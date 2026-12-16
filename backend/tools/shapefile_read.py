"""Read an ESRI shapefile (.shp + .dbf) from a zip into shapely geometries and attribute dicts.

Only what the TNGIS downloads use: points, lines and polygons (with their Z and M variants), in longitude/latitude
or in a WGS84 Transverse Mercator grid such as UTM zone 44N (converted to longitude/latitude here; the
Urban_Local_Body_Boundary layer is the one TNGIS download in UTM). Kept here so building the map data needs no GIS
library beyond shapely.
"""
import math
import re
import struct
import zipfile

import numpy as np
import shapely
from shapely.geometry import LineString, MultiLineString, MultiPoint, MultiPolygon, Point, Polygon

POINT, POLYLINE, POLYGON, MULTIPOINT = 1, 3, 5, 8
BASE = {1: 1, 3: 3, 5: 5, 8: 8, 11: 1, 13: 3, 15: 5, 18: 8, 21: 1, 23: 3, 25: 5, 28: 8}


def _parts(buf, at):
    """(parts, points) of a polyline / polygon record that starts at `at` (after the shape type)."""
    n_parts, n_points = struct.unpack_from("<2i", buf, at + 32)
    idx = list(struct.unpack_from(f"<{n_parts}i", buf, at + 40))
    p0 = at + 40 + 4 * n_parts
    xy = struct.unpack_from(f"<{2 * n_points}d", buf, p0)
    pts = list(zip(xy[0::2], xy[1::2]))
    return [pts[a:b] for a, b in zip(idx, idx[1:] + [n_points])]


def _polygon(rings):
    """Shapefile rings: outer rings run clockwise, holes counter-clockwise; each hole goes in the outer ring holding it."""
    outers, holes = [], []
    for r in rings:
        if len(r) < 4:
            continue
        (holes if shapely.LinearRing(r).is_ccw else outers).append(r)
    if not outers:                                     # some writers ignore the winding rule
        outers, holes = holes, []
    polys = [[o, []] for o in outers]
    for h in holes:
        hp = Polygon(h)
        home = next((p for p in polys if Polygon(p[0]).contains(hp.representative_point())), None)
        if home:
            home[1].append(h)
    geoms = [shapely.make_valid(Polygon(o, hs)) for o, hs in polys]
    geoms = [g for g in geoms if not g.is_empty]
    if not geoms:
        return None
    return geoms[0] if len(geoms) == 1 else shapely.union_all(geoms)


def read_shp(buf):
    """Every record of a .shp file as a shapely geometry (None for a null shape)."""
    out, at = [], 100
    while at + 8 <= len(buf):
        length = struct.unpack_from(">i", buf, at + 4)[0] * 2
        rec = at + 8
        kind = BASE.get(struct.unpack_from("<i", buf, rec)[0], 0)
        body = rec + 4
        if kind == POINT:
            out.append(Point(struct.unpack_from("<2d", buf, body)))
        elif kind == MULTIPOINT:
            n = struct.unpack_from("<i", buf, body + 32)[0]
            xy = struct.unpack_from(f"<{2 * n}d", buf, body + 36)
            out.append(MultiPoint(list(zip(xy[0::2], xy[1::2]))))
        elif kind == POLYLINE:
            lines = [LineString(p) for p in _parts(buf, body) if len(p) > 1]
            out.append(lines[0] if len(lines) == 1 else MultiLineString(lines) if lines else None)
        elif kind == POLYGON:
            out.append(_polygon(_parts(buf, body)))
        else:
            out.append(None)
        at = rec + length
    return out


def read_dbf(buf, encoding="utf-8"):
    """Every record of a .dbf file as a dict of stripped strings (numbers stay as their text)."""
    n, header, size = struct.unpack_from("<IHH", buf, 4)
    fields, at = [], 32
    while buf[at] != 0x0D:
        name = buf[at:at + 11].split(b"\0")[0].decode("ascii", "replace")
        fields.append((name, buf[at + 16]))
        at += 32
    rows, at = [], header
    for _ in range(n):
        rec, at = buf[at:at + size], at + size
        if rec[:1] == b"*":                            # deleted record
            rows.append(None)
            continue
        row, pos = {}, 1
        for name, width in fields:
            raw = rec[pos:pos + width]
            pos += width
            try:
                row[name] = raw.decode(encoding).strip()
            except UnicodeDecodeError:
                row[name] = raw.decode("latin-1").strip()
        rows.append(row)
    return rows


A, F = 6378137.0, 1 / 298.257223563           # WGS84
E2 = F * (2 - F)
EP2 = E2 / (1 - E2)


def tm_params(prj):
    """(false easting, false northing, central meridian, scale) of a WGS84 Transverse Mercator .prj; None for
    plain longitude/latitude. Any other projection or datum is refused, so nothing is read in the wrong place."""
    if "PROJCS" not in prj:
        return None
    if "Transverse_Mercator" not in prj or "WGS_1984" not in prj:
        raise ValueError(f"unsupported projection: {prj[:80]}")

    def par(name, default):
        m = re.search(r'PARAMETER\["%s",\s*([-0-9.eE+]+)\]' % name, prj, re.I)
        return float(m.group(1)) if m else default

    return par("False_Easting", 0.0), par("False_Northing", 0.0), par("Central_Meridian", 0.0), par("Scale_Factor", 1.0)


def tm_to_lonlat(xy, params):
    """Grid coordinates (n x 2 array, metres) to longitude/latitude (Snyder's inverse series, USGS PP 1395, p. 63:
    well under a metre within a few degrees of the central meridian, which covers Tamil Nadu in UTM 44N)."""
    fe, fn, lon0, k0 = params
    x, y = xy[:, 0] - fe, xy[:, 1] - fn
    e1 = (1 - math.sqrt(1 - E2)) / (1 + math.sqrt(1 - E2))
    mu = y / k0 / (A * (1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256))
    phi1 = (mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * np.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * np.sin(4 * mu)
            + (151 * e1 ** 3 / 96) * np.sin(6 * mu) + (1097 * e1 ** 4 / 512) * np.sin(8 * mu))
    s, c, t = np.sin(phi1), np.cos(phi1), np.tan(phi1)
    n1 = A / np.sqrt(1 - E2 * s ** 2)
    r1 = A * (1 - E2) / (1 - E2 * s ** 2) ** 1.5
    t1, c1 = t ** 2, EP2 * c ** 2
    d = x / (n1 * k0)
    lat = phi1 - (n1 * t / r1) * (d ** 2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * EP2) * d ** 4 / 24
                                  + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * EP2 - 3 * c1 ** 2) * d ** 6 / 720)
    lon = (d - (1 + 2 * t1 + c1) * d ** 3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * EP2 + 24 * t1 ** 2) * d ** 5 / 120) / c
    return np.column_stack([lon0 + np.degrees(lon), np.degrees(lat)])


def read_zip(path):
    """[(geometry, attributes)] of the shapefile in a TNGIS download zip, skipping null shapes and deleted rows."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        shp = next(n for n in names if n.lower().endswith(".shp"))
        stem = shp[:-4]
        dbf = next(n for n in names if n.lower() == (stem + ".dbf").lower())
        cpg = next((n for n in names if n.lower() == (stem + ".cpg").lower()), None)
        enc = z.read(cpg).decode("ascii", "replace").strip() if cpg else "utf-8"
        if enc.upper() in ("UTF-8", "UTF8", ""):
            enc = "utf-8"
        prj = next((n for n in names if n.lower() == (stem + ".prj").lower()), None)
        tm = tm_params(z.read(prj).decode("latin-1")) if prj else None
        geoms, rows = read_shp(z.read(shp)), read_dbf(z.read(dbf), enc)
    if tm:
        geoms = [None if g is None else shapely.transform(g, lambda xy: tm_to_lonlat(xy, tm)) for g in geoms]
    return [(g, r) for g, r in zip(geoms, rows) if g is not None and r is not None]

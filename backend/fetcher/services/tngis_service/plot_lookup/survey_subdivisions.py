"""Official TNGIS subdivision polygons for one rural survey number."""
import json
import math
import re
import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

from core.errors import FetchError

from ..browser.ensure_browser import _ensure_browser
from ..files.status_info import _status
from ..login.login_form_open import _login_form_open
from ..login.session_lost import _session_lost
from ..state import S
from ..viewer.open_viewer import _open_viewer

_WAIT_MS = 20_000
_POLL_MS = 250
_MEMORY_CACHE_MAX = 500
_EARTH_RADIUS_M = 6_371_008.8
_CACHE_PATH = Path(__file__).resolve().parents[3] / "data" / "subdiv_geom_cache.sqlite"
_CACHE_LOCK = threading.Lock()

_GEOM_READY_JS = """() => !!(
  typeof landEncryption !== 'undefined' &&
  typeof GI_API_BASE !== 'undefined' &&
  typeof _mapSessionKey !== 'undefined' && _mapSessionKey &&
  typeof _mapSessionId !== 'undefined' && _mapSessionId &&
  typeof _mapCsrfToken !== 'undefined' && _mapCsrfToken
)"""

_FETCH_GEOMETRY_JS = """async ([district, taluk, village, survey]) => {
  if (typeof _mapSessionPromise !== 'undefined' && _mapSessionPromise) {
    try { await _mapSessionPromise; } catch (e) {}
  }
  if (!_mapSessionKey || !_mapSessionId || !_mapCsrfToken) {
    return { success: 0, error: 'session_not_ready', data: null };
  }
  const body = {
    case: 'survey_number',
    code_type: 'revenue',
    district_code: district,
    taluk_code: taluk,
    village_code: village,
    survey_number: survey,
    include_adjoining: false,
  };
  const payload = landEncryption.encrypt(JSON.stringify(body), _mapSessionKey);
  try {
    const response = await fetch(`${GI_API_BASE}/land/get-geom`, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'X-Secure-Request': 'true',
        'X-Session-ID': _mapSessionId,
        'X-CSRF-Token': _mapCsrfToken,
      },
      body: JSON.stringify({ payload }),
    });
    if (response.status === 401 || response.status === 403) {
      return { success: 0, error: 'session_expired', data: null };
    }
    const result = await response.json();
    if (typeof decodeApiResponse === 'function') return decodeApiResponse(result, _mapSessionKey);
    if (!result || !result.payload) return result;
    const decoded = landEncryption.decrypt(result.payload, _mapSessionKey);
    return decoded ? JSON.parse(decoded) : { success: 0, error: 'decrypt_failed', data: null };
  } catch (error) {
    return { success: 0, error: String(error), data: null };
  }
}"""


def _cache_connection():
    _CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(_CACHE_PATH), timeout=10)
    con.execute(
        "CREATE TABLE IF NOT EXISTS survey_subdivisions "
        "(d TEXT NOT NULL, t TEXT NOT NULL, v TEXT NOT NULL, s TEXT NOT NULL, "
        "payload TEXT NOT NULL, PRIMARY KEY (d,t,v,s))"
    )
    return con


def _cache_get(key):
    try:
        with _CACHE_LOCK, closing(_cache_connection()) as con:
            row = con.execute(
                "SELECT payload FROM survey_subdivisions WHERE d=? AND t=? AND v=? AND s=?", key
            ).fetchone()
        return json.loads(row[0]) if row else None
    except (OSError, sqlite3.Error, ValueError) as e:
        print(f"[tngis] subdivision geometry cache read failed: {e}", flush=True)
        return None


def _cache_put(key, value):
    try:
        with _CACHE_LOCK, closing(_cache_connection()) as con:
            with con:
                con.execute(
                    "INSERT OR REPLACE INTO survey_subdivisions (d,t,v,s,payload) VALUES (?,?,?,?,?)",
                    (*key, json.dumps(value, separators=(",", ":"))),
                )
    except (OSError, sqlite3.Error, TypeError, ValueError) as e:
        print(f"[tngis] subdivision geometry cache write failed: {e}", flush=True)


def _base_survey(value):
    return str(value or "").strip().split("/", 1)[0].upper()


def _position_tree(value):
    if not isinstance(value, list):
        return
    if len(value) >= 2 and all(isinstance(n, (int, float)) and math.isfinite(n) for n in value[:2]):
        lon, lat = float(value[0]), float(value[1])
        if -180 <= lon <= 180 and -90 <= lat <= 90:
            yield lon, lat
        return
    for item in value:
        yield from _position_tree(item)


def _valid_geometry(geometry):
    if isinstance(geometry, str):
        try:
            geometry = json.loads(geometry)
        except ValueError:
            return None
    if not isinstance(geometry, dict) or geometry.get("type") not in ("Polygon", "MultiPolygon"):
        return None
    coords = geometry.get("coordinates")
    points = list(_position_tree(coords))
    if len(points) < 4:
        return None
    return geometry, points


def _point_in_ring(point, ring):
    x, y = point
    inside = False
    for i, current in enumerate(ring):
        previous = ring[i - 1]
        x1, y1 = previous[:2]
        x2, y2 = current[:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _label_point(geometry, points):
    xs, ys = zip(*points)
    bbox_center = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    for polygon in polygons:
        if polygon and _point_in_ring(bbox_center, polygon[0]):
            return bbox_center
    # A vertex average is a stable fallback for narrow or concave parcels.
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def _ring_area_centroid(ring, reference_lat):
    if not isinstance(ring, list) or len(ring) < 4:
        return 0.0, None
    scale_x = math.cos(math.radians(reference_lat)) * _EARTH_RADIUS_M
    projected = [
        (math.radians(point[0]) * scale_x, math.radians(point[1]) * _EARTH_RADIUS_M)
        for point in ring
        if isinstance(point, (list, tuple)) and len(point) >= 2
    ]
    if len(projected) < 4:
        return 0.0, None
    cross_sum = 0.0
    x_sum = 0.0
    y_sum = 0.0
    for index, (x2, y2) in enumerate(projected):
        x1, y1 = projected[index - 1]
        cross = x1 * y2 - x2 * y1
        cross_sum += cross
        x_sum += (x1 + x2) * cross
        y_sum += (y1 + y2) * cross
    if abs(cross_sum) < 1e-8:
        return 0.0, None
    signed_area = cross_sum / 2
    return abs(signed_area), (x_sum / (3 * cross_sum), y_sum / (3 * cross_sum))


def _geometry_metrics(geometry, points):
    reference_lat = sum(lat for _, lat in points) / len(points)
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    total_area = 0.0
    weighted_x = 0.0
    weighted_y = 0.0
    spherical_area = 0.0
    for polygon in polygons:
        if not polygon:
            continue
        for ring_index, ring in enumerate(polygon):
            area, center = _ring_area_centroid(ring, reference_lat)
            if not area:
                continue
            sign = 1 if ring_index == 0 else -1
            total_area += sign * area
            if center:
                weighted_x += sign * area * center[0]
                weighted_y += sign * area * center[1]
            ring_area = 0.0
            for index, current in enumerate(ring):
                previous = ring[index - 1]
                lon1, lat1 = map(math.radians, previous[:2])
                lon2, lat2 = map(math.radians, current[:2])
                ring_area += (lon2 - lon1) * (2 + math.sin(lat1) + math.sin(lat2))
            spherical_area += sign * abs(ring_area * _EARTH_RADIUS_M**2 / 2)

    if total_area <= 0:
        lon, lat = _label_point(geometry, points)
        total_area = max(spherical_area, 0.0)
    else:
        scale_x = math.cos(math.radians(reference_lat)) * _EARTH_RADIUS_M
        lon = math.degrees(weighted_x / total_area / scale_x) if scale_x else sum(x for x, _ in points) / len(points)
        lat = math.degrees(weighted_y / total_area / _EARTH_RADIUS_M)

    xs, ys = zip(*points)
    bbox = [min(xs), min(ys), max(xs), max(ys)]
    return round(max(spherical_area, 0.0), 2), [round(lat, 6), round(lon, 6)], bbox


def _features(data, survey):
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            return [], []
    raw = data.get("features") if isinstance(data, dict) else data
    if not isinstance(raw, list):
        return [], []

    polygons, labels = [], []
    for index, feature in enumerate(raw):
        if not isinstance(feature, dict):
            continue
        props = feature.get("properties") if isinstance(feature.get("properties"), dict) else {}
        if props.get("is_adjoining"):
            continue
        reported_survey = props.get("survey_number") or props.get("survey_no")
        if reported_survey and _base_survey(reported_survey) != survey:
            continue
        sub = ""
        for field in ("sub_division_number", "sub_division", "subdiv_no", "SubdivNo", "subdivision"):
            value = props.get(field)
            if value not in (None, ""):
                candidate = str(value).strip()
                if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9/-]{0,19}", candidate):
                    sub = candidate
                    break
        if not sub:
            continue
        valid = _valid_geometry(feature.get("geometry"))
        if valid is None:
            continue
        geometry, points = valid
        lon, lat = _label_point(geometry, points)
        area_sqm, centroid, bbox = _geometry_metrics(geometry, points)
        label = f"{survey}/{sub}"
        polygons.append({
            "type": "Feature",
            "id": index,
            "properties": {
                "sub": sub,
                "survey_no": survey,
                "label": label,
                "area_sqm": area_sqm,
                "centroid": centroid,
                "bbox": bbox,
            },
            "geometry": geometry,
        })
        labels.append({
            "type": "Feature",
            "id": index,
            "properties": {"sub": sub, "label": label},
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
        })
    return polygons, labels


def survey_subdivisions_geom(payload: dict) -> dict:
    """Fetch/cache every official subdivision polygon for a survey from the authenticated GI Viewer."""
    codes = tuple(str(payload.get(name) or "").strip() for name in
                  ("district_code", "taluk_code", "village_code"))
    survey = _base_survey(payload.get("survey_no"))
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{1,16}", code) for code in codes) or not re.fullmatch(
        r"[A-Z0-9.-]{1,32}", survey
    ):
        raise FetchError("Missing or invalid village and survey details.", 400)
    key = (*codes, survey)

    memory = S.setdefault("survey_subdivisions_cache", {})
    if key in memory:
        return memory[key]
    cached = _cache_get(key)
    if cached is not None:
        memory[key] = cached
        return cached
    if not S["logged_in"]:
        return {"status": "need_login", **_status()}

    page = _ensure_browser()
    S["last_used"] = time.time()
    # Fast path: when the GI Viewer is already open and session keys are live, skip _open_viewer & _session_lost checks.
    ready = False
    try:
        ready = bool(page.evaluate(_GEOM_READY_JS))
    except Exception:
        ready = False
    if not ready:
        _open_viewer(page)
        if _session_lost(page):
            S["logged_in"] = False
            return {"status": "need_login", "message": "The GI Viewer login has expired. Log in again.", **_status()}
        waited = 0
        while waited < _WAIT_MS:
            ready = bool(page.evaluate(_GEOM_READY_JS))
            if ready:
                break
            page.wait_for_timeout(_POLL_MS)
            waited += _POLL_MS
    if not ready:
        if _login_form_open(page):
            S["logged_in"] = False
            return {"status": "need_login", "message": "The GI Viewer login has expired. Log in again.", **_status()}
        return {"status": "not_ready", "survey_no": survey, "count": 0, "features": {"type": "FeatureCollection", "features": []},
                "labels": {"type": "FeatureCollection", "features": []}, "message": "The GI Viewer map is not ready yet."}

    result = page.evaluate(_FETCH_GEOMETRY_JS, [*codes, survey])
    if isinstance(result, dict) and (result.get("rate_limited") or result.get("status") == 429):
        return {"status": "rate_limited", "survey_no": survey, "retry_after_seconds": result.get("retry_after_seconds"), "count": 0,
                "features": {"type": "FeatureCollection", "features": []},
                "labels": {"type": "FeatureCollection", "features": []}}
    if isinstance(result, dict) and result.get("error"):
        if result["error"] in ("session_expired", "unauthorized"):
            S["logged_in"] = False
            return {"status": "need_login", "message": "The GI Viewer login has expired. Log in again.", **_status()}
        status = "not_ready" if result["error"] == "session_not_ready" else "error"
        return {
            "status": status,
            "survey_no": survey,
            "count": 0,
            "message": "The GI Viewer geometry request could not be completed.",
            "features": {"type": "FeatureCollection", "features": []},
            "labels": {"type": "FeatureCollection", "features": []},
        }
    data = result.get("data") if isinstance(result, dict) else None
    polygons, labels = _features(data, survey)
    response = {
        "status": "success" if polygons else "empty",
        "survey_no": survey,
        "count": len(polygons),
        "features": {"type": "FeatureCollection", "features": polygons},
        "labels": {"type": "FeatureCollection", "features": labels},
        "source": "TNGIS Tamil Nilam GI Viewer",
    }
    if polygons:
        memory[key] = response
        while len(memory) > _MEMORY_CACHE_MAX:
            memory.pop(next(iter(memory)))
        _cache_put(key, response)
    S["last_used"] = time.time()
    print(f"[tngis] subdivisions {survey}: {len(polygons)} polygon(s)", flush=True)
    return response

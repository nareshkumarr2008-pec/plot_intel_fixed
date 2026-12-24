import _targets  # noqa: F401
import pytest

from core.errors import FetchError
from services.tngis_service.plot_lookup import survey_subdivisions as module


def test_extracts_only_valid_inner_subdivision_polygons():
    raw = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"sub_division_number": "2A"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[80, 12], [80.01, 12], [80.01, 12.01], [80, 12]]],
                },
            },
            {
                "type": "Feature",
                "properties": {"sub_division": "3", "is_adjoining": True},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[80, 12], [80.01, 12], [80.01, 12.01], [80, 12]]],
                },
            },
            {
                "type": "Feature",
                "properties": {"sub_division": "4"},
                "geometry": {"type": "Point", "coordinates": [80, 12]},
            },
        ],
    }

    polygons, labels = module._features(raw, "102")

    assert [feature["properties"]["sub"] for feature in polygons] == ["2A"]
    assert labels[0]["properties"]["label"] == "102/2A"
    assert labels[0]["geometry"]["type"] == "Point"
    assert polygons[0]["properties"]["area_sqm"] > 0
    assert polygons[0]["properties"]["centroid"] == [12.003333, 80.006667]
    assert polygons[0]["properties"]["bbox"] == [80.0, 12.0, 80.01, 12.01]


def test_rejects_punctuation_only_subdivision_codes():
    raw = {
        "features": [
            {
                "type": "Feature",
                "properties": {"sub_division_number": "///"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[80, 12], [80.01, 12], [80.01, 12.01], [80, 12]]],
                },
            }
        ]
    }

    polygons, labels = module._features(raw, "102")

    assert polygons == []
    assert labels == []


def test_rejects_invalid_village_codes_before_opening_tngis(monkeypatch):
    monkeypatch.setitem(module.S, "logged_in", True)
    with pytest.raises(FetchError, match="invalid village"):
        module.survey_subdivisions_geom(
            {"district_code": "../", "taluk_code": "02", "village_code": "003", "survey_no": "102"}
        )


def test_successful_geometry_is_cached_on_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "_CACHE_PATH", tmp_path / "subdiv.sqlite")
    key = ("01", "02", "003", "102")
    value = {"status": "success", "count": 1}

    module._cache_put(key, value)

    assert module._cache_get(key) == value

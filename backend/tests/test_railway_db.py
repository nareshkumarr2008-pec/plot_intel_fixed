import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import railway_db


class RailwayDbTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.orig_db = railway_db.DB_PATH
        railway_db.DB_PATH = self.tmp.name
        railway_db._CACHE.clear()

        conn = railway_db.init_db(self.tmp.name)
        conn.executemany(
            "INSERT INTO railway_stations (name, type, district, lat, lng) VALUES (?, ?, ?, ?, ?)",
            [
                ("Chennai Central", "railway", "Chennai", 13.0827, 80.2707),
                ("Pudukkottai", "railway", "Pudukkottai", 10.3797, 78.8208),
                ("Central Metro", "metro", "Chennai", 13.0815, 80.2731),
            ],
        )
        conn.execute(
            "INSERT INTO railway_tracks (name, geojson) VALUES (?, ?)",
            ("Main Line", json.dumps({"type": "LineString", "coordinates": [[80.2700, 13.0820], [80.2750, 13.0820]]})),
        )
        conn.commit()
        conn.close()
        railway_db._load_data(force=True)

    def tearDown(self):
        railway_db.DB_PATH = self.orig_db
        railway_db._CACHE.clear()
        os.unlink(self.tmp.name)

    def test_chennai_within_500m_and_metro(self):
        res = railway_db.nearby_railway(13.0825, 80.2720, "Chennai")
        self.assertTrue(res["in_chennai"])
        self.assertEqual(res["station"]["name"], "Chennai Central")
        self.assertEqual(res["metro"]["name"], "Central Metro")
        self.assertTrue(res["track"]["is_too_close"])
        self.assertLess(res["track"]["distance_km"], 0.5)

    def test_non_chennai_no_metro_and_exact_distance(self):
        res = railway_db.nearby_railway(10.5000, 78.6000, "Pudukkottai")
        self.assertFalse(res["in_chennai"])
        self.assertIsNone(res["metro"])
        self.assertEqual(res["station"]["name"], "Pudukkottai")
        self.assertGreater(res["station"]["distance_km"], 10.0)

    def test_24h_cache_hit(self):
        res1 = railway_db.nearby_railway(13.0825, 80.2720, "Chennai")
        railway_db._RAILWAY_STATIONS.clear()
        res2 = railway_db.nearby_railway(13.0825, 80.2720, "Chennai")
        self.assertEqual(res1, res2)

    def test_missing_database_is_reported_not_answered_empty(self):
        railway_db.DB_PATH = self.tmp.name + ".absent"
        railway_db._load_data(force=True)
        with self.assertRaises(railway_db.DataMissing):
            railway_db.nearby_railway(13.0825, 80.2720, "Chennai")


if __name__ == "__main__":
    unittest.main()

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bus_db
import railway_db


class BusDbTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.orig_db = bus_db.DB_PATH
        bus_db.DB_PATH = self.tmp.name
        bus_db._CACHE.clear()

        conn = bus_db.init_db(self.tmp.name)
        conn.executemany(
            "INSERT INTO bus_stops (name, type, district, lat, lng) VALUES (?, ?, ?, ?, ?)",
            [
                ("Thiruvarur New Bus Stand", "bus_stand", "Thiruvarur", 10.7662, 79.6347),
                ("Vilamal Bus Stop", "bus_stop", "Thiruvarur", 10.7700, 79.6500),
            ],
        )
        conn.commit()
        conn.close()
        bus_db._load_data(force=True)

    def tearDown(self):
        bus_db.DB_PATH = self.orig_db
        bus_db._CACHE.clear()
        os.unlink(self.tmp.name)

    def test_nearby_bus_and_bbox(self):
        res = bus_db.nearby_bus(10.7670, 79.6360)
        self.assertEqual(res["bus_stand"]["name"], "Thiruvarur New Bus Stand")
        self.assertEqual(res["bus_stop"]["name"], "Vilamal Bus Stop")
        fc = bus_db.stops_in_bbox([79.60, 10.75, 79.66, 10.78])
        self.assertEqual(len(fc["features"]), 2)

    def test_missing_database_is_reported_not_answered_empty(self):
        bus_db.DB_PATH = self.tmp.name + ".absent"
        bus_db._load_data(force=True)
        with self.assertRaises(bus_db.DataMissing):
            bus_db.nearby_bus(10.7670, 79.6360)

    def test_cache_stays_bounded(self):
        for i in range(railway_db.CACHE_MAX):
            bus_db._CACHE[(i, i)] = (0.0, {})
        bus_db.nearby_bus(10.7670, 79.6360)
        self.assertEqual(len(bus_db._CACHE), 1)


if __name__ == "__main__":
    unittest.main()

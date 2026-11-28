import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from asha.app import app


class Api(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()

    def test_ask(self):
        r = self.c.post("/api/ask", json={"q": "pregnant woman having fits"}).get_json()
        self.assertEqual(r["level"], "RED")

    def test_visits(self):
        r = self.c.get("/api/visits?date=2026-11-28&limit=5").get_json()
        self.assertEqual(len(r["items"]), 5)
        self.assertGreater(r["summary"]["total"], 5)

    def test_bad_date(self):
        self.assertEqual(self.c.get("/api/visits?date=nope").status_code, 400)

    def test_index_served(self):
        self.assertEqual(self.c.get("/").status_code, 200)


if __name__ == "__main__":
    unittest.main()

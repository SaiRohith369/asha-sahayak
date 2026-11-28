import os, sys, unittest
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from asha import planner

T = date(2026, 11, 28)


def row(**kw):
    base = dict(household_id="HH1", head_name="X", village="V", member_id="M1", member_name="Asha", category="general",
                dob="", edd="", last_visit="", high_risk="0", vaccines_done="", notes="")
    base.update(kw)
    return base


class Planner(unittest.TestCase):
    def test_anc_due_and_not_due(self):
        edd = (T + timedelta(days=100)).isoformat()  # ~26 weeks: monthly
        due = planner.plan(T, [row(category="pregnant", edd=edd, last_visit=(T - timedelta(days=40)).isoformat())])
        self.assertEqual(len(due), 1)
        not_due = planner.plan(T, [row(category="pregnant", edd=edd, last_visit=(T - timedelta(days=5)).isoformat())])
        self.assertEqual(not_due, [])

    def test_past_edd_is_top(self):
        rows = [row(category="pregnant", edd=(T - timedelta(days=4)).isoformat(), member_id="A"),
                row(category="adult_htn", member_id="B")]
        self.assertEqual(planner.plan(T, rows)[0]["beneficiary_id"], "A")

    def test_newborn_hbnc(self):
        dob = (T - timedelta(days=8)).isoformat()
        items = planner.plan(T, [row(category="newborn", dob=dob, last_visit=(T - timedelta(days=5)).isoformat())])
        self.assertIn("day 7", items[0]["task"])

    def test_vaccine_due(self):
        dob = (T - timedelta(days=60)).isoformat()
        items = planner.plan(T, [row(category="child", dob=dob, vaccines_done="birth")])
        self.assertIn("6-week", items[0]["task"])

    def test_high_risk_ranks_higher(self):
        edd = (T + timedelta(days=100)).isoformat()
        lv = (T - timedelta(days=40)).isoformat()
        a = planner.plan(T, [row(category="pregnant", edd=edd, last_visit=lv, high_risk="1")])[0]["score"]
        b = planner.plan(T, [row(category="pregnant", edd=edd, last_visit=lv)])[0]["score"]
        self.assertGreater(a, b)


if __name__ == "__main__":
    unittest.main()

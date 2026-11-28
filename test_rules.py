import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from asha import rules


def fired(text):
    return rules.top_level(rules.check(text))


class DangerSigns(unittest.TestCase):
    def test_headline_demo_case(self):
        self.assertEqual(fired("8 mahine ki pregnant hai, bleeding ho rahi hai"), "RED")

    def test_languages(self):
        for q in ["గర్భిణికి రక్తస్రావం అవుతోంది", "गर्भवती को खून आ रहा है", "baby dudh nahi pi raha",
                  "paapa paalu tagatledu", "pregnant woman having fits"]:
            self.assertEqual(fired(q), "RED", q)

    def test_typos(self):
        for q in ["bleding in pregnancy", "preganant women convulsions", "baby ka badan thanda hai"]:
            self.assertIsNotNone(fired(q), q)

    def test_numbers(self):
        self.assertEqual(fired("pregnant BP 150/100"), "RED")
        self.assertEqual(fired("pregnant Hb 6"), "RED")
        self.assertEqual(fired("BP 190/125"), "RED")
        self.assertIsNone(fired("pregnant BP 110/70"))

    def test_routine_is_quiet(self):
        for q in ["how to measure blood pressure in pregnancy", "IFA tablet schedule", "when is BCG given",
                  "टीकाकरण की सारणी बताइए", "how to teach breastfeeding position"]:
            self.assertIsNone(fired(q), q)

    def test_no_negation_by_design(self):
        # We never assume a danger sign is absent.
        self.assertEqual(fired("pregnant, no bleeding"), "RED")

    def test_alert_explains_itself(self):
        a = rules.check("pregnant woman having fits")[0]
        self.assertTrue(a["matched"] and a["protocol_ref"] and a["title_hi"] and a["title_te"])


if __name__ == "__main__":
    unittest.main()

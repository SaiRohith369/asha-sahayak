import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from asha.assistant import Assistant

A = Assistant()


class Pipeline(unittest.TestCase):
    def test_danger_beats_everything(self):
        r = A.ask("pregnant, bleeding, what dose of antibiotic should I give")
        self.assertEqual(r["level"], "RED")
        self.assertTrue(r["citations"])

    def test_answer_is_cited(self):
        r = A.ask("IFA tablet kab tak leni hai")
        self.assertEqual(r["level"], "INFO")
        self.assertEqual(r["citations"][0]["id"], "ANC-02")
        for line in r["answer"]:  # extractive: every line is copied from the cited section
            self.assertIn(line, A.by_id["ANC-02"]["body"])

    def test_refusal(self):
        for q in ["what dose of amoxicillin for baby", "antibiotic kitna dena hai", "paracetamol syrup kitne ml"]:
            self.assertEqual(A.ask(q)["level"], "REFUSED", q)

    def test_out_of_scope(self):
        for q in ["who won the cricket match", "tell me a joke", "capital of France"]:
            self.assertEqual(A.ask(q)["level"], "NO_MATCH", q)

    def test_empty(self):
        self.assertEqual(A.ask("   ")["level"], "NO_MATCH")


if __name__ == "__main__":
    unittest.main()

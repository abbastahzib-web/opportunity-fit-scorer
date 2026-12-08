import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fitscore import RubricError, load_rubric, score, score_all  # noqa: E402
from fitscore.cli import load_opportunities  # noqa: E402

RUBRIC = """
name = "test"
[priority]
hot_min = 3
warm_min = 2
cold_min = 1

[[must_have]]
id = "M1"
label = "B2B"
field = "customer"
in = ["b2b", "enterprise"]

[[deal_breaker]]
id = "D1"
label = "Equity only"
field = "pay"
equals = "equity only"

[[nice_to_have]]
id = "N1"
label = "Warm route"
field = "route"
equals = "warm"
weight = 2

[[nice_to_have]]
id = "N2"
label = "Early stage"
field = "stage"
in = ["seed", "series a"]

[[nice_to_have]]
id = "N3"
label = "Judgement call"

[[risk]]
id = "R1"
label = "Short runway"
field = "runway_months"
max = 8
"""


def rubric_from(text):
    with tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False) as fh:
        fh.write(text)
    return load_rubric(fh.name)


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.r = rubric_from(RUBRIC)

    def test_hot(self):
        res = score({"name": "a", "customer": "B2B", "route": "warm", "stage": "Seed"}, self.r)
        self.assertEqual(res.priority, "hot")
        self.assertEqual(res.points, 3)
        self.assertEqual(res.score_line, "3 of 4: N1 N2")

    def test_must_have_fail_skips(self):
        res = score({"customer": "consumer", "route": "warm"}, self.r)
        self.assertEqual(res.priority, "skip")

    def test_missing_must_have_goes_to_review(self):
        res = score({"route": "warm"}, self.r)
        self.assertEqual(res.priority, "review")
        self.assertTrue(res.open_questions)

    def test_deal_breaker_skips(self):
        res = score({"customer": "b2b", "route": "warm", "pay": "Equity Only"}, self.r)
        self.assertEqual(res.priority, "skip")

    def test_missing_deal_breaker_is_unchecked_not_blocking(self):
        res = score({"customer": "b2b", "stage": "seed"}, self.r)
        self.assertEqual(res.priority, "cold")
        self.assertEqual(len(res.unchecked), 1)

    def test_risk_caps_priority(self):
        res = score({"customer": "b2b", "route": "warm", "stage": "seed", "runway_months": 5}, self.r)
        self.assertEqual(res.priority, "cold")
        self.assertEqual(len(res.risks), 1)

    def test_zero_points_skips(self):
        res = score({"customer": "b2b"}, self.r)
        self.assertEqual(res.priority, "skip")

    def test_manual_answer(self):
        res = score({"customer": "b2b", "answers": {"N3": "yes"}}, self.r)
        self.assertEqual(res.gained, ["N3"])

    def test_answer_overrides_field(self):
        res = score({"customer": "consumer", "answers": {"M1": True}, "stage": "seed"}, self.r)
        self.assertEqual(res.priority, "cold")

    def test_sorting(self):
        opps = [
            {"name": "skip me", "customer": "consumer"},
            {"name": "warm", "customer": "b2b", "route": "warm"},
            {"name": "hot", "customer": "b2b", "route": "warm", "stage": "seed"},
        ]
        self.assertEqual([r.name for r in score_all(opps, self.r)], ["hot", "warm", "skip me"])


class RubricErrors(unittest.TestCase):
    def test_duplicate_id(self):
        with self.assertRaises(RubricError):
            rubric_from('[[must_have]]\nid="A"\n[[risk]]\nid="A"\n')

    def test_field_without_operator(self):
        with self.assertRaises(RubricError):
            rubric_from('[[must_have]]\nid="A"\nfield="x"\n')

    def test_two_operators(self):
        with self.assertRaises(RubricError):
            rubric_from('[[must_have]]\nid="A"\nfield="x"\nmin=1\nmax=2\n')


class ExampleFiles(unittest.TestCase):
    def test_csv_lists_and_answers(self):
        opps = load_opportunities(str(ROOT / "examples" / "engagements.csv"))
        corvid = next(o for o in opps if o["name"] == "Corvid Sensors")
        self.assertEqual(corvid["answers"]["N5"], "yes")
        self.assertIn("|", corvid["symptoms"])

    def test_examples_run(self):
        for rubric, data in [
            ("commercial-leadership-role.toml", "roles.json"),
            ("fractional-gtm-engagement.toml", "engagements.csv"),
        ]:
            out = subprocess.run(
                [sys.executable, "-m", "fitscore", f"rubrics/{rubric}", f"examples/{data}", "-f", "json"],
                cwd=ROOT, capture_output=True, text=True, check=True,
            ).stdout
            results = json.loads(out)
            self.assertTrue(results)
            self.assertEqual(results[0]["priority"], "hot")


if __name__ == "__main__":
    unittest.main()

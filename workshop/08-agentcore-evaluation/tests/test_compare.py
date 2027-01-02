"""Exercise the shared Workshop 5 constraints without a model or a cluster."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ASSETS = Path(__file__).resolve().parents[1] / "assets"
sys.path.insert(0, str(ASSETS))

import compare
import verify


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.case = next(c for c in compare.CASES if c["name"] == "accident")
        self.s = compare.snapshot(self.case)

    def test_replay_keeps_controller_cases_out_of_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = subprocess.run([sys.executable, "-B", ASSETS / "compare.py", "replay"],
                                 cwd=tmp, check=True, capture_output=True, text=True)
            self.assertIn("stale REMEASURE", run.stdout)
            folder, = Path(tmp).glob("evaluation-*")
            with (folder / "comparison.csv").open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 9)
            self.assertEqual([r["status"] for r in rows], ["VALID", "VALID", "AGREED",
                             "VALID", "INVALID", "AGREED", "VALID", "VALID", "ESCALATED"])
            self.assertTrue(all(not r["ms"] and not r["inputTokens"] for r in rows))
            self.assertFalse(list(folder.glob("*-span.json")))

    def test_single_repair_stops_after_one_retry(self):
        ask = Mock(side_effect=[compare.pair([5500, 1701]), compare.pair([5500, 1700])])
        result = compare.trial(self.s, "single", ask)
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(len(result["turns"]), 2)
        message = json.loads(ask.call_args.args[1])
        self.assertEqual(message["ranges_kbps"]["festival_kbps"], [1000, 2200])
        self.assertEqual(message["correction"]["festival_max_if_ambulance_unchanged"], 1700)
        ask = Mock(return_value=compare.pair([5500, 1701]))
        self.assertEqual(compare.trial(self.s, "single", ask)["status"], "INVALID")
        self.assertEqual(ask.call_count, 2)

    def test_timeout_and_veto_are_different(self):
        failed = compare.trial(self.s, "multi", Mock(side_effect=TimeoutError))
        self.assertEqual(failed["status"], "INCONCLUSIVE")
        veto = compare.trial(self.s, "multi", compare.scripted(dict(self.case, veto=True)))
        self.assertEqual((veto["status"], veto["offer"]), ("ESCALATED", None))

    def test_paired_order_and_usage(self):
        def ask(model, role, message, instruction, usage):
            usage.append({"inputTokens": 10, "outputTokens": 2})
            return compare.scripted(self.case)(role, message)

        with tempfile.TemporaryDirectory() as tmp, patch.object(compare.agent, "ask", ask), \
                patch("builtins.print"):
            rows = compare.run(Path(tmp), [self.case], 2, model=object())
            self.assertEqual([r["arm"] for r in rows], ["code", "single", "multi", "code", "multi", "single"])
            self.assertEqual([r["inputTokens"] for r in rows[:3]], [None, 10, 50])
            self.assertEqual(len(list(Path(tmp).glob("*-span.json"))), 4)

    def test_stop_before_traffic_on_invalid_pair(self):
        path = Mock()
        for mode, case, rate in [("bedrock", "accident", 1701), ("replay", "accident", 1700),
                                  ("bedrock", "tight", 1700)]:
            path.read_text.return_value = json.dumps(dict(mode=mode, case=case, arm="single",
                                                         status="VALID", offer=compare.pair([5500, rate])))
            with self.assertRaises(ValueError):
                verify.verify("demo", path)

    def test_partial_results_survive_inference_failure(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(compare.agent, "ask", side_effect=TimeoutError), \
                patch("builtins.print"):
            with self.assertRaises(RuntimeError):
                compare.run(Path(tmp), [self.case], 1, model=object())
            with (Path(tmp) / "comparison.csv").open(encoding="utf-8") as handle:
                self.assertEqual([r["status"] for r in csv.DictReader(handle)], ["VALID", "INCONCLUSIVE"])

    def test_measurement_needs_approval_and_fresh_baseline(self):
        for approval, fresh, expected in [("", True, "CANCELLED"), ("APPLY demo 5500 1700", False, "REMEASURE"),
                                          ("APPLY demo 5500 1700", True, "UNSATISFIED")]:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(Path, "cwd", return_value=Path(tmp)), patch.object(verify.lab, "check_context"), \
                    patch("builtins.input", side_effect=["BASELINE demo", approval]), patch("builtins.print"), \
                    patch.object(verify, "fresh", return_value=fresh), patch.object(verify, "Pair") as network:
                output = Path(tmp) / "candidate.json"
                compare.save(output, dict(status="VALID", offer=compare.pair([5500, 1700]),
                                          arm="single", mode="bedrock", case="accident"))
                network.return_value.pair.side_effect = [compare.lab.fixture(), compare.lab.fixture(False, True)]
                self.assertEqual(verify.verify("demo", output), expected)
                self.assertEqual(network.return_value.pair.call_count, 2 if expected == "UNSATISFIED" else 1)


if __name__ == "__main__":
    unittest.main()

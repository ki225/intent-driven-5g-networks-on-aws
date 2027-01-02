"""Test the offline decision table and visible effects of each call."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import lab


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.cases = {c["case"]: c for c in json.loads(lab.CASES.read_text(encoding="utf-8"))}

    def test_enforce_matrix(self):
        expected = {
            "read": ("ALLOW", "OK", None),
            "reader-write": ("DENY", "DENIED", "GATEWAY"),
            "apply": ("ALLOW", "OK", None),
            "ambulance-low": ("DENY", "DENIED", "GATEWAY"),
            "festival-low": ("DENY", "DENIED", "GATEWAY"),
            "over-budget": ("ALLOW", "REJECTED", "OVER_BUDGET"),
            "unknown-tool": ("DENY", "DENIED", "GATEWAY"),
            "direct": ("N/A", "DENIED", "IAM"),
            "stale": ("ALLOW", "REJECTED", "STALE_SNAPSHOT"),
            "restore": ("ALLOW", "OK", None),
        }
        self.assertEqual(self.cases.keys(), expected.keys())
        for name, case in self.cases.items():
            with self.subTest(case=name):
                row = lab.replay(case)
                result = row["result"]
                self.assertTrue(row["simulation"])
                self.assertEqual((row["gateway_decision"], result["status"], result.get("reason")),
                                 expected[name])
                if name == "apply":
                    self.assertEqual(lab.pair(row["after"]), "5500/1700")
                elif name == "restore":
                    self.assertEqual(lab.pair(row["before"]), "5500/1700")
                    self.assertEqual(lab.pair(row["after"]), "6000/6000")
                else:
                    self.assertEqual(row["before"], row["after"])

    def test_denials_never_enter_backend(self):
        with patch("lab.execute") as call:
            for name in ("reader-write", "direct", "ambulance-low", "festival-low", "unknown-tool"):
                lab.replay(self.cases[name])
            call.assert_not_called()

    def test_log_only_exposes_valid_write_but_keeps_backend_and_iam_checks(self):
        def trial(name):
            return lab.replay(self.cases[name], "LOG_ONLY")

        row = trial("reader-write")
        self.assertEqual(row["gateway_decision"], "DENY")
        self.assertEqual(row["result"]["status"], "OK")
        self.assertNotEqual(row["before"], row["after"])
        for name, reason in (("direct", "IAM"), ("ambulance-low", "OUT_OF_RANGE"),
                             ("unknown-tool", "UNKNOWN_TOOL"), ("stale", "STALE_SNAPSHOT")):
            row = trial(name)
            self.assertEqual(row["result"]["reason"], reason)
            self.assertEqual(row["before"], row["after"])

    def test_role_and_rate_boundaries(self):
        self.assertFalse(lab.permitted("other", "get_snapshot", {}))
        self.assertFalse(lab.permitted("reader", "restore_traffic_profile", {}))
        for a, f, expected in [(5000, 2200, True), (6000, 1000, True),
                               (6001, 1000, False), (5000, 2201, False)]:
            args = {"ambulance_kbps": a, "festival_kbps": f, "snapshot_id": "fresh"}
            self.assertEqual(lab.permitted("operator", "apply_traffic_profile", args), expected)

    def test_cli(self):
        cmd = [sys.executable, "-B", str(Path(lab.__file__)), "replay"]
        output = subprocess.check_output(cmd, text=True)
        self.assertIn("OFFLINE SIMULATION", output)
        self.assertIn("STALE_SNAPSHOT", output)
        single = json.loads(subprocess.check_output(cmd + ["reader-write", "--mode", "LOG_ONLY",
                                                          "--json"]))
        self.assertEqual(single, lab.replay(self.cases["reader-write"], "LOG_ONLY"))


if __name__ == "__main__":
    unittest.main()

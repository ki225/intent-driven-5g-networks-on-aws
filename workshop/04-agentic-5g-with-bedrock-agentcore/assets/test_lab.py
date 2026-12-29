"""Run with python3 -B test_lab.py. No AWS account or Kubernetes cluster required."""

import json
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

import lab

PROTECT = {"service": "PROTECT", "ran": "CLEAR", "core": "LIMIT_BACKGROUND"}


class FakeNetwork(lab.Replay):
    def __init__(self, name="accident", fail=()):
        super().__init__(name)
        self.fail, self.calls = set(fail), []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def limit(self):
        self.calls.append("limit")
        super().limit()
        if "limit" in self.fail:
            raise RuntimeError("drift")

    def restore(self):
        self.calls.append("restore")
        if "restore" in self.fail:
            raise RuntimeError("restore failed")
        super().restore()


class Cases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        for item in (patch("builtins.print"),
                     patch.dict("sys.modules", {"live": None, "cloud": None})):
            item.start()
            self.addCleanup(item.stop)

    def report(self):
        (path,) = Path.cwd().glob("report-*.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        path.unlink()
        return data

    def live(self, net, decide=lab.replay_decide, answer="APPLY lab"):
        modules = {"live": types.SimpleNamespace(Network=lambda context: net),
                   "cloud": types.SimpleNamespace(decide=decide)}
        with patch.dict("sys.modules", modules), patch("builtins.input", return_value=answer):
            return lab.main(["run", "--live", "--context", "lab"])

    def test_replays_stay_offline(self):
        # setUp blocks imports of live and cloud.
        expected = {"accident": ("SATISFIED", 0), "normal": ("NO_ACTION", 0),
                    "recovery": ("RESTORED", 0), "unknown": ("UNKNOWN", 1),
                    "regression": ("ROLLED_BACK", 1)}
        ids = set()
        for name, (status, code) in expected.items():
            with self.subTest(name):
                self.assertEqual(lab.main(["replay", name]), code)
                report = self.report()
                self.assertEqual((report["status"], report["limited"]), (status, False))
                self.assertEqual(bool(report["incidents"]), code == 1)
                ids.add(report["report_id"])
        self.assertEqual(len(ids), len(expected))

    def test_live_limits_once_then_recovers(self):
        net, seen = FakeNetwork(), []

        def decide(state):
            seen.append(state)
            return lab.replay_decide(state)

        self.assertEqual(self.live(net, decide), 0)
        self.assertEqual(net.calls, ["limit", "restore"])
        self.assertEqual([s["scenario"] for s in seen], ["accident", "recovery"])
        self.assertEqual(set(seen[0]), {"snapshot_id", "scenario", "round", "captured_at",
                                        "limited", *lab.MEASURES})
        report = self.report()
        self.assertEqual((report["status"], report["recovery"], report["limited"]),
                         ("SATISFIED", "RESTORED", False))

    def test_disagreement_stops_after_three_rounds(self):
        net = FakeNetwork()
        self.assertEqual(self.live(net, lambda state: {**PROTECT, "ran": "HOLD"}), 1)
        report = self.report()
        self.assertEqual((report["status"], len(report["rounds"]), net.calls),
                         ("ESCALATED", 3, []))

    def test_recovery_disagreement_still_restores(self):
        net = FakeNetwork()
        self.assertEqual(self.live(net, lambda state: PROTECT), 1)
        self.assertEqual(net.calls, ["limit", "restore"])
        self.assertEqual(self.report()["recovery"], "ESCALATED")

    def test_festival_floor_also_applies_after_a_cap(self):
        net = FakeNetwork()
        net.samples = (lab.CONTENDED, {**lab.CAPPED, "festival_mbps": 0.99})
        self.assertEqual(self.live(net), 1)
        self.assertEqual(net.calls, ["limit", "restore"])
        self.assertEqual(self.report()["status"], "ROLLED_BACK")
        self.assertTrue(lab.targets_met({**lab.CAPPED, "festival_mbps": 1.0}))

    def test_unmet_festival_floor_is_not_success(self):
        net = FakeNetwork()
        net.samples = ({**lab.CAPPED, "festival_mbps": 0.5}, lab.CAPPED)
        self.assertEqual(self.live(net), 1)
        self.assertEqual(net.calls, [])
        self.assertEqual(self.report()["status"], "ESCALATED")

    def test_invalid_proposals_change_nothing(self):
        for bad in (None, {}, {**PROTECT, "command": "tc"}, {**PROTECT, "core": "DELETE"},
                    {**PROTECT, "ran": []}):
            with self.subTest(bad=bad):
                net = FakeNetwork()
                self.assertEqual(self.live(net, lambda state: bad), 1)
                self.assertEqual((self.report()["status"], net.calls), ("UNKNOWN", []))

    def test_stale_measurement_is_not_executed(self):
        net, clock = FakeNetwork(), [1000.0]

        def decide(state):
            clock[0] += lab.MAX_AGE_S + 1
            return PROTECT

        with patch("lab.time.time", side_effect=lambda: clock[0]):
            self.assertEqual(self.live(net, decide), 1)
        self.assertEqual(net.calls, [])
        self.assertEqual(self.report()["incidents"][0]["type"], "STALE")

    def test_failures_after_change_restore(self):
        def interrupted(state):
            if state["scenario"] == "recovery":
                raise KeyboardInterrupt
            return PROTECT

        for net, decide in ((FakeNetwork(fail=["limit"]), lab.replay_decide),
                            (FakeNetwork(), interrupted)):
            with self.subTest(fail=net.fail):
                self.assertEqual(self.live(net, decide), 1)
                self.assertEqual(net.calls, ["limit", "restore"])
                self.assertFalse(net.limited)
                self.assertEqual(self.report()["status"], "UNKNOWN")

    def test_failed_restore_is_reported(self):
        self.assertEqual(self.live(FakeNetwork(fail=["restore"])), 1)
        report = self.report()
        self.assertEqual((report["status"], report["limited"]), ("CLEANUP_FAILED", True))

    def test_opt_in_and_flags(self):
        net = FakeNetwork()
        self.assertEqual(self.live(net, answer="yes"), 1)
        self.assertEqual(net.calls, [])
        self.assertEqual(list(Path.cwd().iterdir()), [])
        with patch("sys.stderr"):
            for argv in (["run", "--context", "lab"], ["run", "--live"]):
                with self.assertRaises(SystemExit):
                    lab.main(argv)

    def test_restore_command(self):
        net = FakeNetwork("recovery")
        modules = {"live": types.SimpleNamespace(Network=lambda context: net)}
        with patch.dict("sys.modules", modules):
            self.assertEqual(lab.main(["restore", "--live", "--context", "lab"]), 0)
        self.assertEqual((net.calls, net.limited), (["restore"], False))

    def test_policy_boundaries(self):
        state = {"scenario": "accident", "limited": False, **lab.CONTENDED}
        self.assertEqual(lab.policy(state), "LIMIT_BACKGROUND")
        for change in ({"scenario": "normal"}, {"limited": True}, {"ambulance_mbps": 5.0},
                       {"festival_mbps": 1.0}, {"ran_ready": False}, {"shared_drops": 0}):
            with self.subTest(change=change):
                self.assertEqual(lab.policy({**state, **change}), "HOLD")

    def test_bad_measurements(self):
        missing = dict(lab.CONTENDED)
        del missing["shared_drops"]
        bad = [missing, {**lab.CONTENDED, "extra": 1}]
        bad += [{**lab.CONTENDED, key: value} for key, value in (
            ("ambulance_mbps", None), ("ambulance_mbps", float("nan")),
            ("festival_mbps", -1.0), ("ran_ready", 1), ("shared_drops", True),
            ("shared_drops", -1))]
        for sample in bad:
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                lab.check_sample(sample)


if __name__ == "__main__":
    unittest.main()

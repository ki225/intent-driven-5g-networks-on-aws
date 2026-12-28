"""Run with python3 -B test_lab.py. No AWS account or Kubernetes cluster required."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import lab
import network


class Cases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        disabled = patch("subprocess.run", side_effect=AssertionError("External command"))
        disabled.start()
        self.addCleanup(disabled.stop)
        stdout = patch("builtins.print")
        stdout.start()
        self.addCleanup(stdout.stop)

    def run_step(self, *args):
        with patch("sys.argv", ["lab.py", *args]):
            lab.main()

    def prepare(self, scenario="accident"):
        self.run_step("init", scenario)
        for step in ("observe", "translate", "analyze", "plan"):
            self.run_step(step)
        return lab.read("plan")

    def test_accept_once(self):
        plan = self.prepare()
        self.assertEqual(plan["proposed_kbps"], 6000)
        with patch("builtins.input", return_value="APPROVE " + plan["case_id"]):
            self.run_step("execute")
            with self.assertRaises(ValueError):
                self.run_step("execute")
        self.run_step("verify")
        self.assertEqual(lab.read("report")["status"], "SATISFIED")

    def test_reject(self):
        self.prepare()
        with patch("builtins.input", return_value="no"):
            self.run_step("execute")
        self.run_step("verify")
        self.assertEqual(lab.read("report")["status"], "REJECTED")
        self.assertFalse(Path("after.json").exists())

    def test_festival(self):
        self.assertEqual(self.prepare("festival")["action"], "KEEP")
        self.run_step("verify")
        self.assertEqual(lab.read("report")["evidence"], lab.read("baseline"))

    def test_rescue(self):
        self.assertEqual(self.prepare("rescue")["action"], "ESCALATE")
        with self.assertRaises(ValueError):
            self.run_step("execute")
        self.run_step("verify")
        self.assertEqual(lab.read("report")["status"], "ESCALATED")

    def test_model_cannot_override_escalation(self):
        plan = {"action": "ESCALATE", "proposed_kbps": 9600}
        with patch("lab.converse", return_value={"action": "TEST", "proposed_kbps": 9600}):
            with self.assertRaises(ValueError):
                lab.propose({"mode": "live", "settings": {}}, plan, {"satisfied": False})
        self.assertFalse(Path("plan.json").exists())

    def test_result_below_target(self):
        plan = self.prepare()
        with patch("builtins.input", return_value="APPROVE " + plan["case_id"]), \
                patch("lab.sample", return_value={"receiver_mbps": 4.99, "mean_rtt_ms": 20}):
            self.run_step("execute")
        self.run_step("verify")
        self.assertEqual(lab.read("report")["status"], "UNSATISFIED")

    def test_modified_plan(self):
        plan = self.prepare()
        plan["proposed_kbps"] = 9000
        Path("plan.json").write_text(json.dumps(plan))
        with self.assertRaises(ValueError):
            self.run_step("execute")

    def test_model_cannot_add_fields_or_change_rate(self):
        profile = lab.SCENARIOS["festival"]
        for extra in ({"command": "unexpected"}, {"min_uplink_mbps": True},
                      {"min_uplink_mbps": 2}, {"service": "unknown"}):
            with self.assertRaises(ValueError):
                lab.validate({**profile["intent"], **extra}, profile)

    def test_no_measurement(self):
        plan = self.prepare()
        with patch("builtins.input", return_value="APPROVE " + plan["case_id"]), \
                patch("lab.sample", side_effect=ValueError("missing evidence")):
            with self.assertRaises(ValueError):
                self.run_step("execute")
        self.run_step("verify")
        self.assertEqual(lab.read("report")["status"], "INCONCLUSIVE")

    def test_limits(self):
        plan = self.prepare()
        intent = plan["intent"]
        for mbps, rtt, expected in [(5, 30, True), (4.999, 30, False), (5, 31, False)]:
            result = lab.assess(intent, {"receiver_mbps": mbps, "mean_rtt_ms": rtt})
            self.assertEqual(result["satisfied"], expected)

    def test_receiver_evidence(self):
        state = {"camera": "10.60.0.1", "upf": {"ip": "10.0.0.8"},
                 "receiver": {"ip": "10.0.0.9"}}
        summary = {"seconds": 30, "bits_per_second": 4980000, "lost_percent": 17,
                   "jitter_ms": 0.51, "sender": False}
        doc = {"start": {"connected": [{"local_host": "10.60.0.1", "remote_host": "10.0.0.9"}]},
               "server_output_text": "local 10.0.0.9 port 5201 connected to 10.0.0.8 port 2000",
               "end": {"sum_received": summary, "sum_sent": {"bits_per_second": 6000000}}}
        ping = "5 packets transmitted, 5 received\nrtt min/avg/max/mdev = 5/9.6/15/0.2 ms"
        result = network.read_result(json.dumps(doc), ping, state)
        self.assertEqual(result["receiver_mbps"], 4.98)
        for change in ({"server_output_text": "wrong peer"},
                       {"end": {"sum_received": {**summary, "seconds": 5}}},
                       {"end": {"sum_received": {**summary, "sender": True}}}):
            with self.assertRaises(ValueError):
                network.read_result(json.dumps({**doc, **change}), ping, state)

    def test_topology_drift(self):
        with patch("network.snapshot", return_value={"camera": "changed"}):
            with self.assertRaisesRegex(ValueError, "Topology changed"):
                network.measure("lab", {}, 6000, "after")


if __name__ == "__main__":
    unittest.main()

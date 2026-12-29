"""Run with python3 -B test_lab.py. No AWS account or Kubernetes cluster required."""

import json
import os
from pathlib import Path
import subprocess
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

    def test_gap_display_keeps_full_precision_for_planning(self):
        self.run_step("init", "rescue")
        self.run_step("observe")
        self.run_step("translate")
        with patch("builtins.print") as display:
            self.run_step("analyze")
        self.assertIn("6.81 Mbit/s", display.call_args.args[0])
        self.assertEqual(lab.read("gap")["shortfall_mbps"], 8 - 1.19)
        self.run_step("plan")
        self.assertEqual(lab.read("plan")["action"], "ESCALATE")

    def test_contention_escalates_without_second_test(self):
        plan = self.prepare("contention")
        self.assertEqual(plan["action"], "ESCALATE")
        self.assertEqual(plan["baseline"]["offered_kbps"], 6000)
        self.assertEqual(plan["baseline"]["receiver_mbps"], 2.8)
        with self.assertRaises(ValueError):
            self.run_step("execute")
        self.run_step("verify")
        self.assertEqual(lab.read("report")["status"], "ESCALATED")
        self.assertFalse(Path("after.json").exists())

    def test_contention_is_offline_only(self):
        with patch("lab.live_settings") as settings, self.assertRaisesRegex(ValueError, "offline only"):
            self.run_step("init", "contention", "--live")
        settings.assert_not_called()
        self.assertFalse(Path("case.json").exists())

    def test_offline_fixture_cannot_be_promoted_to_live(self):
        self.run_step("init", "contention")
        case = lab.read("case")
        Path("case.json").write_text(json.dumps({**case, "mode": "live"}))
        with patch("lab.live_settings") as settings, self.assertRaisesRegex(ValueError, "offline only"):
            self.run_step("observe")
        settings.assert_not_called()

    def test_model_cannot_override_escalation(self):
        plan = {"action": "ESCALATE", "proposed_kbps": 9600}
        with patch("lab.converse", return_value={"action": "TEST", "proposed_kbps": 9600}):
            with self.assertRaises(ValueError):
                lab.propose({"mode": "live", "settings": {}}, plan,
                            {"shortfall_mbps": 6.81, "rtt_excess_ms": 0})
        self.assertFalse(Path("plan.json").exists())

    def test_model_gets_boundary_facts_without_the_answer(self):
        plan = {"action": "TEST", "proposed_kbps": 6000, "reason": "local only"}
        gap = {"satisfied": False, "shortfall_mbps": 3.81, "rtt_excess_ms": 0}
        with patch("lab.converse", return_value={"action": "ESCALATE", "proposed_kbps": 6000}) as model:
            with self.assertRaisesRegex(ValueError, "local policy"):
                lab.propose({"mode": "live", "settings": {}}, plan, gap)
        facts = json.loads(model.call_args.args[2])
        self.assertEqual(facts, {
            "throughput_met": False, "rtt_met": True, "within_cap": True,
            "increases_load": True, "proposed_kbps": 6000,
        })
        self.assertFalse(Path("plan.json").exists())

    def test_result_below_target(self):
        plan = self.prepare()
        with patch("builtins.input", return_value="APPROVE " + plan["case_id"]):
            self.run_step("execute")
        result = {**lab.read("after"), "receiver_mbps": 4.99}
        Path("after.json").write_text(json.dumps(result))
        self.run_step("verify")
        self.assertEqual(lab.read("report")["status"], "UNSATISFIED")

    def prepare_live(self, scenario="accident"):
        settings = dict(region="test", context="lab", model="mock", table="reports")
        env = patch("lab.live_settings", return_value=settings)
        env.start()
        self.addCleanup(env.stop)
        self.run_step("init", scenario, "--live")
        case = lab.read("case")
        state = {"upf": {"ip": "10.0.0.8"}}
        baseline = dict(receiver_mbps=1.19, mean_rtt_ms=12, loss_pct=0,
                        jitter_ms=0.1, peer=state["upf"]["ip"])
        proposal = ({"action": "KEEP", "proposed_kbps": 1200} if scenario == "festival"
                    else {"action": "TEST", "proposed_kbps": 6000})
        choices = [lab.SCENARIOS[scenario]["intent"], proposal]
        with patch("lab.snapshot", return_value=state), \
                patch("lab.measure", side_effect=[baseline, {**baseline, "receiver_mbps": 5.7}]), \
                patch("lab.converse", side_effect=choices), \
                patch("builtins.input", side_effect=["BASELINE", "APPROVE " + case["id"]]):
            for step in ("observe", "translate", "analyze", "plan"):
                self.run_step(step)
            if scenario == "accident":
                self.run_step("execute")

    def test_expired_baseline_blocks_approval(self):
        plan = self.prepare()
        expired = plan["baseline"]["time"] + lab.MAX_BASELINE_AGE + 1
        with patch("lab.time.time", return_value=expired), patch("lab.sample") as send, \
                patch("builtins.input", return_value="APPROVE " + plan["case_id"]):
            with self.assertRaisesRegex(ValueError, "Baseline expired"):
                self.run_step("execute")
            send.assert_not_called()
        self.assertFalse(Path("decision.json").exists())

    def test_expired_keep_and_baseline_publication(self):
        self.prepare_live("festival")
        deadline = lab.read("baseline")["time"] + lab.MAX_BASELINE_AGE
        with patch("lab.time.time", return_value=deadline + 1), patch("lab.aws") as aws:
            for cmd in (("verify",), ("publish", "baseline")):
                with self.assertRaisesRegex(ValueError, "Baseline expired"):
                    self.run_step(*cmd)
            aws.assert_not_called()
            self.assertFalse(Path("report.json").exists())

    def test_keep_at_deadline_can_be_archived_later(self):
        self.prepare_live("festival")
        deadline = lab.read("baseline")["time"] + lab.MAX_BASELINE_AGE
        with patch("lab.time.time", return_value=deadline):
            self.run_step("verify")
        with patch("lab.time.time", return_value=deadline + 1), patch("lab.aws") as aws:
            self.run_step("archive")
            self.assertEqual(aws.call_args.args[2], "put-item")

    def test_live_report_and_publication(self):
        self.prepare_live()
        with patch("lab.aws") as aws:
            self.run_step("publish", "baseline")
            self.run_step("verify")
            self.run_step("publish", "after")
            self.run_step("archive")
        self.assertEqual([c.args[2] for c in aws.call_args_list],
                         ["put-metric-data", "put-metric-data", "put-item"])
        record = json.loads(aws.call_args.kwargs["Item"]["Report"]["S"])
        self.assertEqual(record["status"], "SATISFIED")
        self.assertNotIn("peer", record["evidence"])
        self.assertNotIn("peer", record["baseline"])

    def test_mismatched_or_truncated_after_is_inconclusive(self):
        self.prepare_live()
        after = lab.read("after")
        bad = [{"source": "offline"}, {"case_id": "another"}, {"phase": "baseline"},
               {"offered_kbps": 1200}, {"time": lab.read("decision")["time"] - 1},
               {"peer": "simulated"}, {"loss_pct": 101}, {"mean_rtt_ms": None},
               {"time": 9999999999}, {"extra": "unexpected"}]
        for raw in [json.dumps({**after, **change}) for change in bad] + ['{"time":', "null"]:
            with self.subTest(raw=raw), patch("lab.aws") as aws:
                Path("after.json").write_text(raw)
                self.run_step("verify")
                self.assertEqual(lab.read("report")["status"], "INCONCLUSIVE")
                with self.assertRaises(ValueError):
                    self.run_step("publish", "after")
                aws.assert_not_called()
                self.run_step("archive")
                record = json.loads(aws.call_args.kwargs["Item"]["Report"]["S"])
                self.assertEqual(record["status"], "INCONCLUSIVE")
                self.assertIsNone(record["evidence"])
                Path("report.json").unlink()

    def test_recheck_before_publishing_or_archiving(self):
        self.prepare_live()
        self.run_step("verify")
        Path("after.json").write_text(json.dumps({**lab.read("after"), "source": "offline"}))
        with patch("lab.aws") as aws:
            for cmd in (("publish", "after"), ("archive",)):
                with self.assertRaisesRegex(ValueError, "Report differs"):
                    self.run_step(*cmd)
            Path("baseline.json").write_text(json.dumps({**lab.read("baseline"), "case_id": "other"}))
            with self.assertRaisesRegex(ValueError, "Unexpected baseline"):
                self.run_step("publish", "baseline")
            aws.assert_not_called()

    def test_existing_result_prevents_execution(self):
        self.prepare()
        Path("after.json").write_text("{}")
        with patch("lab.sample") as send, self.assertRaisesRegex(ValueError, "Unexpected result"):
            self.run_step("execute")
        send.assert_not_called()
        self.assertFalse(Path("decision.json").exists())

    def test_unknown_decision_cannot_approve(self):
        self.prepare_live()
        Path("decision.json").write_text(json.dumps({**lab.read("decision"), "status": "PENDING"}))
        with self.assertRaisesRegex(ValueError, "Invalid approval"):
            self.run_step("verify")

    def test_invalid_model_responses_retained_locally(self):
        settings = dict(region="test", model="mock")
        response = {"stopReason": "end_turn", "output": {"message": {"content": [{"text": "bad"}]}}}
        with patch("lab.aws", return_value=response), self.assertRaises(json.JSONDecodeError):
            lab.extract(settings, "test")
        self.assertEqual(lab.read("translation-response"), response)
        truncated = {"stopReason": "max_tokens"}
        with patch("lab.aws", return_value=truncated), self.assertRaisesRegex(ValueError, "Incomplete"):
            lab.propose({"mode": "live", "settings": settings},
                        {"action": "TEST", "proposed_kbps": 6000},
                        {"shortfall_mbps": 3.81, "rtt_excess_ms": 0})
        self.assertEqual(lab.read("proposal-response"), truncated)
        self.assertFalse(Path("plan.json").exists())

    def test_single_json_fence_for_both_model_steps(self):
        settings = dict(region="test", model="mock")
        profile = lab.SCENARIOS["accident"]
        proposal = {"action": "TEST", "proposed_kbps": 6000}

        def fenced(value):
            text = "```json\r\n" + json.dumps(value) + "\r\n```\r\n"
            return {"stopReason": "end_turn", "output": {"message": {"content": [{"text": text}]}}}

        responses = [fenced(profile["intent"]), fenced(proposal)]
        with patch("lab.aws", side_effect=responses) as calls:
            candidate = lab.extract(settings, profile["request"])
            self.assertEqual(lab.validate(candidate, profile)["min_uplink_mbps"], 5)
            lab.propose({"mode": "live", "settings": settings}, proposal,
                        {"shortfall_mbps": 3.81, "rtt_excess_ms": 0})
        self.assertEqual(calls.call_count, 2)
        for call in calls.call_args_list:
            self.assertEqual(call.kwargs["inferenceConfig"]["temperature"], 0)
        self.assertEqual(lab.read("translation-response"), responses[0])
        self.assertEqual(lab.read("proposal-response"), responses[1])
        self.assertEqual(lab.read("proposal"), proposal)

    def test_reject_text_around_json_and_multiple_blocks(self):
        block = '```json\n{"action":"TEST","proposed_kbps":6000}\n```'
        for i, text in enumerate(("prefix\n" + block, block + "\ntrailer", block + "\n" + block,
                                  block[:-3], block.replace("json", "python"), "[]",
                                  "```json\n" + block + "\n```")):
            response = {"stopReason": "end_turn", "output": {"message": {"content": [{"text": text}]}}}
            with self.subTest(text=text), patch("lab.aws", return_value=response), self.assertRaises(ValueError):
                lab.converse({"region": "test", "model": "mock"}, "prompt", "data", f"attempt-{i}")

    def test_fence_does_not_override_policy(self):
        text = '```json\n{"action":"TEST","proposed_kbps":6001}\n```'
        response = {"stopReason": "end_turn", "output": {"message": {"content": [{"text": text}]}}}
        with patch("lab.aws", return_value=response), self.assertRaisesRegex(ValueError, "local policy"):
            lab.propose({"mode": "live", "settings": {"region": "test", "model": "mock"}},
                        {"action": "TEST", "proposed_kbps": 6000},
                        {"shortfall_mbps": 3.81, "rtt_excess_ms": 0})
        self.assertFalse(Path("plan.json").exists())

    def test_failed_iperf_preserves_stdout(self):
        state = {"ue": {"name": "camera"}, "receiver": {"ip": "10.0.0.9"}, "camera": "10.60.0.1"}
        error = '{"error":"server busy"}'
        results = [subprocess.CompletedProcess(["ping"], 0, "five replies"),
                   subprocess.CompletedProcess(["iperf3"], 1, error)]
        with patch("network.snapshot", return_value=state), \
                patch("subprocess.run", side_effect=results), self.assertRaises(subprocess.CalledProcessError):
            network.measure("test", state, 1200, "baseline")
        self.assertEqual(Path("baseline-iperf.json").read_text(), error)
        self.assertFalse(Path("baseline.json").exists())

    def test_probe_timeout_retains_partial_output(self):
        partial = b'{"start":'
        error = subprocess.TimeoutExpired(["kubectl"], 90, output=partial)
        with patch("subprocess.run", side_effect=error), self.assertRaises(subprocess.TimeoutExpired):
            network.ue("test", "camera", "iperf3", output="after-iperf.json")
        self.assertEqual(Path("after-iperf.json").read_bytes(), partial)
        self.assertFalse(Path("after.json").exists())

    def test_workshop_setup_and_navigation(self):
        workshop = Path(__file__).resolve().parents[1]
        setup = (workshop / "01-environment-setup/README.md").read_text(encoding="utf-8")
        for variable in ("CLUSTER", "KUBECONFIG"):
            self.assertIn(f"export {variable}=", setup)
        self.assertIn("auth can-i create pods --subresource=exec", setup)
        self.assertNotIn("auth can-i create pods/exec", setup)
        for resource in ("pods.metrics.k8s.io", "deployments.apps", "pods/log"):
            self.assertIn(resource, setup)
        root = workshop.parents[1]
        index = (root / "README.md").read_text(encoding="utf-8")
        for link in ("docs/architecture/5gcityverse-aws.png", f"workshop/{workshop.name}/README.md",
                     f"workshop/{workshop.name}/10-cleanup/README.md"):
            self.assertIn(f"]({link})", index)
            self.assertTrue((root / link).is_file())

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

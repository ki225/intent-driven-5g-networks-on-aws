"""No AWS or Kubernetes access. Exercise owner votes and evidence failures."""

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import lab
from contract import agreement, eligible, met, MINIMUM, offers
from lab import fixture, scripted, snapshot


class Checks(unittest.TestCase):
    def setUp(self):
        self.s = snapshot("accident", fixture())
        self.r = scripted(self.s, "accident")

    def test_three_feasible_offers(self):
        self.assertEqual(offers(), {"A": [6000, 1200], "B": [5200, 2000], "C": [5600, 1600]})
        self.assertEqual(offers((5000, 4000)), {})

    def test_opposing_votes(self):
        self.r["rounds"].pop()
        self.assertEqual(agreement(self.s, self.r), ("ESCALATED", None))

    def test_common_vote(self):
        status, deal = agreement(self.s, self.r)
        self.assertEqual((status, deal["offer"], deal["rounds"]), ("AGREED", "C", 3))
        self.assertEqual(deal["services"]["festival"]["offered_mbps"], 1.6)

    def test_direct_compromise_is_valid(self):
        self.r["rounds"] = [self.r["rounds"][-1]]
        self.assertEqual(agreement(self.s, self.r)[0], "AGREED")

    def test_unauthorized_counteroffer(self):
        for owner, vote in (("festival", "COUNTER_A"), ("ambulance", "COUNTER_B")):
            with self.subTest(owner=owner):
                row = dict(offer="C", ambulance="ACCEPT", festival="ACCEPT")
                row[owner] = vote
                self.r["rounds"] = [row]
                with self.assertRaisesRegex(ValueError, "cannot authorize"):
                    agreement(self.s, self.r)

    def test_wrong_snapshot(self):
        self.r["snapshot"] = {**self.s, "shared_drops": 0}
        with self.assertRaises(ValueError):
            agreement(self.s, self.r)

    def test_extraneous_field(self):
        self.r["rounds"][0]["rate"] = 9000
        with self.assertRaises(ValueError):
            agreement(self.s, self.r)

    def test_rejected_offer_cannot_return(self):
        self.r["rounds"][-1]["offer"] = "A"
        with self.assertRaises(ValueError):
            agreement(self.s, self.r)

    def test_timeout(self):
        self.s["captured_at"] -= 181
        self.assertEqual(agreement(self.s, self.r), ("REMEASURE", None))

    def test_no_shared_bottleneck(self):
        self.s["shared_drops"] = 0
        self.assertEqual(eligible(self.s), "REMEASURE")

    def test_missing_telemetry(self):
        m = fixture()
        m["festival"]["loss_pct"] = float("nan")
        with self.assertRaises(ValueError):
            met(m, MINIMUM)

    def test_inclusive_thresholds(self):
        m = fixture(False)
        m["ambulance"].update(mbps=5, loss_pct=1)
        m["festival"].update(mbps=1, loss_pct=1)
        self.assertTrue(met(m, MINIMUM))
        m["festival"]["loss_pct"] = 1.001
        self.assertFalse(met(m, MINIMUM))

    def run_roles(self, failure=None, override=None):
        import importlib.util
        folder = Path(__file__).resolve().parent
        path = folder.parents[1] / "04-agentic-5g-with-bedrock-agentcore/assets/aws/agent.py"
        spec = importlib.util.spec_from_file_location("transport", path)
        transport = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(transport)
        with patch.dict(sys.modules, {"transport": transport}):
            import agent
        votes = iter(["READY", "CONTENDED", "A", "ACCEPT", "COUNTER_B",
                      "B", "COUNTER_C", "ACCEPT", "C", "ACCEPT", "ACCEPT"])
        key = self.s["snapshot_id"]
        tool = Mock()
        tool.mcp_tool.name = "LabTarget___get_snapshot"
        self.reads, self.asked, self.options = [], [], []

        def read(tool_use_id, name, arguments):
            self.assertEqual(name, tool.mcp_tool.name)
            self.assertEqual(arguments, {"snapshot_id": key})
            self.reads.append(tool_use_id)
            data = dict(self.s)
            result = dict(toolUseId=tool_use_id, status="success")
            if tool_use_id == "festival-1" and failure:
                failure(result, data)
            return dict(result, content=[{"text": json.dumps(data)}])

        def ask(model, role, choices, message):
            prompt = json.loads(message)
            self.assertEqual(prompt["snapshot"], self.s)
            self.assertEqual(prompt["allowed_votes"], list(choices))
            self.assertEqual(len(self.reads), len(self.asked) + 1)
            self.asked.append(role)
            self.options.append(choices)
            return (override or {}).get(self.reads[-1], next(votes))

        gateway = Mock()
        gateway.call_tool_sync.side_effect = read
        with patch.object(agent, "ask", ask):
            return agent.negotiate(key, None, gateway, [tool])

    def test_agent_loop(self):
        self.assertEqual(self.run_roles(), self.r)
        self.assertEqual(len(set(self.reads)), 11)
        self.assertEqual(self.asked, ["ran", "core"] + ["mediator", "ambulance", "festival"] * 3)
        self.assertEqual(self.options, [
            ("READY", "HOLD"), ("CONTENDED", "HOLD"),
            ("A", "B", "C"), ("ACCEPT", "COUNTER_C", "REJECT"), ("COUNTER_B", "COUNTER_C", "REJECT"),
            ("B", "C"), ("COUNTER_C", "REJECT"), ("ACCEPT", "COUNTER_C", "REJECT"),
            ("C",), ("ACCEPT", "REJECT"), ("ACCEPT", "REJECT")])

    def test_stop_on_disallowed_model_vote(self):
        for call, vote in [("mediator-2", "A"), ("festival-1", "ACCEPT"),
                           ("ambulance-1", "COUNTER_B")]:
            with self.subTest(call=call):
                with self.assertRaisesRegex(RuntimeError, "stage=vote reason=not_allowed"):
                    self.run_roles(override={call: vote})
                self.assertEqual(self.reads[-1], call)

    def test_stop_before_model_on_failed_or_inconsistent_read(self):
        for stage, failure in [
                ("read reason=tool_status", lambda r, s: r.update(status="error")),
                ("read reason=call_id", lambda r, s: r.update(toolUseId="wrong")),
                ("snapshot reason=snapshot_id", lambda r, s: s.update(snapshot_id="0" * 32)),
                ("snapshot reason=changed", lambda r, s: s.update(shared_drops=1))]:
            with self.subTest(failure=failure):
                with self.assertRaisesRegex(RuntimeError, f"role=festival round=1 stage={stage} error="):
                    self.run_roles(failure)
                self.assertEqual(len(self.reads), 5)
                self.assertEqual(self.asked, ["ran", "core", "mediator", "ambulance"])

    def test_replays(self):
        for case, result in [("accident", "SATISFIED"), ("normal", "NO_CONFLICT"),
                             ("impossible", "INFEASIBLE"), ("disagree", "ESCALATED"),
                             ("stale", "REMEASURE"), ("regression", "UNSATISFIED")]:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                run = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("lab.py")),
                                      "replay", "--case", case], cwd=tmp,
                                     capture_output=True, text=True)
                self.assertEqual(run.returncode, int(case not in {"normal", "accident"}), run.stderr)
                path, = Path(tmp).glob("case-*")
                self.assertIn(str(path), run.stdout)
                self.assertEqual(json.loads((path / "report.json").read_text())["status"], result)
                self.assertEqual((path / "agreement.json").exists(), case in {"accident", "regression"})


class LiveChecks(unittest.TestCase):
    """Drive the operator prompts without opening a network connection."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        self.root = Path.cwd()
        self.env = dict(CITY5G_TABLE="fixture", CITY5G_RUNTIME_ARN="fixture", AWS_REGION="test")

    def trial(self, inputs, response, expected, fresh=True):
        with patch.dict(os.environ, self.env), patch.object(sys, "argv", [
                "lab.py", "live", "--context", "lab"]), patch("lab.check_context"), \
                patch("builtins.input", side_effect=inputs), patch("measure.Pair") as pair, \
                patch("lab.remote", side_effect=response) as remote, patch("lab.fresh", return_value=fresh), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            pair.return_value.pair.return_value = fixture()
            self.assertEqual(lab.main(), 1)
        report = json.loads(Path("report.json").read_text())
        self.assertEqual(report["status"], expected)
        if Path("snapshot.json").exists():
            remote.assert_called_once()
            self.assertEqual(report["snapshot_id"], json.loads(Path("snapshot.json").read_text())["snapshot_id"])
        else:
            remote.assert_not_called()
            self.assertIsNone(report["snapshot_id"])
        self.assertFalse(Path("after").exists())
        self.assertFalse(Path("verification.json").exists())
        return pair.return_value.pair.call_count

    def test_cancel_baseline(self):
        self.assertEqual(self.trial([""], None, "CANCELLED"), 0)
        self.assertFalse(Path("snapshot.json").exists())

    def test_cancel_apply(self):
        self.assertEqual(self.trial(["BASELINE lab", ""], lambda s: scripted(s, "accident"),
                                    "CANCELLED"), 1)
        self.assertEqual(json.loads(Path("agreement.json").read_text())["agreement_id"],
                         json.loads(Path("report.json").read_text())["snapshot_id"])

    def test_runtime_timeout_stops_without_retry(self):
        self.assertEqual(self.trial(["BASELINE lab"], TimeoutError("agent timeout"),
                                    "INCONCLUSIVE"), 1)
        self.assertFalse(Path("agreement.json").exists())
        self.assertFalse(Path("negotiation.json").exists())

    def test_expiry_while_awaiting_approval(self):
        self.assertEqual(self.trial(["BASELINE lab", "APPLY lab C"], lambda s: scripted(s, "accident"),
                                    "REMEASURE", fresh=False), 1)

    def test_unauthorized_accept_stops_before_agreement(self):
        for key in ("A", "B"):
            with self.subTest(offer=key):
                os.chdir(self.root)
                def respond(s):
                    row = dict(offer=key, ambulance="ACCEPT", festival="ACCEPT")
                    return dict(snapshot=s, ran="READY", core="CONTENDED", rounds=[row])
                self.assertEqual(self.trial(["BASELINE lab"], respond, "INCONCLUSIVE"), 1)
                self.assertFalse(Path("agreement.json").exists())

    def test_receiver_checks_negotiated_sender_rate(self):
        from measure import Pair
        network = Pair("lab")
        network.state = {"festival": {"name": "ue", "ue_ip": "10.60.0.2"},
                         "receiver": {"ip": "192.0.2.2"}, "upf": {"ip": "192.0.2.1"}}
        profile = dict(protocol="UDP", duration=30, reverse=0, target_bitrate=1_600_000)
        link = dict(local_host="10.60.0.2", remote_host="192.0.2.2", remote_port=5202)
        data = dict(start=dict(connected=[link], timestamp={"timesecs": 1}, test_start=profile),
                    server_output_text="connected to 192.0.2.1 port 5202",
                    end=dict(sum_received=dict(sender=False, seconds=30, bits_per_second=1_590_000,
                                               lost_percent=0.4, jitter_ms=0.1)))
        with patch.object(network, "_exec", return_value=json.dumps(data)) as command:
            self.assertEqual(network.stream("festival", 1600, self.root)["mbps"], 1.59)
            self.assertIn("1600K", command.call_args.args)
        profile["target_bitrate"] = 6_000_000
        with patch.object(network, "_exec", return_value=json.dumps(data)):
            with self.assertRaisesRegex(ValueError, "traffic profile"):
                network.stream("festival", 1600, self.root)


if __name__ == "__main__":
    unittest.main()

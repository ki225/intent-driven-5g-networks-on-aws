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
from contract import agreement, check_offer, eligible, met, MINIMUM
from lab import fixture, scripted, snapshot


def pair(ambulance, festival):
    return dict(ambulance_kbps=ambulance, festival_kbps=festival)


def one_round(s, offer, ambulance="ACCEPT", festival="ACCEPT"):
    row = dict(offer=offer, ambulance=ambulance, festival=festival)
    return dict(snapshot=s, ran="READY", core="CONTENDED", rounds=[row])


INVALID = [pair(4999, 1200), pair(5500, 999), pair(6001, 1000), pair(5000, 6001),
           pair(5600, 1601), pair(5600.0, 1600), pair("5600", 1600), pair(5600, True),
           {"ambulance_kbps": 5600}, {**pair(5600, 1600), "extra": 1}, [5600, 1600],
           "COUNTER", None]


class Checks(unittest.TestCase):
    def setUp(self):
        self.s = snapshot("accident", fixture())
        self.r = scripted(self.s, "accident")

    def test_new_numeric_agreements(self):
        for rates in ((5000, 1000), (5431, 1769), (6000, 1200), (5000, 2200), (5317, 1402)):
            with self.subTest(rates=rates):
                status, deal = agreement(self.s, one_round(self.s, pair(*rates)))
                self.assertEqual((status, deal["offer"]), ("AGREED", pair(*rates)))
                self.assertEqual([deal["services"][k]["offered_mbps"]
                                  for k in ("ambulance", "festival")],
                                 [rate / 1000 for rate in rates])

    def test_invalid_offers_and_counteroffers(self):
        for bad in INVALID:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    agreement(self.s, one_round(self.s, bad))
                with self.assertRaises(ValueError):
                    agreement(self.s, one_round(self.s, pair(5500, 1500), festival=bad))

    def test_matching_counters_need_a_new_round_and_two_acceptances(self):
        counter = pair(5571, 1610)
        response = one_round(self.s, pair(5800, 1400), counter, counter)
        self.assertEqual(agreement(self.s, response), ("ESCALATED", None))
        response["rounds"].append(dict(offer=counter, ambulance="ACCEPT", festival="ACCEPT"))
        status, deal = agreement(self.s, response)
        self.assertEqual((status, deal["offer"]), ("AGREED", counter))

    def test_missing_owner_limits_do_not_skip_a_rate_check(self):
        for key in ("minimum", "request"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_offer(pair(5600, 900), {**self.s, key: self.s[key][:1]}, [])

    def test_common_vote(self):
        status, deal = agreement(self.s, self.r)
        self.assertEqual((status, deal["offer"], deal["rounds"]),
                         ("AGREED", pair(5500, 1700), 3))
        self.assertEqual(deal["services"]["festival"]["offered_mbps"], 1.7)

    def test_accepts_from_different_rounds_do_not_combine(self):
        self.r["rounds"] = self.r["rounds"][:2]
        self.assertEqual([self.r["rounds"][0]["ambulance"], self.r["rounds"][1]["festival"]],
                         ["ACCEPT", "ACCEPT"])
        self.assertEqual(agreement(self.s, self.r), ("ESCALATED", None))

    def test_offers_cannot_repeat(self):
        for change in (lambda rows: rows[2].update(offer=rows[0]["offer"]),
                       lambda rows: rows[1].update(ambulance=rows[0]["offer"]),
                       lambda rows: rows[0].update(festival=rows[0]["offer"])):
            response = scripted(self.s, "accident")
            change(response["rounds"])
            with self.assertRaisesRegex(ValueError, "repeats"):
                agreement(self.s, response)

    def test_closed_negotiation_cannot_continue(self):
        for vote in ("ACCEPT", "REJECT"):
            with self.subTest(vote=vote):
                response = scripted(self.s, "accident")
                response["rounds"][0].update(ambulance="ACCEPT", festival=vote)
                with self.assertRaises(ValueError):
                    agreement(self.s, response)

    def test_three_round_limit(self):
        self.r["rounds"].append(dict(offer=pair(5400, 1500), ambulance="ACCEPT",
                                     festival="ACCEPT"))
        with self.assertRaisesRegex(ValueError, "round count"):
            agreement(self.s, self.r)

    def test_domain_veto(self):
        self.r.update(ran="HOLD")
        with self.assertRaisesRegex(ValueError, "veto"):
            agreement(self.s, self.r)
        self.r["rounds"] = []
        self.assertEqual(agreement(self.s, self.r), ("ESCALATED", None))

    def test_wrong_snapshot(self):
        self.r["snapshot"] = {**self.s, "shared_drops": 0}
        with self.assertRaises(ValueError):
            agreement(self.s, self.r)

    def test_replayed_response_from_another_case(self):
        with self.assertRaisesRegex(ValueError, "Snapshot mismatch"):
            agreement(snapshot("accident", fixture()), self.r)

    def test_extraneous_field(self):
        self.r["rounds"][0]["rate"] = 9000
        with self.assertRaises(ValueError):
            agreement(self.s, self.r)

    def test_timeout(self):
        self.s["captured_at"] -= 181
        self.assertEqual(agreement(self.s, self.r), ("REMEASURE", None))

    def test_no_shared_bottleneck(self):
        self.s["shared_drops"] = 0
        self.assertEqual(eligible(self.s), "REMEASURE")

    def test_infeasible_minimums(self):
        self.assertEqual(eligible(snapshot("impossible", fixture())), "INFEASIBLE")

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

    def answers(self):
        """Model output for the teaching example. Only counters specify nonzero rates."""
        def owner(vote):
            if isinstance(vote, str):
                return dict(decision=vote, **pair(0, 0))
            return dict(decision="COUNTER", **vote)

        values = {"ran-0": {"ran": "READY"}, "core-0": {"core": "CONTENDED"}}
        for number, row in enumerate(self.r["rounds"], 1):
            values[f"mediator-{number}"] = row["offer"]
            for role in ("ambulance", "festival"):
                values[f"{role}-{number}"] = owner(row[role])
        return values

    def load_agent(self):
        import importlib.util
        folder = Path(__file__).resolve().parent
        path = folder.parents[1] / "04-agentic-5g-with-bedrock-agentcore/assets/aws/agent.py"
        spec = importlib.util.spec_from_file_location("transport", path)
        transport = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(transport)
        with patch.dict(sys.modules, {"transport": transport}):
            import agent
        return agent

    def test_runtime_configures_only_the_workshop_reasoning_model(self):
        agent = self.load_agent()
        for model_id in ("openai.gpt-oss-120b-1:0", "other-model"):
            model, gateway, tools = Mock(), Mock(), [Mock()]
            payload = {"snapshot_id": self.s["snapshot_id"]}

            def connect(request, handler):
                return handler(request["snapshot_id"], model, gateway, tools)

            with self.subTest(model_id=model_id), patch.dict(os.environ, MODEL_ID=model_id), \
                    patch.object(agent, "with_gateway", connect), patch.object(agent, "negotiate") as run:
                self.assertIs(agent.invoke(payload), run.return_value)
                run.assert_called_once_with(payload["snapshot_id"], model, gateway, tools)
                if model_id == "openai.gpt-oss-120b-1:0":
                    model.update_config.assert_called_once_with(
                        max_tokens=2048, additional_request_fields={"reasoning_effort": "low"})
                else:
                    model.update_config.assert_not_called()

    def run_roles(self, failure=None, override=None, fail_at="festival-1"):
        agent = self.load_agent()
        answers = {**self.answers(), **(override or {})}
        key = self.s["snapshot_id"]
        tool = Mock()
        tool.mcp_tool.name = "LabTarget___get_snapshot"
        self.reads, self.asked, self.messages = [], [], []

        def read(tool_use_id, name, arguments):
            self.assertEqual(name, tool.mcp_tool.name)
            self.assertEqual(arguments, {"snapshot_id": key})
            self.reads.append(tool_use_id)
            data = dict(self.s)
            result = dict(toolUseId=tool_use_id, status="success")
            if tool_use_id == fail_at and failure:
                failure(result, data)
            return dict(result, content=[{"text": json.dumps(data)}])

        def ask(model, role, message):
            prompt = json.loads(message)
            self.assertEqual(prompt["snapshot"], self.s)
            self.assertEqual(len(self.reads), len(self.asked) + 1)
            self.asked.append(role)
            self.messages.append(prompt)
            answer = answers[self.reads[-1]]
            if isinstance(answer, Exception):
                raise answer
            return answer

        gateway = Mock()
        gateway.call_tool_sync.side_effect = read
        with patch.object(agent, "ask", ask):
            return agent.negotiate(key, None, gateway, [tool])

    def test_agent_loop(self):
        self.assertEqual(self.run_roles(), self.r)
        self.assertEqual(len(set(self.reads)), 11)
        self.assertEqual(self.asked, ["ran", "core"] + ["mediator", "ambulance", "festival"] * 3)
        offers = [row["offer"] for row in self.r["rounds"]]
        # Owners see completed rounds only, so neither sees the other's current vote.
        for message in self.messages[2:]:
            done = message["round"] - 1
            self.assertEqual(message["history"], self.r["rounds"][:done])
            self.assertEqual(message["budget_kbps"], 7200)
            self.assertEqual(message["ranges_kbps"], pair([5000, 6000], [1000, 2200]))
            self.assertEqual(message["constraint"], "ambulance_kbps + festival_kbps <= 7200")
        self.assertEqual(self.messages[-1]["CURRENT"], offers[-1])
        self.assertEqual(self.messages[-1]["forbidden_pairs_for_new_proposals"], offers)

    def test_owner_context_shares_current_and_history_but_keeps_votes_private(self):
        self.run_roles()
        personal = {"your_rate_kbps", "your_minimum_kbps"}
        for role, message in zip(self.asked, self.messages):
            if role in ("ran", "core", "mediator"):
                self.assertFalse((personal | {"rounds_remaining_after_this", "deadline"}) & message.keys())
        for i, row in enumerate(self.r["rounds"]):
            ambulance, festival = self.messages[3 + 3 * i:5 + 3 * i]
            self.assertEqual({k: v for k, v in ambulance.items() if k not in personal},
                             {k: v for k, v in festival.items() if k not in personal})
            for role, message, floor in (("ambulance", ambulance, 5000), ("festival", festival, 1000)):
                self.assertEqual(message["CURRENT"], row["offer"])
                self.assertEqual(message["history"], self.r["rounds"][:i])
                self.assertEqual(message["your_rate_kbps"], row["offer"][role + "_kbps"])
                self.assertEqual(message["your_minimum_kbps"], floor)
                self.assertEqual(message["rounds_remaining_after_this"], 2 - i)
                self.assertEqual("deadline" in message, i == 2)

    def test_agents_can_agree_on_other_numbers(self):
        accept = dict(decision="ACCEPT", **pair(0, 0))
        response = self.run_roles(override={
            "mediator-1": pair(5123, 1987), "ambulance-1": accept, "festival-1": accept})
        self.assertEqual(agreement(self.s, response)[1]["offer"], pair(5123, 1987))
        self.assertEqual(len(self.reads), 5)

    def test_non_counter_votes_cannot_change_rates(self):
        for decision in ("ACCEPT", "REJECT"):
            for rates in (pair(5000, 1000), pair(0, 1700), pair(5300, 0)):
                with self.subTest(decision=decision, rates=rates):
                    vote = dict(decision=decision, **rates)
                    with self.assertRaisesRegex(RuntimeError, "stage=vote reason=not_allowed"):
                        self.run_roles(override={"ambulance-1": vote})

    def test_reject_and_exhausted_rounds_escalate(self):
        reject = dict(decision="REJECT", **pair(0, 0))
        response = self.run_roles(override={"festival-1": reject})
        self.assertEqual((len(response["rounds"]), len(self.reads)), (1, 5))
        self.assertEqual(agreement(self.s, response), ("ESCALATED", None))
        counter = dict(decision="COUNTER", **pair(5400, 1800))
        response = self.run_roles(override={"ambulance-3": counter})
        self.assertEqual((len(response["rounds"]), len(self.reads)), (3, 11))
        self.assertEqual(agreement(self.s, response), ("ESCALATED", None))

    def test_domain_veto_stops_before_offers(self):
        response = self.run_roles(override={"core-0": {"core": "HOLD"}})
        self.assertEqual((response["rounds"], self.reads), ([], ["ran-0", "core-0"]))

    def test_one_numeric_correction_preserves_history_and_evidence(self):
        first = self.r["rounds"][0]["offer"]
        for call, answer, reason in [
                ("mediator-1", pair(6000, 1201), "over_budget"),
                ("mediator-3", first, "repeated_offer"),
                ("festival-1", dict(decision="COUNTER", **pair(5500, 999)), "outside_limits"),
                ("ambulance-2", dict(decision="COUNTER", **first), "repeated_offer")]:
            retry = call + "-retry"
            with self.subTest(call=call), contextlib.redirect_stdout(io.StringIO()) as log:
                response = self.run_roles(override={call: answer, retry: self.answers()[call]})
                self.assertEqual(response, self.r)
                self.assertEqual(agreement(self.s, response)[0], "AGREED")
                self.assertEqual(len(set(self.reads)), 12)
                i = self.reads.index(call)
                self.assertEqual(self.reads[i + 1], retry)
                feedback = dict(reason=reason, previous=pair(answer["ambulance_kbps"], answer["festival_kbps"]))
                if reason == "over_budget":
                    feedback["festival_max_if_ambulance_unchanged"] = 1200
                self.assertEqual(self.messages[i + 1], dict(self.messages[i], correction=feedback))
                self.assertIn(f"reason={reason} action=correct", log.getvalue())

    def test_correction_limit_is_shared_across_roles_and_rounds(self):
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(
                RuntimeError, "role=ambulance round=2 stage=vote reason=outside_limits"):
            self.run_roles(override={"mediator-1": pair(6000, 1201),
                                     "mediator-1-retry": self.answers()["mediator-1"],
                                     "ambulance-2": dict(decision="COUNTER", **pair(4999, 1500))})
        self.assertEqual(self.reads[-1], "ambulance-2")

    def test_owner_may_explicitly_accept_or_reject_current_after_invalid_counter(self):
        first = self.r["rounds"][0]["offer"]
        for pair_attempt in (first, pair(6000, 1300), pair(4999, 2000)):
            for decision, status in (("ACCEPT", "AGREED"), ("REJECT", "ESCALATED")):
                with self.subTest(pair=pair_attempt, decision=decision), contextlib.redirect_stdout(io.StringIO()):
                    response = self.run_roles(override={
                        "festival-1": dict(decision="COUNTER", **pair_attempt),
                        "festival-1-retry": dict(decision=decision, **pair(0, 0))})
                    self.assertEqual(response["rounds"], one_round(self.s, first, festival=decision)["rounds"])
                    self.assertEqual(agreement(self.s, response)[0], status)
                    self.assertEqual(self.reads[-1], "festival-1-retry")

    def test_invalid_correction_cannot_become_a_vote(self):
        bad = dict(decision="COUNTER", **pair(5500, 1800))
        for answer, reason in [(bad, "over_budget"), (dict(decision="ACCEPT", **pair(1, 0)), "not_allowed")]:
            with self.subTest(answer=answer), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(RuntimeError, f"stage=vote reason={reason}"):
                    self.run_roles(override={"festival-1": bad, "festival-1-retry": answer})
                self.assertEqual(self.reads[-1], "festival-1-retry")

    def test_correction_stops_before_model_if_evidence_changes_or_expires(self):
        for reason in ("changed", "expired"):
            with self.subTest(reason=reason), contextlib.redirect_stdout(io.StringIO()):
                if reason == "expired":
                    self.s["captured_at"] -= 181
                failure = (lambda r, s: s.update(shared_drops=42)) if reason == "changed" else None
                with self.assertRaisesRegex(RuntimeError, f"stage=snapshot reason={reason}"):
                    self.run_roles(failure, {"mediator-1": pair(6000, 1201)}, "mediator-1-retry")
                self.assertEqual(self.asked, ["ran", "core", "mediator"])

    def test_truncated_answer_stops_without_numeric_correction(self):
        class MaxTokensReachedException(Exception):
            pass

        with self.assertRaisesRegex(RuntimeError, "stage=model reason=structured_output error=MaxTokensReachedException"):
            self.run_roles(override={"festival-2": MaxTokensReachedException()})
        self.assertEqual(self.reads[-1], "festival-2")
        self.assertEqual(len(self.reads), 8)

    def test_stop_on_invalid_model_output(self):
        for call, answer in [
                ("ran-0", {"ran": "CONTENDED"}),
                ("mediator-1", pair(5500, "1700")),
                ("mediator-2", {"ambulance_kbps": 5500}),
                ("festival-1", dict(decision="COUNTER", **pair(True, 1000))),
                ("ambulance-1", dict(decision="COUNTER", extra=1, **pair(5100, 900))),
                ("ambulance-1", dict(decision="MAYBE", **pair(0, 0)))]:
            with self.subTest(call=call, answer=answer):
                with self.assertRaisesRegex(RuntimeError, "stage=vote reason=not_allowed"):
                    self.run_roles(override={call: answer})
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

    def test_check_offer_returns_rates_in_owner_order(self):
        self.assertEqual(check_offer(pair(5500, 1700), self.s, []), [5500, 1700])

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
                patch("builtins.input", side_effect=inputs), patch("measure.Pair") as network, \
                patch("lab.remote", side_effect=response) as remote, patch("lab.fresh", return_value=fresh), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            network.return_value.pair.return_value = fixture()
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
        return network.return_value.pair.call_count

    def test_cancel_baseline(self):
        self.assertEqual(self.trial([""], None, "CANCELLED"), 0)
        self.assertFalse(Path("snapshot.json").exists())

    def test_cancel_apply(self):
        self.assertEqual(self.trial(["BASELINE lab", ""], lambda s: scripted(s, "accident"),
                                    "CANCELLED"), 1)
        self.assertEqual(json.loads(Path("agreement.json").read_text())["agreement_id"],
                         json.loads(Path("report.json").read_text())["snapshot_id"])

    def test_approval_must_name_the_agreed_numbers(self):
        for answer in ("APPLY lab", "APPLY lab 5800 1400", "APPLY lab 1700 5500"):
            with self.subTest(answer=answer):
                os.chdir(self.root)
                self.assertEqual(self.trial(["BASELINE lab", answer],
                                            lambda s: scripted(s, "accident"), "CANCELLED"), 1)

    def test_approved_numbers_reach_the_senders(self):
        offer = pair(5317, 1883)
        with patch.dict(os.environ, self.env), patch.object(sys, "argv", [
                "lab.py", "live", "--context", "lab"]), patch("lab.check_context"), \
                patch("builtins.input", side_effect=["BASELINE lab", "APPLY lab 5317 1883"]), \
                patch("measure.Pair") as network, \
                patch("lab.remote", side_effect=lambda s: one_round(s, offer)), \
                contextlib.redirect_stdout(io.StringIO()):
            network.return_value.pair.side_effect = [fixture(), fixture(False)]
            self.assertEqual(lab.main(), 0)
        self.assertEqual(network.return_value.pair.call_count, 2)
        self.assertEqual(network.return_value.pair.call_args.args, ([5317, 1883], Path("after")))

    def test_runtime_timeout_stops_without_retry(self):
        self.assertEqual(self.trial(["BASELINE lab"], TimeoutError("agent timeout"),
                                    "INCONCLUSIVE"), 1)
        self.assertFalse(Path("agreement.json").exists())
        self.assertFalse(Path("negotiation.json").exists())

    def test_expiry_while_awaiting_approval(self):
        self.assertEqual(self.trial(["BASELINE lab", "APPLY lab 5500 1700"],
                                    lambda s: scripted(s, "accident"),
                                    "REMEASURE", fresh=False), 1)

    def test_invalid_agreement_stops_before_approval(self):
        for offer in (pair(6000, 1201), pair(4999, 1000)):
            with self.subTest(offer=offer):
                os.chdir(self.root)
                self.assertEqual(self.trial(["BASELINE lab"], lambda s: one_round(s, offer),
                                            "INCONCLUSIVE"), 1)
                self.assertFalse(Path("agreement.json").exists())

    def test_receiver_checks_negotiated_sender_rate(self):
        from measure import Pair
        network = Pair("lab")
        network.state = {"festival": {"name": "ue", "ue_ip": "10.60.0.2"},
                         "receiver": {"ip": "192.0.2.2"}, "upf": {"ip": "192.0.2.1"}}
        profile = dict(protocol="UDP", duration=30, reverse=0, target_bitrate=1_700_000)
        link = dict(local_host="10.60.0.2", remote_host="192.0.2.2", remote_port=5202)
        data = dict(start=dict(connected=[link], timestamp={"timesecs": 1}, test_start=profile),
                    server_output_text="connected to 192.0.2.1 port 5202",
                    end=dict(sum_received=dict(sender=False, seconds=30, bits_per_second=1_690_000,
                                               lost_percent=0.4, jitter_ms=0.1)))
        with patch.object(network, "_exec", return_value=json.dumps(data)) as command:
            self.assertEqual(network.stream("festival", 1700, self.root)["mbps"], 1.69)
            self.assertIn("1700K", command.call_args.args)
        profile["target_bitrate"] = 6_000_000
        with patch.object(network, "_exec", return_value=json.dumps(data)):
            with self.assertRaisesRegex(ValueError, "traffic profile"):
                network.stream("festival", 1700, self.root)


if __name__ == "__main__":
    unittest.main()

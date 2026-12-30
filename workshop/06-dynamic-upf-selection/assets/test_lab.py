import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, MagicMock

from network import Network, PROFILES, RX, UE, live
from policy import CASES, assess, choose, replay, sample, terms, WEIGHTS


def agreement_fixture():
    return dict(status="AGREED", mode="replay",
                offer=dict(ambulance_kbps=5500, festival_kbps=1700),
                accepted_by=["ambulance", "festival"],
                services={"ambulance": dict(minimum_mbps=5, offered_mbps=5.5),
                          "festival": dict(minimum_mbps=1, offered_mbps=1.7)})


class Policy(unittest.TestCase):
    def test_cases(self):
        outcomes = [("edge-a", "SATISFIED"), ("edge-a", "SATISFIED"),
                    ("central", "SATISFIED"), ("central", "KEPT"),
                    (None, "RENEGOTIATE"), (None, "RENEGOTIATE"), ("edge-a", "RESTORED")]
        for case, expected in zip(CASES, outcomes, strict=True):
            with self.subTest(case=case):
                r = replay(case, "video")
                self.assertEqual((r["decision"]["selected"], r["status"]), expected)
                self.assertIsNone(r["actual_upf"])

    def test_weight_change(self):
        self.assertEqual(replay("nearest", "stream")["decision"]["selected"], "central")

    def test_boundary(self):
        self.assertFalse(assess(sample(30, 5, 100, 1), WEIGHTS["video"])[0])

    def test_no_override(self):
        rows = {"central": sample(1, 10, 0, 1.01), "edge-a": sample(29, 5, 99)}
        self.assertEqual(choose(rows, margin=1)["selected"], "edge-a")

    def test_margin(self):
        rows = replay("unstable", "video")["probes"]
        self.assertEqual(choose(rows, margin=0)["selected"], "edge-a")
        self.assertEqual(choose(rows)["reason"], "inside switch margin")

    def test_exact_switch_margin(self):
        rows = {"central": sample(15, 7, 33), "edge-a": sample(15, 7, 8)}
        self.assertEqual(choose(rows)["selected"], "central")
        rows["edge-a"]["load"] = 7.99
        self.assertEqual(choose(rows)["selected"], "edge-a")

    def test_invalid_samples(self):
        for bad in (-1, float("nan"), float("inf"), True, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                choose({"central": sample(4, bad, 0)})

    def test_agreement(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "agreement.json"
            data = agreement_fixture()
            path.write_text(json.dumps(data))
            self.assertEqual(terms(path), "Workshop 5 replay")
            data["services"]["festival"]["minimum_mbps"] = True
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                terms(path)
            data["services"]["festival"]["minimum_mbps"] = 1
            data["services"]["ambulance"]["offered_mbps"] = 8
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                terms(path)
            for ambulance, festival in [(6000, 1201), (4999, 1000), (6001, 1000)]:
                data = agreement_fixture()
                data["offer"] = dict(ambulance_kbps=ambulance, festival_kbps=festival)
                data["services"]["ambulance"]["offered_mbps"] = ambulance / 1000
                data["services"]["festival"]["offered_mbps"] = festival / 1000
                path.write_text(json.dumps(data))
                with self.subTest(ambulance=ambulance), self.assertRaises(ValueError):
                    terms(path)


class Reports(unittest.TestCase):
    def test_relative_agreement_and_invalid_terms(self):
        script = Path(__file__).resolve().with_name("lab.py")
        data = agreement_fixture()
        for floor, status in [(1, "KEPT"), (True, "INCONCLUSIVE")]:
            with self.subTest(floor=floor), TemporaryDirectory() as tmp:
                data["services"]["festival"]["minimum_mbps"] = floor
                (Path(tmp) / "agreement.json").write_text(json.dumps(data))
                run = subprocess.run([sys.executable, "-B", str(script), "--agreement", "agreement.json",
                                      "replay", "nearest", "--profile", "stream"],
                                     cwd=tmp, capture_output=True, text=True)
                self.assertEqual(run.returncode, int(status == "INCONCLUSIVE"), run.stderr)
                self.assertNotIn("Traceback", run.stderr)
                self.assertIn("Case nearest profile stream", run.stdout)
                path, = Path(tmp).glob("case-*/selection-report.json")
                report = json.loads(path.read_text())
                self.assertEqual(report["status"], status)
                self.assertEqual(report["terms"], None if run.returncode else "Workshop 5 replay")
                if run.returncode:
                    self.assertIn("Use an accepted Workshop 5 agreement", report["error"])
                    self.assertNotIn("decision", report)


class Controller(unittest.TestCase):
    def test_edge_upf_and_gnb_share_a_prefix(self):
        names = [UE, RX, *(name for profile in PROFILES.values() for name in profile[2:])]
        pods = [dict(metadata=dict(name=name + "-5bb7b77b75-x7kmc", uid=name),
                     status=dict(podIP=f"192.0.2.{i}",
                                 containerStatuses=[dict(ready=True, restartCount=0)]))
                for i, name in enumerate(names, 1)]
        net = object.__new__(Network)
        net.k = lambda *args: json.dumps(dict(items=pods))
        self.assertEqual(set(net.inventory()), set(names))
        pods.append(dict(metadata=dict(name="w6-edge-5bb7b77b75-other")))
        with self.assertRaisesRegex(ValueError, "Expected one Pod for w6-edge"):
            net.inventory()

    def test_topology_change_or_unreadable_inventory_stops_before_attach(self):
        net = object.__new__(Network)
        net.pods = {"name": "original"}
        net.inventory = MagicMock(side_effect=[{"name": "new"}, ValueError("missing pod")])
        with patch("network.subprocess.Popen") as launch:
            for _ in range(2):
                with self.assertRaisesRegex(RuntimeError, "topology"):
                    with net.attach("central", "fallback"):
                        self.fail("unexpected fallback")
            launch.assert_not_called()

    def test_interrupt_checks_remote_ue_even_after_client_exits(self):
        net = object.__new__(Network)
        net.cmd = ["kubectl"]
        net.pods = {UE: dict(name="ue"), PROFILES["edge-a"][3]: dict(ip="192.0.2.1")}
        net.inventory = lambda: net.pods
        for error, expected in [(None, KeyboardInterrupt), (OSError("disconnected"), RuntimeError)]:
            with patch("network.subprocess.Popen") as launch, patch("builtins.open"):
                child = launch.return_value
                child.poll.return_value = 1
                net.ue = MagicMock(side_effect=[KeyboardInterrupt, error])
                with self.assertRaises(expected):
                    with net.attach("edge-a", "selected"):
                        self.fail("unexpected attachment")
                self.assertTrue(launch.call_args.kwargs["start_new_session"])
                script = net.ue.call_args.args[2]
                for check in ["/proc/", "cmdline", "kill -INT", "ueTun0"]:
                    self.assertIn(check, script)
                child.stdin.close.assert_called_once()

    def test_wrong_peer(self):
        net = object.__new__(Network)
        net.ping = lambda n: 4
        net.rx, net.peer = "192.0.2.1", {"edge-a": "192.0.2.2"}
        link = dict(local_host="10.61.0.1", remote_host=net.rx, remote_port=5201)
        profile = dict(protocol="UDP", reverse=0, target_bitrate=5600000)
        net.ue = lambda *a, **kw: json.dumps(dict(
            start=dict(connected=[link], test_start=profile),
            end=dict(sum_received=dict(sender=False, seconds=30)),
            server_output_text="connected to 192.0.2.3 port 123"))
        with patch.object(Path, "write_text"), self.assertRaisesRegex(ValueError, "peer"):
            net.measure("edge-a", link["local_host"], "selected")

    def trial(self, answer, after, fallback, probe="PROBE test"):
        net = self.net = MagicMock()
        net.attach.return_value.__enter__.return_value = ("10.61.0.1", 55)
        net.measure.side_effect = [sample(12, 5.6, 1), sample(12, 3, 1), after, fallback]
        report = {}
        with patch("network.Network", return_value=net), patch("builtins.print"), \
                patch("builtins.input", side_effect=[probe, answer]):
            result = live("test", report)
        return result, net.measure.call_count, report

    def test_cancel(self):
        self.assertEqual(self.trial("", None, None, probe="")[:2], ("CANCELLED", 0))
        self.net.attach.assert_not_called()
        self.assertEqual(self.trial("", None, None)[:2], ("CANCELLED", 2))

    def test_expiry_stops_before_selected_session(self):
        with patch("network.time.monotonic", side_effect=[0, 301]), self.assertRaisesRegex(ValueError, "expired"):
            self.trial("SELECT test edge-a", None, None)
        self.assertEqual(self.net.attach.call_count, 2)

    def test_unsafe_state_never_falls_back(self):
        with self.assertRaises(RuntimeError):
            self.trial("SELECT test edge-a", RuntimeError("cannot verify cleanup"), None)
        self.assertEqual(self.net.attach.call_count, 3)

    def test_failed_session(self):
        status, count, r = self.trial("SELECT test edge-a", ValueError("no UE"), sample(3, 5.5, 1))
        self.assertEqual((status, count, r["fallback_upf"]), ("RESTORED", 4, "central"))

    def test_fallback_can_fail_sla(self):
        self.assertEqual(self.trial("SELECT test edge-a", sample(40, 6, 1),
                                    sample(6, 3, 1))[:2], ("RENEGOTIATE", 4))


if __name__ == "__main__":
    unittest.main()

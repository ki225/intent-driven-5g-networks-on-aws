"""Offline tests: kubectl is faked. Run: python -m unittest test_live"""

import json
import unittest
from unittest import mock

import live

DEFAULT = "qdisc pfifo_fast 0: dev ueTun0 root refcnt 2 bands 3"
OURS = "qdisc tbf 4a: dev ueTun0 root refcnt 2 rate 1200Kbit burst 10Kb lat 100ms"
FOREIGN = "qdisc netem 8001: dev ueTun0 root refcnt 2 limit 1000 delay 5ms"
UE_IPS = {"ambulance": "10.60.0.1", "festival": "10.60.0.2"}
POD_IPS = {"upf": "10.0.0.1", "gnb": "10.0.0.2", "ambulance": "10.0.0.3",
           "festival": "10.0.0.4", "receiver": "10.0.0.5"}


def pod(role):
    return {
        "metadata": {"name": role, "uid": f"uid-{role}", "labels": dict(live.ROLES[role])},
        "status": {"podIP": POD_IPS[role], "containerStatuses": [{"restartCount": 0}],
                   "conditions": [{"type": "Ready", "status": "True"}]},
    }


class Cluster:
    def __init__(self):
        self.pods = {role: pod(role) for role in live.ROLES}
        self.qdisc, self.drops, self.peer = DEFAULT, 100, POD_IPS["upf"]
        self.policer, self.changes, self.ports = True, [], []
        self.skew = 0

    def __call__(self, context, *args):
        if args[0] == "get":
            return json.dumps({"items": list(self.pods.values())})
        name, command = args[1], args[5:]
        if command[:3] == ("tc", "qdisc", "show"):
            return "qdisc noqueue 0: dev lo root refcnt 2\n" + self.qdisc
        if command[:3] == ("tc", "qdisc", "add"):
            self.changes.append("add")
            self.qdisc = OURS
            return ""
        if command[:3] == ("tc", "qdisc", "del"):
            self.changes.append("del")
            self.qdisc = DEFAULT
            return ""
        if command[:2] == ("tc", "-s"):
            if not self.policer:
                return ""
            return ("action order 1: police 0x1 rate 8Mbit burst 64Kb mtu 64Kb action drop\n"
                    f" Sent 9 bytes 1 pkt (dropped {self.drops}, overlimits 0 requeues 0)")
        if command[:2] == ("ip", "-o"):
            return f"5: ueTun0 inet {UE_IPS[name]}/32 scope global ueTun0"
        if command[:3] == ("ip", "route", "get"):
            return f"{command[3]} from {command[5]} dev ueTun0"
        self.ports.append(command[command.index("-p") + 1])
        self.drops += 25
        return json.dumps({
            "start": {"connected": [{"local_host": UE_IPS[name],
                                     "remote_host": POD_IPS["receiver"],
                                     "remote_port": int(command[command.index("-p") + 1])}],
                      "timestamp": {"timesecs": 1000 + (self.skew if name == "festival" else 0)},
                      "test_start": {"protocol": "UDP", "target_bitrate": 6000000,
                                     "duration": 30, "reverse": 0}},
            "server_output_text": f"local 10.0.0.5 port 1 connected to {self.peer} port 2",
            "end": {"sum_received": {"sender": False, "seconds": 30.0,
                                     "bits_per_second": 3_900_000}},
        })


class LiveTest(unittest.TestCase):
    def setUp(self):
        self.cluster = Cluster()
        patcher = mock.patch.object(live, "kubectl", self.cluster)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_measure_returns_the_agreed_fields(self):
        with live.Network("lab") as net:
            sample = net.measure()
        self.assertEqual(sample, {"ambulance_mbps": 3.9, "festival_mbps": 3.9,
                                  "ran_ready": True, "shared_drops": 50})
        self.assertEqual(sorted(self.cluster.ports), ["5201", "5202"])
        self.assertEqual(self.cluster.changes, [])

    def test_limit_and_restore_are_idempotent(self):
        with live.Network("lab") as net:
            net.limit()
            net.limit()
            net.measure()
            net.restore()
            net.restore()
        self.assertEqual(self.cluster.changes, ["add", "del"])

    def test_exit_removes_the_cap_after_a_failure(self):
        with self.assertRaises(RuntimeError), live.Network("lab") as net:
            net.limit()
            raise RuntimeError("boom")
        self.assertEqual(self.cluster.qdisc, DEFAULT)

    def test_enter_removes_a_leftover_cap_even_without_a_receiver(self):
        self.cluster.qdisc = OURS
        del self.cluster.pods["receiver"]
        with live.Network("lab"):
            self.assertEqual(self.cluster.qdisc, DEFAULT)

    def test_foreign_qdisc_is_never_touched(self):
        self.cluster.qdisc = FOREIGN
        with self.assertRaisesRegex(ValueError, "Foreign"), live.Network("lab"):
            pass
        self.assertEqual((self.cluster.qdisc, self.cluster.changes), (FOREIGN, []))

    def test_cap_drift_raises(self):
        with live.Network("lab") as net:
            net.limit()
            self.cluster.qdisc = DEFAULT
            with self.assertRaisesRegex(ValueError, "drifted"):
                net.measure()

    def test_bad_evidence_raises(self):
        for attribute, value, reason in (("peer", POD_IPS["ambulance"], "UPF"),
                                         ("policer", False, "policer")):
            with self.subTest(reason), live.Network("lab") as net:
                setattr(self.cluster, attribute, value)
                with self.assertRaisesRegex(ValueError, reason):
                    net.measure()
                setattr(self.cluster, attribute, getattr(Cluster(), attribute))

    def test_replaced_pod_raises(self):
        with live.Network("lab") as net:
            net.measure()
            self.cluster.pods["upf"]["metadata"]["uid"] = "new"
            with self.assertRaisesRegex(ValueError, "Topology"):
                net.limit()
        self.assertEqual(self.cluster.changes, [])

    def test_nonconcurrent_measurements_are_rejected(self):
        self.cluster.skew = 5
        with live.Network("lab") as net, self.assertRaisesRegex(ValueError, "start together"):
            net.measure()

    def test_unready_gnb_is_reported(self):
        self.cluster.pods["gnb"]["status"]["conditions"] = []
        with live.Network("lab") as net:
            self.assertFalse(net.measure()["ran_ready"])


if __name__ == "__main__":
    unittest.main()

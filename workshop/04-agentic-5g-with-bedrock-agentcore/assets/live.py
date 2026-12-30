"""Measure two UE uplinks and cap the festival one. Lab Linux shaper only, no AWS calls.

Setup and manual cleanup are in NETWORK.md. No radio telemetry and no UPF metrics are read.
"""

from concurrent.futures import ThreadPoolExecutor
import ipaddress
import json
import math
import re
import subprocess

OFFERED = "6000K"
DURATION = 30
CAP = ["handle", "4a:", "tbf", "rate", "1200kbit", "burst", "10kb", "latency", "100ms"]
FLOWS = {"ambulance": "5201", "festival": "5202"}
ROLES = {
    "upf": {"nf": "upf"},
    "gnb": {"component": "gnb"},
    "ambulance": {"component": "ue", "app.kubernetes.io/instance": "fru"},
    "festival": {"component": "ue", "app.kubernetes.io/instance": "festival"},
    "receiver": {"app": "w4-receiver"},
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def kubectl(context, *args):
    return subprocess.run(
        ["kubectl", "--context", context, "-n", "free5gc", *args],
        text=True, stdout=subprocess.PIPE, timeout=90, check=True,
    ).stdout


def receiver_sample(raw, ue_ip, receiver_ip, upf_ip, port, expected_bps=6_000_000):
    """Accept only the receiver summary of a full run that arrived through the UPF."""
    data = json.loads(raw)
    require("error" not in data, f"iperf3 failed: {data.get('error')}")
    link = data["start"]["connected"][0]
    start = data["start"]["timestamp"]["timesecs"]
    profile = data["start"]["test_start"]
    require(type(start) is int and start > 0, "Invalid stream timestamp")
    require(profile["protocol"] == "UDP" and profile["target_bitrate"] == expected_bps
            and profile["duration"] == DURATION and profile["reverse"] == 0,
            "Unexpected traffic profile")
    require(link["local_host"] == ue_ip and link["remote_host"] == receiver_ip
            and link["remote_port"] == int(port),
            "Unexpected iperf3 endpoints")
    peer = re.search(r"connected to (?:::ffff:)?([0-9.]+) port ", data["server_output_text"])
    require(peer and peer[1] == upf_ip, "Receiver did not see the UPF. Check routes and NAT.")
    summary = data["end"]["sum_received"]
    require(summary["sender"] is False and 29 <= summary["seconds"] <= 31,
            "Missing full receiver window")
    rate = summary["bits_per_second"]
    require(type(rate) in (int, float) and math.isfinite(rate) and rate >= 0, "Invalid bitrate")
    return start, rate / 1_000_000


class Network:
    """Each context starts and ends with the festival uplink uncapped."""

    def __init__(self, context):
        self.context = context
        self.state = None  # bound on first use, so restore() still works on a broken topology
        self.capped = False

    def __enter__(self):
        self.restore()  # removes only our own cap, e.g. left by a killed run
        return self

    def __exit__(self, *exc):
        if self.capped:
            self.restore()

    def _run(self, *args):
        return kubectl(self.context, *args)

    def _exec(self, pod, container, *args):
        return self._run("exec", pod, "-c", container, "--", *args)

    def _pods(self, role):
        labels = ROLES[role].items()
        items = json.loads(self._run("get", "pods", "-o", "json"))["items"]
        found = [p for p in items if labels <= p["metadata"].get("labels", {}).items()]
        require(len(found) == 1, f"Expected exactly one {role} Pod")
        require(not found[0]["metadata"].get("deletionTimestamp"), f"{role} Pod is terminating")
        return found[0]

    def _snapshot(self):
        state = {}
        for role in ROLES:
            pod = self._pods(role)
            meta, status = pod["metadata"], pod["status"]
            ready = any(c["type"] == "Ready" and c["status"] == "True"
                        for c in status.get("conditions", []))
            require(ready or role == "gnb", f"{role} Pod is not ready")
            state[role] = {
                "name": meta["name"], "uid": meta["uid"], "ready": ready,
                "ip": str(ipaddress.IPv4Address(status["podIP"])),
                "restarts": sum(c["restartCount"] for c in status["containerStatuses"]),
            }
        receiver = state["receiver"]["ip"]
        for role in FLOWS:
            pod = state[role]["name"]
            shown = self._exec(pod, "ue", "ip", "-o", "-4", "addr", "show", "dev", "ueTun0")
            found = re.findall(r"inet ([0-9.]+)/32", shown)
            require(len(found) == 1, f"{role}: expected one /32 address on ueTun0")
            require(ipaddress.IPv4Address(found[0]) in ipaddress.ip_network("10.60.0.0/16"),
                    f"{role}: unexpected UE pool")
            state[role]["ue_ip"] = found[0]
            route = self._exec(pod, "ue", "ip", "route", "get", receiver, "from", found[0])
            require(re.search(r"\bdev ueTun0\b", route), f"{role}: restore the ueTun0 route")
        require(state["ambulance"]["ue_ip"] != state["festival"]["ue_ip"], "UEs share an address")
        return state

    def _bound(self):
        """Fail if any Pod, address or route moved since the first use."""
        current = self._snapshot()
        if self.state is None:
            self.state = current
        require(current == self.state, "Topology changed. Start a new run.")
        return current

    def _cap_present(self, pod):
        lines = self._exec(pod, "shaper", "tc", "qdisc", "show").splitlines()
        roots = [line.split() for line in lines if " dev ueTun0 root " in line]
        if not roots or roots[0][2] == "0:":  # no tunnel, or the kernel default qdisc
            return False
        root = " ".join(roots[0])
        require(root.startswith("qdisc tbf 4a: ") and " rate 1200Kbit " in root,
                f"Foreign qdisc on ueTun0, left untouched: {root}")
        return True

    def _drops(self):
        """Cumulative drop count of the shared 8 Mbit/s policer on the receiver."""
        shown = self._exec(self.state["receiver"]["name"], "ambulance",
                           "tc", "-s", "filter", "show", "dev", "eth0", "ingress")
        counts = re.findall(r"\bdropped (\d+)", shown)
        require(len(re.findall(r"police .* rate 8Mbit ", shown)) == 1 and len(counts) == 1,
                "Shared 8 Mbit/s policer is missing or changed")
        return int(counts[0])

    def _send(self, role):
        source, receiver = self.state[role]["ue_ip"], self.state["receiver"]["ip"]
        raw = self._exec(self.state[role]["name"], "ue", "iperf3", "-c", receiver,
                         "-p", FLOWS[role], "-B", source, "--bind-dev", "ueTun0", "-u",
                         "-b", OFFERED, "-l", "1200", "-t", str(DURATION), "-J",
                         "--get-server-output")
        return receiver_sample(raw, source, receiver, self.state["upf"]["ip"], FLOWS[role])

    def measure(self):
        state = self._bound()
        festival = state["festival"]["name"]
        require(self._cap_present(festival) == self.capped, "Festival cap drifted")
        before = self._drops()
        with ThreadPoolExecutor(len(FLOWS)) as pool:
            (first, ambulance), (second, background) = pool.map(self._send, FLOWS)
        require(abs(first - second) <= 2, "Uplinks did not start together")
        drops = self._drops() - before
        require(drops >= 0, "Policer counter was reset")
        self._bound()
        require(self._cap_present(festival) == self.capped, "Festival cap drifted")
        return {"ambulance_mbps": ambulance, "festival_mbps": background,
                "ran_ready": state["gnb"]["ready"], "shared_drops": drops}

    def limit(self):
        pod = self._bound()["festival"]["name"]
        present = self._cap_present(pod)
        self.capped = True  # set first: a failed add must still be cleaned up
        if not present:
            # "add", never "replace": it fails if someone else's qdisc is there.
            self._exec(pod, "shaper", "tc", "qdisc", "add", "dev", "ueTun0", "root", *CAP)
            require(self._cap_present(pod), "Cap was not installed")

    def restore(self):
        pod = self._pods("festival")["metadata"]["name"]
        if self._cap_present(pod):
            self._exec(pod, "shaper", "tc", "qdisc", "del", "dev", "ueTun0", "root", "handle", "4a:")
            require(not self._cap_present(pod), "Cap is still present")
        self.capped = False

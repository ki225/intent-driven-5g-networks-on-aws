"""Read the Workshop 2 topology and run one bounded uplink measurement."""

import ipaddress
import json
import math
from pathlib import Path
import re
import subprocess

CAP_KBPS = 6000
DURATION = 30
LABELS = {
    "amf": ("nf", "amf"), "smf": ("nf", "smf"), "upf": ("nf", "upf"),
    "gnb": ("component", "gnb"), "ue": ("component", "ue"),
    "receiver": ("app", "control-center"),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def kubectl(context, *args, output=None):
    try:
        result = subprocess.run(
            ["kubectl", "--context", context, "-n", "free5gc", *args],
            text=True, stdout=subprocess.PIPE, timeout=90,
        )
    except subprocess.TimeoutExpired as exc:
        if output and exc.stdout:
            partial = exc.stdout
            Path(output).write_bytes(partial if isinstance(partial, bytes) else partial.encode())
        raise
    if output:
        Path(output).write_text(result.stdout, encoding="utf-8")
    result.check_returncode()
    return result.stdout


def ue(context, pod, *args, output=None):
    return kubectl(context, "exec", pod, "-c", "ue", "--", *args, output=output)


def snapshot(context):
    pods = json.loads(kubectl(context, "get", "pods", "-o", "json"))["items"]
    state = {}
    for role, (key, value) in LABELS.items():
        matches = [p for p in pods if p["metadata"].get("labels", {}).get(key) == value]
        require(len(matches) == 1, f"Expected exactly one {role} Pod")
        pod = matches[0]
        meta, status = pod["metadata"], pod["status"]
        ready = any(c["type"] == "Ready" and c["status"] == "True"
                    for c in status.get("conditions", []))
        require(ready and not meta.get("deletionTimestamp"), f"{role} is not ready")
        state[role] = {
            "name": meta["name"], "uid": meta["uid"], "node": pod["spec"]["nodeName"],
            "ip": str(ipaddress.IPv4Address(status["podIP"])),
            "restarts": sum(c["restartCount"] for c in status["containerStatuses"]),
        }
    pod = state["ue"]["name"]
    addr = ue(context, pod, "ip", "-o", "-4", "addr", "show", "dev", "ueTun0")
    addresses = re.findall(r"inet ([0-9.]+)/32", addr)
    require(len(addresses) == 1, "Expected one /32 address on ueTun0")
    camera = ipaddress.IPv4Address(addresses[0])
    require(camera in ipaddress.ip_network("10.60.0.0/16"), "Unexpected UE pool")
    state["camera"] = str(camera)
    route = ue(context, pod, "ip", "route", "get", state["receiver"]["ip"],
               "from", str(camera))
    require(re.search(r"\bdev ueTun0\b", route), "Restore the Workshop 2 UE route")
    return state


def finite(value, field):
    require(type(value) in (float, int) and math.isfinite(value) and value >= 0,
            f"Invalid {field}")
    return value


def read_result(raw, ping, state):
    """Accept only the receiver summary and the peer from this same iperf3 run."""
    data = json.loads(raw)
    require("error" not in data, "iperf3 reported an error")
    link = data["start"]["connected"][0]
    require(link["local_host"] == state["camera"]
            and link["remote_host"] == state["receiver"]["ip"], "Unexpected endpoints")
    server = data["server_output_text"]
    peer = re.search(r"connected to (?:[:]{2}ffff:)?([0-9.]+) port ", server)
    require(peer and peer[1] == state["upf"]["ip"], "Receiver did not see the UPF")
    summary = data["end"]["sum_received"]
    require(summary["sender"] is False and 29 <= finite(summary["seconds"], "time") <= 31,
            "Missing full receiver window")
    stats = re.search(r"min/avg/max/(?:mdev|stddev) = [\d.]+/([\d.]+)/", ping)
    require(stats and "5 packets transmitted, 5 received" in ping,
            "Need five ping replies and an RTT summary")
    loss = finite(summary["lost_percent"], "loss")
    require(loss <= 100, "Loss outside range")
    return {
        "receiver_mbps": finite(summary["bits_per_second"], "bitrate") / 1_000_000,
        "mean_rtt_ms": finite(float(stats[1]), "RTT"),
        "loss_pct": loss, "jitter_ms": finite(summary["jitter_ms"], "jitter"),
        "peer": peer[1],
    }


def measure(context, state, kbps, phase):
    require(type(kbps) is int and 0 < kbps <= CAP_KBPS, "Rate outside lab policy")
    require(snapshot(context) == state, "Topology changed. Start a fresh case.")
    pod, receiver = state["ue"]["name"], state["receiver"]["ip"]
    ping = ue(context, pod, "ping", "-I", "ueTun0", "-c", "5", "-W", "2", receiver,
              output=f"{phase}-ping.txt")
    raw = ue(context, pod, "iperf3", "-c", receiver, "-p", "5201",
             "-B", state["camera"], "--bind-dev", "ueTun0", "-u", "-b", f"{kbps}K",
             "-l", "1200", "-t", str(DURATION), "-J", "--get-server-output",
             output=f"{phase}-iperf.json")
    require(snapshot(context) == state, "Topology changed during measurement")
    return read_result(raw, ping, state)

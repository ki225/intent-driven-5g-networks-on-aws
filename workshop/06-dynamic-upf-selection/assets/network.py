"""One simulated subscriber. Keep the kubectl client attached to its UE process."""
import json
import re
import subprocess
import time
from contextlib import contextmanager
from ipaddress import ip_address, ip_network
from pathlib import Path

from policy import WEIGHTS, assess, choose, require

PROFILES = {
    "central": ("010203", "10.60.0.0/16", "free5gc-helm-free5gc-upf-upf", "fru-freeranue-gnb"),
    "edge-a": ("112233", "10.61.0.0/16", "w6-edge", "w6-edge-fru-freeranue-gnb"),
}
UE = "fru-freeranue-ue"
RX = "control-center"

# Check the remote process as well as the tunnel. A disconnected kubectl can leave either behind.
IDLE = r'''
idle() {
  test ! -e /sys/class/net/ueTun0 || return 1
  for file in /proc/[0-9]*/comm; do
    read -r name < "$file" || return 1
    test "$name" != free-ran-ue || return 1
  done
}
'''


class Network:
    def __init__(self, context):
        actual = subprocess.check_output(["kubectl", "config", "current-context"],
                                         text=True, timeout=15).strip()
        require(context == actual and context, "Check the dedicated cluster")
        self.cmd = ["kubectl", "--context", context, "-n", "free5gc"]
        self.pods = self.inventory()
        self.rx = self.pods[RX]["ip"]
        self.peer = {k: self.pods[v[2]]["ip"] for k, v in PROFILES.items()}
        require(len(set(self.peer.values())) == 2, "UPFs must be distinct")
        for key, (_, _, _, gnb) in PROFILES.items():
            logs = self.k("logs", self.pods[gnb]["name"], "-c", "gnb")
            require("N2 setup complete" in logs and f"UPF endpoint {self.peer[key]}:2152" in logs,
                    f"Check {key} gNB logs")
        self.ue("sh", "-ec", IDLE + "idle")
        print("UPFs", self.peer, "receiver", self.rx)

    def k(self, *args, timeout=45):
        return subprocess.check_output([*self.cmd, *args], timeout=timeout, text=True).strip()

    def inventory(self):
        pods = json.loads(self.k("get", "pods", "-o", "json"))["items"]
        result = {}
        for name in [UE, RX, *(n for row in PROFILES.values() for n in row[2:])]:
            # Deployment names can share a prefix. Strip only the ReplicaSet hash and Pod suffix.
            found = [p for p in pods if p["metadata"]["name"].rsplit("-", 2)[0] == name]
            require(len(found) == 1, "Expected one Pod for " + name)
            pod = found[0]
            statuses = pod["status"].get("containerStatuses", [])
            require(not pod["metadata"].get("deletionTimestamp") and statuses and
                    all(c["ready"] for c in statuses), "Not ready: " + name)
            result[name] = dict(name=pod["metadata"]["name"], ip=pod["status"]["podIP"],
                                uid=pod["metadata"]["uid"], restarts=sum(c["restartCount"] for c in statuses))
        return result

    def ue(self, *args, **kwargs):
        return self.k("exec", self.pods[UE]["name"], "-c", "ue", "--", *args, **kwargs)

    def check_topology(self):
        # A changed or unreadable inventory invalidates both probes, including any fallback.
        try:
            require(self.inventory() == self.pods, "Topology changed")
        except Exception as exc:
            raise RuntimeError("Cannot confirm the original topology. Remeasure both paths.") from exc

    def stop(self, child):
        try:
            self.ue("sh", "-ec", IDLE + r'''
if test -s /tmp/w6.pid; then
  pid=$(cat /tmp/w6.pid)
  if test -e "/proc/$pid/cmdline"; then
    test "$(tr '\000' ' ' <"/proc/$pid/cmdline")" = "./free-ran-ue ue -c /tmp/w6.yaml -n 1 "
    kill -INT "$pid"
  fi
fi
for i in $(seq 1 20); do
  if idle; then exit 0; fi
  sleep 1
done
exit 1
''')
        finally:
            child.stdin.close()
            if child.poll() is None:
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.terminate()
                    child.wait(timeout=5)

    def ping(self, count):
        output = self.ue("ping", "-I", "ueTun0", "-c", str(count), "-W", "2", self.rx)
        require(f"{count} received" in output, "Incomplete ping sample")
        return float(re.search(r"= [\d.]+/([\d.]+)/", output)[1])

    @contextmanager
    def attach(self, key, label):
        self.check_topology()
        sd, pool, upf, gnb = PROFILES[key]
        address = self.pods[gnb]["ip"]
        script = IDLE + r'''
idle
sed -e "/ranControlPlaneIp:/s/:.*/: \"$1\"/" -e "/ranDataPlaneIp:/s/:.*/: \"$1\"/" \
    -e "/sd:/s/010203/$2/" ./config/ue.yaml > /tmp/w6.yaml
grep -q "sd: \"$2\"" /tmp/w6.yaml
echo $$ >/tmp/w6.pid
exec ./free-ran-ue ue -c /tmp/w6.yaml -n 1
'''
        with open(label + "-ue.log", "x") as log:
            child = subprocess.Popen([*self.cmd, "exec", "-i", self.pods[UE]["name"], "-c", "ue",
                                      "--", "sh", "-ec", script, "sh", address, sd],
                                     stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                                     start_new_session=True)
            try:
                ip = self.ue("sh", "-ec", """
for i in $(seq 1 35); do
  ip=$(ip -o -4 addr show dev ueTun0 2>/dev/null | awk '{split($4,a,"/");print a[1]}')
  if [ -n "$ip" ]; then echo "$ip"; exit 0; fi
  sleep 1
done
echo 'No tunnel. Inspect the private UE log.' >&2
exit 1""", timeout=55)
                require(ip_address(ip) in ip_network(pool), "Unexpected session pool")
                self.ue("ip", "route", "add", self.rx + "/32", "dev", "ueTun0", "src", ip)
                self.ping(1)
                first = time.monotonic()
                route = self.k("exec", self.pods[upf]["name"], "-c", "upf", "--",
                               "ip", "route", "get", ip)
                require("dev upfgtp" in route, "Wrong UPF route")
                require("PDU session establishment complete" in Path(label + "-ue.log").read_text(),
                        "Check the PDU session log")
                print(label, key, "SD", sd, "UE", ip, "via", self.peer[key])
                yield ip, first
            finally:
                try:
                    self.stop(child)
                except Exception as exc:
                    raise RuntimeError("Cannot confirm UE cleanup. Check the process and ueTun0.") from exc

    def measure(self, key, ip, label):
        rtt = self.ping(5)
        raw = self.ue("iperf3", "-c", self.rx, "-B", ip, "--bind-dev", "ueTun0",
                      "-u", "-b", "5600K", "-l", "1200", "-t", "30", "-J", "--get-server-output",
                      timeout=70)
        Path(label + "-iperf.json").write_text(raw)
        report = json.loads(raw)
        link = report["start"]["connected"][0]
        config = report["start"]["test_start"]
        stats = report["end"]["sum_received"]
        peer = re.search(r"connected to (?:::ffff:)?([0-9.]+) port ", report["server_output_text"])
        require(link["local_host"] == ip and link["remote_host"] == self.rx
                and link["remote_port"] == 5201 and config["protocol"] == "UDP"
                and config["target_bitrate"] == 5600000 and config["reverse"] == 0
                and stats["sender"] is False and 29 <= stats["seconds"] <= 31,
                "Unexpected traffic or incomplete receiver report")
        require(peer and peer[1] == self.peer[key], "Receiver peer does not match the selected UPF")
        pod = self.pods[PROFILES[key][2]]["name"]
        cpu = self.k("top", "pod", pod, "--no-headers").split()[1]
        require(cpu.endswith("m"), "Expected millicores")
        self.check_topology()
        row = dict(healthy=True, ue=ip, receiver_peer=peer[1], rtt_ms=rtt,
                   mbps=stats["bits_per_second"] / 1e6, loss_pct=stats["lost_percent"],
                   cpu_m=int(cpu[:-1]), load=min(100, int(cpu[:-1]) / 10))
        assess(row, WEIGHTS["video"])
        print(label, row)
        return row


def live(context, report):
    net = Network(context)
    report.update(upfs=net.peer, probes={})
    if input(f"Type PROBE {context} to run both paths: ") != "PROBE " + context:
        return "CANCELLED"
    with net.attach("edge-a", "edge") as (ip, _):
        report["probes"]["edge-a"] = net.measure("edge-a", ip, "edge")
    started = time.monotonic()
    with net.attach("central", "central") as (ip, _):
        before = net.measure("central", ip, "central")
        report["probes"]["central"] = report["before"] = before
        decision = report["decision"] = choose(report["probes"])
        print(json.dumps(decision, indent=2))
        key = decision["selected"]
        if not key:
            return "RENEGOTIATE"
        if key == "central":
            report.update(actual_upf=key, after=before, interruption_s=0)
            return "KEPT"
        if input(f"Type SELECT {context} {key} to rebuild: ") != f"SELECT {context} {key}":
            return "CANCELLED"
        require(time.monotonic() - started <= 300, "Probe expired. Remeasure.")
        net.check_topology()
        net.ping(1)
        last = time.monotonic()
    try:
        with net.attach(key, "selected") as (ip, first):
            report["interruption_s"] = round(first - last, 3)
            after = report["after"] = net.measure(key, ip, "selected")
            report["actual_upf"] = key
            if not assess(after, WEIGHTS["video"])[0]:
                return "SATISFIED"
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        report["selection_error"] = str(exc)
    print("Rechecking the original profile")
    with net.attach("central", "fallback") as (ip, _):
        report["fallback"] = net.measure("central", ip, "fallback")
        report["fallback_upf"] = "central"
    return "RESTORED" if not assess(report["fallback"], WEIGHTS["video"])[0] else "RENEGOTIATE"

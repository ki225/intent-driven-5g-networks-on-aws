"""Reuse Workshop 4 topology checks. Change only the two iperf3 sender rates."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

from contract import OWNERS, REQUEST, require

W4 = Path(__file__).resolve().parents[2] / "04-agentic-5g-with-bedrock-agentcore" / "assets"
sys.path.insert(0, str(W4))
import live


class Pair(live.Network):
    def check(self):
        state = self._bound()
        require(state["gnb"]["ready"], "gNB is not Ready")
        require(not self._cap_present(state["festival"]["name"]), "Restore Workshop 4 first")
        return state

    def stream(self, role, rate, folder):
        pod = self.state[role]
        rx = self.state["receiver"]["ip"]
        port = live.FLOWS[role]
        raw = self._exec(pod["name"], "ue", "iperf3", "-c", rx, "-p", port,
                         "-B", pod["ue_ip"], "--bind-dev", "ueTun0", "-u",
                         "-b", f"{rate}K", "-l", "1200", "-t", "30", "-J", "--get-server-output")
        (folder / f"{role}.json").write_text(raw)
        start, mbps = live.receiver_sample(raw, pod["ue_ip"], rx, self.state["upf"]["ip"],
                                           port, expected_bps=rate * 1000)
        summary = json.loads(raw)["end"]["sum_received"]
        return dict(start=start, mbps=mbps, loss_pct=summary["lost_percent"],
                    jitter_ms=summary["jitter_ms"], offered_kbps=rate)

    def pair(self, rates, folder):
        require(len(rates) == 2 and all(type(r) is int and 0 < r <= cap
                                       for r, cap in zip(rates, REQUEST)), "Invalid rates")
        self.check()
        folder.mkdir()
        before = self._drops()
        with ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(self.stream, role, rate, folder)
                       for role, rate in zip(OWNERS, rates)]
            a, f = [task.result() for task in futures]
        require(abs(a["start"] - f["start"]) <= 2, "Streams started too far apart")
        drops = self._drops() - before
        require(drops >= 0, "Policer counter reset")
        self.check()
        return dict(ambulance=a, festival=f, shared_drops=drops, ran_ready=True)

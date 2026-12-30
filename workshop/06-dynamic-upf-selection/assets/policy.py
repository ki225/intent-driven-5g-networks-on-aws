"""Measurements use Mbit/s, mean RTT in ms, loss in percent and a 0–100 load index."""
import json
import math
from pathlib import Path

WEIGHTS = {"video": (.4, .3, .2, .1), "stream": (.1, .7, .1, .1)}
INTENT = dict(service="emergency_video", minimum_throughput_mbps=5,
              maximum_rtt_ms=30, maximum_packet_loss_pct=1)
CASES = ("nearest", "congestion", "failure", "unstable", "shared", "impossible", "regression")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def terms(path):
    if not path:
        return "worksheet"
    data = json.loads(Path(path).read_text())
    message = "Use an accepted Workshop 5 agreement"
    floors = {"ambulance": 5, "festival": 1}
    services, offer = data["services"], data["offer"]
    require(data["status"] == "AGREED" and data["accepted_by"] == list(floors) and
            type(offer) is dict and offer.keys() == {name + "_kbps" for name in floors} and
            all(type(rate) is int for rate in offer.values()) and
            sum(offer.values()) <= 7200 and services.keys() == floors.keys(), message)
    for name, floor in floors.items():
        service, rate = services[name], offer[name + "_kbps"]
        require(service == {"minimum_mbps": floor, "offered_mbps": rate / 1000} and
                all(type(v) in (int, float) for v in service.values()) and
                floor * 1000 <= rate <= 6000, message)
    require(data["mode"] in ("live", "smoke", "replay"), "Unknown agreement origin")
    return "Workshop 5 " + data["mode"]


def assess(row, weights):
    if row.get("healthy") is not True:
        return ["unavailable"], None
    values = [row.get(k) for k in ("rtt_ms", "mbps", "load", "loss_pct")]
    require(all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in values),
            "Incomplete or invalid metrics")
    rtt, rate, load, loss = values
    require(load <= 100 and loss <= 100, "Invalid percentage")
    reasons = [name for name, bad in (
        ("RTT", rtt > INTENT["maximum_rtt_ms"]),
        ("throughput", rate < INTENT["minimum_throughput_mbps"]),
        ("loss", loss > INTENT["maximum_packet_loss_pct"])) if bad]
    if reasons:
        return reasons, None
    components = (1 - rtt / 30, min(rate / 10, 1), 1 - load / 100, 1 - loss / 100)
    return [], sum(w * x for w, x in zip(weights, components))


def choose(samples, current="central", profile="video", margin=.05):
    ranking = {}
    for name, sample in samples.items():
        reasons, score = assess(sample, WEIGHTS[profile])
        ranking[name] = dict(excluded=reasons, score=score)
    valid = {k: v["score"] for k, v in ranking.items() if v["score"] is not None}
    best = max(valid, key=valid.get, default=None)
    reason = "no eligible path"
    if best is not None:
        reason = "highest score"
        if current in valid and best != current:
            gain = valid[best] - valid[current]
            if gain <= margin or math.isclose(gain, margin, rel_tol=0, abs_tol=1e-12):
                best, reason = current, "inside switch margin"
    return dict(current=current, selected=best, reason=reason, candidates=ranking,
                profile=profile, margin=margin)


def sample(rtt, rate, load, loss=0):
    return dict(healthy=True, rtt_ms=rtt, mbps=rate, load=load, loss_pct=loss)


def replay(case, profile):
    rows = {"central": sample(24, 9, 60), "edge-a": sample(12, 7, 40),
            "edge-b": sample(22, 7, 55)}
    current = "central"
    if case == "congestion":
        rows["central"] = sample(45, 3, 85)
        rows["edge-a"] = sample(12, 10, 40)
    elif case == "failure":
        current = "edge-a"
        rows["edge-a"] = {"healthy": False}
    elif case == "regression":
        rows["central"] = sample(26, 5.1, 95)
    elif case == "unstable":
        rows["central"] = sample(13, 7, 40)
    elif case == "shared":
        for row in rows.values():
            row.update(mbps=3, loss_pct=38)
    elif case == "impossible":
        rows["central"]["rtt_ms"] = 42
        rows["edge-a"]["loss_pct"] = 4
        rows["edge-b"]["mbps"] = 4
    decision = choose(rows, current, profile)
    selected = decision["selected"]
    after = dict(rows[selected]) if selected else None
    if case == "regression" and after:
        after["loss_pct"] = 4
    result = dict(mode="replay", case=case, before=rows[current], probes=rows,
                  decision=decision, after=after, actual_upf=None, interruption_s=None)
    if not selected:
        result.update(status="RENEGOTIATE")
    elif assess(after, WEIGHTS[profile])[0]:
        result.update(status="RESTORED", fallback=rows[current])
    else:
        result.update(status="KEPT" if selected == current else "SATISFIED")
    return result

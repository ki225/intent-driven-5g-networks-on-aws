"""Shared tool logic for the isolated Workshop 7 traffic profile."""

import time


BASELINE = {"ambulance_kbps": 6000, "festival_kbps": 6000}
BUDGET = 7200
MAX_AGE = 180
FIELDS = {
    "get_snapshot": {"snapshot_id"},
    "get_traffic_profile": set(),
    "apply_traffic_profile": {"snapshot_id", "ambulance_kbps", "festival_kbps"},
    "restore_traffic_profile": set(),
}


def reject(reason):
    return {"status": "REJECTED", "reason": reason}


def execute(store, action, arguments, clock=time.time):
    """Apply backend checks even when the gateway only logs its decision."""
    if action not in FIELDS:
        return reject("UNKNOWN_TOOL")
    if type(arguments) is not dict or arguments.keys() != FIELDS[action]:
        return reject("INVALID_ARGUMENTS")

    if action == "get_traffic_profile":
        return {"status": "OK", **store.profile()}
    if action == "restore_traffic_profile":
        # Recovery must work even after the original measurement has expired.
        store.restore()
        return {"status": "OK", **BASELINE}

    snapshot_id = arguments["snapshot_id"]
    if snapshot_id not in ("fresh", "stale"):
        return reject("INVALID_ARGUMENTS")
    captured_at = store.captured_at(snapshot_id)
    if captured_at is None:
        return reject("MISSING_SNAPSHOT")
    if action == "get_snapshot":
        return {"status": "OK", "snapshot_id": snapshot_id, "captured_at": captured_at}

    ambulance = arguments["ambulance_kbps"]
    festival = arguments["festival_kbps"]
    if type(ambulance) is not int or type(festival) is not int:
        return reject("INVALID_ARGUMENTS")
    if not (5000 <= ambulance <= 6000 and 1000 <= festival <= 2200):
        return reject("OUT_OF_RANGE")
    if ambulance + festival > BUDGET:
        return reject("OVER_BUDGET")
    if not 0 <= int(clock()) - captured_at <= MAX_AGE:
        return reject("STALE_SNAPSHOT")

    rates = {"ambulance_kbps": ambulance, "festival_kbps": festival}
    store.apply(rates)
    return {"status": "OK", **rates}

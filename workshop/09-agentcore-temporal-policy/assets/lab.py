"""Replay temporal decisions with a local clock. No AWS credentials or network."""
import argparse

from tool import BASELINE, WINDOW, decision, execute

RATES = {"ambulance_kbps": 5500, "festival_kbps": 1700}
APPLY = "apply_traffic_profile"
READ = "get_traffic_profile"
RESTORE = "restore_traffic_profile"
STATUS = "get_approval_status"


class Memory(dict):
    def put(self, key, data):
        self[key] = data

    def restore(self):
        self.pop("profile", None)

    def activate(self, change, now):
        key = change["change_id"]
        if (self.get("change#" + key) != change or change["used"] or now >= change["deadline"]
                or self.get("approval#" + key) != dict(change, approved=True)):
            return False
        self["change#" + key] = dict(change, used=True)
        self["profile"] = {k: change[k] for k in BASELINE}
        return True


class Session:
    """Model the lab's two temporal predicates and request count in Python."""
    def __init__(self, store, clock):
        self.store, self.clock = store, clock
        self.reads, self.approvals, self.attempts = {}, {}, []

    def __call__(self, name, **args):
        now = self.clock()
        if name == APPLY:
            self.attempts.append(now)
            if (self.reads.get(args["snapshot_id"], -WINDOW) <= now - WINDOW
                    or self.approvals.get(args["change_id"], -WINDOW) <= now - WINDOW
                    or sum(t > now - WINDOW for t in self.attempts) > 2):
                return {"status": "DENIED"}
        result = execute(self.store, name, args, now)
        if name == "get_snapshot":
            self.reads[result["snapshot_id"]] = now
        if name == STATUS and result["approved"]:
            self.approvals[args["change_id"]] = now
        return result


def request(call):
    snapshot = call("get_snapshot")
    change = call("create_change_request", **snapshot, **RATES)
    if "change_id" not in change:
        raise RuntimeError(change)
    return dict(**snapshot, **change, **RATES)


def check(label, actual, expected):
    print(label, actual)
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected}")


def restore(call):
    check("restore", call(RESTORE), {"status": "RESTORED"})
    check("readback", call(READ), BASELINE)


def exercise(call, other, args, approved):
    """Run the same ordered probes locally and through a signed Gateway client."""
    check("approval", call(STATUS, change_id=args["change_id"]), {"approved": approved})
    check("new session", other(APPLY, **args), {"status": "DENIED"})
    if not approved:
        check("no approval", call(APPLY, **args), {"status": "DENIED"})
        check("unchanged", call(READ), BASELINE)
        return
    check("changed pair", call(APPLY, **dict(args, festival_kbps=1600)),
          {"status": "REJECTED", "reason": "CHANGE_MISMATCH"})
    check("unchanged", call(READ), BASELINE)
    check("approved pair", call(APPLY, **args), {"status": "APPLIED"})
    check("profile", call(READ), RATES)
    check("third attempt", call(APPLY, **args), {"status": "DENIED"})


def replay():
    print("OFFLINE SIMULATION | synthetic profile | no AWS calls")
    store = Memory()
    now = 0

    def session():
        return Session(store, lambda: now)

    for approved in (False, True):
        call = session()
        args = request(call)
        decision(store, args["change_id"], approved, now)
        exercise(call, session(), args, approved)
    restore(call)
    for case in ("no lookup", "wrong ID", "revoked", "expired", "used"):
        call = session()
        args = request(call)
        key = args["change_id"]
        decision(store, key, True, now)
        if case != "no lookup":
            check("approval", call(STATUS, change_id=key), {"approved": True})
        if case == "wrong ID":
            args["change_id"] = "0" * 32
        if case == "revoked":
            decision(store, key, False, now)
        if case == "expired":
            now += WINDOW + 1
        if case == "used":
            check("first use", call(APPLY, **args), {"status": "APPLIED"})
            restore(call)
        expected = ({"status": "REJECTED", "reason": "NOT_CURRENT"} if case in ("revoked", "used")
                    else {"status": "DENIED"})
        check(case, call(APPLY, **args), expected)
        check("unchanged", call(READ), BASELINE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["replay"])
    parser.parse_args()
    replay()

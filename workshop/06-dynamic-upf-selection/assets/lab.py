"""Run from a private case directory outside the repository."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from policy import CASES, INTENT, WEIGHTS, replay, terms


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agreement")
    modes = parser.add_subparsers(dest="mode", required=True)
    local = modes.add_parser("replay")
    local.add_argument("case", choices=CASES)
    local.add_argument("--profile", choices=WEIGHTS, default="video")
    remote = modes.add_parser("live")
    remote.add_argument("--context", required=True)
    remote.set_defaults(case="live", profile="video")
    args = parser.parse_args()
    os.umask(0o077)
    agreement = Path(args.agreement).absolute() if args.agreement is not None else None
    report = dict(mode=args.mode, case=args.case, profile=args.profile, intent=INTENT,
                  terms=None, actual_upf=None, interruption_s=None)
    folder = Path(tempfile.mkdtemp(prefix="case-", dir=Path.cwd()))
    os.chdir(folder)
    print("Case", args.case, "profile", args.profile)
    print("Evidence", folder, flush=True)
    try:
        report["terms"] = terms(agreement)
        if args.mode == "replay":
            report.update(replay(args.case, args.profile))
        else:
            from network import live
            report["status"] = live(args.context, report)
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status="INCONCLUSIVE", error=f"{type(exc).__name__} {exc}")
        print(report["error"], file=sys.stderr)
    Path("selection-report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    choice = report.get("decision", {})
    print(choice.get("selected"), choice.get("reason"), report["status"])
    return int(report["status"] in ("INCONCLUSIVE", "CANCELLED"))


if __name__ == "__main__":
    sys.exit(main())

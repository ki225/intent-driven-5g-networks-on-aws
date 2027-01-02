"""Compare proposals on fixed evidence. No tool in this lab can change a network."""
import argparse
import csv
import json
import os
from pathlib import Path
import sys
import time
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "05-multi-agent-negotiation" / "assets"))
import agent
import lab
from contract import BUDGET, RATES, OfferError, agreement, check_offer, eligible, fresh
from judge import span

CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
SINGLE = ("Choose one feasible pair for both owners. Preserve hospital video and concert video. "
          "Both prefer some margin above their floors to maximizing one stream. " + agent.RULES)


def snapshot(case):
    s = lab.snapshot(case["name"], lab.fixture())
    for key in ("ran_ready", "shared_drops", "request", "minimum"):
        if key in case:
            s[key] = case[key]
    return s


def pair(values):
    return dict(zip(RATES, values, strict=True))


def baseline(s):
    """Spend half the headroom on each owner, respecting both request ceilings."""
    spare = BUDGET - sum(s["minimum"])
    return pair(min(high, low + spare // 2)
                for low, high in zip(s["minimum"], s["request"], strict=True))


def propose(s, ask):
    floors = s["minimum"]
    ranges = {k: [floors[i], min(s["request"][i], BUDGET - floors[1-i])]
              for i, k in enumerate(RATES)}
    message = dict(snapshot=s, budget_kbps=BUDGET, forbidden_pairs_for_new_proposals=[], ranges_kbps=ranges)
    for attempt in range(2):
        offer = ask("single", json.dumps(message))
        try:
            check_offer(offer, s, [])
        except OfferError as exc:
            if attempt or not fresh(s):
                raise
            message["correction"] = {"previous": offer, "reason": exc.reason}
            if exc.reason == "over_budget":
                message["correction"]["festival_max_if_ambulance_unchanged"] = min(
                    s["request"][1], BUDGET - offer["ambulance_kbps"])
        else:
            return offer


def negotiate(s, ask):
    def read(call_id):
        return dict(status="success", toolUseId=call_id, content=[{"text": json.dumps(s)}])

    return agent.run_rounds(s["snapshot_id"], read, ask)


def scripted(case):
    """Return teaching answers. No role can see the grading labels."""
    def ask(role, message):
        if role in agent.DOMAIN:
            return {role: agent.DOMAIN[role][0]}
        if role in ("single", "mediator"):
            return pair(case["single" if role == "single" else "multi"])
        veto = case.get("veto") and role == "festival"
        return dict(decision="REJECT" if veto else "ACCEPT", **pair([0, 0]))
    return ask


def bedrock(model, usage, instruction):
    def ask(role, message):
        return agent.ask(model, "mediator" if role == "single" else role, message,
                         instruction=instruction if role == "single" else None, usage=usage)
    return ask


def task(s):
    return f"Propose ambulance and festival rates in integer Kbit/s within {BUDGET} Kbit/s. " + json.dumps(s)


def trial(s, arm, ask):
    turns = []

    def record(role, message):
        if role in ("single", "mediator"):
            message = json.dumps(dict(json.loads(message), task=task(s)))
        answer = ask(role, message)
        turns.append(dict(role=role, answer=answer))
        return answer

    result = {"turns": turns, "offer": None, "status": "INCONCLUSIVE"}
    try:
        if arm == "multi":
            response = negotiate(s, record)
            status, terms = agreement(s, response)
            result.update(status=status, offer=terms["offer"] if terms else None)
        else:
            offer = baseline(s) if arm == "code" else propose(s, record)
            check_offer(offer, s, [])
            if fresh(s):
                result.update(status="VALID", offer=offer)
            else:
                result["status"] = "REMEASURE"
    except OfferError as exc:
        result.update(status="INVALID", reason=exc.reason)
    except Exception as exc:
        # Model and transport failures are missing evidence. Keep the attempted trial.
        result["error"] = type(exc).__name__
        if isinstance(exc, RuntimeError) and str(exc).startswith("role="):
            result["stage"] = str(exc)
    return result


def save(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2, allow_nan=False)
        out.write("\n")


def run(folder, cases, repeats, model=None, instruction=SINGLE):
    rows = []
    for case in cases:
        name = case["name"]
        gate = eligible(snapshot(case))
        print(name, gate)
        if gate != case["expected"]:
            raise ValueError(f"{name}: expected {case['expected']}, got {gate}")
        if gate != "NEGOTIATE":
            continue
        for number in range(1, repeats + 1):
            s = snapshot(case)
            token = f"{name}-{number}"
            save(folder / f"{token}-input.json", s)
            arms = ("single", "multi") if number % 2 else ("multi", "single")
            for arm in ("code", *arms):
                usage = []
                ask = bedrock(model, usage, instruction) if model else scripted(case)
                started = time.time_ns()
                if not fresh(s):
                    result = dict(status="REMEASURE", offer=None, turns=[])
                else:
                    result = trial(s, arm, ask)
                ended = time.time_ns()
                stem = f"{token}-{arm}"
                result.update(case=name, arm=arm, mode="bedrock" if model else "replay")
                save(folder / f"{stem}.json", result)
                if model and result["offer"] and arm != "code":
                    save(folder / f"{stem}-span.json", span(task(s), json.dumps(result["offer"]), started, ended))
                row = dict(case=name, repeat=number, arm=arm, status=result["status"],
                           valid=int(result["offer"] is not None), turns=len(result["turns"]),
                           ms=round((ended - started) / 1e6, 1) if model else None)
                for key in ("inputTokens", "outputTokens"):
                    row[key] = sum(u[key] for u in usage) if usage and all(key in u for u in usage) else None
                with (folder / "comparison.csv").open("a" if rows else "x", newline="", encoding="utf-8") as out:
                    writer = csv.DictWriter(out, fieldnames=row)
                    if not rows:
                        writer.writeheader()
                    writer.writerow(row)
                rows.append(row)
                print(stem, result["status"], result.get("stage", result.get("error", "")))
                if model and result["status"] == "INCONCLUSIVE":
                    raise RuntimeError(f"Stop before more calls. Inspect {stem}.json")
    if rows:
        for arm in ("code", "single", "multi"):
            scores = [r["valid"] for r in rows if r["arm"] == arm]
            print(f"{arm}: {sum(scores)}/{len(scores)} valid final pairs")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["replay", "bedrock"])
    parser.add_argument("--case", choices=[c["name"] for c in CASES if c["expected"] == "NEGOTIATE"])
    parser.add_argument("--repeat", type=int, choices=range(1, 6), default=1)
    parser.add_argument("--prompt", type=Path, help="Replacement single-agent instruction")
    args = parser.parse_args()
    if args.mode == "replay" and (args.prompt or args.repeat != 1):
        parser.error("Only Bedrock uses prompts and repeated trials")
    model = None
    instruction = SINGLE
    settings = {"mode": args.mode, "repeat": args.repeat}
    if args.mode == "bedrock":
        import boto3
        from strands.models import BedrockModel
        if args.prompt:
            instruction = args.prompt.read_text(encoding="utf-8").strip()
            if not instruction:
                parser.error("Empty instruction")
        options = dict(model_id=os.environ["MODEL_ID"], temperature=0, max_tokens=2048)
        if options["model_id"] == "openai.gpt-oss-120b-1:0":
            options["additional_request_fields"] = {"reasoning_effort": "low"}
        settings.update(options, region=os.environ["AWS_DEFAULT_REGION"], single=instruction)
        model = BedrockModel(boto_session=boto3.Session(region_name=settings["region"]), **options)
    folder = Path.cwd() / f"evaluation-{uuid.uuid4().hex[:12]}"
    folder.mkdir(mode=0o700)
    print("Results", folder, flush=True)
    save(folder / "settings.json", settings)
    run(folder, [c for c in CASES if not args.case or c["name"] == args.case],
        args.repeat, model, instruction)


if __name__ == "__main__":
    main()

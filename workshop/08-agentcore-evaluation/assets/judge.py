"""Score one recorded agent turn with AgentCore Evaluations."""

import argparse
import json
import math
from pathlib import Path
import re
import uuid

SCOPE = "opentelemetry.instrumentation.city5g"
EVALUATOR = "Builtin.Helpfulness"


def span(prompt: str, response: str, started_ns: int, ended_ns: int) -> dict:
    """Record the whole decision as one turn, including any negotiation time."""
    return {
        "traceId": uuid.uuid4().hex, "spanId": uuid.uuid4().hex[:16],
        "name": "invoke_agent city5g", "kind": "INTERNAL", "scope": {"name": SCOPE},
        "startTimeUnixNano": started_ns, "endTimeUnixNano": ended_ns,
        "attributes": {
            "session.id": str(uuid.uuid4()), "gen_ai.operation.name": "invoke_agent",
            "gen_ai.task.input": prompt, "gen_ai.task.output": response,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    turn = json.loads(parser.parse_args().file.read_text(encoding="utf-8"))
    if not isinstance(turn, dict) or turn.get("scope") != {"name": SCOPE}:
        parser.error("Expected one city5g agent span")
    attrs = turn.get("attributes")
    start, end = turn.get("startTimeUnixNano"), turn.get("endTimeUnixNano")
    if (not re.fullmatch("[0-9a-f]{32}", str(turn.get("traceId")))
            or not re.fullmatch("[0-9a-f]{16}", str(turn.get("spanId")))
            or turn.get("name") != "invoke_agent city5g"
            or not isinstance(attrs, dict) or attrs.get("gen_ai.operation.name") != "invoke_agent"
            or not all(isinstance(attrs.get(k), str) and attrs[k].strip()
                       for k in ("session.id", "gen_ai.task.input", "gen_ai.task.output"))
            or type(start) is not int or type(end) is not int or not 0 < start <= end):
        parser.error("Incomplete agent turn")

    import boto3

    reply = boto3.client("bedrock-agentcore").evaluate(
        evaluatorId=EVALUATOR, evaluationInput={"sessionSpans": [turn]})
    results = reply["evaluationResults"]
    if len(results) != 1:
        raise SystemExit("Expected one evaluation result")
    result = results[0]
    if "errorCode" in result or "errorMessage" in result:
        raise SystemExit(f"Evaluation failed ({result.get('errorCode', 'unknown')})")
    context = result.get("context", {}).get("spanContext", {})
    if (result.get("evaluatorId") != EVALUATOR or context.get("traceId") != turn["traceId"]
            or context.get("sessionId") != attrs["session.id"]):
        raise SystemExit("Evaluation does not match this turn")
    score = result.get("value")
    if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1:
        raise SystemExit("Missing or invalid helpfulness score")
    print(json.dumps({"evaluatorId": EVALUATOR, "value": score,
                      "explanation": result.get("explanation"), "tokenUsage": result.get("tokenUsage")},
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

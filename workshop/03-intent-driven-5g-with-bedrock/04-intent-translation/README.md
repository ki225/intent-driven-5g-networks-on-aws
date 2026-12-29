[Workshop 3 home](../README.md) · 04 · 10 min

# Translate natural language into network intents

Extract the dispatcher's requirement into a small JSON object. You will check the translation before using it in a plan. Keep credentials, subscriber keys, IMSIs, and real incident details out of the request.

## 1. Inspect the model boundary

Open [lab.py](../assets/lab.py) and find `converse` and `validate`. In live mode the program sends the synthetic request and a fixed extraction prompt to the [Bedrock Converse API](https://docs.aws.amazon.com/cli/latest/reference/bedrock-runtime/converse.html). It asks for one JSON object. The application supplies the permitted vocabulary. No tools, cluster data, or AWS credentials appear in the model messages.

The replay path reads a prepared candidate for the original request. It exercises the same validator. It cannot demonstrate how a model handles paraphrases.

## 2. Translate and review

```bash
lab translate
cat translation.json
cat intent.json
```

Compare the original request with the candidate. A validated accident intent should contain the following fields.

```json
{
  "scenario": "accident",
  "location": "downtown",
  "service": "emergency_video",
  "min_uplink_mbps": 5,
  "max_mean_rtt_ms": 30,
  "rtt_source": "local policy"
}
```

Check the explicit throughput target in `translation.json`. In live mode the candidate comes from the model. Replay uses the exercise's prepared answer. The application adds the final two fields. The validator compares the candidate with a known answer for this small catalog. Passing this exercise cannot establish how the model would interpret a new request. Reject a translation that changes the meaning, even when its fields pass validation.

## 3. Test a bad candidate locally

Run this example in either path. It calls the validator directly without making an inference request or writing to the case.

```bash
PYTHONPATH="$WS3/assets" python3 -B - <<'PY'
from lab import SCENARIOS, validate
profile = SCENARIOS["accident"]
try:
    validate({**profile["intent"], "command": "change the cluster"}, profile)
except ValueError as error:
    print("Rejected as expected:", error)
else:
    raise SystemExit("Unexpected acceptance")
PY
```

If the live call returns `AccessDenied`, confirm the Region, model ID, and `bedrock:InvokeModel` permission. The CLI saves the original response in `translation-response.json`. It accepts one JSON object, either plain or enclosed in a single Markdown code block labeled `json`. Truncated output, extra prose, multiple blocks, and unexpected fields stop the exercise.

Inspect the response and request in your private case directory. After correcting a failed live accident case, run `new_case accident --live` in the same shell and restart at chapter 02. Keep the existing table and cluster. Never paste generated text into a shell.

**Checkpoint** — Show which field came from the user, which field came from policy, and why the extra command was rejected.

[← Previous](../03-define-network-intents/README.md) · [Next · Analyze the current network state →](../05-network-state-analysis/README.md)

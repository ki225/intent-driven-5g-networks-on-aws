[Workshop 3 home](../README.md) · 04 · 10 min

# Translate natural language into network intents

Extract the dispatcher's requirement into a small JSON object. You will check the translation before using it in a plan. Keep credentials, subscriber keys, IMSIs, and real incident details out of the request.

## 1. Inspect the model boundary

Open [lab.py](../assets/lab.py) and find `converse` and `validate`. In live mode the program sends the synthetic request and a fixed extraction prompt to the [Bedrock Converse API](https://docs.aws.amazon.com/cli/latest/reference/bedrock-runtime/converse.html). It asks for one JSON object. The application supplies the permitted vocabulary. No tools, cluster data, or AWS credentials appear in the model messages.

The replay path reads a prepared candidate for the original request. It exercises the same validator. It cannot demonstrate how a model handles paraphrases.

## 2. Translate and review

```bash
lab translate
```

Compare the printed request and candidate in `translation.json` with the validated intent in `intent.json`. For the accident case, expect these fields.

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

<details><summary>If the live translation fails</summary>

For `AccessDenied`, confirm the Region, model ID, and `bedrock:InvokeModel` permission. If Bedrock returned a response, inspect `translation-response.json` in your private case directory. The CLI accepts one JSON object, either plain or enclosed in a single Markdown code block labeled `json`. Truncated output, extra prose, multiple blocks, and unexpected fields stop the exercise.

After correcting the problem, run `new_case accident --live` in the same shell and restart at [chapter 02](../02-network-observability/README.md). Keep the existing table and cluster. Never paste generated text into a shell.

</details>

## 3. Test a bad candidate locally

Run this example in either path. It calls the validator directly without making an inference request or writing to the case.

```bash
PYTHONPATH="$WS3/assets" python3 -B - <<'PY'
from lab import SCENARIOS, validate
profile = SCENARIOS["accident"]
for field, value in (("command", "change the cluster"), ("role", "operator")):
    try:
        validate({**profile["intent"], field: value}, profile)
    except ValueError as error:
        print(field, "rejected as expected:", error)
    else:
        raise SystemExit(f"Unexpected acceptance of {field}")
PY
```

Expect two rejections. The validator accepts only the four request fields in the catalog. Neither a command nor a claim about the caller's role belongs in the intent.

**Checkpoint** — Show which field came from the user, which field came from policy, and why the extra command was rejected.

[← Previous](../03-define-network-intents/README.md) · [Next · Analyze the current network state →](../05-network-state-analysis/README.md)

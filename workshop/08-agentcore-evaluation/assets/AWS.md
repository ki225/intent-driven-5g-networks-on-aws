[Workshop 8](../README.md) · [Compare results](../README.md#08-compare-the-evidence) · [Clean up](#6-clean-up)

# Compare proposals on Amazon Bedrock

## 1. Prepare

Start in the [private results directory](../README.md#01-prepare-a-private-results-directory).
Use Linux or WSL with Python 3.11, AWS CLI v2 and a dedicated lab role.
Use synthetic inputs only. Check [Bedrock](https://aws.amazon.com/bedrock/pricing/)
and [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)
before continuing. Inference and evaluation are billed separately.

The example follows [Workshop 5](../../05-multi-agent-negotiation/assets/AWS.md)
in `us-east-1`. Check [service availability](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
and [evaluation permissions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html).
You need model access and permission to invoke the model, including streaming,
and `bedrock-agentcore:Evaluate` for the judge. This path runs Strands locally.
It creates no Runtime, Gateway or CloudWatch log group.

```bash
cd "${CASES8:?}"
export AWS_DEFAULT_REGION=us-east-1
export MODEL_ID=openai.gpt-oss-120b-1:0
aws sts get-caller-identity
python3 -m venv env
PY8="$CASES8/env/bin/python"
"$PY8" -m pip install boto3==1.45.11 strands-agents==1.72.0
```

Confirm the intended account and role. Keep the terminal open. Stop on errors
and [clean up](#6-clean-up). Use a model approved for structured responses and
temperature zero in your Region. Both paths use the same model ID, temperature
and 2,048-token output limit per inference.

## 2. Run a paired trial

Start with one accident. One comparison can use up to two single-agent turns
and twelve negotiation turns. Strands can make more than one inference per
turn. Each repeat incurs new charges.

```bash
"$PY8" -B "$W8/assets/compare.py" bedrock --case accident
read -r -p 'Accident results directory: ' RUN8
cat "${RUN8:?}/comparison.csv"
cat "$RUN8/accident-1-single.json" "$RUN8/accident-1-multi.json"
```

Check `status` and `offer`. A timeout or malformed model response can end
the run as `INCONCLUSIVE` with a partial CSV. Inspect the last result
file. Check model access, the Region and any recorded stage. Keep failed runs
separate from a deliberate `REJECT`.

If the first call worked and the budget permits, compare all three cases
twice. This runs six paired trials, up to 84 role turns.

```bash
"$PY8" -B "$W8/assets/compare.py" bedrock --repeat 2
read -r -p 'Full results directory: ' FULL8
cat "${FULL8:?}/comparison.csv"
```

Compare the same case across both orders. Sum input and output tokens
separately. Multiply each total by its matching regional on-demand price per
token and add the two estimates. Blank cells mean usage was unavailable or
no model ran. This estimate excludes the judge and any network resources.

## 3. Evaluate one turn

Find a single-agent accident result with `VALID`. If the run returned no
pair, skip that result. Inspect the file before sending it to AWS.

```bash
cat "$RUN8/accident-1-single-span.json"
```

The [runner](compare.py) records one [top-level agent span](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/supported-frameworks-generic.html)
for each successful model path. Compare the task, output, trace ID and
timestamps with the input and result files. The span contains the common
request and final pair. It omits the internal votes and system instructions.

```bash
"$PY8" -B "$W8/assets/judge.py" "$RUN8/accident-1-single-span.json"
```

Inspect `value`, `explanation` and the judge's `tokenUsage`. Repeat with
`accident-1-multi-span.json` only if the owners agreed. Check the reason against
the numeric limits. The [on-demand evaluator](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/getting-started-on-demand.html)
scores helpfulness. Never use it to approve traffic. An API error, a missing
score or an unrelated trace leaves the evaluation incomplete. Check the
service's Region, permissions and span format before spending more.

## 4. Measure one pair

**Optional.** Use only your isolated two-UE network and completed `accident`
results. Each measurement sends real test traffic. The comparison checks
the effect of the rates under current conditions. It cannot replay the
earlier radio and network conditions.

Set the paths below in this terminal.

```bash
export CASES5="$CASES8"
export W5="$W8/../05-multi-agent-negotiation"
export W4="$W8/../04-agentic-5g-with-bedrock-agentcore/assets"
```

Follow [Workshop 5 network preparation](../../05-multi-agent-negotiation/README.md#aws-only--prepare-the-network-on-the-second-pass)
through the context check. Keep the network terminals and the original
camera binding for cleanup. Skip the Workshop 5 Runtime deployment.
After preparation, confirm `CTX` against the dedicated cluster. Check each
rate yourself. This is a new operator-authorized experiment. Prior votes
carry no authorization into this lab.

```bash
"$PY8" -B "$W8/assets/verify.py" "$RUN8/accident-1-single.json" --context "${CTX:?}"
```

1. Type `BASELINE` followed by the displayed context to send two simultaneous
   6 Mbit/s streams. Press Enter at either prompt to cancel.
2. If the fresh baseline shows contention, review the displayed pair. Type
   the full `APPLY` line only if you approve one 30-second trial.
3. Open `verification.json` under the printed measurement directory. Check
   both throughputs, loss and jitter against `snapshot.json`. Inspect the
   raw iperf3 reports under `before/` and `after/` if a target was missed.
4. If the multi-agent case reached `AGREED`, repeat with `accident-1-multi.json`.
   Alternate order in later trials. Identical rates test measurement variation.

A stale baseline or missing evidence stops the trial. `UNSATISFIED` returns a
nonzero exit code even when both streams finished. Only a completed second
measurement produces `verification.json`. Clean up the network before further
inference experiments.

## 5. Change one instruction

If you completed both repeats in step 2, recover the original single-agent
instruction from that run and add one sentence. Keep the model and cases fixed.

```bash
"$PY8" - "$FULL8/settings.json" <<'PY'
import json, sys
from pathlib import Path
prompt = json.loads(Path(sys.argv[1]).read_text())["single"]
Path("revision.txt").open("x").write(prompt + " If the two floors consume the budget, return both floors.")
PY
"$PY8" -B "$W8/assets/compare.py" bedrock --repeat 2 --prompt revision.txt
```

Compare `tight` first. Did the first proposal improve? Did the number of
turns change? Use the unchanged negotiation as a check on run-to-run
variation. These small samples do not establish statistical significance.

## 6. Clean up

If you prepared the network, follow [Workshop 5 cleanup](../../05-multi-agent-negotiation/README.md#10--clean-up)
steps 3–6, including the original camera binding. Skip deletion of any stack
you did not create. Confirm that no test streams remain. An interrupted
stream can continue for the rest of its 30-second window.

The model and judge calls create no dedicated deployment to tear down.
Keep results private and follow [local cleanup](../README.md#11-clean-up).
The virtual environment is inside the private directory.

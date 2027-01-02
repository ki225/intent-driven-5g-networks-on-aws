[Workshop 8](../README.md) · [Compare results](../README.md#08-compare-the-evidence) · [Clean up](#6-clean-up)

# Compare proposals on Amazon Bedrock

## 1. Prepare

Start in the [private results directory](../README.md#01-prepare-a-private-results-directory)
in your **controller terminal**. Use Linux or WSL with Python 3.11+, AWS CLI v2
and a profile for a dedicated lab role.
Use synthetic inputs only. Check [Bedrock](https://aws.amazon.com/bedrock/pricing/)
and [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)
before continuing. Inference and evaluation are billed separately.

The example follows [Workshop 5](../../05-multi-agent-negotiation/assets/AWS.md)
in `us-east-1`. Check [service availability](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
and [evaluation permissions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html).
You need model access and permission to invoke the model, including streaming,
and `bedrock-agentcore:Evaluate` for the judge. This path runs Strands locally.
It creates no Runtime, Gateway or CloudWatch log group.

Enter your lab profile name.

```bash
read -r -p 'Lab AWS profile: ' AWS_PROFILE
```

```bash
cd "${CASES8:?}"
export AWS_PROFILE AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
export MODEL_ID=openai.gpt-oss-120b-1:0
aws sts get-caller-identity
```

Stop unless the account and role match your lab. Use a model that supports
structured responses and temperature zero in your Region. Both approaches use
the same model ID, temperature and 2,048-token output limit per inference.

```bash
python3 -m venv env
PY8="$CASES8/env/bin/python"
"$PY8" -m pip install boto3==1.45.11 strands-agents==1.72.0
```

Keep this terminal open. To resume, restore `W8` and `CASES8`, repeat the
profile and identity checks and set `PY8="$CASES8/env/bin/python"`. Restore
`RUN8` and `FULL8` from the paths you recorded in step 2. Stop on errors
and [clean up](#6-clean-up) if you leave the lab.

## 2. Run a paired trial

Start with one accident. One comparison can use up to two single-agent turns
and twelve negotiation turns. Strands can make more than one inference per
turn. Each repeat incurs new charges.

```bash
"$PY8" -B "$W8/assets/compare.py" bedrock --case accident
```

Record the printed `Results` path. Enter that path below.

```bash
read -r -p 'Accident results directory: ' RUN8
```

```bash
cat "${RUN8:?}/comparison.csv"
```

Expect rows for `code`, `single` and `multi`. A timeout or malformed model
response can end the run as `INCONCLUSIVE` with a partial CSV. Stop and inspect
the JSON file named in the error. Check model access, the Region and the
recorded stage. Keep failed runs separate from a deliberate `REJECT`.

If both approaches finished, compare `status`, `offer` and the sequence of `turns`.

```bash
cat "$RUN8/accident-1-single.json" "$RUN8/accident-1-multi.json"
```

**Optional repeats.** If the budget permits, compare all three cases twice.
This runs six paired trials, up to 84 role turns. Skip to [step 3](#3-evaluate-one-turn)
if you only want to evaluate the accident.

```bash
"$PY8" -B "$W8/assets/compare.py" bedrock --repeat 2
```

Record the new `Results` path and enter it below. Keep `RUN8` for the accident.

```bash
read -r -p 'Full results directory: ' FULL8
```

```bash
cat "${FULL8:?}/comparison.csv"
```

Compare the same case across both orders. Sum input and output tokens
separately. Multiply each total by its matching regional on-demand price per
token and add the two estimates. Blank cells mean usage was unavailable or
no model ran. This estimate excludes the judge and any network resources.

## 3. Evaluate one turn

You can score one or both answers. Each evaluation is billed separately.
Use `accident-1-single-span.json` for a `VALID` single-agent answer.
For an `AGREED` negotiation, substitute `accident-1-multi-span.json` in both
commands below. If neither returned a pair, [compare the evidence](../README.md#08-compare-the-evidence)
without a judge score.

```bash
cat "$RUN8/accident-1-input.json"
cat "$RUN8/accident-1-single-span.json"
```

The [runner](compare.py) records one [top-level agent span](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/supported-frameworks-generic.html)
for each successful model path. Before sending it to AWS, compare
`gen_ai.task.input` with the snapshot and `gen_ai.task.output` with the
final offer. The span omits the internal votes and system instructions.
[judge.py](judge.py) checks the trace and session IDs in the reply.

```bash
"$PY8" -B "$W8/assets/judge.py" "$RUN8/accident-1-single-span.json"
```

The [on-demand evaluator](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/getting-started-on-demand.html)
`Builtin.Helpfulness` returns a `value` from 0 to 1. Check the `explanation`
against the numeric limits and record the judge's `tokenUsage`. An API error,
a missing score or an unrelated trace leaves the evaluation incomplete.
Check the Region, permissions and span format before spending more.

In one `us-east-1` run, both answers scored 0.67. Could the judge tell
which pair had owner approval? [Compare the evidence](../README.md#08-compare-the-evidence)
before changing the prompt. Never use the score to approve traffic.

## 4. Change one instruction

If you completed both repeats in step 2, recover the original single-agent
instruction and add one sentence. Otherwise continue to [chapter 10](../README.md#10-verify-delivery).

```bash
revision=$(mktemp "${CASES8:?}/revision.XXXXXX") &&
  "$PY8" - "${FULL8:?}/settings.json" > "$revision" <<'PY'
import json, sys
from pathlib import Path
settings = json.loads(Path(sys.argv[1]).read_text())
print("Original", settings["model_id"], settings["region"], file=sys.stderr)
prompt = settings["single"]
print(prompt + " If the two floors consume the budget, return both floors.")
PY
printf 'Current %s %s\n' "$MODEL_ID" "$AWS_DEFAULT_REGION"
cat "$revision"
```

Check the last sentence and confirm the model and Region still match
`settings.json`. Continue only if you have budget for up to 84 more role turns.

```bash
"$PY8" -B "$W8/assets/compare.py" bedrock --repeat 2 --prompt "${revision:?}"
```

Compare `tight-1-single.json` and `tight-2-single.json` in the new results
directory with the same files in `FULL8`. Did the first proposal improve?
Did the number of turns change? Use the unchanged negotiation to check
run-to-run variation. These small samples do not establish statistical
significance. Return to [chapter 10](../README.md#10-verify-delivery).

## 5. Measure one pair

**Optional.** Before you provision anything, check the Bedrock results in
`RUN8`. You need a `VALID` single-agent or `AGREED` multi-agent accident
result. If neither qualifies, [clean up](#6-clean-up). Replay files and
the Python baseline cannot start traffic.

Allow about 25 minutes with a running two-UE lab. Starting from scratch
adds [Workshop 2 setup and chapters 01–06](../../02-5g-core-on-eks/README.md#modules),
the second UE and cleanup. Budget for EKS, three workers, the relay, storage,
logs, NAT and traffic. Use a dedicated cluster and test subscribers only.

### Prepare the network

Keep the **controller terminal** in `CASES8`. The Workshop 5 context check
uses `CASES5` for this same directory.

```bash
export CASES5="${CASES8:?}"
```

Follow [Workshop 5 network preparation](../../05-multi-agent-negotiation/README.md#aws-only--prepare-the-network-on-the-second-pass)
with these stopping points. Verify any existing resources before reusing them.

1. In **terminal A** at the repository root, follow Workshop 2 through
   [chapter 06](../../02-5g-core-on-eks/06-city-traffic/README.md). For a new cluster,
   use [self-paced setup](../../02-5g-core-on-eks/01-eks-cluster/self-paced.md).
   Keep A, the camera UE in B and the private API relay open.
2. In the **network** and **festival UE** terminals, follow
   [Workshop 4 network setup](../../04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md)
   through **5. Preflight**, including its 30-second measurement. Save the
   `RX` and `owned_routes` declarations privately. Keep the controller in
   `CASES8` even when Workshop 4 refers to its `assets` directory. Skip the
   cloud deployment.
3. Return to step 3 of Workshop 5 network preparation. Paste the terminal A
   exports into the **controller**. Stay in `CASES8`. In A, save the original
   camera binding and helper definitions as directed. Run the controller
   checks. Confirm the lab identity, matching `CTX`, both `ueTun0` routes,
   shared drops and no festival cap. Return here before Workshop 5 chapter 04.

### Run the trial

Check each rate yourself. Prior votes carry no authorization into this
experiment. For an `AGREED` pair, substitute `accident-1-multi.json` below.

```bash
"$PY8" -B "$W8/assets/verify.py" "$RUN8/accident-1-single.json" --context "${CTX:?}"
```

1. Type `BASELINE` followed by the displayed context to send two simultaneous
   6 Mbit/s streams for 30 seconds. Press Enter at either prompt to cancel.
2. If the fresh baseline shows contention, review the displayed pair. Type
   the full `APPLY` line only if you approve one more 30-second trial.
3. Open `verification.json` under the printed measurement directory. Check
   both throughputs, loss and jitter against `snapshot.json`. Inspect the
   raw iperf3 reports under `before/` and `after/` if a target was missed.
4. If both candidates qualify, repeat with the other file. Each candidate
   needs its own baseline. Identical rates test measurement variation.

| Result | What to check |
| --- | --- |
| `SATISFIED` | With the gNB ready, the hospital received at least 5 Mbit/s and the concert receiver at least 1 Mbit/s. Each lost at most 1% of datagrams. |
| `UNSATISFIED` | The trial finished with a nonzero exit code. Find the missed target in `verification.json`. Jitter is diagnostic. |
| `REMEASURE` or `CANCELLED` | No `verification.json`. Check for shared drops and a baseline no older than 180 seconds before trying again. |

In one 5,000/2,200 Kbit/s trial, neither stream lost a datagram. The hospital
received 4.999792 Mbit/s. That rounds to 5.00, but the trial was `UNSATISFIED`.
Compare `receivers.ambulance.mbps` in `verification.json` with the 5 Mbit/s
target before rounding.

These measurements describe current conditions. They cannot reproduce the
earlier snapshot. [Clean up](#6-clean-up) as soon as you finish or stop early.

## 6. Clean up

The model and judge calls create no dedicated deployment. If you skipped
the network or already removed it, continue to [local files](../README.md#local-files).

Wait for any interrupted 30-second streams to finish. Follow
[Workshop 5 cleanup](../../05-multi-agent-negotiation/README.md#10--clean-up)
**steps 3–6 only** for the resources you created. Remove the Workshop 4
bindings and the original camera binding **before stopping the UEs**.
Finish the Helm and subscriber cleanup. Keep the relay open until
[Workshop 2 cleanup](../../02-5g-core-on-eks/09-cleanup/README.md).
Verify the removal of your lab resources there. Leave hosted infrastructure
in place. Finally, [clean up local files](../README.md#local-files).

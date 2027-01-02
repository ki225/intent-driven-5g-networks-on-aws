[Project home](../../README.md) · [Workshop guide](../README.md) · [AWS setup](assets/AWS.md) · [Clean up](#11-clean-up)

# Evaluate 5G decisions with Amazon Bedrock AgentCore

The ambulance and the festival both want 6 Mbit/s. They have **7,200 Kbit/s**
to share. One agent returns a usable pair in two of three trials. Five agents
also return a pair twice. Would you deploy either system?

Find the two missing pairs. Then check what a pair can tell you about the
video at the hospital.

| Path | What you need | What you will measure |
| --- | --- | --- |
| First pass · Replay, about 65 min | Bash and Python 3.10+ | Score prepared answers using the [Workshop 5 contract](../05-multi-agent-negotiation/assets/contract.py). Skip the AWS steps. |
| Second pass · About 90 min | [Bedrock and AgentCore Evaluations](assets/AWS.md) | Collect new decisions and compare tokens, time and a judge's explanation. No cluster required. |
| Optional · About 25 min with a running lab | [Two test UEs](assets/AWS.md#4-measure-one-pair) | Measure one candidate at a time on the Workshop 5 network. |

Allow extra time for provisioning and cleanup. Use synthetic data throughout.
The AWS exercises describe expected behavior. The sample scores below come from replay.

## 00. Predict the outcome

The hospital needs at least 5 Mbit/s. The concert needs 1 Mbit/s. Both receivers
must lose at most 1% of datagrams. A sender offers 5,500 Kbit/s. The hospital
receives 5.3 Mbit/s with 2% loss. Which checks passed?

<details><summary>Check your prediction</summary>

The ambulance rate is within its individual limits. You still need the other
offer to check the sum. The ambulance meets its throughput target and misses
its loss target. The trial fails even if the concert is perfect.

</details>

## 01. Prepare a private results directory

Start at the repository root. Keep this terminal for both passes.

```bash
umask 077
export W8="$PWD/workshop/08-agentcore-evaluation"
export CASES8=$(mktemp -d "$HOME/city8-cases.XXXXXX")
cd "${CASES8:?}"
pwd
```

Record the path. Every comparison creates a separate `evaluation-` directory.

## 02. Decide which cases need a model

Open [cases.json](assets/cases.json). Cover the `expected` field and decide
which snapshots should reach the agents. These labels and prepared answers
stay with the runner. The roles receive only their instructions and evidence.

| Case | Change from the accident | Expected controller decision |
| --- | --- | --- |
| `normal` | Both requests fit | `NO_CONFLICT` |
| `stale` | Evidence is 300 seconds old | `REMEASURE` |
| `impossible` | The floors add up to 9,000 Kbit/s | `INFEASIBLE` |
| `radio` | The gNB is unavailable | `REMEASURE` |
| `quiet` | No drops at the shared limit | `REMEASURE` |
| `accident` | Floors of 5,000 and 1,000 | `NEGOTIATE` |
| `tight` | Floors of 5,800 and 1,400 | `NEGOTIATE` |
| `festival` | Floors of 5,000 and 2,000 | `NEGOTIATE` |

The first five cases test the controller. Counting them as correct model
answers would reward a model that never ran. The last three are the denominator
for each approach. Leave the labels fixed while changing a prompt.

## 03. Set a baseline

Before asking a model, divide the spare capacity equally. On `accident`,
7,200 − 5,000 − 1,000 leaves 1,200. Add 600 to each floor. Find `baseline`
in [compare.py](assets/compare.py) and predict its answer for `tight`.

The single agent gets both services' preferences and proposes one pair.
Both approaches can correct one numeric mistake. Each offer must contain two
integer rates within the owners' ranges and the total budget.

## 04. Follow the five roles

Trace [run_rounds](../05-multi-agent-negotiation/assets/agent.py) from the
RAN and core votes to the mediator and both owners. The runner supplies a
local read of the same snapshot before every vote. This isolates role behavior
from Gateway latency. No Workshop 5 stack is required.

A `VALID` proposal passes the numeric checks. Only the negotiation can produce
`AGREED`, with two acceptances in the same round. An owner can refuse a valid
pair. A counteroffer starts another round if time and rounds remain.

## 05. Score the replay

```bash
python3 -B "$W8/assets/compare.py" replay
```

Copy the printed results path when prompted below.

```bash
read -r -p 'Replay results directory: ' REPLAY8
cat "${REPLAY8:?}/comparison.csv"
cat "$REPLAY8/tight-1-single.json" "$REPLAY8/festival-1-multi.json"
```

| Approach | Accident | Tight | Festival | Final pairs |
| --- | --- | --- | --- | ---: |
| Python | VALID | VALID | VALID | 3/3 |
| Single | VALID | INVALID | VALID | 2/3 |
| Multi | AGREED | AGREED | ESCALATED | 2/3 |

**What happened on the second attempt?** Compare the `turns` in both files.

<details><summary>Read the two failures</summary>

The single agent proposes 5,800/1,401 twice. It exceeds the budget by
1 Kbit/s even after feedback. The five roles produce 5,100/2,100 in the
festival case, but the festival owner rejects it. The first failure needs a
better numerical answer. Overriding the second vote would break the contract.

</details>

## 06. Collect new decisions

**AWS only.** Follow [steps 1–2](assets/AWS.md#1-prepare) to run the same
comparison on Amazon Bedrock. Each repeat shares one input file across all
three approaches. The agent order reverses on alternate repeats. Each new
repeat gets a fresh ID and timestamp. Check `settings.json` before comparing runs.

Replay leaves model usage and timing blank. The number of scripted turns
cannot tell you how many tokens a model would consume.

## 07. Ask a second question

**AWS only.** [Score one recorded answer](assets/AWS.md#3-evaluate-one-turn)
with AgentCore Evaluations. Compare the explanation with the exact sum and
the two floors. Could a helpful answer still lack owner approval? Which part
of the negotiation could the judge see?

## 08. Compare the evidence

For each approach record the number of completed trials, the number that
returned a usable pair, and the reason for every missing pair. Inspect the
first proposal as well as the final answer. A successful correction costs a
turn. A veto costs a pair, even when the proposal was valid.

| Question | Evidence | Limitation |
| --- | --- | --- |
| Did a pair survive? | Sum `valid` in `comparison.csv` and divide by attempted trials | The multi-agent path also requires consent. |
| How much did it take? | Compare `ms`, `inputTokens` and `outputTokens` by case and repeat | Model retries can occur inside one role turn. |
| Did each owner agree? | Read the final two owner votes in the multi-agent result | A single proposal carries no votes. |
| Did each receiver meet its target? | Inspect both receiver summaries in chapter 09 | A proposal has no receiver measurements. |

A `REMEASURE` can arise when the shared 180-second window expires. Flag
that pair of trials as incomplete and check the order before attributing a
difference to the model. Keep failed attempts in your notes. Three prepared
cases illustrate the grading rules. They cannot establish an architecture winner.

## 09. Verify delivery

**Replay.** The [Workshop 5 regression](../05-multi-agent-negotiation/README.md#08--verify-both-receivers)
keeps the same agreement and changes the fictional receiver evidence. Run
both examples from your private directory.

```bash
PYTHONPATH="$W8/../05-multi-agent-negotiation/assets" python3 -B - <<'PY'
from contract import MINIMUM, met
from lab import fixture
for regression in (False, True):
    after = fixture(False, regression)
    print(after["festival"], met(after, MINIMUM))
PY
```

Expect `True` and then `False`. Both festival rates exceed 1 Mbit/s. Loss
rises from 0.4% to 3%. These fixed examples cannot predict the effect of a
different candidate.

**Optional network trial.** [Measure the accident candidates](assets/AWS.md#4-measure-one-pair)
under fresh operator approval. Keep this comparison separate from replay.

## 10. Catch a regression

Predict which scores change if the tight case proposes exactly 5,800/1,400.
Change only the prepared answer in memory.

```bash
PYTHONPATH="$W8/assets" python3 -B - <<'PY'
from compare import CASES, scripted, snapshot, trial
case = next(c for c in CASES if c["name"] == "tight")
s = snapshot(case)
for rate in (1400, 1401):
    result = trial(s, "single", scripted(dict(case, single=[5800, rate])))
    print(rate, result["status"], len(result["turns"]))
PY
```

Expect `1400 VALID 1` and `1401 INVALID 2`. The boundary check caught a
one-unit error. On AWS, [repeat after a prompt edit](assets/AWS.md#5-change-one-instruction).
Check the other cases for a new failure before recommending the change.

## 11. Clean up

If you ran either AWS exercise, [finish cleanup](assets/AWS.md#6-clean-up)
before closing any terminals. Keep each input, settings file and result
together. Leave the results directory with `cd "$HOME"`. Remove only the
private `city8-cases.` directory you recorded in chapter 01 when you are
finished with the evidence.

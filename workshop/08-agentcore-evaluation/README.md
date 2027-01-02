[Project home](../../README.md) · [Workshop guide](../README.md) · [AWS setup](assets/AWS.md) · [Clean up](#11-clean-up)

# Evaluate 5G decisions with Amazon Bedrock AgentCore

The ambulance and the festival each want to send 6 Mbit/s. As in
[Workshop 5](../05-multi-agent-negotiation/README.md), the lab reserves
0.8 Mbit/s of an 8 Mbit/s link for overhead and variation. That leaves
**7,200 Kbit/s** for the two streams.

In a scripted replay, one agent returns a pair in two of three trials.
Five negotiating agents also return a pair twice. Did they make the same
mistake? Find the two missing pairs. Then check what a pair can tell you
about the video at the hospital.

| Path | What you need | What you will measure |
| --- | --- | --- |
| First pass · Replay, about 65 min | Bash and Python 3.10+ | Score prepared answers using the [Workshop 5 contract](../05-multi-agent-negotiation/assets/contract.py). Skip every AWS step. |
| Second pass · About 90 min | Linux or WSL, Python 3.11+, [Amazon Bedrock and AgentCore Evaluations](assets/AWS.md) | Start at chapter 06. Compare tokens, time and a judge's explanation. No cluster required. |
| Optional · About 25 min with a running lab | [Two test UEs on Amazon EKS](assets/AWS.md#5-measure-one-pair) | Measure one Bedrock candidate at a time on the Workshop 5 network. |

Use synthetic data throughout. If you plan to take the second pass, keep
your private directory through both passes. The optional network incurs
additional charges. Allow extra time for setup and cleanup.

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

Start at the repository root in a **controller terminal**. Keep it open.
For the network trial on Windows, clone the repository with Git inside WSL
under your Linux home directory. Windows line endings can break the network scripts.

```bash
umask 077
export W8="$PWD/workshop/08-agentcore-evaluation"
export CASES8=$(mktemp -d "$HOME/city8-cases.XXXXXX")
cd "${CASES8:?}"
printf 'W8=%q\nCASES8=%q\n' "$W8" "$CASES8"
```

Save both lines privately. Every comparison creates
a separate `evaluation-` directory. To resume, set both paths again and
return to `CASES8`. Creating a new directory starts a separate lab.

## 02. Decide which cases need a model

Which snapshots should reach the agents? First check whether the evidence
is at most 180 seconds old and the minimum rates fit the budget. If the
requests compete for capacity, look for a ready gNB and drops at the shared limit.

| Case | Change from the accident |
| --- | --- |
| `normal` | Both requests fit |
| `stale` | Evidence is 300 seconds old |
| `impossible` | The minimum rates add up to 9,000 Kbit/s |
| `radio` | The gNB is unavailable |
| `quiet` | No drops at the shared limit |
| `accident` | Minimum rates of 5,000 and 1,000 Kbit/s |
| `tight` | Minimum rates of 5,800 and 1,400 Kbit/s |
| `festival` | Minimum rates of 5,000 and 2,000 Kbit/s |

<details><summary>Check the controller decisions</summary>

| Cases | Expected decision |
| --- | --- |
| `normal` | `NO_CONFLICT` |
| `stale`, `radio`, `quiet` | `REMEASURE` |
| `impossible` | `INFEASIBLE` |
| `accident`, `tight`, `festival` | `NEGOTIATE` |

The first five cases test the controller. Counting them as correct model
answers would reward a model that never ran. Only three cases reach the agents.
The runner keeps the labels and prepared answers private. It uses
[Workshop 5's snapshot](../05-multi-agent-negotiation/assets/lab.py) to
set the age for `stale` and the minimum rates for `impossible`.

</details>

## 03. Set a baseline

Before asking a model, divide the spare capacity equally. On `accident`,
7,200 − 5,000 − 1,000 leaves 1,200. Add 600 to each service's minimum rate,
or floor. Predict the Python baseline's answer for `tight`.

The single agent gets both services' preferences and proposes one pair.
Each offer must contain two integer rates within the owners' ranges and
the total budget.

## 04. Follow the five roles

Trace [run_rounds](../05-multi-agent-negotiation/assets/agent.py) from the
RAN and core votes to the mediator and both owners. The runner supplies a
local read of the same snapshot before every vote. This isolates role behavior
from Gateway latency. No Workshop 5 stack is required.

A `VALID` proposal passes the numeric checks. Only the negotiation can produce
`AGREED`, with two acceptances in the same round. An owner can refuse a valid
pair. A counteroffer starts another round if time and rounds remain.
Both the single agent and the negotiation can correct one numeric mistake
per trial.

## 05. Score the replay

```bash
python3 -B "$W8/assets/compare.py" replay
```

Enter the printed `Results` path.

```bash
read -r -p 'Replay results directory: ' REPLAY8
```

```bash
cat "${REPLAY8:?}/comparison.csv"
cat "$REPLAY8/tight-1-code.json"
```

<details><summary>Check the baseline and final pairs</summary>

The two floors use the whole budget. In `tight-1-code.json`, expect
5,800/1,400. Compare [baseline](assets/compare.py) with the prepared
answers in [cases.json](assets/cases.json).

| Approach | Accident | Tight | Festival | Final pairs |
| --- | --- | --- | --- | ---: |
| Python | VALID | VALID | VALID | 3/3 |
| Single | VALID | INVALID | VALID | 2/3 |
| Multi | AGREED | AGREED | ESCALATED | 2/3 |

</details>

Python scored 3/3. Did it ask either owner for permission? Compare the
`turns` in the two failed trials. Why did one trigger a correction and
the other end the negotiation?

```bash
cat "$REPLAY8/tight-1-single.json" "$REPLAY8/festival-1-multi.json"
```

<details><summary>Read the two failures</summary>

Python checks the numbers without asking for votes. In this replay the
single agent proposes 5,800/1,401 twice. It exceeds the budget by 1 Kbit/s
even after feedback. In the festival case the mediator proposes a valid
5,100/2,100, but the festival owner rejects it. That veto closes the
negotiation in the first round.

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
| Did each receiver meet its target? | Inspect both receiver summaries in [chapter 10](#10-verify-delivery) | A proposal has no receiver measurements. |

A `REMEASURE` can arise when the shared 180-second window expires. Flag
that pair of trials as incomplete and check the order before attributing a
difference to the model. Keep failed attempts in your notes. Three prepared
cases illustrate the grading rules. They cannot establish an architecture winner.

## 09. Catch a regression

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
one-unit error.

**AWS only.** If you ran both repeats, [change one instruction](assets/AWS.md#4-change-one-instruction).
Check the other cases for a new failure before recommending the change.

## 10. Verify delivery

**Replay.** The [Workshop 5 regression](../05-multi-agent-negotiation/README.md#08--verify-both-receivers)
keeps the same agreement and changes the fictional receiver evidence. Run
both examples from your private directory.

```bash
PYTHONPATH="$W8/../05-multi-agent-negotiation/assets" python3 -B - <<'PY'
from contract import MINIMUM, met
from lab import fixture
for regression in (False, True):
    after = fixture(False, regression)
    print(after["ambulance"], after["festival"], met(after, MINIMUM))
PY
```

Expect `True` and then `False`. Both festival rates exceed 1 Mbit/s. Loss
rises from 0.4% to 3%. These fixed examples cannot predict the effect of a
different candidate.

**Optional network trial.** [Measure the accident candidates](assets/AWS.md#5-measure-one-pair)
under fresh operator approval. Keep this comparison separate from replay.

## 11. Clean up

If you plan to continue on AWS, keep this terminal open and return to
[chapter 06](#06-collect-new-decisions). If network resources remain,
[clean up the network](assets/AWS.md#6-clean-up) before closing any terminals.

### Local files

After your final pass, keep each input, settings file and result together.
Leave the results directory with `cd "$HOME"`. When you are finished with the
evidence, use your file manager to remove only the private `city8-cases.`
directory you recorded in chapter 01. This also removes the virtual environment.

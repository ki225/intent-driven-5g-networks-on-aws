[Project home](../../README.md) · [Workshop guide](../README.md) · [AWS setup](assets/AWS.md) · [Clean up](#11-clean-up)

# Require approval for 5G traffic changes with Amazon Bedrock AgentCore

An operator asks to send **5,500 Kbit/s** from an ambulance and **1,700 Kbit/s**
from a festival. A reviewer approves. The operator then lowers the festival
rate to **1,600**. The sum still fits. Should the write go through?

Follow one change from a snapshot to a profile update. In the same session,
try the altered pair, the approved pair and then the approved pair again.
Which attempts reach the backend? Which one changes the profile?

| Path | Requirements | What you can verify |
| --- | --- | --- |
| First pass · Replay, about 70 min | Bash and Python 3.10+ (`python3`). On Windows, use WSL. | Follow chapters 00–11. Take both roles in one terminal. Skip the AWS steps. |
| Optional · Template check | [One AWS identity](assets/AWS.md#1-prepare) | Render the template and check it with CloudFormation without deploying. |
| Second pass · About 180 min including replay | [Private AWS sandbox](assets/AWS.md), two people with distinct IAM principals | Start at [chapter 07](#07-review-the-change). Test the deployed Dogwood policies, signed tool calls, a human decision and an atomic DynamoDB write. |

Allow extra time for deployment and deletion. All rates and snapshots are
synthetic. The only profile lives in memory or a disposable DynamoDB table.
No UE, model, production change system or earlier stack is required. AWS
results below are predictions to check in your sandbox.

## 00. Locate the missing check

[Workshop 7](../07-agentcore-policy/README.md) checks the current caller,
action and individual rates. Both pairs in the opening question fit those
limits. How could a rule on the current rates alone tell which pair the
reviewer saw?

Each sender starts at 6,000 Kbit/s. Those are the original requests.
For a new pair, reserve 800 Kbit/s of the shared 8,000 Kbit/s link for
overhead and variation. The two proposed rates must total at most 7,200 Kbit/s.

Keep three questions separate throughout this lab.

1. Did this operator read the snapshot and see an affirmative decision?
2. Does the requested pair still match an open, approved change?
3. Which rates are stored after the call?

## 01. Inspect the starting state

Start at the repository root. Keep this terminal in `assets`. Each Python
example creates its own in-memory store and discards it on exit.

```bash
cd workshop/09-agentcore-temporal-policy/assets
python3 -B - <<'PY'
from lab import Memory, READ, Session, request
store = Memory()
call = Session(store, lambda: 0)
print(call(READ))
change = request(call)
print(change)
print(call(READ))
PY
```

Expect 6,000/6,000 before and after the request. Find the two generated IDs.
The snapshot identifies the evidence. The change identifies the proposal.
Creating the proposal leaves the profile untouched.

## 02. Draw the permission boundary

```mermaid
sequenceDiagram
    participant O as Operator
    participant G as Gateway and Policy
    participant L as Lambda
    participant D as DynamoDB
    participant H as Reviewer
    O->>G: Get snapshot and request a change
    G->>L: Invoke each tool in order
    L->>D: Store evidence and proposed rates
    H->>D: Read the request and record a decision
    O->>G: Get approval status for the change
    G->>L: Read the decision
    L->>D: Check the current records
    L-->>G: Return approved true or false
    G-->>O: Return the status
    O->>G: Apply the pair
    G->>G: Check both responses and count attempts
    G->>L: Forward an allowed request
    L->>D: Check approval, consume change and store pair together
```

The reviewer uses a separate role. The operator reads the decision through
the Gateway in the operator's own [policy session](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-session-based-temporal.html).
Sharing an ID between people would not give them a shared history.

## 03. Follow the six tools

Open [tool.py](assets/tool.py). Which two tools let the operator restore
and verify the baseline after reaching the apply limit?

| Tool | Evidence or effect |
| --- | --- |
| `get_snapshot` | Creates a synthetic snapshot with a five-minute deadline and returns its ID |
| `create_change_request` | Checks the snapshot, both rates and the 7,200 Kbit/s budget, then records the pair |
| `get_approval_status` | Reads the decision and returns an `approved` boolean |
| `apply_traffic_profile` | Checks both IDs and both rates before attempting one transaction |
| `get_traffic_profile` | Reads the stored override or returns the baseline |
| `restore_traffic_profile` | Clears the override without reopening a consumed change |

There is no approval tool. The reviewer can write a decision, but cannot
change the proposal through the reviewer role.

## 04. Replay the changes

First the reviewer rejects a request. Then the reviewer approves a fresh
request. Predict what happens in the approved run when the operator changes
sessions, lowers one rate or repeats a successful write.

- `DENIED` means the Gateway stopped the call before it reached the backend.
- `REJECTED` with a reason means the backend received the call and refused
  the write. The reviewer's decision is a separate record.

```bash
python3 -B lab.py replay
```

Keep this output for chapters 07–10. Start at the first `approval` line.
It shows `False`. Find `new session` and `no approval`. Both attempts stop
before the backend. Now find the next `approval` line with `True`.

<details><summary>Check the approved run</summary>

| Probe | What changes | Expected result |
| --- | --- | --- |
| New session | Same operator and IDs, empty history | DENIED |
| Attempt 1 · Changed pair | Original session, festival rate 1,600 | REJECTED · CHANGE_MISMATCH |
| Attempt 2 · Approved pair | Use the proposed 1,700 | APPLIED |
| Attempt 3 · Same pair | Repeat the approved pair | DENIED |
| Restore | Remove the override | RESTORED, then 6,000/6,000 |

</details>

The [replay](assets/lab.py) models these cases in Python. Editing a
`.dogwood` file changes the next deployment only. A replay pass cannot
confirm that AWS accepted a policy.

## 05. Read the permit

Open [operate.dogwood](assets/aws/policies/operate.dogwood). Find the five
actions and check that `apply_traffic_profile` is absent. An unconditional
permit for apply could let the operator skip the approval check.

Next read [apply.dogwood](assets/aws/policies/apply.dogwood). Dogwood extends
Cedar with [temporal conditions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html).
Find the two `formerly within 5m` expressions. Both must match.

- The snapshot response returned the requested snapshot ID.
- The status call used this change ID and returned `approved: true`.

The [Gateway target](assets/aws/template.yaml) declares both output fields.
A request to check an approval is insufficient. Wait for the response before
applying. The two predicates require both responses before apply. They do
not impose an order between those reads.

## 06. Change one session ID

Keep the snapshot and change IDs. Give a second client a fresh session and
let it read only the approval. Predict the result before running this block.

```bash
python3 -B - <<'PY'
from lab import APPLY, STATUS, Memory, Session, decision, request
db = Memory()
first = Session(db, lambda: 0)
args = request(first)
decision(db, args["change_id"], True, 0)
second = Session(db, lambda: 1)
print(second(STATUS, change_id=args["change_id"]))
print(second(APPLY, **args))
PY
```

Expect `{'approved': True}` followed by `{'status': 'DENIED'}`. Which
response is missing?

<details><summary>Check your reasoning</summary>

The second session never received the matching snapshot. A fresh session
starts with an empty history, including a fresh request count. The approval
record remains in the table.

</details>

## 07. Review the change

**Replay.** Take both roles in one terminal. The operator requests the
change. As the reviewer, check the rates and UTC deadline. Type `REJECT`,
a space and the displayed change ID. The operator then reads the decision.

```bash
python3 -B -c '
import time
from lab import Memory, Session, STATUS, request
from probe9 import review

db = Memory()
operator = Session(db, lambda: int(time.time()))
key = request(operator)["change_id"]
review(db, key)
print(operator(STATUS, change_id=key))
'
```

Expect `REJECTED` and `{'approved': False}`. Run the block again and type
`APPROVE` followed by a space and the **new** ID. Expect `APPROVED` and
`{'approved': True}`. If you mistype the answer or miss the five-minute
deadline, rerun the whole block. This exercises the review prompt locally.
It cannot verify IAM separation.

Find `revoked` in the chapter 04 output. The operator saw an approval and the reviewer
subsequently withdrew it. Which record has the most recent information?
Inspect `Store.activate` in [tool.py](assets/tool.py). The transaction checks
the current approval and the unused request before writing the profile.
If either check fails, none of its writes take effect.

**AWS only.** Follow the [AWS guide](assets/AWS.md#1-prepare) through cleanup.
With one identity, stop after the template check and remove the local files.
With two participants, run one rejection and one approval on a dedicated
stack. Save the results for the next chapter.

## 08. Count attempts

Read [limit.dogwood](assets/aws/policies/limit.dogwood). Count each apply
request in the last five minutes, including the current request. The third
one matches `n > 2`. Even the altered pair that Lambda rejected used one
attempt. The new session's earlier probe used a separate count.

Why keep a consumed flag if the Gateway already counts calls? A caller can
start another session. The stored change stays consumed across sessions.
The count is a per-session exercise. It cannot enforce a global quota.

## 09. Diagnose the failures

Return to the last five replay cases. Match each result to the evidence.

<details><summary>Check where each attempt stopped</summary>

| Case | Result | What to inspect |
| --- | --- | --- |
| `no lookup` | DENIED | The reviewer approved, but the operator never read the decision. |
| `wrong ID` | DENIED | The operator read the right decision, then sent a different change ID on apply. |
| `revoked` | REJECTED · NOT_CURRENT | The earlier approval still matches the session history. The current decision fails the transaction. |
| `expired` | DENIED | Advancing the clock by 301 seconds puts both reads outside the window. |
| `used` | REJECTED · NOT_CURRENT | The first write consumed the request. Restoring the rates did not revive it. |

</details>

The snapshot deadline starts at capture. A late status read cannot extend it.
A policy denial and a backend rejection can both leave the stored rates unchanged.

## 10. Verify recovery

Find `readback` after `restore`. Expect the original 6,000/6,000. The
[restore permit](assets/aws/policies/operate.dogwood) remains available
when another apply would fail. A readback confirms a stored configuration.
To check what the hospital received, you would need a separate measurement,
as in Workshop 8.

## 11. Clean up

Replay discards its store on exit. If you stopped during an AWS step,
[finish cleanup](assets/AWS.md#5-clean-up). Keep the saved paths and any
stack ARN until you have verified removal.

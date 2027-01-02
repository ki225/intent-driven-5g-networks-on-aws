[Project home](../../README.md) · [Workshop guide](../README.md) · [AWS setup](assets/AWS.md) · [Clean up](#11-clean-up)

# Require approval for 5G traffic changes with Amazon Bedrock AgentCore

An operator asks to send **5,500 Kbit/s** from an ambulance and **1,700 Kbit/s**
from a festival. A reviewer approves. The operator then lowers the festival
rate to **1,600**. The sum still fits. Should the write go through?

Follow one change from a snapshot to a profile update. Try the approved pair
twice. Find out why a recent approval can still leave the second write blocked.

| Path | Requirements | What you can verify |
| --- | --- | --- |
| First pass · Replay, about 70 min | Bash and Python 3.10+ | Python simulates session history and runs the backend with an in-memory store. |
| Second pass · About 180 min including replay | [Private AWS sandbox](assets/AWS.md), two distinct IAM principals | Test the deployed Dogwood policies, signed tool calls, a human decision and an atomic DynamoDB write. |

Allow extra time for deployment and deletion. All rates and snapshots are
synthetic. The only profile lives in memory or a disposable DynamoDB table.
No UE, model, production change system or earlier stack is required. AWS
results below are predictions to check in your sandbox.

## 00. Locate the missing check

[Workshop 7](../07-agentcore-policy/README.md) checks the current caller,
action and individual rates. Both pairs in the opening question fit those
limits. How could a rule on the current rates alone tell which pair the
reviewer saw?

Keep three questions separate throughout this lab.

1. Did this operator read the snapshot and see an affirmative decision?
2. Does the requested pair still match an open, approved change?
3. Which rates are stored after the call?

## 01. Inspect the starting state

Start at the repository root. Keep this terminal in `assets`.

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

Open [tool.py](assets/tool.py). Which operation can still run if the
operator has exhausted the apply limit?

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

```bash
python3 -B lab.py replay
```

Start with the rejected request. Find `approval`, `new session` and
`no approval`. Both attempts stop before the backend. Now follow the
approved request. Cover the last column and predict each result.

| Probe | What changes | Expected result |
| --- | --- | --- |
| New session | Same operator and IDs, empty history | DENIED |
| Changed pair | Original session, festival rate 1,600 | REJECTED · CHANGE_MISMATCH |
| Approved pair | Restore the proposed 1,700 | APPLIED |
| Third attempt | Repeat the approved pair | DENIED |
| Restore | Remove the override | RESTORED, then 6,000/6,000 |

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

**AWS only.** [Prepare and deploy](assets/AWS.md#1-prepare-the-two-callers)
before continuing. Leave the Gateway in `ENFORCE`.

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

Expect `approved: True` followed by `DENIED`. Which response is missing?

<details><summary>Check your reasoning</summary>

The second session never received the matching snapshot. A fresh session
starts with an empty history, including a fresh request count. The approval
record remains in the table.

</details>

## 07. Review the change

**AWS only.** [Run one rejection and one approval](assets/AWS.md#3-reject-the-first-change).
Each run creates a new snapshot, change and session. Check the exact rates
before answering the review prompt. The operator's typed expectation checks
the response. Only the reviewer writes the decision.

**Replay.** Find `revoked`. The operator saw an approval and the reviewer
subsequently withdrew it. Which record has the most recent information?
Inspect `Store.activate` in [tool.py](assets/tool.py). The transaction checks
the current approval and the unused request before writing the profile.
If either check fails, none of its writes take effect.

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

| Case | What to inspect |
| --- | --- |
| `no lookup` | The reviewer approved, but the operator never read the decision. |
| `wrong ID` | The read was for another change. |
| `revoked` | A historical approval still matches. The current decision fails the transaction. |
| `expired` | Advancing the local clock by 301 seconds puts both reads outside the window. |
| `used` | The first write consumed the request. Restoring the rates did not revive it. |

The snapshot deadline starts at capture. A late status read cannot extend it.
A policy denial and a backend rejection can both leave the stored rates unchanged.

## 10. Verify recovery

Find `readback` after `restore`. Expect the original 6,000/6,000. The
[restore permit](assets/aws/policies/operate.dogwood) remains available
when another apply would fail. A readback confirms a stored configuration.
It tells you nothing about the throughput of an ambulance receiver.

## 11. Clean up

Replay discards its store on exit. On AWS, [restore and delete the lab](assets/AWS.md#5-clean-up)
even if a test stopped before the expected result. Keep the stack ARN and
both terminals until you have verified removal.

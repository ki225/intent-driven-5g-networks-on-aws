[Project home](../../README.md) · [Workshop guide](../README.md) · [AWS setup](assets/AWS.md) · [Clean up](#10-clean-up)

# Authorize 5G traffic profile changes with Amazon Bedrock AgentCore Policy

A hospital and a festival have agreed to send **5,500 and 1,700 Kbit/s**.
A reader and an operator submit identical requests. Should both requests
change the rates? What if the operator adds just **1 Kbit/s**?

Use those three calls to locate the decision that stops each unsafe write.
You will inspect the caller, the Gateway decision, the backend response and
the stored profile separately.

| Path | Requirements | What you can verify |
| --- | --- | --- |
| First pass · Replay, about 60 min | Bash and Python 3.10+ | Complete chapters 00–10 here. Python simulates IAM and Gateway decisions and runs the backend checks with an in-memory store. |
| Second pass · Full lab, about 175 min including replay | [Dedicated AWS sandbox](assets/AWS.md) | Follow steps 1–6 in the AWS guide. Test signed MCP calls, Cedar policies on AgentCore Gateway, Lambda and a disposable DynamoDB table. |

The chapter times cover both passes. Allow extra time for AWS to provision and delete resources.
With **35 extra minutes** (210 total), [trace the two callers](assets/AWS.md#prepare-for-tracing).
Decide before the first AWS probe. You need a sandbox with CloudWatch Transaction Search enabled.

> **Lab validation.** We ran replay and tested the AWS path in `us-east-1`
> on 2027-01-02 (UTC). We verified signed requests in both Gateway modes
> and checked the stored profile. See [the observed results](assets/AWS.md#5-inspect-decisions).

You can start here. [Workshop 4](../04-agentic-5g-with-bedrock-agentcore/README.md)
explains snapshot reads. [Workshop 5](../05-multi-agent-negotiation/README.md)
explains how the two services agreed on rates. No previous stacks, EKS cluster,
model access or UPF deployment are required. The lab uses a scripted client to
make each request repeatable. **All rates are synthetic.** Neither path
modifies a UE, changes a 5G QoS policy or measures service delivery.

## 00. Identify the risk

**10 min.** The simulated senders each start at 6,000 Kbit/s. They share an
8,000 Kbit/s link. Reserve 800 Kbit/s for overhead and variation. That leaves
7,200 Kbit/s for a negotiated pair. The initial 6,000/6,000 represents
offered load before control, so it deliberately exceeds the budget.

```mermaid
flowchart LR
    R[Reader] --> I{IAM}
    O[Operator] --> I
    I -->|Signed MCP request| G[AgentCore Gateway]
    I -->|Direct Lambda call| X[Denied for both roles]
    G --> P{Cedar policies}
    P -->|Denied in ENFORCE| D[No tool execution]
    P -->|Allowed or LOG_ONLY| L[Lambda]
    L --> B{Check rates, sum and snapshot age}
    B -->|Reject| N[Keep existing profile]
    B -->|Apply or restore| T[(Lab profile)]
    L -->|Read| T
```

The earlier workshops keep Kubernetes access on a local controller. Here the
**write itself** goes through the Gateway. The two test roles cannot directly
invoke the Lambda or access the table. The deployer is separate and can seed
synthetic evidence. Keep those permissions out of the test roles.

## 01. Prepare the lab

**15 min.** From the repository root, enter the lab and stay in `assets`.
Run the offline tests first. They need no AWS credentials.

```bash
cd workshop/07-agentcore-policy/assets
python3 -B -m unittest -v test_lab test_authorization
```

Expect `OK`. Each replay starts a new trial. A successful command can contain
an expected denial. Keep the terminal open through [cleanup](#10-clean-up).

## 02. Inspect the tools

**10 min.** Compare the read-only `get_snapshot` in
[Workshop 4](../04-agentic-5g-with-bedrock-agentcore/assets/aws/template.yaml)
with the four tools in [this lab's target](assets/aws/template.yaml).
The table describes access in enforcement mode (`ENFORCE`).

| Tool | Reader | Operator | Effect |
| --- | --- | --- | --- |
| `get_snapshot` | Yes | Yes | Read the capture time of a synthetic snapshot |
| `get_traffic_profile` | Yes | Yes | Read the current pair |
| `apply_traffic_profile` | No | Within limits | Store a pair if the evidence is fresh and the pair fits |
| `restore_traffic_profile` | No | Yes | Clear the override and recover the original offered load |

Predict what the Gateway can decide during `tools/list`. It knows the caller
and available actions. It will only see the proposed rates at `tools/call`.
[Discovery filtering](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html)
describes what the client sees. A client can also call a tool by name. Check the signed call
even if you already know which tools appeared in the list.

## 03. Locate the Policy Engine

**15 min.** Find `Engine`, `Gateway`, `Target` and `Tool` in the template.
Trace one request from the signed caller to the table. Which role actually
writes the profile? Check `ToolRole` for the allowed DynamoDB key.

The Lambda function assumes `ToolRole` to write the `profile` key.
The Gateway role invokes the function. On the second pass you will
[deploy the stack](assets/AWS.md#2-deploy) and check its engine association.

Open [lab.py](assets/lab.py) and find `permitted`. It models the
expected decisions in Python. Editing a Cedar file will **not** change replay.

## 04. Write a read rule

**20 min.** Follow [the Cedar exercise](assets/POLICIES.md) to build a permit
from the caller, action and Gateway. Compare it with the supplied rule.
Then hold both rates constant and change only the caller.

```bash
python3 -B lab.py replay reader-write --json
python3 -B lab.py replay apply --json
```

Both requests contain 5,500/1,700. For the reader, expect `DENY`, a
`DENIED` result and an unchanged profile. For the operator, expect
`ALLOW`, `OK` and the new rates in `after`. The caller role comes from
the simulated identity. On AWS it comes from the signed request.

## 05. Restrict the arguments

**20 min.** In [the forbid rule](assets/policies/forbid-unsafe-rates.cedar),
match the principal to the operator in the write permit, then locate the
four comparisons. The allowed intervals include both ends.
All rates are integer Kbit/s.

| Field | Minimum | Maximum |
| --- | ---: | ---: |
| `ambulance_kbps` | 5,000 | 6,000 |
| `festival_kbps` | 1,000 | 2,200 |

```bash
python3 -B lab.py replay ambulance-low
python3 -B lab.py replay festival-low
python3 -B lab.py replay over-budget --json
```

**Checkpoint.** Why can 5,500/1,701 pass the Gateway?

<details><summary>Compare the checks</summary>

Both numbers fit their individual ranges. Their sum is 7,201. The backend
returns `REJECTED` with `OVER_BUDGET` and the profile stays unchanged.
The two lower-bound cases are stopped earlier by the explicit forbid.

</details>

## 06. Protect writes and recovery

**25 min.** Compare the [tool handler](assets/aws/tool.py) and
[controller](assets/controller.py). A caller supplies a snapshot ID. The
backend reads the corresponding capture time from the store. It rejects a
future timestamp or evidence older than 180 seconds. The Lambda can change
only the `profile` row, so it cannot refresh the evidence to approve itself.

```bash
python3 -B lab.py replay stale --json
python3 -B lab.py replay restore --json
```

The stale trial starts at the baseline. Restore starts from a separate
5,500/1,700 fixture. It removes the override even if the original evidence
has expired. Restoring the initial load is a cleanup operation. It does
not certify that both streams can be delivered.

## 07. Test the authorization boundaries

**20 min.** Predict which layer will stop each write. Then run all ten cases.

```bash
python3 -B lab.py replay
```

Expect ten rows under `OFFLINE SIMULATION`. Compare **Gateway**, **Outcome**
and **Before → After** with the answer key.

| Trial | Gateway in ENFORCE | Expected outcome |
| --- | --- | --- |
| `read` | Allow | Reader sees the snapshot |
| `reader-write` | Deny | No matching write permit |
| `apply` | Allow | Operator stores 5,500/1,700 |
| `ambulance-low` | Deny | Ambulance at 4,999 |
| `festival-low` | Deny | Festival at 999 |
| `over-budget` | Allow | Backend rejects 7,201 total |
| `unknown-tool` | Deny in simulation | No permit for a new action |
| `direct` | Outside Gateway | IAM denies direct Lambda access |
| `stale` | Allow | Backend rejects old evidence |
| `restore` | Allow | Operator restores 6,000/6,000 |

The fictional `reset_network` action illustrates default deny. An unregistered
tool on AWS can fail routing or discovery before a policy decision. Use the
registered write action with the reader to demonstrate a real denial.

In the [AWS enforcement checks](assets/AWS.md#3-test-enforcement), the two
callers share one profile throughout the probe. A rejected request leaves the
last accepted pair in place. In replay, each row starts from its own fixture.

## 08. Compare logging with enforcement

**15 min.** Predict which of these three trials will actually change the profile.

```bash
python3 -B lab.py replay reader-write --mode LOG_ONLY
python3 -B lab.py replay ambulance-low --mode LOG_ONLY
python3 -B lab.py replay direct --mode LOG_ONLY
```

Only the first changes it. The Gateway records a deny but forwards the
request. The backend independently rejects the second pair. IAM still
blocks the direct call. In the [AWS comparison](assets/AWS.md#4-compare-modes),
the reader attempts a restore instead of an apply. The same principle holds.
Gateway-wide `LOG_ONLY` lets writes through even when a rule would deny them.

## 09. Investigate one decision

**15 min.** For each of `reader-write`, `over-budget` and `stale`, record
the caller, arguments, Gateway decision, tool result and final profile.
Use your JSON results from chapters 04–06. An unchanged profile alone cannot
tell you which check stopped the write. On AWS, use the signed probe output
for each request and [CloudWatch](assets/AWS.md#5-inspect-decisions) to
compare the totals by mode.

**Exit question.** Does an authorized write prove that the ambulance received
5 Mbit/s? Explain which [receiver measurements](../05-multi-agent-negotiation/README.md#08--verify-both-receivers)
you would still need to collect.

<details><summary>Check your reasoning</summary>

The reader has no write permit. Both operator requests reach the backend,
which rejects the excessive sum and the stale snapshot for different reasons.
Even a successful write records only the requested rates. To verify delivery,
measure the receiver's throughput and packet loss over the trial.

</details>

### Which check stopped the change?

**Optional, 15 min of the extra 35.** Cover the last column. A colleague says
“the rates stayed the same.” Which piece of evidence would you ask for next?
Use the cases in chapter 07 or the [trace exercise](assets/AWS.md#trace-the-two-callers).

| Observation | Check next | What it tells you |
| --- | --- | --- |
| The direct Lambda dry run returns `AccessDeniedException` | Did the request use the Gateway? | IAM blocked the direct path. There is no Cedar decision for that call. |
| The reader cannot find the write tool | Compare both lists, then check the reader's signed apply in `ENFORCE` | The list describes discovery. The denied call confirms enforcement. |
| The operator can see the tool but 4,999/1,700 fails | Compare the call with 5,500/1,700 | The first ambulance rate breaks the Cedar floor. |
| The operator adds 1 Kbit/s to the festival rate and gets `OVER_BUDGET` | Add the two rates and check the backend result | Each rate fits individually. The backend rejects 7,201 Kbit/s. |

**One more case.** The reader restores the profile despite a deny decision.
Which mode would explain both observations? Check chapter 08 before changing a rule.

## 10. Clean up

**10 min.** Offline runs discard their in-memory state on exit. You can stop here.

For the full lab, stay in `assets` and follow [the AWS guide](assets/AWS.md#1-prepare)
from setup through [cleanup](assets/AWS.md#6-clean-up), even if a trial stops early.
Verify the restored baseline, then confirm removal of the isolated stack,
Gateway workload identity and package bucket. Leave other workshops' resources alone.

[All workshops](../README.md) · Workshop 5 · Advanced · 180 minutes

# Negotiate service levels with Amazon Bedrock AgentCore

An ambulance needs to send video to the hospital. The festival next door is streaming a live concert. Both senders offer 6 Mbit/s. The two services share an 8 Mbit/s limit.

In [Workshop 4](../04-agentic-5g-with-bedrock-agentcore/README.md#check-what-each-stream-lost), the festival receiver met its throughput target while losing about 80% of its datagrams. What if the two service owners could agree on **how much to send** before the next stream starts?

You will propose a pair of sender rates, trace two owners' decisions and check whether both receivers meet their targets. The [SLA worksheet](../../use-cases/05-sla-negotiation/README.md) is optional.

| Path | What runs |
| --- | --- |
| First pass · Replay | Use Bash and Python 3.10+. Follow chapters 00–10 in order, skipping every **AWS only** step. The proposals and measurements are fictional. |
| Second pass · Live | In the same terminal, go directly to [01 · Prepare the network](#aws-only--prepare-the-network-on-the-second-pass) → [04 · Deploy and test the agents](#04--give-the-agents-the-same-evidence) → [07 · Run the trial](#07--review-and-run-the-agreement) → [08 · Verify](#08--verify-both-receivers) → [10 · Clean up](#10--clean-up). |

The estimate covers one negotiation and the replay scenarios. Allow extra time for EKS creation and deletion. The live path incurs charges for compute, networking, model calls, AgentCore, storage and logs. [Clean up](#10--clean-up) even if you stop early.

## 00 · Follow the two requests

The hospital needs **at least 5 Mbit/s**. The festival needs **at least 1 Mbit/s**. Each owner also requires **at most 1% packet loss** in a 30-second UDP trial. The loss limit is a new lab requirement. Keep both minimum rates from the worksheet.

```mermaid
flowchart LR
  A[Ambulance owner] <-->|Vote or counteroffer| M[Mediator]
  F[Festival owner] <-->|Vote or counteroffer| M
  R[RAN readiness] --> M
  C[Core path evidence] --> M
  M --> P[Local policy and operator]
  P --> T[Two short UE streams]
  T --> V[Receiver rate, loss and jitter]
```

The roles represent different interests in one trusted lab. An agreement permits one test. It reserves no capacity and creates no 5G QoS Flow.

## 01 · Prepare the lab

If you plan to run the live trial on Windows, start with a fresh clone made with Git inside WSL under your Linux home directory. A Windows checkout mounted under `/mnt` may contain CRLF line endings that break Bash scripts in the network prerequisites.

**First pass only.** In a **controller terminal**, start at the repository root. Keep case files outside the checkout.

```bash
umask 077
export W5="$PWD/workshop/05-multi-agent-negotiation"
export W4="$PWD/workshop/04-agentic-5g-with-bedrock-agentcore/assets"
python3 -B "$W5/assets/test_lab.py" -v
export CASES5=$(mktemp -d "$HOME/city5-cases.XXXXXX")
cd "${CASES5:?}"
pwd
```

Expect `OK`. Keep the printed path. Each run of `lab.py` creates a separate directory under `CASES5`. Keep this shell open for both passes. For replay, continue to [chapter 02](#02--separate-commitments-from-preferences).

### AWS only · Prepare the network on the second pass

Keep the original `W5`, `W4`, and `CASES5` values. Skip the first-pass setup above. Reuse a dedicated two-UE setup if available. Otherwise complete [Workshop 2 through chapter 06](../02-5g-core-on-eks/README.md) and follow [Workshop 4 network setup](../04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md) through **5. Preflight**, including the 30-second measurement. Return here before the Workshop 4 deployment link. You will deploy the Workshop 5 agents in chapter 04.

Leave both UE sessions and the API relay running. Paste the Workshop 2 terminal A exports for `KUBECONFIG`, `CHARTS`, `CTX`, `AWS_REGION`, and the AWS profile or role setting into the Workshop 5 controller terminal. Stay in `CASES5` even when the earlier guide refers to its own controller directory.

```bash
cd "${CASES5:?}"
export AWS_PAGER=""
aws sts get-caller-identity
echo "${CTX:?} ${AWS_REGION:?}"
kubectl config current-context
```

Stop if the account or context differs from the dedicated lab. Check that both paths use `ueTun0`, the shared policer recorded drops, and no festival cap remains. If a `kubectl exec -it` session times out, the UE may still be running. Recheck both routes and pings in the network terminal using [Workshop 4 preflight](../04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md#5-preflight). If both work, continue with those UEs. Do not start a duplicate process. Continue to [chapter 04](#04--give-the-agents-the-same-evidence).

## 02 · Separate commitments from preferences

The owner agents prefer higher rates. A minimum is a hard limit. A preference can change during negotiation as an owner sees the history of offers and votes.

| Owner | Preferred | Minimum | Service preference |
| --- | ---: | ---: | --- |
| Ambulance | 6 | 5 | Clear headroom above the minimum for hospital video |
| Festival | 6 | 1 | The best picture quality that leaves the ambulance a workable rate |

Rates are in Mbit/s. No list of approved splits exists. Any pair of numbers within [the limits](#05--check-the-limits-on-an-offer) can be proposed, and each owner decides whether to accept it.

## 03 · Inspect the five roles

Read [the role instructions](assets/agent.py). Predict how each owner will respond if the mediator opens with 5.8 Mbit/s for the ambulance and 1.4 Mbit/s for the festival.

| Role | Evidence or decision |
| --- | --- |
| RAN | Is the simulated gNB Pod Ready? This check cannot tell us cell load. |
| Core | Did the shared receiver policer drop packets? This observation alone cannot locate a UPF fault. |
| Ambulance and festival | Each independently accepts, rejects or counters with two new rates. |
| Mediator | Proposes two integer rates in Kbit/s after reviewing the history. |

The local controller checks readiness and shared drops before calling the agents. The RAN and core roles review that same evidence to demonstrate how a domain can veto negotiation. They have no additional sensors.

The mediator returns `ambulance_kbps` and `festival_kbps`. Each owner returns those fields plus a `decision`. The runtime checks the answer and records the vote in `negotiation.json`.

| Owner decision | Rate fields in the model response | Vote in the saved round |
| --- | --- | --- |
| `ACCEPT` or `REJECT` | Both zero | The string `"ACCEPT"` or `"REJECT"` |
| `COUNTER` | Two proposed rates | A pair such as `{"ambulance_kbps": 5200, "festival_kbps": 2000}` |

Both owners see the same `CURRENT` pair and the history of completed rounds. Neither sees the other owner's vote for this round. The runtime highlights each owner's rate and minimum in `your_rate_kbps` and `your_minimum_kbps`. For the opening pair above, the ambulance compares 5,800 with 5,000 and the festival compares 1,400 with 1,000.

How much could each owner gain by countering? The prompt gives reliable service above the minimum a higher priority than extra picture quality. Each owner sees `rounds_remaining_after_this`. In the final round, a reminder explains that a counteroffer would leave no time for another vote. The owner still decides whether to accept, reject or counter.

The runtime checks each proposed pair and counteroffer. Each agent sees the rate ranges and the shared budget. The two upper bounds cannot both fit, so the agent must also check the sum. The field `forbidden_pairs_for_new_proposals` lists every pair the mediator has already put to a vote. Owners can accept the current pair, but cannot propose it again.

Once per negotiation, the runtime can ask the same agent to correct a pair outside the limits, over budget or already proposed by the mediator. It reads the snapshot again and checks its identity, contents and age. The agent sees its previous pair and the reason. If the sum exceeded the budget, it also sees how much the festival could send at the previous ambulance rate.

The correction stays in the same round. An invalid counteroffer counts as no vote. The owner can submit a different valid counteroffer or explicitly accept or reject the current pair. A second invalid pair stops the negotiation. A contradictory answer, such as `ACCEPT` with nonzero rates, stops it immediately.

A `REJECT` closes the negotiation. Agreement requires two `ACCEPT` decisions on the same pair in the same round, and there are at most three rounds.

## 04 · Give the agents the same evidence

Replay loads prepared responses. On the live path, the controller stores a fresh snapshot in DynamoDB. Before each vote, Amazon Bedrock AgentCore Runtime calls the read-only Lambda tool through AgentCore Gateway. It checks the snapshot ID and compares the values with the first read before passing them to the Strands agent for that role. The runtime keeps the verified ID. Each model returns only its decision and any proposed rates. If a read fails or the evidence changes, negotiation stops. Only the local controller has Kubernetes access.

**AWS only.** On the second pass, [build, deploy and run the smoke test](assets/AWS.md). It uses real agents with fictional measurements. A Runtime invocation can make up to 12 agent calls. Two domain reviews and three rounds of three roles account for 11 calls. One optional numeric correction can add a twelfth. After `AGREED`, keep the Python environment active and go to [chapter 07](#07--review-and-run-the-agreement). If you stop, [clean up](#10--clean-up).

## 05 · Check the limits on an offer

The lab budgets 7.2 Mbit/s for application payloads and leaves 0.8 Mbit/s for overhead and variation. The [local policy](assets/contract.py) checks every offer and counteroffer against the following limits.

- exactly two integer sender rates in Kbit/s, `ambulance_kbps` and `festival_kbps`
- ambulance from 5,000 to 6,000 and festival from 1,000 to 6,000
- a total of at most 7,200
- a pair that the mediator has not already offered

Try your own opening proposal. With the ambulance sending 5,431 Kbit/s, how high can the festival rate go? Change the two numbers and run the same check the mediator uses.

```bash
PYTHONPATH="$W5/assets" python3 -B - <<'PY'
from contract import check_offer
from lab import fixture, snapshot

proposal = dict(ambulance_kbps=5431, festival_kbps=1700)
print(check_offer(proposal, snapshot("accident", fixture()), []))
PY
```

<details><summary>Show answer</summary>

The original pair prints `[5431, 1700]` and leaves 69 Kbit/s unused. Try `festival_kbps=1770`. The expected traceback ends with `contract.OfferError: Offer exceeds the budget` (exit code 1). Retry with `1769` and expect `[5431, 1769]`. Both owners must still decide whether to accept it.

</details>

## 06 · Follow a negotiation

```bash
python3 -B "$W5/assets/lab.py" replay
```

Expect `Status SATISFIED`. Copy the directory printed after `Case`. Run this block once, then paste the path at the prompt without quotes. It compares the snapshot and IDs across the saved files, shows the rounds and prints the receiver measurements. Keep the `inspect_trial` function for chapter 08.

```bash
inspect_trial() {
  local folder
  read -r -p "Case directory: " folder || return 1
  python3 -B - "${folder:?}" <<'PY'
import json
from pathlib import Path
import sys

def load(name):
    return json.loads((Path(sys.argv[1]) / (name + ".json")).read_text())

report = load("report")
print(report["status"])
if report["status"] not in ("SATISFIED", "UNSATISFIED"):
    sys.exit("No completed trial. Inspect report.json before continuing.")
snapshot, negotiation, agreement = map(load, ("snapshot", "negotiation", "agreement"))
if negotiation["snapshot"] != snapshot:
    sys.exit("Snapshot mismatch")
if not snapshot["snapshot_id"] == report["snapshot_id"] == agreement["agreement_id"]:
    sys.exit("Case ID mismatch")
print("Snapshot and IDs match.", agreement["status"], agreement["offer"])
for row in negotiation["rounds"]:
    print(row)
result = load("verification")
for owner in ("ambulance", "festival"):
    print(owner, result[owner]["mbps"], "Mbit/s", result[owner]["loss_pct"], "% loss")
PY
}
inspect_trial
```

The replay is a fixed teaching example. Rates below are ambulance / festival in Kbit/s.

| Round | Offer | Ambulance | Festival |
| --- | --- | --- | --- |
| 1 | 5,800 / 1,400 | ACCEPT | Counter 5,200 / 2,000 |
| 2 | 5,200 / 2,000 | Counter 5,500 / 1,700 | ACCEPT |
| 3 | 5,500 / 1,700 | ACCEPT | ACCEPT |

**Why can't we stop after round 2?** Each owner has accepted a different pair. Only round 3 has two votes for the same terms. Compare `agreement.json` with the original requests. Its `agreement_id` must match the `snapshot_id` in both `snapshot.json` and `report.json`.

**What if both owners counter with the same rates?** The mediator can propose that pair in the next round. Both owners still need to accept it. If the third round ends with counteroffers, the controller reports `ESCALATED`.

<details><summary>Optional exercise · Change one vote</summary>

Run a fresh replay in memory. Predict what happens when the festival rejects the final pair. This exercise leaves the saved files untouched.

```bash
PYTHONPATH="$W5/assets" python3 -B - <<'PY'
from contract import agreement
from lab import fixture, scripted, snapshot

s = snapshot("accident", fixture())
response = scripted(s, "accident")
print(agreement(s, response)[0])
response["rounds"][-1]["festival"] = "REJECT"
print(agreement(s, response)[0])
PY
```

Expect `AGREED` followed by `ESCALATED`. The proposed rates still pass the policy checks, but the controller lacks both approvals.

</details>

**Will AWS produce these numbers?** Not necessarily. Live agents choose their own offers and counteroffers within the limits, so the pairs, the number of rounds and the outcome can differ.

## 07 · Review and run the agreement

The local controller checks the snapshot, domain advice, vote history, rate limits and freshness. It permits at most three rounds. Replay already simulated both streams. For a live run, reserve both UE terminals and receiver ports exclusively for this lab.

**AWS only**

Be ready to review both numbers when the prompt appears. The snapshot expires 180 seconds after capture, including model calls and operator review. Save the detailed comparison with replay for chapter 08.

```bash
python3 -B "$W5/assets/lab.py" live --context "${CTX:?}"
```

1. Confirm the context. Type `BASELINE <context>` to measure two simultaneous 6 Mbit/s streams.
2. Check that both owners accepted the same pair in the final round. A failed negotiation sends no second pair.
3. Review both offered rates. To run one 30-second trial, type `APPLY <context> <ambulance_kbps> <festival_kbps>` with the displayed numbers. Press Enter to cancel. If the snapshot expires, start a new case with a fresh baseline.

Canceling either prompt returns `CANCELLED` (exit code 1). Canceling the baseline leaves `snapshot_id` null. Canceling the trial keeps the baseline and agreement for review. Neither cancellation produces a verification measurement.

Only the two iperf3 sender rates change. No persistent traffic cap is installed. An interrupted test can continue until its 30-second window ends.

## 08 · Verify both receivers

Read `report.json` first. For a completed live trial, run `inspect_trial` from [chapter 06](#06--follow-a-negotiation) again and paste the **live** case directory. Compare the offers and votes with the replay. If the trial stopped early, inspect the status and any error in the report, then [clean up](#10--clean-up).

Compare each measured rate with its minimum and both loss percentages with 1%. Jitter is diagnostic. In live cases, inspect `before/` and `after/` for the raw iperf3 reports. The CLI checks both UPF peers, the sender rates, stable topology and a maximum two-second start difference.

The accident replay ends with `AGREED` in the agreement and `SATISFIED` in the report. The fictional receivers measured 5.48 and 1.69 Mbit/s with 0.3% and 0.4% loss. What would you tell the festival operator if the loss were 3%?

<details><summary>Show answer</summary>

The festival stream still meets its rate target but misses its loss limit. Report `UNSATISFIED`. The `regression` replay in chapter 09 demonstrates this outcome with 1.65 Mbit/s and 3% loss.

</details>

## 09 · Test the limits

These are local replays on either path. Run this block from `CASES5`. Each run creates a separate directory and uses no cloud resources. Leave any live stack and table unchanged. An exit code of 1 can mean an expected policy outcome or an error. Check the status as well.

```bash
check_replay() {
  local result rc=0
  echo "Running $1"
  result=$(python3 -B "$W5/assets/lab.py" replay --case "$1") || rc=$?
  echo "$result"
  if [[ $rc != "$3" || ${result##*$'\n'} != "Status $2" ]]; then
    echo "Unexpected result for $1. Inspect the case before continuing." >&2
    return 1
  fi
}
check_replay normal NO_CONFLICT 0 &&
  check_replay impossible INFEASIBLE 1 &&
  check_replay disagree ESCALATED 1 &&
  check_replay stale REMEASURE 1 &&
  check_replay regression UNSATISFIED 1
```

| Case | Expected status | What changed |
| --- | --- | --- |
| normal | `NO_CONFLICT` | Both requests fit. |
| impossible | `INFEASIBLE` | The two minimums add up to 9 Mbit/s. |
| disagree | `ESCALATED` | The festival rejects the last offer. |
| stale | `REMEASURE` | The sample has expired. |
| regression | `UNSATISFIED` | The agreement stands, but festival loss reaches 3%. |

Compare `minimum` in the impossible snapshot with the 7,200 Kbit/s budget. The two values follow ambulance, festival order. In the stale snapshot, `captured_at` is a Unix timestamp set 300 seconds in the past. Both cases stop before a second measurement. `ESCALATED` and `REMEASURE` also leave no verification result.

For `INCONCLUSIVE`, inspect the error and any partial evidence. Restore missing routes or model access and start a new case. Never reuse an earlier approval.

**Checkpoint** — If a particular path is congested, another UPF might help. If every path shares the same 8 Mbit/s receiver limit, what would changing UPFs solve?

<details><summary>Show answer</summary>

A different UPF could change the path to the receiver. Both flows would still share the same receiver limit. Reducing the offered load addresses that constraint directly.

</details>

## 10 · Clean up

1. Run `ls -la "${CASES5:?}"` and match the directory with the path you recorded in chapter 01. Keep each case's files together and logs private. Offline learners can finish here. If you plan to continue to the [second pass](#aws-only--prepare-the-network-on-the-second-pass), keep this directory and terminal open.
2. Wait for any active stream to finish. [Delete this workshop's cloud resources](assets/AWS.md#4-delete-the-stack-and-archives) and verify their absence.
3. In the network terminal follow [Workshop 4 manual cleanup](../04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md#manual-cleanup) up to **Ctrl+C**. Verify that the cap, both receiver routes and both `w4-lab` NAT rules are gone. Leave both UEs running.
4. In **Workshop 2 terminal A**, [remove the camera binding](#remove-the-camera-binding) before stopping the camera UE. Skip this step if you already verified removal of both the camera route and its NAT rule.
5. Stop both UEs with **Ctrl+C** or [check detached UEs](#if-a-ue-terminal-disconnected). Resume Workshop 4 cleanup in the network terminal to remove the festival resources, receiver and second test subscriber.
6. If you created the cluster, complete [Workshop 2 cleanup](../02-5g-core-on-eks/09-cleanup/README.md) in its original terminal. Confirm the namespace, cluster, workers, relay, NAT gateway and dedicated stack are gone. For a hosted lab, return the environment as directed by the organizer.

After your final pass and any cloud cleanup, keep the evidence you need. To discard local cases, leave the case directory with `cd "$HOME"` and remove only the recorded `city5-cases.*` directory using your file manager. Keep the deployment record until you have verified cloud cleanup.

### Remove the camera binding

The camera used a separate [Workshop 2 route and NAT rule](../02-5g-core-on-eks/06-city-traffic/README.md#2-route-only-the-test-flow). In the original terminal A, check the context, functions and saved mapping.

```bash
kubectl config current-context
declare -F unbind_receiver ue upf
declare -p BOUND_RX rule tag
```

Continue only if the functions are present and the nonempty `BOUND_RX`, addresses and `camera-` tag match your lab. If the shell state is missing, check the original route and rule against your lab records. Do not recreate the binding to remove it.

```bash
camera_rx=${BOUND_RX:?} &&
  unbind_receiver &&
  ue ip -4 route show exact "$camera_rx/32" &&
  upf iptables -t nat -S POSTROUTING
```

In the same terminal, expect the route lookup to succeed with no output and the rules listing to succeed without your camera tag. Stop on errors or unexpected entries. Continue with step 5.

### If a UE terminal disconnected

At the **Ctrl+C** step of Workshop 4 cleanup, after removing the routes and NAT rules, use the network terminal to inspect each detached UE. Check the lab context and compare the command line with the one you started. PIDs can change.

```bash
kubectl config current-context
echo "${CTX:?}"
ue_process() {
  local config
  case "$1" in
    fru) config=./config/ue.yaml ;;
    festival) config=/tmp/festival.yaml ;;
    *) return 1 ;;
  esac
  k exec "deploy/$1-freeranue-ue" -c ue -- sh -ec '
    pid=
    for f in /proc/[0-9]*/comm; do
      [ "$(cat "$f" 2>/dev/null)" = free-ran-ue ] || continue
      dir=${f%/comm}
      cmd=$(tr "\000" " " < "$dir/cmdline")
      echo "$dir $cmd"
      [ -z "$pid" ] && [ "$cmd" = "./free-ran-ue ue -c $1 -n 1 " ] || exit 1
      pid=${dir##*/}
    done
    if [ "$2" = stop ] && [ -n "$pid" ]; then
      kill -INT "$pid"
    fi' sh "$config" "${2:-inspect}"
}
ue_process festival
ue_process fru
```

Stop on a failed check, an unfamiliar command or multiple processes. For each confirmed detached UE, run only its command, `ue_process festival stop` or `ue_process fru stop`. Repeat the inspection without `stop` and expect success with no process listed. Resume Workshop 4 cleanup at the Helm uninstall step.

[Next, compare UPF paths in Workshop 6 →](../06-dynamic-upf-selection/README.md) · [Return to all workshops](../README.md)

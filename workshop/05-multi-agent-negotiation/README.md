[All workshops](../README.md) · Workshop 5 · Advanced · 180 minutes

# Negotiate service levels with Amazon Bedrock AgentCore

An ambulance needs to send video to the hospital. The festival next door is streaming a live concert. Both senders offer 6 Mbit/s. The two services share an 8 Mbit/s limit.

In [Workshop 4](../04-agentic-5g-with-bedrock-agentcore/README.md#check-what-each-stream-lost), the festival receiver met its throughput target while losing about 80% of its datagrams. What if the two service owners could agree on **how much to send** before the next stream starts?

You will compare offers, follow two owners through a negotiation and verify the agreement at both receivers. Bring the [SLA worksheet](../../use-cases/05-sla-negotiation/README.md) if you completed it.

| Path | What runs |
| --- | --- |
| First pass · Replay | Use Python 3.10+ and Bash. Complete chapters 00–10, skipping every **AWS only** step. Proposals and measurements are fictional. |
| Second pass · Live | Return to [chapter 01](#01--prepare-the-lab) in the same controller terminal. Prepare the two Workshop 4 UE paths, [test the agents](#04--give-the-agents-the-same-evidence), then [run the live case](#07--review-and-run-the-agreement) and complete chapters 08 and 10. |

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

In a **controller terminal**, start at the repository root. Keep case files outside the checkout.

```bash
umask 077
export W5="$PWD/workshop/05-multi-agent-negotiation"
export W4="$PWD/workshop/04-agentic-5g-with-bedrock-agentcore/assets"
python3 -B "$W5/assets/test_lab.py" -v
export CASES5=$(mktemp -d "$HOME/city5-cases.XXXXXX")
cd "${CASES5:?}"
pwd
```

Expect `OK`. Keep the printed path. Each invocation creates a new case directory. It holds only the files produced by completed steps, plus a final status when the CLI can write one.

### AWS only · Prepare the network on the second pass

Keep the original `W5`, `W4`, and `CASES5` values. Reuse an existing dedicated two-UE setup. If you cleaned it up, rebuild [Workshop 2 through chapter 06](../02-5g-core-on-eks/README.md) and follow [Workshop 4 network setup](../04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md) through **5. Preflight**. Skip the Workshop 4 controller and cloud deployment.

Leave both UE sessions and the API relay running. Paste the Workshop 2 terminal A exports for `KUBECONFIG`, `CHARTS`, `CTX`, `AWS_REGION`, and the AWS profile or role setting into the Workshop 5 controller terminal. Stay in `CASES5` even when the earlier guide refers to its own controller directory.

```bash
cd "${CASES5:?}"
aws sts get-caller-identity
echo "${CTX:?} ${AWS_REGION:?}"
kubectl config current-context
```

Stop if the account or context differs from the dedicated lab. Check that both paths use `ueTun0`, the shared policer recorded drops, and no festival cap remains. If a `kubectl exec -it` session times out, the UE may still be running. Recheck both routes and pings in the network terminal using [Workshop 4 preflight](../04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md#5-preflight). If both work, continue with those UEs. Do not start a duplicate process. Continue to [chapter 04](#04--give-the-agents-the-same-evidence).

## 02 · Separate commitments from preferences

The owner agents prefer higher rates. Each can accept or counter with only the [offers](#05--generate-feasible-offers) that owner authorized. A minimum is a hard limit. A preference can change during negotiation.

| Owner | Preferred | Minimum | Acceptable offers |
| --- | ---: | ---: | --- |
| Ambulance | 6 | 5 | A or C |
| Festival | 6 | 1 | B or C |

Rates are in Mbit/s. The owners each prefer one offer and authorize C as a compromise. These teaching instructions make agreement possible without giving the mediator permission to lower a minimum.

## 03 · Inspect the five roles

Read [the role instructions](assets/agent.py). Predict how each owner will respond when the mediator opens with A. Opening with A and prioritizing an unused counteroffer are mediator preferences. The controller separately enforces each owner's authorized offers.

| Role | Evidence or decision |
| --- | --- |
| RAN | Is the simulated gNB Pod Ready? This check cannot tell us cell load. |
| Core | Did the shared receiver policer drop packets? This observation alone cannot locate a UPF fault. |
| Ambulance and festival | Each independently accepts, rejects or proposes an unused alternative. |
| Mediator | Selects an unused offer after reviewing the counteroffers. |

The runtime constructs a ballot for each vote. The mediator can choose only an unused offer. With one offer left, the mediator has just one choice. Each owner can accept an authorized current offer, counter with an unused authorized offer or reject. Even the last offer needs two independent acceptances.

## 04 · Give the agents the same evidence

Replay loads prepared responses. On the live path, the controller stores a fresh snapshot in DynamoDB. Before each vote, Amazon Bedrock AgentCore Runtime calls the read-only Lambda tool through AgentCore Gateway. It checks the snapshot ID and compares the values with the first read before passing them to the Strands agent for that role. The runtime keeps the verified ID. Each model returns only its vote. If a read fails or the evidence changes, negotiation stops. Only the local controller has Kubernetes access.

**AWS only.** After completing the [chapter 06 replay](#06--follow-a-negotiation) on the first pass, [build, deploy and run the smoke test](assets/AWS.md) once. It uses real agents with fictional measurements. Five roles can make up to 11 agent calls in one Runtime invocation — two domain reviews plus a mediator and two owners in each of three rounds. Keep the Python environment active and continue to chapter 07.

## 05 · Generate feasible offers

The lab allocates 7.2 Mbit/s to application payloads and leaves 0.8 Mbit/s for overhead and variation. This is a planning allowance, not a measured guarantee. Inspect the three points the [local planner](assets/contract.py) considers.

```bash
PYTHONPATH="$W5/assets" python3 -B -c 'from contract import offers; print(offers())'
```

| Offer | Ambulance (Kbit/s) | Festival (Kbit/s) |
| --- | ---: | ---: |
| A | 6,000 | 1,200 |
| B | 5,200 | 2,000 |
| C | 5,600 | 1,600 |

These are sender rates. The worksheet uses A, B and C for a different set of offers. Here all three fit the 7.2 Mbit/s payload budget. Which one is acceptable to both owners?

<details><summary>Show answer</summary>

Only C appears in both authorization lists. An operator with both lists could select C directly. The negotiation shows how separate owners can express their preferences and confirm the same terms. The controller still requires both votes, even if C is the opening offer.

</details>

## 06 · Follow a negotiation

```bash
python3 -B "$W5/assets/lab.py" replay
```

Open `negotiation.json` in the printed case directory. Check that its top-level `snapshot` matches `snapshot.json`, then read the rows in order.

| Round | Offer | Ambulance | Festival |
| --- | --- | --- | --- |
| 1 | A | ACCEPT | COUNTER_B |
| 2 | B | COUNTER_C | ACCEPT |
| 3 | C | ACCEPT | ACCEPT |

**Why can't we stop after round 2?** In this replay, each owner has accepted a different offer. Only round 3 has two votes for the same terms. Compare `agreement.json` with the original requests and the rate table. Its `agreement_id` must match the `snapshot_id` in both `snapshot.json` and `report.json`.

**Can the votes differ on AWS?** In one AgentCore smoke test, round 1 matched the replay. In round 2, both owners answered `COUNTER_C` to B. The festival owner preferred B but was authorized to propose C. The votes alone cannot explain why it did so. Even with matching counteroffers, the mediator still had to propose C in round 3 and obtain two `ACCEPT` votes.

## 07 · Review and run the agreement

The local controller checks the snapshot, domain advice, vote history, rate limits and freshness. It permits at most three rounds. Replay already simulated both streams. For a live run, reserve both UE terminals and receiver ports exclusively for this lab.

**AWS only**

```bash
python3 -B "$W5/assets/lab.py" live --context "${CTX:?}"
```

1. Confirm the context. Type `BASELINE <context>` to measure two simultaneous 6 Mbit/s streams.
2. Compare the new offers and votes with the replay. Check that both owners accepted the same terms. The model can disagree. A failed negotiation sends no second pair.
3. Review both offered rates. To run one 30-second trial, type `APPLY <context> <offer>` using the displayed ID. Press Enter to cancel. A snapshot older than 180 seconds requires a fresh measurement.

Canceling either prompt returns `CANCELLED` (exit code 1). Canceling the baseline leaves `snapshot_id` null. Canceling the trial keeps the baseline and agreement for review. Neither cancellation produces a verification measurement.

Only the two iperf3 sender rates change. No persistent traffic cap is installed. An interrupted test can continue until its 30-second window ends.

## 08 · Verify both receivers

Read `report.json` first. For a completed trial, open `snapshot.json` and `verification.json` from the **same** case. Compare each measured rate with its minimum and both loss percentages with 1%. Jitter is diagnostic. In live cases, inspect `before/` and `after/` for the raw iperf3 reports. The CLI checks both UPF peers, the sender rates, stable topology and a maximum two-second start difference.

The accident replay ends with `AGREED` in the agreement and `SATISFIED` in the report. The fictional receivers measured 5.58 and 1.59 Mbit/s with 0.3% and 0.4% loss. What would you tell the festival operator if the loss were 3%?

<details><summary>Show answer</summary>

At 1.55 Mbit/s and 3% loss, the festival stream meets its rate target and misses its loss limit. Report `UNSATISFIED`. Both owners agreed to the trial, but that vote cannot establish delivery.

</details>

## 09 · Test the limits

These are local replays on either path. Run the loop from `CASES5`. Each run creates a separate directory and uses no cloud resources. Leave any live stack and table unchanged. An exit code of 1 can mean an expected policy outcome or an error. Check the status as well.

```bash
check_replay() {
  local result rc=0
  echo "Case $1"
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

1. Review your case directories under `CASES5`. Keep each case's snapshot, negotiation, agreement, verification, and report together when available. Keep raw logs private. Offline learners can finish here.
2. Wait for any active stream to finish. [Delete this workshop's cloud resources](assets/AWS.md#4-delete-the-stack-and-archives) and verify their absence.
3. In the network terminal follow [Workshop 4 manual cleanup](../04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md#manual-cleanup) up to **Ctrl+C**. Verify that the cap, both receiver routes and both `w4-lab` NAT rules are gone. Leave both UEs running.
4. In **Workshop 2 terminal A**, [remove the camera binding](#remove-the-camera-binding). Check each binding even during a full teardown. If you keep the core, remove this binding before stopping the camera UE.
5. Stop both UEs with **Ctrl+C** or [check detached UEs](#if-a-ue-terminal-disconnected). Resume Workshop 4 cleanup in the network terminal to remove the festival resources, receiver and second test subscriber.
6. If you created the cluster, complete [Workshop 2 cleanup](../02-5g-core-on-eks/09-cleanup/README.md) in its original terminal. Confirm the namespace, cluster, workers, relay, NAT gateway and dedicated stack are gone. For a hosted lab, return the environment as directed by the organizer.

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

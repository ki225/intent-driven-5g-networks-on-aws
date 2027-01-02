[All workshops](../README.md) · Workshop 4 · Advanced · 180 minutes

# Build an agentic 5G control loop with Amazon Bedrock AgentCore

An ambulance and a festival crowd upload video at the same time. Each sends **6 Mbit/s** through a shared **8 Mbit/s** lab limit. During the accident the ambulance needs at least **5 Mbit/s** and the festival stream must keep **1 Mbit/s** or more. Three role agents (service, RAN, and core) propose what to do. Local code decides whether anything may change, makes at most one change, measures again, and undoes a change that did not help.

Everything runs from the command line. There is no frontend.

> [!IMPORTANT]
> The only network change is Linux `tc` traffic shaping in your own lab: the background sender is capped at 1200 Kbit/s. This is not 5G QoS. It does not change 5QI, ARP, subscriber policy, PFCP rules, or radio scheduling, and it cannot guarantee emergency service. Use a private test environment with synthetic data.

## Choose your path

| Path | What you need | What runs |
| --- | --- | --- |
| Offline replay (sections 1–7, about 100 min) | Python 3.10+ | The real controller and local policy with **fictional** measurements and prepared role proposals. No cluster or AWS calls. |
| Live lab (all sections, 180 min) | A [Workshop 2](../02-5g-core-on-eks/README.md) environment, plus the [network](assets/NETWORK.md) and [cloud](assets/CLOUD.md) setup | Two UE uplinks, receiver measurements, and role agents on AWS. |

The estimate covers hands-on time. Allow extra time to create and clean up the Workshop 2 cluster and to wait for AWS resource deletion. Live costs can include EKS, data transfer, model tokens, and AgentCore usage. Check the [AWS Pricing Calculator](https://calculator.aws/) and complete section 12 even if you leave early.

## Schedule

| Section | Outcome | Time |
| --- | --- | ---: |
| 1 | Understand the control loop | 10 min |
| 2 | Run the tests | 10 min |
| 3 | Place the lab in the 5G system | 15 min |
| 4 | Replay an accident | 20 min |
| 5 | Read the decision history | 15 min |
| 6 | Replay the cases that must not change anything | 15 min |
| 7 | Replay recovery and regression | 15 min |
| 8 | Prepare the live network | 30 min |
| 9 | Deploy the role agents | 25 min |
| 10 | Run the live accident | 15 min |
| 11 | Interpret failures | 5 min |
| 12 | Clean up | 5 min |

## 1. Understand the control loop (10 min)

```mermaid
flowchart TD
    O[Observe both receivers for 30 s] --> V{Valid and complete?}
    V -- no --> U[UNKNOWN]
    V -- yes --> P[Service, RAN and core agents propose]
    P --> D{Local policy and agents agree?}
    D -- nothing to do --> N[NO_ACTION]
    D -- no, rounds left --> O
    D -- no, after 3 rounds --> E[ESCALATED]
    D -- yes --> C[Execute one change]
    C --> M[Measure again]
    M -- both targets met --> S[SATISFIED]
    M -- either missed --> R[Roll back: ROLLED_BACK]
    S -- live run --> X[Recovery: release priority, restore, measure]
```

The agents only choose words from a fixed list. They never write commands.

**Who can do what?** On AWS the three specialists share one Runtime IAM role.
The Gateway exposes one read-only tool, `get_snapshot`. The optional
[snapshot exercise](assets/POLICY.md) restricts that read. Only the local
controller can apply or restore the traffic cap in this workflow.

| Role | Allowed proposals |
| --- | --- |
| `service` | `PROTECT`, `RELEASE`, `HOLD` |
| `ran` | `CLEAR`, `HOLD` |
| `core` | `LIMIT_BACKGROUND`, `RESTORE`, `HOLD` |

The controller caps the background stream only when **all** of these are true:

1. The scenario is `accident` and no cap is active.
2. The ambulance receives less than 5 Mbit/s.
3. The festival stream receives more than 1 Mbit/s.
4. `ran_ready` is true and `shared_drops` is greater than 0.
5. The agents answer `PROTECT`, `CLEAR`, and `LIMIT_BACKGROUND`.
6. The measurement is no more than 120 seconds old.

Before a cap, the festival stream must be **above** 1 Mbit/s to leave room for the change. After the cap, **exactly** 1 Mbit/s meets its minimum. Restoring needs `RELEASE` and `RESTORE`. The controller records the RAN vote but does not require `CLEAR` to restore the default state.

**Checkpoint** — All three agents propose a cap, but `shared_drops` is 0. What happens?

<details><summary>Show answer</summary>

Nothing changes. The evidence does not show that the shared limit is the problem.

</details>

## 2. Run the tests (10 min)

From the repository root:

```bash
cd workshop/04-agentic-5g-with-bedrock-agentcore/assets
python3 -B -m unittest discover -v
```

All tests should end with `OK`. They replace the live network and the agents with fakes. On Windows, use `python` instead of `python3`.

Keep this `assets` shell as the controller terminal for the replay and live run. The network and cloud guides use separate shells.

## 3. Place the lab in the 5G system (15 min)

```mermaid
flowchart LR
    A[Ambulance UE] --> G[gNB]
    F[Festival UE] --> G
    G -- N3 --> U[UPF]
    U -- N6 --> L[Shared 8 Mbit/s lab policer] --> DN[DN receivers]
    A -. N1 NAS .- AMF[AMF]
    F -. N1 NAS .- AMF
    AMF -. N2 .- G
    AMF -. N11 .- SMF
    SMF -. N4 .- U
```

N1 is the logical UE–AMF NAS relationship. The simulated gNB carries the signalling over N2. N3 carries user traffic between the gNB and UPF. N4 is the SMF–UPF control interface. Both iperf3 servers and the shared policer live in one Pod on the DN side of N6. The controller caps only the festival UE tunnel, before traffic reaches the gNB.

Trace the permissions separately from the packets. The controller writes the
snapshot and invokes Runtime. Runtime signs the Gateway request. The Gateway
role invokes Lambda, whose role can read the table. The controller uses its
own Kubernetes context for `tc`. A Gateway rule cannot intercept this last step.

Compare the following Release 18 procedures with the [Workshop 3 references](../03-intent-driven-5g-with-bedrock/README.md#3gpp-background-and-accuracy-limits).

- TS 23.501 §4.2.3: the non-roaming reference architecture.
- TS 23.501 §5.7: the QoS model. Compare it with this lab's `tc` cap. The lab uses the existing session QoS Flow and assigns no dedicated one to the ambulance.
- TS 23.502 §4.2.2.2: UE registration.
- TS 23.502 §4.3.2.2: UE-requested PDU session establishment. Both UEs need a session before they can upload.
- [TS 23.503 §6.3.1](https://www.etsi.org/deliver/etsi_ts/123500_123599/123503/18.11.00_60/ts_123503v181100p.pdf#page=127) describes PCC rules. Dynamic PCC rules go from PCF to SMF. This experiment sends no PCC request and changes no QoS Flow. Ambulance and festival are synthetic application labels.

The measurements have limits:

| Field | Meaning |
| --- | --- |
| `ambulance_mbps`, `festival_mbps` | Rates seen by each receiver in overlapping 30-second tests with at most two seconds of start skew |
| `ran_ready` | A readiness check of the simulated RAN, not radio telemetry |
| `shared_drops` | Increase in drops at the lab policer on the DN receiver, not a UPF metric |

## 4. Replay an accident (20 min)

```bash
python3 -B lab.py replay accident
```

The command prints a JSON report, saves it as `report-<id>.json`, and ends with:

```text
Status: SATISFIED. Report: report-<id>.json
```

The fictional evidence is:

| Moment | Ambulance | Festival | Shared drops | Cap |
| --- | ---: | ---: | ---: | --- |
| Before | 3.9 | 3.9 | 1800 | off |
| After | 5.8 | 1.15 | 0 | on |

The replay ends while its simulated cap is still in use, then removes it during cleanup, so the report shows `"limited": false`.

**Exercise** — Check each of the six conditions in section 1 against the `rounds[0]` entry. Which one would fail if the festival stream received 0.9 Mbit/s?

<details><summary>Show answer</summary>

Condition 3 fails. The festival stream is already below its minimum. The local policy blocks a cap even if all three agents recommend one.

</details>

## 5. Read the decision history (15 min)

Run this immediately after section 4. It reads the most recently modified report in this directory. Confirm that the first line shows `replay accident SATISFIED` before interpreting it.

```bash
python3 -c "
import json, glob, os
r = json.load(open(max(glob.glob('report-*.json'), key=os.path.getmtime)))
print(r['mode'], r['scenario'], r['status'])
for e in r['rounds']:
    s = e['snapshot']
    print(s['scenario'], s['round'], s['ambulance_mbps'], e.get('proposals'), e.get('policy'))
for i in r['incidents']:
    print(i['type'], i['detail'])
"
```

In each round entry:

- `snapshot` is what the agents saw.
- `proposals` is what they answered.
- `policy` is the only action the local rules allowed.
- `after` exists only if a change was made. `rollback` exists only if it was undone.

A round with only a `snapshot` means the agent response was rejected or the agent call failed. Look in `incidents`.

The report's `policy` field comes from `lab.py`. A Gateway authorization decision
concerns a tool call. In the optional lab, inspect [Policy metrics and any enabled traces](assets/POLICY.md#inspect-the-evidence).
An allowed read can still lead to a local decision to leave the network alone.

`mode` is `replay` for simulated data and `live` for measured data. Never present a replay report as network evidence.

## 6. Replay the cases that must not change anything (15 min)

Run the examples interactively. The `unknown` case here and `regression` in section 7 deliberately return exit code 1. Check each report before continuing.

```bash
python3 -B lab.py replay normal
python3 -B lab.py replay unknown
```

| Case | Evidence | Expected status | Why |
| --- | --- | --- | --- |
| `normal` | Both streams receive 1.19, no drops | `NO_ACTION` | There is no emergency, so the 5 Mbit/s objective does not apply. |
| `unknown` | The ambulance rate is missing | `UNKNOWN` (exit code 1) | A missing value is not 0 Mbit/s. The controller stops before asking the agents. |

**Exercise** — Why would substituting zero for the missing rate be unsafe?

<details><summary>Show answer</summary>

Zero would count as a measured shortfall and could trigger a cap on another user's stream. The missing sample tells you nothing about delivery. Recover the measurement before deciding.

</details>

**What if an agent cannot read a snapshot?** Open [test_cloud.py](assets/test_cloud.py) and find `test_unavailable_snapshot_never_produces_votes` from section 2. The test simulates a permission error when the host calls Runtime. The host records `INCONCLUSIVE` and issues no votes. To identify the source of a real denial, check the Gateway decision in the [optional exercise](assets/POLICY.md#inspect-the-evidence).

## 7. Replay recovery and regression (15 min)

```bash
python3 -B lab.py replay recovery
python3 -B lab.py replay regression
```

`recovery` starts with the cap already on. The agents answer `RELEASE` and `RESTORE`, the controller removes the cap, and the status is `RESTORED`. The ambulance rate falls from 5.8 to 3.9 afterwards. That is expected because emergency priority has ended.

`regression` is the replay name. Its snapshot uses the `accident` scenario so the controller can apply the same policy. The simulated ambulance receiver then reports 2.1 Mbit/s. The controller records a `REGRESSION` incident, removes the cap, measures again, and reports `ROLLED_BACK` (exit code 1). It does not retry.

Offline-only learners can continue with [section 11](#11-interpret-failures-5-min) and [cleanup](#12-clean-up-5-min).

## 8. Prepare the live network (30 min)

Keep the Workshop 2 terminals open, including the API relay if you use one. Use the same Linux or WSL host for these steps. Open new terminals as each guide requests them.

| Terminal | Purpose |
| --- | --- |
| Workshop 2 A and B | A holds the original environment for cleanup. B runs the ambulance UE. |
| Controller from section 2 | Stay in `assets`. Activate the controller virtual environment in section 9 and use it through section 10. |
| Network | Start at the repository root. Install the receiver, manage the routes, and keep the shell open for cleanup. |
| Festival UE | Run the second UE while both streams are measured. |
| Deployer | In section 9, start at the repository root. Deploy and remove the AWS resources here. |

Follow [the network guide](assets/NETWORK.md) and check these conditions before continuing.

- Both UEs have their own PDU session and reach their receivers.
- The shared 8 Mbit/s policer is in place.
- The background cap is off. This is the default state.

## 9. Deploy the role agents (25 min)

Follow [assets/CLOUD.md](assets/CLOUD.md) to deploy the agents in a separate shell and run a smoke test from the controller terminal in `assets`. The smoke test uses a fictional snapshot and real model calls. Continue after validating the response.

**Optional, 30–45 extra minutes.** After the smoke test, try
[Restrict access to network snapshots](assets/POLICY.md). You can also go
straight to section 10. IAM authenticates the caller in both paths. The
optional Policy Engine additionally checks which snapshot the caller requests.

## 10. Run the live accident (15 min)

Return to the **controller terminal** in `assets` with the [virtual environment](assets/CLOUD.md#connect-the-controller) active. Check that it uses the same Workshop 2 kubeconfig and dedicated context as the network terminal. Stop if they differ.

```bash
kubectl config current-context
echo "${CTX:?Copy the verified context from the network shell}"
```

If both names match the dedicated lab, run the controller.

```bash
python3 -B lab.py run --live --context "$CTX"
```

The command asks you to type `APPLY <context>`. Any other input cancels with nothing sent or changed. After you accept, it runs without further prompts:

1. Measures both uplinks for 30 seconds.
2. Asks the agents and checks their answers against local policy.
3. Caps the background stream if every condition holds, then measures again.
4. Rolls back if either receiver misses its target or the gNB loses readiness.
5. If both targets were met, runs recovery: releases priority, removes the cap, and measures again.

When both receivers meet their targets under the cap and recovery succeeds, expect `"status": "SATISFIED"`, `"recovery": "RESTORED"`, and `"limited": false`. `SATISFIED` describes the measurement taken while the cap was on.

If both targets already pass, expect `NO_ACTION`. If three rounds end without an agreed, permitted change, expect `ESCALATED`. In either case, keep the result and inspect the evidence. The baseline can vary from run to run.

The accident and recovery phases each allow three decision rounds. A recovery disagreement produces a nonzero exit even if the earlier accident trial passed. Use a snapshot ID from the report to [trace one decision](assets/CLOUD.md#trace-one-decision).

### Check what each stream lost

Before cleanup, read the receiver logs in the controller terminal. Match each 30-second summary to the report by timestamp and order. Include the capped intervals as well as the final recovery measurement.

```bash
for stream in ambulance festival; do
  echo "$stream"
  kubectl --context "${CTX:?}" -n free5gc logs deploy/w4-receiver -c "$stream" --timestamps \
    | grep -E 'connected to|receiver'
done
```

One live run on 2026-12-29 UTC in `us-east-1` with regional Amazon Nova Pro returned `SATISFIED`, `RESTORED`, and `limited=false`. Your results will vary.

| Measurement | Festival cap | Ambulance (Mbit/s) | Festival (Mbit/s) | Shared policer drops |
| --- | --- | ---: | ---: | ---: |
| Accident baseline | Off | 4.55 | 3.28 | 13,016 |
| After applying the cap | On | 6.00 | 1.18 | 0 |
| Before releasing the cap | On | 6.00 | 1.18 | 0 |
| After restoration | Off | 3.12 | 4.71 | 13,010 |

Both capped samples met the rate targets. Yet the festival receiver reported **15,055 of 18,747 datagrams lost (80.31%)** in each. The application still offered 6 Mbit/s while the UE limited egress to 1.2 Mbit/s. `shared_drops` counts only drops at the receiver's shared policer. A zero there cannot establish end-to-end delivery. The receiver summary alone cannot locate every loss.

`RESTORED` means the controller removed the cap and obtained a valid measurement. The two streams can share the link differently afterward.

**Review** — Would you accept the festival video at that loss rate? Consider lowering the application's sending rate and adding a packet-loss target before declaring the video usable.

## 11. Interpret failures (5 min)

| Status or incident | Meaning | What to do |
| --- | --- | --- |
| `NO_ACTION` | The objective is already met or there is no emergency. | Check that both senders were active if you expected contention. |
| `ESCALATED` | Three rounds ended without an allowed, agreed change. | Read `DISAGREEMENT`, `NOT_ACTIONABLE`, or `STALE` incidents. |
| `DISAGREEMENT` | At least one role did not support the allowed action. | Compare `proposals` with `snapshot`. Do not loosen the policy to get a pass. |
| `NOT_ACTIONABLE` | At least one target is unmet or readiness is uncertain. A cap is not justified. | Check `ran_ready`, `shared_drops`, and the festival rate. |
| `STALE` | The agents took more than 120 seconds. | Check agent latency in [CLOUD.md](assets/CLOUD.md). |
| `ROLLED_BACK` | The change failed to satisfy both services and was removed. | Investigate the path before another run. |
| `UNKNOWN` | A measurement, agent response, or command failed. | Read the `ERROR` incident. Do not infer any rate. |
| `CLEANUP_FAILED` | The cap may still be active. | Run the restore command in section 12, then verify with [NETWORK.md](assets/NETWORK.md). |

If `recovery` is `ESCALATED` while the status is `SATISFIED`, the agents did not agree to release. Cleanup removed the cap anyway, without a verification measurement.

For a failed read, check the caller's IAM permission to invoke the Gateway,
then the tool listing and actual call. A missing tool can indicate a target or
discovery problem. A listed tool can still be denied for a particular input.
If you enabled Policy, check its decision metrics. A trace, when enabled, can
confirm the outcome of a specific request. A completed read followed by
`NOT_ACTIONABLE` points to the local check in section 1.

## 12. Clean up (5 min)

The five minutes cover hands-on work. Stay until AWS finishes deleting the resources and you have verified removal. Budget additional time for Workshop 2 cleanup.

Offline learners only need to review their local reports. For live runs, the controller attempts to remove the traffic cap after errors and **Ctrl+C**. If the process is killed or loses connectivity, the cap can remain. While the festival UE and shaper still run, remove any remaining cap from the controller terminal. This command is safe to repeat.

```bash
python3 -B lab.py restore --live --context "${CTX:?}"
```

Complete the steps for the resources you created, including any partial deployments.

1. Follow [network cleanup](assets/NETWORK.md#manual-cleanup) to remove the test routes, stop the senders, and remove the shared policer.
2. Follow [cloud cleanup](assets/CLOUD.md#tear-down) to remove the agents and permissions. If you enabled the [snapshot exercise](assets/POLICY.md#clean-up), also verify removal of its engine and policy.
3. Keep or delete your `report-*.json` files. Live reports contain your context name and may contain error details, so review them before sharing.
4. If you no longer need the cluster, complete [Workshop 2 cleanup](../02-5g-core-on-eks/09-cleanup/README.md).

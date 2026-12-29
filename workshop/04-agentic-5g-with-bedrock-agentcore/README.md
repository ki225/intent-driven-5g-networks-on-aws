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

The time estimate excludes creating the Workshop 2 cluster. Live costs can include EKS, data transfer, model tokens, and AgentCore usage. Check the [AWS Pricing Calculator](https://calculator.aws/) and complete section 12 even if you leave early.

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

Restoring needs `RELEASE` and `RESTORE`. It does not wait for the RAN vote because it returns the lab to its default state.

**Checkpoint:** all three agents propose a cap, but `shared_drops` is 0. What happens? (Nothing changes. The evidence does not show that the shared limit is the problem.)

## 2. Run the tests (10 min)

From the repository root:

```bash
cd workshop/04-agentic-5g-with-bedrock-agentcore/assets
python3 -B -m unittest discover -v
```

All tests should end with `OK`. They replace the live network and the agents with fakes. On Windows, use `python` instead of `python3`.

Run the remaining commands from this `assets` directory.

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

Compare the following Release 18 procedures with the [Workshop 3 reference diagram](../03-intent-driven-5g-with-bedrock/README.md#3gpp-background-and-accuracy-limits).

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

**Exercise:** check each of the six conditions in section 1 against the `rounds[0]` entry. Which one would fail if the festival stream received 0.9 Mbit/s?

## 5. Read the decision history (15 min)

Each report keeps the history of one run: a unique `report_id`, start and finish times, one entry per round, and `incidents`.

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

`mode` is `replay` for simulated data and `live` for measured data. Never present a replay report as network evidence.

## 6. Replay the cases that must not change anything (15 min)

```bash
python3 -B lab.py replay normal
python3 -B lab.py replay unknown
```

| Case | Evidence | Expected status | Why |
| --- | --- | --- | --- |
| `normal` | Both streams receive 1.19, no drops | `NO_ACTION` | There is no emergency, so the 5 Mbit/s objective does not apply. |
| `unknown` | The ambulance rate is missing | `UNKNOWN` (exit code 1) | A missing value is not 0 Mbit/s. The controller stops before asking the agents. |

**Exercise:** explain why treating the missing rate as 0 would have capped the festival stream without evidence.

## 7. Replay recovery and regression (15 min)

```bash
python3 -B lab.py replay recovery
python3 -B lab.py replay regression
```

`recovery` starts with the cap already on. The agents answer `RELEASE` and `RESTORE`, the controller removes the cap, and the status is `RESTORED`. The ambulance rate falls from 5.8 to 3.9 afterwards. That is expected because emergency priority has ended.

`regression` applies the cap, then measures 2.1 Mbit/s for the ambulance. The controller records a `REGRESSION` incident, removes the cap, measures again, and reports `ROLLED_BACK` (exit code 1). It does not retry.

Offline-only learners can continue with sections 11 and 12. The nonzero exit codes above are expected. If your shell uses `set -e`, run those examples interactively.

## 8. Prepare the live network (30 min)

Open a separate setup shell at the repository root. Follow [assets/NETWORK.md](assets/NETWORK.md) and keep that shell for cleanup. Finish its checks before continuing:

- Both UEs have their own PDU session and reach their receivers.
- The shared 8 Mbit/s policer is in place.
- The background cap is off. This is the default state.

Note your Kubernetes context name:

```bash
kubectl config current-context
```

## 9. Deploy the role agents (25 min)

Back in the `assets` shell, follow [assets/CLOUD.md](assets/CLOUD.md) to set up the service, RAN, and core agents and their permissions. The controller sends them only the snapshot: an ID, scenario, round, time, cap state, and the four measurements.

## 10. Run the live accident (15 min)

Check that this shell uses the same Workshop 2 kubeconfig and dedicated context as the setup shell. Stop if they differ.

```bash
CTX=$(kubectl config current-context)
echo "$CTX"
python3 -B lab.py run --live --context "${CTX:?}"
```

The command asks you to type `APPLY <context>`. Any other input cancels with nothing sent or changed. After you accept, it runs without further prompts:

1. Measures both uplinks for 30 seconds.
2. Asks the agents and checks their answers against local policy.
3. Caps the background stream if every condition holds, then measures again.
4. Rolls back if either receiver misses its target or the gNB loses readiness.
5. If both targets were met, runs recovery: releases priority, removes the cap, and measures again.

A successful report has `"status": "SATISFIED"`, `"recovery": "RESTORED"`, and `"limited": false`. `SATISFIED` describes the measurement taken while the cap was on. The cap is gone when the command exits.

The accident and recovery phases each allow three decision rounds. A recovery disagreement produces a nonzero exit even if the earlier accident trial passed.

Measured rates vary. Compare your report with the replay, but do not expect the same numbers.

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

## 12. Clean up (5 min)

Offline learners only need to review their local reports. For live runs, cleanup runs automatically after errors and Ctrl+C. It cannot run if the process is killed or the host loses power or connectivity. After a live run, remove any remaining cap. This command is safe to repeat:

```bash
python3 -B lab.py restore --live --context "${CTX:?}"
```

Then:

1. Follow the cleanup steps in [NETWORK.md](assets/NETWORK.md) to stop the senders and remove the shared policer.
2. Follow the cleanup steps in [CLOUD.md](assets/CLOUD.md) to remove the agents and permissions.
3. Keep or delete your `report-*.json` files. Live reports contain your context name and may contain error details, so review them before sharing.
4. If you no longer need the cluster, complete [Workshop 2 cleanup](../02-5g-core-on-eks/09-cleanup/README.md).

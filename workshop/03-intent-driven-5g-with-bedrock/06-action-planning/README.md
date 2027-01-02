[Workshop 3 home](../README.md) · 06 · 10 min

# Generate and validate an action plan

Convert the gap into a bounded action the operator can inspect. The lab permits one temporary change to the simulated camera's sending profile. The existing 5G core, subscriber, session, and receiver stay in place.

## 1. Generate the plan

```bash
lab plan
```

In live mode the second Converse call for this case receives the proposed load and four true-or-false values. The CLI checks whether the receiver met the throughput and RTT targets (`throughput_met`, `rtt_met`), whether the load is at or below the cap (`within_cap`), and whether it exceeds the baseline load (`increases_load`).

The model applies the supplied decision table and echoes the proposed load. The CLI withholds the expected decision, Pod addresses, and credentials. A temperature of zero reduces sampling variation, but the answer can still be wrong. Replay uses the local policy to produce the candidate.

Inspect `proposal.json` first. For the accident replay, expect the following proposal.

```json
{"action": "TEST", "proposed_kbps": 6000}
```

The local planner independently calculates the only permitted action. A mismatch, unexpected field, or modified rate stops planning. For example, the accident proposal of 6,000 Kbit/s **equals** the cap. If the baseline fell short at 1,200 Kbit/s and RTT is within policy, the correct action is `TEST`. A model that proposes `ESCALATE` here leaves no `plan.json`.

<details><summary>If the proposal fails validation</summary>

Keep the failed case for diagnosis. Inspect `proposal-response.json` for the original live response if available. To retry the accident case, run `new_case accident --live` in the same shell and reuse the original table. For replay, run `new_case accident`. Restart at [chapter 02](../02-network-observability/README.md). Never change an escalation into an approval by editing a file.

</details>

In `plan.json` find `case_id`, `mode`, `action`, `reason`, `proposed_kbps`, `cap_kbps`, and `duration_s`. Review the embedded baseline and intent. The local planner evaluates the following rules in order.

| Condition | Action | Operator response |
| --- | --- | --- |
| Both objectives already pass | `KEEP` | Continue to chapter 08 and verify within two hours of baseline collection |
| Proposed load exceeds 6,000 Kbit/s | `ESCALATE` | Record the limit and continue to chapter 08 |
| RTT exceeds policy or the same load already fell short | `ESCALATE` | Investigate the path before another test |
| A higher, permitted load can test the unmet rate | `TEST` | Review the proposal in chapter 07 |

Only `TEST` has a nonzero duration. A requested rate in an escalated plan describes a proposal that the executor will refuse.

"The same load" means the load the baseline sender offered, not the rate the receiver got. The planner does not examine loss, so review the baseline loss yourself before you approve a test. [Chapter 09](../09-smart-city-scenarios/README.md) shows a case where the sender already offered the full 6,000 Kbit/s.

## 2. Review the accident plan

For the replay, compare the 5,000 Kbit/s requirement with the 6,000 Kbit/s proposal. The extra 1,000 Kbit/s provides room to observe a shortfall. The test offers approximately **22.5 MB** of UDP payload over 30 seconds, before protocol overhead.

Before you proceed, check the following.

- The request and case refer to the same synthetic incident.
- In `plan.json`, the `destination` is the Workshop 2 control center and `interface` is `ueTun0`. Replay shows the planned path only. In live mode, compare the target with your chapter 02 observations.
- The proposal contains only the action and offered load. Replay generates these locally. A live model supplies no command, device name, cluster, or address.
- The test is acceptable on the dedicated lab. It does not reserve a guaranteed bit rate or assign a 5QI.

## 3. Check plan integrity

The CLI rebuilds the plan from the validated intent, observation, and catalog before execution. An edited `plan.json` fails the comparison. This is a teaching safeguard for a trusted lab operator. Keep the programs, policy, and working directory private. A production approval system would need independent identities and protected decision records.

**Checkpoint** — State the proposed action, maximum rate, duration, and the exact reason you would approve or reject it. If the action is `KEEP` or `ESCALATE`, [go to verification](../08-intent-verification/README.md).

[← Previous](../05-network-state-analysis/README.md) · [Next · Execute network actions →](../07-intent-execution/README.md)

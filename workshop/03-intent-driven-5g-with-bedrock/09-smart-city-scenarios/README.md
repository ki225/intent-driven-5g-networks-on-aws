[Workshop 3 home](../README.md) · 09 · 15 min

# Explore smart city scenarios

Run the same decision process for a stadium festival, a riverside rescue, and a contended downtown uplink. The scenario changes the service requirement and local policy. All cases use one simulated device. These scenarios do not move the UE to another physical site.

## 1. Preserve the accident report

```bash
ACCIDENT_DIR=$PWD
```

## 2. Compare three more cases in offline replay

The following function deliberately initializes **offline** cases, even if you completed the AWS path. No additional resources or traffic are required.

```bash
replay_case() {
  new_case "$1" && lab observe && lab translate && lab analyze && lab plan && lab verify
}
replay_case festival
replay_case rescue
replay_case contention
```

For each case, compare the action in the printed plan with the status in the report. All three scenarios finish without executing a second test.

| Scenario | Receiver target | Policy RTT | Proposed load | Expected replay decision |
| --- | ---: | ---: | ---: | --- |
| Downtown accident | 5 Mbit/s | 30 ms | 6 Mbit/s | `TEST`, then `SATISFIED` if approved |
| Stadium festival | 1 Mbit/s | 60 ms | 1.2 Mbit/s | `KEEP`, baseline passes |
| Riverside rescue | 8 Mbit/s | 20 ms | 9.6 Mbit/s | `ESCALATE`, exceeds the 6 Mbit/s cap |
| Downtown contention (offline only) | 5 Mbit/s | 30 ms | 6 Mbit/s, already offered in the baseline | `ESCALATE`, the same load already fell short |

For the rescue, the CLI displays the **6.81 Mbit/s** shortfall with limited precision. The saved `gap.json` and policy checks use the original calculation.

In the contention replay the sender offered 6 Mbit/s, but the receiver got only **2.8 Mbit/s**, a 2.2 Mbit/s shortfall. Pre-test mean RTT was 12 ms. Offering the same load again is not a new experiment, so `lab execute` refuses this plan.

The case name describes the story, not a diagnosis. These fictional numbers do not prove contention. A radio, gNB, N3, UPF, N6, receiver, or sender problem could produce the same result. An investigator needs more evidence, such as measurements at several points on the path. The CLI refuses `--live` for this case because the lab cannot reproduce the condition.

Why does the rescue report contain no second measurement?

<details><summary>Show answer</summary>

The proposed profile exceeds local policy. The operator needs a separate capacity review. Sending at the cap would still offer less than the required 8 Mbit/s. Recording that as a failed network test would be misleading.

</details>

## 3. Practice rejection

```bash
new_case accident
lab observe
lab translate
lab analyze
lab plan
lab execute
```

Press **Enter** at the approval prompt. Then inspect the result.

```bash
lab verify
test ! -e after.json && echo "No second measurement"
cat "$ACCIDENT_DIR/report.json"
```

Expect `REJECTED` for the new case. Compare its case ID and evidence with the original accident report printed last. The new decision leaves the original report unchanged.

## 4. Optional live comparison

This step is outside the 120-minute estimate. To use real measurements, run `new_case festival --live` or `new_case rescue --live` in the original lab shell. Repeat chapters 02–08. The CloudWatch query reads the current scenario automatically. Both translation and planning invoke the model. Read the actual plan before deciding whether to execute. These calls can incur charges. Never raise the cap to force the rescue case through.

An `INCONCLUSIVE` result means the approved test lacks valid evidence. Recover the measurement path and collect a fresh sample before deciding whether the service met its target. An `UNSATISFIED` result means a valid measurement missed a threshold.

**Checkpoint** — Explain why a passing baseline, an operator rejection, a policy escalation, and an unsuccessful measurement require different follow-up actions. A future closed-loop controller would need a new observation and a policy for subsequent decisions.

[← Previous](../08-intent-verification/README.md) · [Next · Clean up resources →](../10-cleanup/README.md)

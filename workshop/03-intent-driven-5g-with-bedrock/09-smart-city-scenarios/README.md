[Workshop 3 home](../README.md) · 09 · 20 min

# Explore smart city scenarios

Run the same decision process for a stadium festival and a riverside rescue. The scenario changes the service requirement and local policy. All cases use one simulated device. These scenarios do not move the UE to another physical site.

## 1. Preserve the accident report

```bash
ACCIDENT_DIR=$PWD
cat "$ACCIDENT_DIR/report.json"
```

## 2. Compare two more cases in offline replay

The following function deliberately initializes **offline** cases, even if you completed the AWS path. No additional resources or traffic are required.

```bash
replay_case() {
  new_case "$1" && lab observe && lab translate && lab analyze && lab plan && lab verify
}
replay_case festival
FESTIVAL_DIR=$PWD
replay_case rescue
RESCUE_DIR=$PWD
```

Compare each `report.json` with its `plan.json`. Both scenarios finish without executing a second test.

| Scenario | Receiver target | Policy RTT | Proposed load | Expected replay decision |
| --- | ---: | ---: | ---: | --- |
| Downtown accident | 5 Mbit/s | 30 ms | 6 Mbit/s | `TEST`, then `SATISFIED` if approved |
| Stadium festival | 1 Mbit/s | 60 ms | 1.2 Mbit/s | `KEEP`, baseline passes |
| Riverside rescue | 8 Mbit/s | 20 ms | 9.6 Mbit/s | `ESCALATE`, exceeds the 6 Mbit/s cap |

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
cat report.json
```

Expect `REJECTED`. The original accident report in `$ACCIDENT_DIR` remains unchanged.

## 4. Optional live comparison

To use real measurements, run `new_case festival --live` or `new_case rescue --live` in the original lab shell. Repeat chapters 02–08, adjusting the CloudWatch scenario dimension. Both translation and planning invoke the model. Read the actual plan before deciding whether to execute. These calls can incur charges. Never raise the cap to force the rescue case through.

**Checkpoint** — Explain why a passing baseline, an operator rejection, a policy escalation, and an unsuccessful measurement require different follow-up actions. A future closed-loop controller would need a new observation and a policy for subsequent decisions.

[← Previous](../08-intent-verification/README.md) · [Next · Clean up resources →](../10-cleanup/README.md)

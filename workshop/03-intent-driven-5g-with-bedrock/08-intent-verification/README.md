[Workshop 3 home](../README.md) · 08 · 10 min

# Verify intent fulfillment

The operator has made a decision. Use evidence from the corresponding case to tell the dispatcher what happened. Wait until any measurement command finishes before creating the final report.

## 1. Verify the outcome

```bash
lab verify
cat report.json
```

For `KEEP`, verify within two hours of baseline collection. If the baseline expires, start a new case. You can still archive a report that you verified on time. Use the first matching outcome below.

| Evidence | Status |
| --- | --- |
| Planner escalated instead of testing | `ESCALATED` |
| Operator declined the proposal | `REJECTED` |
| Approved test has no valid result | `INCONCLUSIVE` |
| Valid baseline selected by `KEEP`, or an approved result meets both targets | `SATISFIED` |
| A complete approved result misses either target | `UNSATISFIED` |

In the approved accident replay, the sender increases the offered load from **1.2 to 6 Mbit/s**. The receiver reports **1.19 and 5.72 Mbit/s** respectively. Mean RTT is **12 and 17 ms**, measured before each stream. Latency under load remains unknown.

The second run is `SATISFIED` because it meets both objectives. Tell the dispatcher about the **4.7% packet loss** too. The exercise has no loss threshold, and a passing throughput test cannot establish video quality. Testing a higher offered load also cannot prove that network capacity increased.

Compare `case_id`, `source`, `phase`, `offered_kbps` and `peer` with the case, plan and topology. The test sample must be dated at or after approval. A missing, incomplete or mismatched result after approval produces `INCONCLUSIVE` with `null` evidence. Inspect the original files and start a fresh case to retry. An invalid baseline or approval stops verification.

## 2. Check live evidence (AWS only)

For a completed test, inspect `after-iperf.json` and `after-ping.txt`. Confirm that `end.sum_received.bits_per_second` divided by 1,000,000 matches the report. Check the peer in `server_output_text` against the UPF Pod IP in `topology.json`. An unexpected path or missing evidence merits investigation. For `KEEP` use the baseline files.

Run the following commands only when `report.json` shows `TEST` with `SATISFIED` or `UNSATISFIED`. For every other outcome, skip to step 3. The CLI checks the evidence again before publishing or archiving.

```bash
lab publish after
receiver_metrics after
```

The [chapter 02 query](../02-network-observability/README.md#3-publish-the-observation-aws-only) selects the current scenario. If no data points appear, wait and retry only `receiver_metrics after`. Do not publish a fabricated zero for a missing result.

## 3. Save and retrieve the decision (AWS only)

The archive stores the intent, action, status, and compact measurements. It excludes the raw prompt, peer address, and topology. The [conditional write](https://docs.aws.amazon.com/cli/latest/reference/dynamodb/put-item.html) prevents a second archive from overwriting this case.

```bash
lab archive
CASE_ID=$(python3 -c 'import json; print(json.load(open("case.json"))["id"])')
aws dynamodb get-item --region "$AWS_REGION" --table-name "$TABLE_NAME" \
  --consistent-read --key "CaseId={S=$CASE_ID}" --query Item.Report.S --output text
```

Compare the returned ID and verdict with `report.json`. If a write timed out, look up the record before attempting another write. Keep local results even if publishing or archiving fails.

## 4. Brief the dispatcher

Write a sentence that includes the required rate, measured rate, RTT, and observation window. For an escalation, name the policy limit instead. Record whether the evidence is simulated or measured.

**Checkpoint** — Your verdict is traceable to one case, one plan, and the correct receiver sample or a documented reason why no sample exists.

[← Previous](../07-intent-execution/README.md) · [Next · Explore smart city scenarios →](../09-smart-city-scenarios/README.md)

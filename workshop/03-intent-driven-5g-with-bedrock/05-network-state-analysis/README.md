[Workshop 3 home](../README.md) · 05 · 15 min

# Analyze the current network state

Compare what the dispatcher asked for with what the receiver measured. The question is whether the evidence already satisfies the intent.

## 1. Calculate the shortfall

```bash
cat baseline.json
cat intent.json
lab analyze
cat gap.json
```

The CLI calculates each difference independently. It clips negative gaps to zero.

| Calculation | Accident replay |
| --- | --- |
| Uplink shortfall | max(0, 5.00 − 1.19) = **3.81 Mbit/s** |
| RTT excess | max(0, 12 − 30) = **0 ms** |
| Both objectives satisfied | `false` |

An RTT excess of zero means the measured RTT is within policy. It does not mean packets travel instantaneously. The shortfall measures the difference between a request and a sample. It cannot reveal how much capacity remains in the network.

## 2. Check the measurement context

```bash
cat topology.json
```

In the live case, identify the gNB and UPF nodes, the receiver Pod UID, and the UE tunnel address. Compare these with the node and CPU observations from chapter 02. High CPU may suggest a follow-up test. One sample cannot establish a bottleneck. The local calculation uses the case's receiver report so another team's CloudWatch samples cannot affect your decision.

## 3. Predict the next action

What would you do if the receiver already delivered 5.1 Mbit/s and the mean RTT was 42 ms?

<details><summary>Show answer</summary>

The throughput requirement passes. The RTT exceeds policy by 12 ms. A faster sender cannot resolve that evidence gap. Escalate for investigation before testing a higher rate.

</details>

**Checkpoint** — Identify the failing objective and explain why the 1.2 Mbit/s baseline cannot test a 5 Mbit/s service target.

[← Previous](../04-intent-translation/README.md) · [Next · Generate and validate an action plan →](../06-action-planning/README.md)

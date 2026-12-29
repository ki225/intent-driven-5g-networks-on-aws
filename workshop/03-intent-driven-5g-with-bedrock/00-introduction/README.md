[Workshop 3 home](../README.md) · 00 · 10 min

# Introduction to intent-based networking

A dispatcher reports an accident downtown. Video from one ambulance must reach the control center at **5 Mbit/s or more**. Your team also has a local policy for emergency video. The mean round-trip time (RTT) must stay at or below **30 ms**.

In this lab, an **intent** describes the outcome the operator wants. You will decide whether the current measurement answers the question and what evidence would justify a different decision.

## 1. Trace the request

```mermaid
flowchart TD
  Operator["Operator request"] --> Model["Amazon Bedrock Converse"]
  Model --> Check["Validate fields and apply local policy"]
  Baseline["Baseline measurement"] --> Compare["Compare requirements and measurements"]
  Check --> Compare
  Compare --> Proposal["Bedrock action proposal"]
  Proposal --> Plan{"Local policy check"}
  Plan -->|KEEP or ESCALATE| Report["Case report"]
  Plan -->|TEST| Review{"Operator approves?"}
  Review -->|No| Report
  Review -->|Yes| UE["free-ran-ue on Amazon EKS"]
  UE --> gNB["gNB"] --> UPF["free5GC UPF"] --> RX["Control center"]
  RX --> Verify["Check receiver rate and RTT"]
  Verify --> Report
  Verify -. metrics .-> CW["Amazon CloudWatch"]
  Report -. archive .-> DB["Amazon DynamoDB"]
```

The model extracts fields from the request and proposes an action from the measured gaps. A local Python program independently computes the permitted action and checks the proposal. The model receives no cluster access. You approve a specific test in the terminal. Once you have a report, the process ends. Continuous monitoring, automatic retries, and rollback are outside this workshop.

The traffic path is UE → gNB → N3 → UPF → N6 → Data Network. The UE can use it because it has registered and then established a PDU Session, which are separate procedures. The workshop home lists the [3GPP references and accuracy limits](../README.md#3gpp-background-and-accuracy-limits).

## 2. Decide what the baseline means

[Workshop 2](../../02-5g-core-on-eks/06-city-traffic/README.md) sends 1.2 Mbit/s from a simulated camera. Suppose the control center receives 1.19 Mbit/s. Can you conclude that the UPF cannot deliver 5 Mbit/s?

<details><summary>Show answer</summary>

No. The sender offered only 1.2 Mbit/s. A higher-rate test can reveal whether the existing path meets the new requirement. Even a passing result applies only to this UE, route, load, and observation window.

</details>

## 3. Define success

You will produce a request, a validated intent, a baseline, a gap calculation, an operator decision when needed, and a report. An honest result can be `UNSATISFIED` or `INCONCLUSIVE`. The lab succeeds when the evidence supports your decision.

**Checkpoint** — Explain which requirement came from the dispatcher, which came from policy, and who can authorize a test.

[Next · Prepare the workshop environment →](../01-environment-setup/README.md)

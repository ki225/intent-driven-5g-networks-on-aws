[Use cases](../README.md) · 02 · [Next · Mass event optimization](../03-mass-event-optimization/README.md)

# Evaluate an emergency video request with on-demand slicing

An accident changes demand on a downtown cell. A dispatcher needs an ambulance video uplink of at least **5 Mbit/s**. The control center last received **1.19 Mbit/s**. Before you ask for more network resources, find out how much traffic the ambulance sent.

## Industry references

[AWS and Nokia](https://aws.amazon.com/blogs/industries/intent-based-nokia-network-slicing-powered-by-amazon-bedrock-enabling-intelligent-adaptive-5g-slicing/) describe how to use external events to set slice objectives. [Nokia's announcement with du and Orange](https://www.nokia.com/newsroom/nokia-and-aws-showcase-industry-first-agentic-ai-powered-network-slicing-with-du-and-orange/) describes live-network trials and lists emergency response as an application. The ambulance rates in this guide belong to the workshop scenario.

## Demonstrated capabilities

In the AWS and Nokia design, two agents on Amazon Bedrock AgentCore exchange information through the Agent-to-Agent (A2A) protocol.

```mermaid
flowchart TD
    E["Incident and location data"] --> A["External events agent"]
    A -->|Slice intent| B["Slicing policy agent"]
    H["Radio counters and historical settings"] --> B
    B -->|Proposed radio parameters| S["Nokia MantaRay SMO"]
    S -->|Apply policy| R["Selected base stations"]
    R -->|Performance counters| S
```

The events agent identifies where demand has changed. The policy agent uses network context to estimate radio settings. Nokia's service management and orchestration platform (SMO) applies the configuration. This handoff illustrates agent collaboration. The two agents have different tasks and share an objective.

## Mapping to this project

[Workshop 3](../../workshop/03-intent-driven-5g-with-bedrock/06-action-planning/README.md) starts with a dispatcher request. On AWS, Amazon Bedrock proposes a test and the operator approves it for one simulated device on Amazon EKS. The CLI changes the traffic offered by the sender. The lab uses an existing session and leaves radio and slice policies unchanged.

## Offline exercise

Run this block from the repository root in an interactive Bash terminal. Check that the plan says `offline` and `TEST`. At the prompt, type `APPROVE` followed by a space and the displayed case ID to replay the second sample. Pressing Enter alone produces `REJECTED`.

```bash
(
  set -e
  lab_path="$PWD/workshop/03-intent-driven-5g-with-bedrock/assets/lab.py"
  workdir=$(mktemp -d)
  cd "$workdir"
  pwd
  lab() { python3 -B "$lab_path" "$@"; }
  lab init accident
  lab observe
  lab translate
  lab analyze
  lab plan
  lab execute
  lab verify
)
```

Compare the two samples for the approved case. The local policy allows a mean round-trip time (RTT) of up to 30 ms.

| Sample | Offered load | Receiver rate | Mean RTT before traffic |
| --- | ---: | ---: | ---: |
| Baseline | 1.2 Mbit/s | 1.19 Mbit/s | 12 ms |
| Approved test | 6 Mbit/s | 5.72 Mbit/s | 17 ms |

**What can you tell the dispatcher when the report says `SATISFIED`?**

<details><summary>Show answer</summary>

The second sample met both thresholds. The first sender offered too little traffic to test the 5 Mbit/s requirement. You have no evidence that network capacity increased. Include the second sample's 4.7% packet loss in your report. Video quality and latency under load remain open questions.

See [Verify intent fulfillment](../../workshop/03-intent-driven-5g-with-bedrock/08-intent-verification/README.md) for the receiver fields to check on a live run.

</details>

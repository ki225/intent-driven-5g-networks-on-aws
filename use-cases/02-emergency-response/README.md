[Use cases](../README.md) · 02 · [Next · Mass event optimization](../03-mass-event-optimization/README.md)

# Evaluate an emergency video request with on-demand slicing

An accident changes demand on a downtown cell. A dispatcher needs an ambulance video uplink of at least **5 Mbit/s**. The control center last received **1.19 Mbit/s**. Before you ask for more network resources, find out how much traffic the ambulance sent.

## Industry references

[Nokia's announcement with du and Orange](https://www.nokia.com/newsroom/nokia-and-aws-showcase-industry-first-agentic-ai-powered-network-slicing-with-du-and-orange/) describes a live-network pilot and identifies emergency response as a potential use for on-demand slicing. The ambulance scenario and rates in this guide come from the workshop.

## How the AWS and Nokia design uses incident data

The [AWS walkthrough](https://aws.amazon.com/blogs/industries/intent-based-nokia-network-slicing-powered-by-amazon-bedrock-enabling-intelligent-adaptive-5g-slicing/) describes two agents on Amazon Bedrock AgentCore. In the section *Agent Coordination and Orchestration*, the external events agent sets slice objectives and sends them to the slicing policy agent over the Agent-to-Agent (A2A) protocol.

The diagram focuses on the three inputs to parameter estimation and the path from a proposal to the base stations.

```mermaid
flowchart TD
    E["Incident and location data"] --> A["External events agent"]
    A -->|Slice intent and context via A2A| B["Slicing policy agent"]
    H["Historical radio parameters"] --> B
    B -->|Proposed radio parameters| S["Nokia MantaRay SMO"]
    S -->|Apply policy| R["Selected base stations"]
```

The slicing policy agent combines intent targets, historical radio parameters, and external context to estimate new settings. Nokia's service management and orchestration platform (SMO) applies the configuration to selected base stations. Step 4 of the walkthrough also describes the monitoring path, where the AI Intent rApp retrieves aggregated counters from the SMO.

## Mapping to this project

[Workshop 3](../../workshop/03-intent-driven-5g-with-bedrock/06-action-planning/README.md) starts with a dispatcher request. On the live path, a model on Amazon Bedrock extracts the requested service and target. The local test profile sets the sender rate. In a second call, the model proposes an action and returns the supplied rate unchanged.

The [local planner](../../workshop/03-intent-driven-5g-with-bedrock/assets/lab.py) rejects the response if the action differs from its own decision or the rate differs from the profile. For a valid `TEST` plan, the operator can authorize one run on a simulated device on Amazon EKS.

The CLI changes the offered traffic on an existing session. This exercise uses no A2A exchange and leaves radio and slice policies unchanged.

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

[Use cases](../README.md) · 04 · [Next · SLA negotiation](../05-sla-negotiation/README.md)

# Resolve conflicting intents in an autonomous network

An energy optimization agent proposes reducing radio power overnight. A service assurance agent needs to preserve coverage for an enterprise customer. Each proposal makes sense on its own. Where should the operator check their combined effect?

## Industry reference

[TM Forum's account of the Conflict Management in Intent-Based Networks Phase II Catalyst](https://inform.tmforum.org/research-and-analysis/proofs-of-concept/autonomy-breaks-without-coordination) describes a proof of concept shown at DTW Ignite in 2026. It uses energy savings and service quality to illustrate competing objectives.

## How the proof of concept handles a conflict

A conflict manager sits between agents and the systems that execute their actions. It checks proposals against existing commitments, available resources, and operator policy. For example, a proposal that risks coverage could apply to fewer cells or move to a quieter period. Structured feedback lets an agent revise and resubmit a rejected proposal.

## Mapping to this project

[Workshop 4](../../workshop/04-agentic-5g-with-bedrock-agentcore/README.md) checks a proposed change against two uplink commitments. During an accident, the ambulance must receive at least **5 Mbit/s** and the festival stream must retain at least **1 Mbit/s**.

In the [live lab](../../workshop/04-agentic-5g-with-bedrock-agentcore/assets/CLOUD.md), the service, RAN, and core roles share one Amazon Bedrock AgentCore Runtime. They read a measurement snapshot through an AgentCore Gateway tool using the Model Context Protocol (MCP). The local controller calls the runtime through the AWS SDK using the runtime's HTTP protocol. It checks the proposals and decides whether to apply a 1.2 Mbit/s cap to the festival device's Linux tunnel.

During an accident with no cap in place, the controller checks three conditions before acting.

1. The ambulance receives less than 5 Mbit/s. The festival receives **more than** 1 Mbit/s, leaving room to reduce its rate.
2. The simulated base station (gNB) is ready and the shared receiver policer recorded drops.
3. All three roles support the action and the measurement is at most 120 seconds old.

After the change, exactly 1 Mbit/s satisfies the festival minimum. The controller cannot rewrite proposals, change radio power, or assign a new 5G quality of service flow.

```mermaid
flowchart TD
    A["Measure both uplinks and collect proposals"] --> B{"All checks pass?"}
    B -->|No| C["Leave traffic unchanged"]
    B -->|Yes| E["Limit festival traffic and measure again"]
    E --> F{"Targets met and gNB ready?"}
    F -->|Yes| G["Record success for the capped interval"]
    F -->|No| H["Remove the cap and measure again"]
```

## Offline exercise

Run the regression case from the repository root. Expect exit code **1** and `ROLLED_BACK`. The controller deliberately signals that the intervention failed. Run this example interactively with shell exit-on-error disabled.

```bash
(
  set -e
  lab_path="$PWD/workshop/04-agentic-5g-with-bedrock-agentcore/assets/lab.py"
  workdir=$(mktemp -d)
  cd "$workdir"
  pwd
  python3 -B "$lab_path" replay regression
)
```

Find `rounds[0]` in the printed report. The three proposals are `PROTECT`, `CLEAR`, and `LIMIT_BACKGROUND`. Follow what happened after the controller accepted them.

| Evidence | Ambulance (Mbit/s) | Festival (Mbit/s) | Drops at shared policer |
| --- | ---: | ---: | ---: |
| `snapshot` | 3.9 | 3.9 | 1,800 |
| `after` | 2.1 | 1.15 | 900 |
| `rollback` | 3.9 | 3.9 | 1,800 |

**The drop count fell by half. Why did the controller undo the change?**

<details><summary>Show answer</summary>

The ambulance received only 2.1 Mbit/s, below both the target and its starting rate. The drop counter covers one Linux policer at the receiver. It cannot establish end-to-end delivery. The controller records a `REGRESSION` incident and removes the cap. The last sample confirms the original rates returned. The emergency objective is still unmet.

</details>

For a live run, compare [the agent decision record](../../workshop/04-agentic-5g-with-bedrock-agentcore/assets/CLOUD.md#trace-one-decision) with the local report. An accepted agent response confirms that the message passed validation. Check `after` and `rollback` to see what the network actually did.

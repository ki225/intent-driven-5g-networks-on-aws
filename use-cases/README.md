[Project home](../README.md) · [Workshop guide](../workshop/README.md)

# Use cases for intent-driven 5G networks

A city needs to carry video from an ambulance and a stadium over the same network. Who sets the minimum rates? Who can change them? How do you know a change helped?

Choose a decision to investigate. Each guide pairs a published industry or research example with a smaller exercise you can run locally.

| Use case | Decision | Published example | Offline exercise |
| --- | --- | --- | --- |
| [01 · Private 5G provisioning](01-private-5g-provisioning/README.md) | Can you accept a request that exceeds a local limit? | Telenor and Nokia private 5G testbed | Workshop 3 · `rescue` |
| [02 · Emergency response](02-emergency-response/README.md) | Does the ambulance need a higher test load? | AWS and Nokia on-demand slicing | Workshop 3 · `accident` |
| [03 · Mass event optimization](03-mass-event-optimization/README.md) | Does a scheduled event justify changing a working service? | AWS and Nokia event planning | Workshop 3 · `festival` |
| [04 · Intent conflict resolution](04-intent-conflict-resolution/README.md) | When should the controller undo a change? | TM Forum Catalyst proof of concept | Workshop 4 · `regression` |
| [05 · Multi-agent SLA negotiation](05-sla-negotiation/README.md) | Which offer can both service owners accept? | AGORAN research testbed | Workshop 4 · `accident` and an offer comparison |

## Run an exercise

Start in the repository root with Bash, `mktemp`, and Python 3.10 or later. If your Python command is `python`, substitute it for `python3`. Each example saves its report in a new temporary directory and prints the path. You can run the cases in any order. No AWS account, model access, or cluster is required.

The examples run the workshop policy code with fictional measurements and prepared model responses. Use the reports to check decisions. For network measurements, follow the live setup in [Workshop 3](../workshop/03-intent-driven-5g-with-bedrock/README.md) or [Workshop 4](../workshop/04-agentic-5g-with-bedrock-agentcore/README.md). Live resources and model calls can incur charges.

## Read the evidence

Cases 02 and 03 show two applications of the same AWS and Nokia solution. Throughout these guides, the replay values and worksheet numbers belong to the exercises. The linked sources describe the mechanisms behind each example.

| Mechanism | What to look for |
| --- | --- |
| Intent translation | A request becomes measurable objectives. Identify which values the customer supplied and which came from policy. |
| Agent collaboration | One agent supplies context or a proposal that another agent uses. |
| Conflict resolution | A controller checks a proposed change against existing commitments and can block or reverse it. |
| Negotiation | Parties evaluate alternatives and agree on acceptable terms. A policy veto alone leaves the original request unresolved. |

For a side-by-side comparison, run cases 04 and 05. Both start with the same measurements and agent proposals. Only the measurements **after** the change tell you whether both services met their targets.

[Use cases](../README.md) · 05 · [Previous · Intent conflict resolution](../04-intent-conflict-resolution/README.md)

# Negotiate service levels across network slices

Two service owners share a radio access network (RAN). Both want more capacity during the same time window. A service-level agreement (SLA) sets the minimum each owner will accept. How can the owners choose a feasible allocation when their preferred rates exceed the available capacity?

## Research reference

Chatzistefanidis et al. describe [AGORAN, an agentic open marketplace for 6G RAN automation](https://www.sciencedirect.com/science/article/pii/S138912862500893X) in *Computer Networks*. They evaluated the design on a private **5G testbed** using OpenAirInterface and FlexRIC with channel traces from a vehicle mobility scenario. The [authors' preprint](https://arxiv.org/pdf/2508.09159) describes the scale of the experiment in section 8. One site served three slices and three user devices. Performance across multiple sites remains an open question.

## How the brokers reach an agreement

A multi-objective optimizer generates a set of feasible, Pareto-efficient offers. Improving one objective would come at the expense of another. Each stakeholder's broker selects a preferred offer and explains its choice. A mediator agent at the Service and Resource Broker (SRB) recommends a compromise. The SRB translates the agreement into radio policies once all parties accept the same offer.

This simplified exchange follows Table 3 of the preprint. It shows two stakeholders and omits the trust checks so you can focus on the negotiation.

```mermaid
flowchart TD
    O["Feasible offers"] --> A["Broker for service A"]
    O --> B["Broker for service B"]
    A -->|Preferred offer| M["SRB mediator agent"]
    B -->|Preferred offer| M
    M -->|Recommendation| C{"All parties accept?"}
    C -->|No| N["Continue negotiation"]
    C -->|Yes| D["Send policies to RAN controllers"]
```

**How many rounds does it take?** Some models reached agreement in one negotiation round in this small testbed. Table 6 counts the initial expression of intent as a separate round and shows that other models needed more exchanges.

## Mapping to this project

[Workshop 4](../../workshop/04-agentic-5g-with-bedrock-agentcore/README.md) uses Amazon Bedrock AgentCore for three advisory roles on the live path. The local controller checks fixed conditions against a snapshot. The roles have no mechanism for exchanging offers, revising an SLA, or negotiating new rates. Use the replay to see what agreement on an **action** looks like, then compare it with agreement on **terms** in the worksheet.

## Offline exercise

Run the accident replay from the repository root. Compare `rounds[0].proposals` and `rounds[0].after` with the [regression case](../04-intent-conflict-resolution/README.md).

```bash
(
  set -e
  lab_path="$PWD/workshop/04-agentic-5g-with-bedrock-agentcore/assets/lab.py"
  workdir=$(mktemp -d)
  cd "$workdir"
  pwd
  python3 -B "$lab_path" replay accident
)
```

Both cases start at 3.9 Mbit/s per stream and produce the same three proposals. Here the ambulance reaches **5.8 Mbit/s** and the festival stream reaches **1.15 Mbit/s**. The status is `SATISFIED`. Cleanup removes the simulated cap, so the final `limited` flag is `false`.

### Compare three offers

For this worksheet only, assume an idealized budget of 8 Mbit/s with no overhead. The ambulance owner will accept at least 5 Mbit/s and the festival owner at least 1 Mbit/s. These invented offers are independent of the replay measurements and the paper's experiments.

| Offer | Ambulance (Mbit/s) | Festival (Mbit/s) | Total (Mbit/s) |
| --- | ---: | ---: | ---: |
| A | 6 | 3 | 9 |
| B | 4 | 4 | 8 |
| C | 5 | 3 | 8 |

**Which offer meets the budget and both commitments? What changes if the festival owner raises the minimum to 4 Mbit/s?**

<details><summary>Show answer</summary>

Only C works. A exceeds the budget. B fits but misses the ambulance minimum. If the festival minimum rises to 4 Mbit/s, the two owners need at least 9 Mbit/s together. No allocation fits. One owner must agree to revised terms, the operator must add capacity, or the request must remain unresolved.

In the replay, `LIMIT_BACKGROUND` names a predefined action. The report has no competing offers or record of either owner accepting new terms. A passing measurement alone cannot establish that negotiation took place.

</details>

[Workshop 5](../../workshop/05-multi-agent-negotiation/README.md) lets agents propose and counter with their own numeric rates, then tests the pair both owners accept. It sets aside 0.8 Mbit/s of headroom and checks receiver loss. Unlike this idealized worksheet, it has no preset list of offers.

[Return to all use cases](../README.md)

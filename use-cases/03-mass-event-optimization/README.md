[Use cases](../README.md) · 03 · [Next · Intent conflict resolution](../04-intent-conflict-resolution/README.md)

# Plan network capacity for a stadium festival

The gates open in an hour. Camera crews are testing their uplinks, vendors are bringing payment terminals online, and the organizer expects a surge in traffic. Which services need attention before the first act?

## Industry references

[Nokia's mass event example](https://www.nokia.com/blog/unlocking-business-opportunities-by-combining-network-slicing-and-artificial-intelligence/) describes planning for spectators, payments, and venue staff. [Nokia's pilot announcement](https://www.nokia.com/newsroom/nokia-and-aws-showcase-industry-first-agentic-ai-powered-network-slicing-with-du-and-orange/) also lists video broadcasting. We use a fictional festival to explore how an operator could plan measurements.

## How the AWS and Nokia design uses a schedule

This is the same slicing design as [emergency response](../02-emergency-response/README.md). A published schedule gives the operator time to plan before demand arrives. In the [AWS walkthrough](https://aws.amazon.com/blogs/industries/intent-based-nokia-network-slicing-powered-by-amazon-bedrock-enabling-intelligent-adaptive-5g-slicing/), the external events agent uses event and location data to define slice objectives. The slicing policy agent combines those objectives with historical radio parameters and external context to estimate new settings for the venue.

### Plan your measurements

Use separate acceptance criteria for each service. For example, a broadcast team can measure received video throughput. A payment provider might track transaction completion time. A passing camera test says little about checkout queues.

| Window | Question for the venue operator | Evidence to collect |
| --- | --- | --- |
| Before the gates open | Can the camera deliver its target rate? | Sender load and receiver average for the same interval |
| During peak attendance | Which services miss their targets? | Per-service results from the same time window, alongside cell utilization |
| After the event | Can you release temporary capacity? | Active service commitments and a fresh measurement after restoring the previous policy |

## Mapping to this project

[Workshop 3](../../workshop/03-intent-driven-5g-with-bedrock/09-smart-city-scenarios/README.md) checks one stadium camera. Its live path can publish measurements to Amazon CloudWatch and archive the decision in Amazon DynamoDB. The scenario uses a fixed request and one simulated device. Crowd forecasts, payment traffic, and automatic radio configuration are outside the exercise.

## Offline exercise

From the repository root, check the camera before the gates open. Predict the action before reading `plan.json`.

```bash
(
  set -e
  lab_path="$PWD/workshop/03-intent-driven-5g-with-bedrock/assets/lab.py"
  workdir=$(mktemp -d)
  cd "$workdir"
  pwd
  lab() { python3 -B "$lab_path" "$@"; }
  lab init festival
  lab observe
  lab translate
  lab analyze
  lab plan
  lab verify
)
```

| Check | Festival target | Baseline | Result |
| --- | ---: | ---: | --- |
| Receiver throughput | At least 1 Mbit/s | 1.19 Mbit/s | Pass |
| Mean round-trip time before traffic | At most 60 ms | 12 ms | Pass |

The planner returns `KEEP`. In `report.json`, look for `"phase": "baseline"` under `evidence`. The controller can return `SATISFIED` without running another test.

**The ambulance and festival replays start with identical measurements. Why do their plans differ?**

<details><summary>Show answer</summary>

The camera meets its 1 Mbit/s target. The ambulance needs 5 Mbit/s, more than the baseline sender offered. The service objective determines whether another test adds useful evidence.

Keep the camera result for this window. To evaluate the crowd surge, collect a new sample during peak demand and check each service separately. The pre-event sample cannot establish venue capacity.

</details>

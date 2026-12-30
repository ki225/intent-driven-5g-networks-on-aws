[Use cases](../README.md) · 01 · [Next · Emergency response](../02-emergency-response/README.md)

# Evaluate a private 5G provisioning request

A rescue team wants to send drone video from a riverbank. The team knows how much bandwidth the application needs. It has no reason to choose a radio configuration. As the service provider, how do you turn the request into a service you can offer?

## Industry reference

In [A customer-centric private 5G experience](https://www.telenor.com/insights/creating-the-future/a-customer-centric-private-5g-experience/), Telenor describes a private 5G testbed. Nokia built a prototype portal that uses GPT-4o mini to translate customer requests into service orders. The portal supports the TM Forum TMF921 Intent Management API and connects to a service orchestrator.

## How a provider could negotiate a request

Telenor describes how TMF921 lets an **intent owner** and an **intent handler** express, report on, and negotiate an intent. The counteroffer below is a teaching example for our rescue scenario. Telenor describes the API capability without reporting this exchange.

```mermaid
sequenceDiagram
    participant O as Intent owner
    participant P as Customer portal
    participant H as Intent handler
    O->>P: Describe the service and location
    P->>H: Submit a structured intent
    H-->>P: Report feasibility
    opt Requested terms cannot be met
        H-->>P: Suggest a lower rate
        P-->>O: Present the alternative
        O->>P: Accept or revise the terms
    end
```

A service provider needs the owner's agreement before treating a lower rate as the new goal. Keep the original request available so both parties can see what changed.

## Mapping to this project

[Workshop 3](../../workshop/03-intent-driven-5g-with-bedrock/04-intent-translation/README.md) uses Amazon Bedrock on the live path to extract fields from a request. Local Python code validates those fields, adds a round-trip time (RTT) limit, and checks the proposed test. In this rescue exercise the controller escalates the request for review. The lab has no TMF921 endpoint, counteroffer exchange, or private network provisioning step.

## Offline exercise

From the repository root, run the rescue case. Compare the request in `translation.json` with the policy in `plan.json`.

```bash
(
  set -e
  lab_path="$PWD/workshop/03-intent-driven-5g-with-bedrock/assets/lab.py"
  workdir=$(mktemp -d)
  cd "$workdir"
  pwd
  lab() { python3 -B "$lab_path" "$@"; }
  lab init rescue
  lab observe
  lab translate
  lab analyze
  lab plan
  lab verify
)
```

| Value | Owner | Meaning |
| --- | --- | --- |
| 8 Mbit/s | Rescue team | Minimum received uplink rate |
| 20 ms | Service policy | Maximum mean RTT before the stream |
| 9.6 Mbit/s | Test profile | Proposed sender load |
| 6 Mbit/s | Lab operator | Maximum permitted sender load |

Expect `ESCALATE` in `plan.json` and `ESCALATED` in `report.json`. The controller sets `evidence` to `null` because it never ran the proposed test.

**Would a successful 6 Mbit/s test settle the request?**

<details><summary>Show answer</summary>

No. Even perfect delivery at the permitted load would fall short of 8 Mbit/s. Ask the owner whether a lower-bandwidth video profile is acceptable or request a capacity review. The lab limit tells you what you may test. The actual network capacity remains unknown.

</details>

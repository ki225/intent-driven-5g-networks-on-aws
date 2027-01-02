[All workshops](../README.md) · Workshop 3 · Advanced · 120 minutes

# Build an intent-driven 5G network with Amazon Bedrock

An ambulance needs to send video from a downtown intersection. The operator asks for at least **5 Mbit/s**. The last camera test delivered **1.19 Mbit/s**. Would you change the 5G core, run a different test, or ask for more information?

Turn that request into a measurable service objective. Use Amazon Bedrock to extract the requirement, compare it with an observation, and review one proposed action. You decide whether to run the test. The receiver provides the evidence.

## Choose your path

| Path | What you need | What runs |
| --- | --- | --- |
| Offline replay | Bash and Python 3.10+ | The same local validation, approval prompt, and verification with a prepared translation and a local proposal. All replay measurements are fictional. |
| AWS lab | AWS CLI v2, kubectl, a regional model, and a dedicated [Workshop 2](../02-5g-core-on-eks/README.md) environment through chapter 06 | One Bedrock Converse readiness check, two calls per live case, a free-ran-ue uplink on EKS, CloudWatch custom metrics, and a DynamoDB report. |

Start with the replay if the EKS environment is unavailable. For a new AWS lab, [check the model](01-environment-setup/README.md) before provisioning EKS. The 120-minute estimate covers one accident case plus the chapter 09 replays. It excludes creating the Workshop 2 cluster and the optional live comparison. The AWS path reuses free5GC, the free-ran-ue gNB and UE, and the receiver over the primary VPC CNI. No Multus installation is required.

> [!IMPORTANT]
> This workshop sends short lab streams of 30 seconds. It cannot reserve bandwidth, change subscriber QoS, or guarantee emergency service. Use a private test environment and synthetic data only.

**Live validation (2026-12-29 UTC)** — We ran each of three cases once with one UE on EKS 1.35 and regional Amazon Nova Pro in `us-east-1`. The accident case selected `TEST`. The receiver measured 1.20 and 6.00 Mbit/s in two 30-second streams with zero packet loss. Mean pre-test RTT was 1.478 and 1.453 ms, respectively. The sender increased the offered load, so the higher rate cannot establish a capacity improvement.

The festival case selected `KEEP` and the rescue case selected `ESCALATE`. All six model responses used a Markdown code block labeled `json`. The chapter examples use fictional replay measurements.

## Modules

| Chapter | Outcome | Time |
| --- | --- | ---: |
| [00 · Introduction to intent-based networking](00-introduction/README.md) | Follow an ambulance video request through one decision | 10 min |
| [01 · Prepare the workshop environment](01-environment-setup/README.md) | Choose offline replay or connect to the Workshop 2 lab | 15 min |
| [02 · Enable 5G network observability](02-network-observability/README.md) | Measure the baseline and publish live metrics to CloudWatch | 15 min |
| [03 · Define network intents](03-define-network-intents/README.md) | Separate the user's requirement from local policy | 5 min |
| [04 · Translate natural language into network intents](04-intent-translation/README.md) | Validate a Bedrock Converse response | 10 min |
| [05 · Analyze the current network state](05-network-state-analysis/README.md) | Calculate the throughput gap and RTT excess | 10 min |
| [06 · Generate and validate an action plan](06-action-planning/README.md) | Choose between keeping, testing, and escalating | 10 min |
| [07 · Execute network actions](07-intent-execution/README.md) | Approve or reject one bounded UE traffic profile | 10 min |
| [08 · Verify intent fulfillment](08-intent-verification/README.md) | Decide from receiver evidence and archive a report | 10 min |
| [09 · Explore smart city scenarios](09-smart-city-scenarios/README.md) | Compare an accident, a festival, a rescue, and a contended uplink | 15 min |
| [10 · Clean up resources](10-cleanup/README.md) | Remove owned resources and verify what remains | 10 min |

## What you will build

Run the [Python CLI](assets/lab.py) on your Linux management host or in the same local WSL environment you used for Workshop 2. [network.py](assets/network.py) performs the live measurements. Review the [scenario policy](assets/scenarios.json) and the [example IAM permissions](assets/iam-example.json) before using AWS. No extra Python packages are required.

```mermaid
flowchart LR
  subgraph Host["Management host"]
    CLI["lab.py: validate, plan, approve, verify"]
  end
  CLI <-->|Converse: extract and propose| BR["Amazon Bedrock"]
  CLI -->|kubectl exec after approval| UE
  subgraph EKS["Amazon EKS lab: user plane"]
    UE["UE (ueTun0)"] -->|simulated radio| GNB["gNB"]
    GNB -->|N3| UPF["UPF"]
    UPF -->|N6| DN["DN: control-center receiver"]
  end
  subgraph CP["free5GC control plane"]
    AMF["AMF"] -->|N11| SMF["SMF"]
  end
  UE -.->|N1 logical NAS via gNB| AMF
  GNB -.->|N2| AMF
  SMF -.->|N4| UPF
  DN -->|receiver report| CLI
  CLI -.->|metrics| CW["CloudWatch"]
  CLI -.->|report| DB["DynamoDB"]
```

In offline replay, nothing outside the management host runs.

Follow one request through four questions. Did the model capture the requirement? Does the local policy allow a useful test? Who can approve and run it? What did the receiver measure? Here the CLI trusts the lab operator and uses the operator's Kubernetes access on the live path. [Workshop 7](../07-agentcore-policy/README.md) adds a separate exercise in which AgentCore Gateway checks a caller's permission to change a stored traffic profile.

## 3GPP background and accuracy limits

| Topic | What applies here |
| --- | --- |
| Reference architecture ([TS 23.501](https://www.etsi.org/deliver/etsi_ts/123500_123599/123501/18.09.00_60/ts_123501v180900p.pdf) §4.2.3) | User data flows UE → gNB → N3 → UPF → N6 → Data Network (DN). Here the DN is the control-center receiver, and free-ran-ue simulates the radio. |
| Registration ([TS 23.502](https://www.etsi.org/deliver/etsi_ts/123500_123599/123502/18.09.00_60/ts_123502v180900p.pdf) §4.2.2.2) | Registers the UE with the 5G system through the AMF. Registration alone does not give the UE a user-plane path. |
| UE-requested PDU Session Establishment ([TS 23.502](https://www.etsi.org/deliver/etsi_ts/123500_123599/123502/18.09.00_60/ts_123502v180900p.pdf) §4.3.2.2) | A separate procedure. The SMF selects and configures the UPF, and the UE receives the address seen on `ueTun0`. Workshop 2 establishes the session. This workshop reuses it. |
| QoS model ([TS 23.501](https://www.etsi.org/deliver/etsi_ts/123500_123599/123501/18.09.00_60/ts_123501v180900p.pdf) §5.7) | Defines QoS Flows, 5QI, and GBR or non-GBR handling. This lab makes no PCC (policy and charging control) request, selects or changes no 5QI, and creates no GBR QoS Flow. The intent is a local acceptance test, not network QoS. |
| Emergency wording | `emergency_video` is a scenario label. There are no emergency services, emergency PDU Session, or emergency or priority QoS. |

The **offered load** is what the sender tries to send. The **received rate** is what arrives at the receiver, and only the latter decides the throughput objective. The **mean RTT** comes from five pings sent *before* the stream, so it is not latency under load.

## Costs

Live costs can include your running EKS cluster and workers, data transfer, model input and output, CloudWatch metrics and requests, and DynamoDB storage and requests. Check the [AWS Pricing Calculator](https://calculator.aws/) and complete cleanup even if you leave early.

## Where to go next

[Workshop 4 · Agentic 5G with Bedrock AgentCore](../04-agentic-5g-with-bedrock-agentcore/README.md) continues from this decision process. Start with fresh measurements in Workshop 4.

**[Start chapter 00 →](00-introduction/README.md)** · [Go to cleanup](10-cleanup/README.md)

[All workshops](../README.md) · Workshop 3 · Advanced · 180 minutes

# Build an intent-driven 5G network with Amazon Bedrock

An ambulance needs to send video from a downtown intersection. The operator asks for at least **5 Mbit/s**. The last camera test delivered **1.19 Mbit/s**. Would you change the 5G core, run a different test, or ask for more information?

Turn that request into a measurable service objective. Use Amazon Bedrock to extract the requirement, compare it with an observation, and review one proposed action. You decide whether to run the test. The receiver provides the evidence.

## Choose your path

| Path | What you need | What runs |
| --- | --- | --- |
| Offline replay | Bash and Python 3.10+ | The same local validation, approval prompt, and verification with a prepared translation and a local proposal. All replay measurements are fictional. |
| AWS lab | A dedicated [Workshop 2](../02-5g-core-on-eks/README.md) environment through chapter 06, AWS CLI v2, kubectl, and a regional model | Two Bedrock Converse calls, a free-ran-ue uplink on EKS, CloudWatch custom metrics, and a DynamoDB report. |

Start with the replay if the EKS environment is unavailable. The time estimate excludes creating the Workshop 2 cluster. The AWS path uses its existing free5GC, free-ran-ue gNB and UE, and receiver over the primary VPC CNI. No Multus installation is required.

> [!IMPORTANT]
> This workshop changes the offered load of one lab stream for 30 seconds. It cannot reserve bandwidth, change subscriber QoS, or guarantee emergency service. Use a private test environment and synthetic data only. The AWS path requires live validation. The sample results below come from offline replay.

## Modules

| Chapter | Outcome | Time |
| --- | --- | ---: |
| [00 · Introduction to intent-based networking](00-introduction/README.md) | Follow an ambulance video request through one decision | 10 min |
| [01 · Prepare the workshop environment](01-environment-setup/README.md) | Choose offline replay or connect to the Workshop 2 lab | 15 min |
| [02 · Enable 5G network observability](02-network-observability/README.md) | Measure the baseline and publish live metrics to CloudWatch | 20 min |
| [03 · Define network intents](03-define-network-intents/README.md) | Separate the user's requirement from local policy | 15 min |
| [04 · Translate natural language into network intents](04-intent-translation/README.md) | Validate a Bedrock Converse response | 20 min |
| [05 · Analyze the current network state](05-network-state-analysis/README.md) | Calculate the throughput gap and RTT excess | 15 min |
| [06 · Generate and validate an action plan](06-action-planning/README.md) | Choose between keeping, testing, and escalating | 20 min |
| [07 · Execute network actions](07-intent-execution/README.md) | Approve or reject one bounded UE traffic profile | 20 min |
| [08 · Verify intent fulfillment](08-intent-verification/README.md) | Decide from receiver evidence and archive a report | 15 min |
| [09 · Explore smart city scenarios](09-smart-city-scenarios/README.md) | Compare an accident, a festival, and a rescue | 20 min |
| [10 · Clean up resources](10-cleanup/README.md) | Remove owned resources and verify what remains | 10 min |

## What you will build

The [Python CLI](assets/lab.py) runs on your management host. [network.py](assets/network.py) performs the live measurements. Review the [scenario policy](assets/scenarios.json) and the [example IAM permissions](assets/iam-example.json) before using AWS. No extra Python packages are required.

Live costs can include your running EKS cluster and workers, data transfer, model input and output, CloudWatch metrics and requests, and DynamoDB storage and requests. Check the [AWS Pricing Calculator](https://calculator.aws/) and complete cleanup even if you leave early.

**[Start chapter 00 →](00-introduction/README.md)** · [Go to cleanup](10-cleanup/README.md)

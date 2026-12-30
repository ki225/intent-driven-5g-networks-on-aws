# Intent-Driven 5G Networks on AWS

Can a traffic camera deliver at least 1.0 Mbit/s to the city's control center? Build a small 5G network, send a test stream, and use receiver measurements to answer that question. All six workshops use free5GC for the core and free-ran-ue for the gNB and UE.

## Use cases

[Explore five 5G use cases](use-cases/README.md) from operator trials, industry demonstrations, and research. Start with a private 5G request, compare emergency and stadium traffic, or investigate what happens when two services compete for capacity. Each case includes an offline exercise.

## Workshops

| Workshop | What you will do | Time |
| --- | --- | --- |
| [1 · Deploy a 5G core on Amazon EC2](workshop/01-5g-core-on-ec2/README.md) | Build a single-host baseline with Docker Compose and test one camera. | 75 min |
| [2 · Deploy a 5G core on Amazon EKS](workshop/02-5g-core-on-eks/README.md) | Use Terraform and Helm, change UPF placement, and verify recovery across workers. | 150 min |
| [3 · Build an intent-driven 5G network with Amazon Bedrock](workshop/03-intent-driven-5g-with-bedrock/README.md) | Translate a service request, review a traffic plan, and verify the result against the intent. | 120 min |
| [4 · Build an agentic 5G control loop with Amazon Bedrock AgentCore](workshop/04-agentic-5g-with-bedrock-agentcore/README.md) | Compare two uplinks, review three agent proposals and test a reversible Linux traffic cap. | 180 min |
| [5 · Negotiate service levels with Amazon Bedrock AgentCore](workshop/05-multi-agent-negotiation/README.md) | Exchange counteroffers, agree on two sender rates and check loss as well as throughput. | 180 min |
| [6 · Select a UPF for an ambulance video session](workshop/06-dynamic-upf-selection/README.md) | Compare paths, rebuild a PDU Session and verify the selected UPF at the receiver. | 210 min |

Start with Workshop 1 or 2. For Workshops 3–5, reuse the EKS lab from Workshop 2 or run the offline exercises without an AWS account. Workshop 6 offers a local replay and a dedicated two-UPF deployment.

[Workshop guide](workshop/README.md) · [EC2 cleanup](workshop/01-5g-core-on-ec2/06-cleanup/README.md) · [EKS cleanup](workshop/02-5g-core-on-eks/09-cleanup/README.md) · [Intent lab cleanup](workshop/03-intent-driven-5g-with-bedrock/10-cleanup/README.md) · [Agent lab cleanup](workshop/04-agentic-5g-with-bedrock-agentcore/README.md#12-clean-up-5-min) · [Negotiation cleanup](workshop/05-multi-agent-negotiation/README.md#10--clean-up) · [Selection cleanup](workshop/06-dynamic-upf-selection/README.md#10--clean-up)

## Architecture

The diagram shows the wider 5GCityVerse design. Workshops 1–5 use one UPF at a time. Workshop 6 compares two active UPFs. See the [single-UE path](workshop/03-intent-driven-5g-with-bedrock/README.md) and [two-UE loop](workshop/04-agentic-5g-with-bedrock-agentcore/README.md) for what you deploy.

![5GCityVerse on AWS architecture](docs/architecture/5gcityverse-aws.png)

## Further reading

[Intent-Based Nokia Network Slicing Powered by Amazon Bedrock](https://aws.amazon.com/blogs/industries/intent-based-nokia-network-slicing-powered-by-amazon-bedrock-enabling-intelligent-adaptive-5g-slicing/) describes how two agents use event data and network measurements to adjust radio policies for emergency response and large events.

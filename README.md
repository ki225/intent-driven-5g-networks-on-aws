<div align="center">
  <img src="docs/blog-cover.png" alt="Amazon Bedrock AgentCore agents negotiate scaling and policy updates for a 5G network running free5GC and free-ran-ue on Amazon EKS." width="100%">
</div>

<h1 align="center">Intent-Driven 5G Networks on AWS</h1>

<p align="center">
  <a href="https://builder.aws.com/content/3OCt4E8aaanv1VTpnbjxEWzfAfi/build-an-intent-driven-5g-network-with-amazon-bedrock-agentcore-and-free5gc">blog post on AWS Builder Center</a> ·
  <a href="https://github.com/ki225/intent-driven-5g-networks-on-aws/issues/new">Contributions welcome</a>
</p>

What if we could manage a 5G network simply by describing what we want to achieve?

In this project, we explore how generative AI and multi-agent systems can help translate service requirements into network actions, negotiate competing demands, and verify whether the network delivers the expected outcomes.

Using free5GC and free-ran-ue, we build a 5G network on Amazon EC2 and Amazon EKS. With Amazon Bedrock and Amazon Bedrock AgentCore, we explore how AI agents can understand network conditions, collaborate, and make decisions based on service intents.

## What you'll learn

- 5G Network Deployment — Deploy an open-source 5G network on AWS using Terraform, Helm, and Kubernetes.
- Intent-Driven Networking — Translate natural language requests into measurable service objectives.
- Multi-Agent Collaboration — Design AI agents with different roles and responsibilities using Strands Agents and Amazon Bedrock AgentCore.
- Multi-Agent Negotiation — Explore how agents exchange proposals and counteroffers to resolve competing service requirements.
- Network Observability — Use network measurements and agent traces to evaluate decisions and verify service outcomes.
- Tool Authorization — Use Amazon Bedrock AgentCore Policy to decide who can change a lab traffic profile and which rates they can request.

## Architecture

The following reference architecture illustrates how AI agents, AWS services, and an open-source 5G network can work together to enable intent-driven network management.

![5GCityVerse on AWS architecture](docs/architecture/diagram.png)

Each workshop focuses on a different part of this architecture. You can start with a basic 5G deployment and progressively explore intent translation, multi-agent collaboration, negotiation, and dynamic traffic routing.

In Workshops 4 and 5 the Gateway provides read-only access to measurements. A local controller applies network changes. Workshop 7 explores a separate path through a Gateway with Cedar policies. Its write tools change a synthetic profile in DynamoDB and leave the 5G network untouched.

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
| [7 · Authorize 5G traffic profile changes with AgentCore Policy](workshop/07-agentcore-policy/README.md) | Compare IAM, Cedar decisions and backend checks using two callers and an isolated profile. | 175 min |

> Don't have an AWS account? Workshops 3–7 include offline replay exercises. Workshop 7 simulates authorization locally. The AWS path evaluates the Cedar policies on a real Gateway.

[Workshop 4 optional snapshot authorization](workshop/04-agentic-5g-with-bedrock-agentcore/assets/POLICY.md) · [Workshop 7 cleanup](workshop/07-agentcore-policy/README.md#10-clean-up)

**Approve a change** · [Workshop 9 · Require approval for 5G traffic changes with Amazon Bedrock AgentCore](workshop/09-agentcore-temporal-policy/README.md) · 180 min. Check recent evidence, ask a second person to review the pair and restore the profile. [Clean up](workshop/09-agentcore-temporal-policy/README.md#11-clean-up)

[Workshop guide](workshop/README.md) · [EC2 cleanup](workshop/01-5g-core-on-ec2/06-cleanup/README.md) · [EKS cleanup](workshop/02-5g-core-on-eks/09-cleanup/README.md) · [Intent lab cleanup](workshop/03-intent-driven-5g-with-bedrock/10-cleanup/README.md) · [Agent lab cleanup](workshop/04-agentic-5g-with-bedrock-agentcore/README.md#12-clean-up-5-min) · [Negotiation cleanup](workshop/05-multi-agent-negotiation/README.md#10--clean-up) · [Selection cleanup](workshop/06-dynamic-upf-selection/README.md#10--clean-up)

## Further reading

[Intent-Based Nokia Network Slicing Powered by Amazon Bedrock](https://aws.amazon.com/blogs/industries/intent-based-nokia-network-slicing-powered-by-amazon-bedrock-enabling-intelligent-adaptive-5g-slicing/) describes how two agents use event data and network measurements to adjust radio policies for emergency response and large events.

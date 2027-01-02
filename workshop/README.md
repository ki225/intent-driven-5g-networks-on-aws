# Intent-Driven 5G Networks on AWS workshops

Start with a service requirement, follow the packets through a 5G network, and decide whether the application received what it needed. Each workshop includes a hands-on path and sample results you can interpret without an AWS account.

For the authorization path, follow the service request in Workshop 3, inspect the read-only Gateway in Workshop 4 and review the agreement in Workshop 5. Then try Workshop 7 directly. Workshop 6 explores a separate question about UPF selection.

## [Workshop 1 · Deploy a 5G core on Amazon EC2](01-5g-core-on-ec2/README.md)

**75 minutes** · Basic Linux and Docker experience · One prepared EC2 instance

A traffic camera needs to deliver at least 1.0 Mbit/s to the city's control center. Build a single-host network with free5GC and free-ran-ue, measure uplink traffic with iperf3, and decide what else you would need to test before adding more cameras.

[Start with the service target →](01-5g-core-on-ec2/00-introduction/README.md) · [Check prerequisites](01-5g-core-on-ec2/01-environment-setup/README.md) · [Clean up](01-5g-core-on-ec2/06-cleanup/README.md)

## [Workshop 2 · Deploy a 5G core on Amazon EKS](02-5g-core-on-eks/README.md)

**150 minutes** · Familiarity with Kubernetes, Helm, and Terraform · Prepared AWS networking, IAM roles, and worker image

Place the 5G core, free-ran-ue base station and camera, and receiver across three workers. Repeat the camera test, observe Pod replacement, and compare the results with a single EC2 instance. Bring your Workshop 1 measurements or use the example worksheet.

[Explore the architecture →](02-5g-core-on-eks/00-introduction/README.md) · [Check prerequisites](02-5g-core-on-eks/01-eks-cluster/README.md) · [Clean up](02-5g-core-on-eks/09-cleanup/README.md)

## [Workshop 3 · Build an intent-driven 5G network with Amazon Bedrock](03-intent-driven-5g-with-bedrock/README.md)

**120 minutes** · Bash and Python 3.10+ · Offline replay or a running Workshop 2 environment

Can an ambulance send video at 5 Mbit/s? Translate the request with Amazon Bedrock, compare receiver measurements with local policy, and decide whether to approve a single traffic test. Inspect CloudWatch metrics and store the outcome in DynamoDB on the AWS path. Compare four city scenarios in offline replay.

[Follow the request →](03-intent-driven-5g-with-bedrock/00-introduction/README.md) · [Choose a path](03-intent-driven-5g-with-bedrock/01-environment-setup/README.md) · [Clean up](03-intent-driven-5g-with-bedrock/10-cleanup/README.md)

## [Workshop 4 · Build an agentic 5G control loop with Amazon Bedrock AgentCore](04-agentic-5g-with-bedrock-agentcore/README.md)

**180 minutes** · Python 3.10+ for offline replay · Dedicated Workshop 2 environment and AgentCore for live runs

Can an ambulance receive 5 Mbit/s while the festival stream keeps at least 1 Mbit/s? Compare two simultaneous uplinks, inspect the service, RAN and core proposals, and verify when the controller keeps, reverses or declines a change. The lab limits a Linux interface and leaves 5G QoS policy unchanged.

**Optional, 30–45 extra minutes.** [Restrict snapshot reads with AgentCore Policy](04-agentic-5g-with-bedrock-agentcore/assets/POLICY.md) on the dedicated Workshop 4 stack.

[Start the lab](04-agentic-5g-with-bedrock-agentcore/README.md) · [Network setup](04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md) · [AgentCore setup](04-agentic-5g-with-bedrock-agentcore/assets/CLOUD.md) · [Cleanup](04-agentic-5g-with-bedrock-agentcore/README.md#12-clean-up-5-min)

## [Workshop 5 · Negotiate service levels with Amazon Bedrock AgentCore](05-multi-agent-negotiation/README.md)

**180 minutes** · Python 3.10+ for replay · Workshop 4 network and a dedicated AgentCore deployment for live runs

Can both owners agree to reduce their sending rates? Follow numeric offers and counteroffers, then test the agreed pair against two throughput minimums and a packet loss limit.

[Start the negotiation](05-multi-agent-negotiation/README.md) · [Deploy the roles](05-multi-agent-negotiation/assets/AWS.md) · [Clean up](05-multi-agent-negotiation/README.md#10--clean-up)

## [Workshop 6 · Select a UPF for an ambulance video session](06-dynamic-upf-selection/README.md)

**210 minutes** · Python 3.10+ for replay · Fresh Workshop 2 infrastructure for the two-UPF lab

Would switching paths improve ambulance video? Compare receiver measurements, select a profile and check the new session against the hospital's limits.

[Compare the paths](06-dynamic-upf-selection/README.md) · [Selection policy](06-dynamic-upf-selection/assets/policy.py) · [Clean up](06-dynamic-upf-selection/README.md#10--clean-up)

## [Workshop 7 · Authorize 5G traffic profile changes with AgentCore Policy](07-agentcore-policy/README.md)

**175 minutes** · Python 3.10+ for replay · Separate AWS sandbox for the live lab · No cluster needed

Can a reader apply the same rates as an operator? Change the caller, the rates and the age of the evidence one at a time. Trace each outcome through IAM, AgentCore Gateway and the backend. Compare logging with enforcement and restore the lab profile.

[Start the lab](07-agentcore-policy/README.md) · [Read the rules](07-agentcore-policy/assets/POLICIES.md) · [Deploy on AWS](07-agentcore-policy/assets/AWS.md) · [Clean up](07-agentcore-policy/README.md#10-clean-up)

## [Workshop 8 · Evaluate 5G decisions with Amazon Bedrock AgentCore](08-agentcore-evaluation/README.md)

**180 minutes** · Python 3.10+ for replay · Amazon Bedrock for new proposals · Optional two-UE trial

Two approaches return a pair in two of three cases. Did they make the same mistake? Read the votes, check each pair and measure what the receivers actually got.

[Start the lab](08-agentcore-evaluation/README.md) · [Compare decisions on AWS](08-agentcore-evaluation/assets/AWS.md) · [Clean up](08-agentcore-evaluation/README.md#11-clean-up)

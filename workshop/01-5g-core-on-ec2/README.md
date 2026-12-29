[All workshops](../README.md) · Workshop 1 · 75 min

# Deploy a 5G core on Amazon EC2

A city is installing a camera at an intersection. The network console shows the camera is online. Can the traffic control center receive its video stream at the required rate?

Your job is to test one camera. **When the camera sends 1.2 Mbit/s for 30 seconds, the control center must receive an average of at least 1.0 Mbit/s.**

You'll start a 5G core and a simulated base station on Amazon EC2, register a device, and send UDP traffic. By the end, you'll know how to verify three separate outcomes — device registration, data session establishment, and application throughput.

This lab adapts the [5GCityVerse](https://github.com/ki225/5GCityVerse) experiment to a single camera. Use the receiver's evidence to decide whether to leave the network alone, investigate a shortfall, or measure again.

## Choose a learning path

- **Hands-on lab.** You need basic Linux and Docker skills. Use an organizer's host or [create your own with AWS CloudFormation](01-environment-setup/README.md). Use the same instance and Compose project throughout. Allow about 75 minutes, plus time to prepare the host and download images.
- **Guided reading.** No AWS account is required. Follow the scenario, answer each review question, and assess the three sample results in chapter 04, and work through the capacity exercise in chapter 05. All example measurements are illustrative. Record your own results separately if you run the lab.

## Workshop modules

| Module | What you'll verify | Time |
| --- | --- | ---: |
| [00 · Define a 5G service target](00-introduction/README.md) | The acceptance criteria and packet path | 5 min |
| [01 · Prepare the AWS environment](01-environment-setup/README.md) | Host tools, kernel support, and network settings | 10 min |
| [02 · Deploy the 5G core and base station](02-deploy-5g-core/README.md) | The base station connects to the core | 15 min |
| [03 · Verify UE registration and PDU sessions](03-5g-connectivity/README.md) | The device identity, tunnel interface, and UE address | 15 min |
| [04 · Send traffic for the city camera scenario](04-city-traffic/README.md) | The receiver's throughput against the service target | 15 min |
| [05 · Explore single-host deployment limits](05-deployment-limitations/README.md) | Which conclusions the measurements support and what to test across hosts | 10 min |
| [06 · Clean up lab resources](06-cleanup/README.md) | The lab containers are gone and you've accounted for AWS resources | 5 min |

## Scope and cost

The lab simulates the radio link and keeps test traffic on a single host. You can run it without 5GCityVerse, Amazon EKS, a physical SIM card, or an AI model. The measurement you collect in chapter 04 gives you a baseline for evaluating future network changes.

For the self-paced stack, budget for one `t3.large` EC2 instance, a 24 GiB gp3 Amazon EBS volume, a public IPv4 address, and any applicable data transfer. Use the [AWS Pricing Calculator](https://calculator.aws/) to estimate costs for your Region and runtime. Follow the [cleanup steps](06-cleanup/README.md) even if you leave early.

**[Start chapter 00 →](00-introduction/README.md)**

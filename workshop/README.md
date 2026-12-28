# Test a city's 5G service requirements on AWS

A city is installing a camera at an intersection. The network console shows the camera is online. Can the traffic control center receive its video stream at the required rate?

Your job is to test one camera. **When the camera sends 1.2 Mbit/s for 30 seconds, the control center must receive an average of at least 1.0 Mbit/s.**

You'll start a 5G core and a simulated base station on Amazon EC2, register a device, and send UDP traffic. By the end, you'll know how to verify three separate outcomes — device registration, data session establishment, and application throughput.

## Choose a learning path

- **Hands-on lab.** You need basic Linux and Docker skills and a dedicated EC2 instance that meets the [environment requirements](01-environment-setup/README.md). Use the same instance and Compose project throughout. Allow about 60 minutes, plus time to prepare the host and download images.
- **Guided reading.** No AWS account is required. Follow the scenario, answer each review question, and assess the three sample results in chapter 04. All example measurements are illustrative. Record your own results separately if you run the lab.

## Workshop modules

| Module | What you'll verify | Time |
| --- | --- | ---: |
| [00 · Define a 5G service target](00-introduction/README.md) | The acceptance criteria and packet path | 5 min |
| [01 · Prepare the AWS environment](01-environment-setup/README.md) | Host tools, kernel support, and network settings | 10 min |
| [02 · Deploy the 5G core and base station](02-deployment/README.md) | The base station connects to the core | 15 min |
| [03 · Verify UE registration and PDU sessions](03-5g-connectivity/README.md) | The device identity, tunnel interface, and UE address | 15 min |
| [04 · Send traffic for the city camera scenario](04-city-traffic/README.md) | The receiver's throughput against the service target | 15 min |

## Scope and cost

The lab simulates the radio link and keeps test traffic on a single host. You can run it without 5GCityVerse, Amazon EKS, a physical SIM card, or an AI model. The measurement you collect in chapter 04 gives you a baseline for evaluating future network changes.

If you use your own AWS account, expect charges for EC2, Amazon EBS, and any billable network resources. Use the [AWS Pricing Calculator](https://calculator.aws/) to estimate costs for your Region and runtime. Follow the cleanup steps even if you leave early.

## Cleanup

1. If the receiver is running, press `Ctrl+C` in terminal B. Stop the port forwarding session on your local computer.
2. If you deployed the network in chapter 02, return to the lab directory in terminal A. Run the first two commands below and confirm that the listed containers belong to this lab before running the last command.

```bash
cd "$HOME/free5gc-compose"
docker compose ps
docker compose down
```

3. Compose keeps the subscriber data volume for your next session. To delete the lab's subscriber records, first confirm that you no longer need them, then run `docker compose down --volumes` in the same directory.
4. If an event organizer provided the instance, follow their instructions for returning it. If you created a dedicated instance, save your measurements, terminate the instance in the EC2 console, and check for retained volumes and other billable resources. Stopping containers leaves the EC2 instance running.

**[Start chapter 00 →](00-introduction/README.md)**

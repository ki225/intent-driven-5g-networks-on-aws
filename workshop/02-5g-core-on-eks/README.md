[All workshops](../README.md) · Workshop 2 · Intermediate · 150 minutes

# Deploy a cloud-native 5G core on Amazon EKS

A city wants to move packet processing closer to its traffic cameras. Does changing the location of the User Plane Function (UPF) help the application? Deploy a small 5G network on three Amazon EC2 worker nodes, send a camera stream through it, and use receiver measurements to evaluate the result.

You will use Terraform for Amazon Elastic Kubernetes Service (Amazon EKS), Helm for free5GC, and **free-ran-ue for both the gNB and the UE**. The receiver runs iperf3 on a separate node. You can start here or bring a report from [Workshop 1](../01-5g-core-on-ec2/README.md).

> [!IMPORTANT]
> We tested the self-paced path on 2026-12-30 (Taipei time) in `us-east-1` with EKS 1.35 and UPF v4.3.1. Both placements completed a single-UE baseline, a test under load, recovery after receiver replacement, and receiver scaling. We verified cleanup. The test excluded 20-UE traffic and the prepared-infrastructure path. Sample measurements are illustrative. Use a dedicated lab account and test subscribers only.

## Choose a path

- **Hands-on lab.** [Create the self-paced environment](01-eks-cluster/self-paced.md) from Linux or WSL, or use [prepared infrastructure](01-eks-cluster/README.md). Keep the same Bash session and working directory for chapters 01–09. The 150 minutes cover one placement, excluding setup and AWS provisioning. To compare placements, allow extra time for [Run B](08-deployment-comparison/README.md#2-reset-the-lab-for-another-run), which repeats the application deployment and traffic test.
- **Guided reading.** Follow the topology and checkpoints, then use the sample worksheet in [08](08-deployment-comparison/README.md). You can do this without AWS credentials.
- **Facilitated event.** If the organizer provides a cluster, use the dedicated context and site labels they supply. Skip infrastructure creation and destruction. Use a dedicated cluster per team because the chart uses fixed resource names.

## Modules

| Module | Outcome | Time |
| --- | --- | ---: |
| [00 · Why Amazon EKS for 5G Core?](00-introduction/README.md) | Choose a placement question and define the acceptance test | 10 min |
| [01 · Provision an Amazon EKS cluster](01-eks-cluster/README.md) | Reach a private cluster with three labeled nodes | 20 min |
| [02 · Prepare the networking environment](02-networking/README.md) | Check the VPC CNI, SCTP, gtp5g, TUN, and interface requirements | 20 min |
| [03 · Deploy the 5G core with Helm](03-deploy-5g-core/README.md) | Start free5GC and verify its service endpoints | 20 min |
| [04 · Configure distributed network functions](04-distributed-network-functions/README.md) | Compare central and edge UPF placement | 20 min |
| [05 · Connect the radio access network](05-ran-connectivity/README.md) | Register a free-ran-ue device and find its tunnel | 15 min |
| [06 · Generate smart city scenario traffic](06-city-traffic/README.md) | Send UDP traffic through the UE tunnel and collect receiver evidence | 15 min |
| [07 · Explore scaling and self-healing](07-scaling-and-self-healing/README.md) | Observe a replica change and Pod replacement | 15 min |
| [08 · Compare EC2 and EKS deployments](08-deployment-comparison/README.md) | Interpret throughput, loss, latency, and resource measurements | 10 min |
| [09 · Clean up resources](09-cleanup/README.md) | Remove the lab and verify what remains | 5 min |

**Optional (5 min)** — After creating the namespace, [check your Kubernetes permissions](03-deploy-5g-core/README.md#optional-check-of-your-kubernetes-permissions). Compare the access an operator needs to deploy free5GC with the access an agent needs to read one measurement.

## Cost and scope

Budget for the EKS cluster, three EC2 instances, EBS storage, CloudWatch logs, cross-AZ traffic, and any NAT gateways or endpoints you maintain. Use the [AWS Pricing Calculator](https://calculator.aws/) for your Region. The lab keeps MongoDB data in temporary Pod storage. Save evidence outside the cluster.

Start with one UPF. The two placement profiles represent separate runs. The optional Multus discussion explains what a second interface would require. This lab uses the primary VPC CNI data path and does not deploy an additional CNI.

**[Start chapter 00 →](00-introduction/README.md)** · [Leaving early? Clean up here](09-cleanup/README.md)

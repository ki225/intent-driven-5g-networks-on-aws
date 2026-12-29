# Intent-Driven 5G Networks on AWS

Can a traffic camera deliver at least 1.0 Mbit/s to the city's control center? Build a small 5G network, send a test stream, and use receiver measurements to answer that question. All three workshops use free5GC for the core and free-ran-ue for the gNB and UE.

| Workshop | What you will do | Time |
| --- | --- | --- |
| [1 · Deploy a 5G core on Amazon EC2](workshop/01-5g-core-on-ec2/README.md) | Build a single-host baseline with Docker Compose and test one camera. | 75 min |
| [2 · Deploy a 5G core on Amazon EKS](workshop/02-5g-core-on-eks/README.md) | Use Terraform and Helm, change UPF placement, and verify recovery across workers. | 150 min |
| [3 · Build an intent-driven 5G network with Amazon Bedrock](workshop/03-intent-driven-5g-with-bedrock/README.md) | Translate a service request, review a traffic plan, and verify the result against the intent. | 180 min |

Start with Workshop 1 or 2. For Workshop 3, reuse the EKS lab from Workshop 2 or run the offline exercises without an AWS account.

[Workshop guide](workshop/README.md) · [EC2 cleanup](workshop/01-5g-core-on-ec2/06-cleanup/README.md) · [EKS cleanup](workshop/02-5g-core-on-eks/09-cleanup/README.md) · [Intent lab cleanup](workshop/03-intent-driven-5g-with-bedrock/10-cleanup/README.md)

## architecture

![5GCityVerse on AWS architecture](docs/architecture/5gcityverse-aws.png)

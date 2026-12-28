# Intent-Driven 5G Networks on AWS

Can a traffic camera deliver at least 1.0 Mbit/s to the city's control center? Build a small 5G network, send a test stream, and use receiver measurements to answer that question. Both workshops use free5GC for the core and free-ran-ue for the gNB and UE.

| Workshop | What you will do | Time |
| --- | --- | --- |
| [1 · Deploy a 5G core on Amazon EC2](workshop/01-5g-core-on-ec2/README.md) | Build a single-host baseline with Docker Compose and test one camera. | 75 min |
| [2 · Deploy a 5G core on Amazon EKS](workshop/02-5g-core-on-eks/README.md) | Use Terraform and Helm, change UPF placement, and verify recovery across workers. | 150 min |

Start with either workshop. You can also use the sample results without an AWS account.

[Workshop guide](workshop/README.md) · [EC2 cleanup](workshop/01-5g-core-on-ec2/06-cleanup/README.md) · [EKS cleanup](workshop/02-5g-core-on-eks/09-cleanup/README.md)

## architecture

![5GCityVerse on AWS architecture](docs/architecture/5gcityverse-aws.png)

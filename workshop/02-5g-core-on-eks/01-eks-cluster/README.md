[Workshop 2 home](../README.md) · 01 · 20 min

# Provision an Amazon EKS cluster

Create a private EKS cluster and three single-node managed groups. The [Terraform configuration](../assets/terraform/main.tf) also creates a worker launch template, an API access rule for the management host, a CloudWatch log group, and the Metrics Server add-on.

## 1. Check the prerequisites

Use a dedicated account and a Linux management host in the lab VPC. Install Git, Bash, AWS CLI v2, Terraform 1.6 or later in the 1.x series, Helm 3, and a kubectl client compatible with your cluster. Use a trusted identity with permission to provision the listed resources and pass the two existing IAM roles. The creator receives cluster administrator access.

| Bring to the lab | Verify before applying |
| --- | --- |
| [Private subnets](https://docs.aws.amazon.com/eks/latest/userguide/network-reqs.html) | Two different Availability Zones in one VPC, DNS support, sufficient free addresses, and outbound access to AWS APIs and public image registries. Reserve `10.60.0.0/16` for UEs. Avoid overlapping VPC, service, and UE ranges. |
| Management host | Private DNS and routing to the cluster. Supply a dedicated source security group attached to this host for TCP 443. |
| [Cluster IAM role](https://docs.aws.amazon.com/eks/latest/userguide/cluster-iam-role.html) | Trust EKS and provide the standard cluster permissions. |
| [Node IAM role](https://docs.aws.amazon.com/eks/latest/userguide/create-node-role.html) | Trust EC2. Provide worker and image pull permissions. This self-contained lab expects the IPv4 VPC CNI permissions on the node role unless the organizer supplies a separate CNI identity. |
| [Custom worker AMI](https://docs.aws.amazon.com/eks/latest/userguide/launch-templates.html) | EKS-compatible x86_64 Amazon Linux 2023 with nodeadm, kubelet, containerd, matching kernel and gtp5g module, SCTP, TUN, and conntrack support for SCTP. Load the modules on boot. Verify the image in your Region before starting. |

The lab does not create a VPC, NAT gateway, IAM roles, or AMI. A stock image without gtp5g cannot run this UPF. Check the [gtp5g project](https://github.com/free5gc/gtp5g) for build requirements. Use a supported Kubernetes minor version that matches the image and the [Metrics Server add-on](https://docs.aws.amazon.com/eks/latest/userguide/metrics-server.html).

## 2. Prepare your shell

From the root of your checkout, run the following in **terminal A**. Keep `LAB` available throughout. If you have a prebuilt cluster, set `REGION` and `CLUSTER` to the organizer's values and skip to step 4.

```bash
export LAB="$PWD/workshop/02-5g-core-on-eks"
export TF="$LAB/assets/terraform"
export NS=free5gc
test -f "$TF/main.tf"
aws sts get-caller-identity
```

Copy the example once. Edit `terraform.tfvars` with your account, Region, cluster name, version, subnet IDs, role ARNs, management security group, and AMI. Keep your variables, saved plan, and state private.

```bash
cp -n "$TF/terraform.tfvars.example" "$TF/terraform.tfvars"
```

## 3. Review and apply

```bash
terraform -chdir="$TF" init
terraform -chdir="$TF" validate
terraform -chdir="$TF" plan -out=lab.tfplan
```

Check the account and every planned change. Expect a new cluster, three worker groups, and no removals. The template configures the lab workers to allow the UPF's namespaced IPv4 forwarding setting. Use only isolated lab nodes. **Applying a saved plan immediately creates billable resources.** Continue only after reviewing it.

```bash
terraform -chdir="$TF" apply lab.tfplan
export REGION=$(terraform -chdir="$TF" output -raw region)
export CLUSTER=$(terraform -chdir="$TF" output -raw cluster_name)
```

## 4. Verify the cluster

Use a separate kubeconfig so that the lab cannot change the default context. In any additional shell, export the same `KUBECONFIG` and `NS` before running kubectl.

```bash
export KUBECONFIG="$HOME/.kube/$CLUSTER-workshop"
aws eks update-kubeconfig --region "$REGION" --name "$CLUSTER" --alias "$CLUSTER"
kubectl config current-context
kubectl get nodes -L lab-site,topology.kubernetes.io/zone
kubectl -n kube-system get pods
```

Look for three Ready workers, one each for `central`, `edge-a`, and `edge-b`. The first two use the first subnet. The third uses the second. If the API times out, check private DNS, the management host's source group, and the route to the endpoint. If workers fail to join, check the AMI version, nodeadm startup logs, IAM role, and outbound connectivity. For a partial deployment, keep the Terraform state and follow [cleanup](../09-cleanup/README.md).

**Checkpoint** — The current context names your lab cluster and each site has a Ready worker.

[← Previous](../00-introduction/README.md) · [Next · Prepare networking →](../02-networking/README.md)

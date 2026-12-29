[Workshop 2 home](../README.md) · 01 · Self-paced setup

# Create the self-paced environment

Use a dedicated AWS account. You'll run Terraform and Kubernetes tools locally. An EC2 relay in the lab VPC reaches the private EKS API over HTTPS. The workers use a NAT gateway to download packages and images. The relay needs no inbound security group rules.

Review the [CloudFormation template](../assets/prerequisites.yaml), [Terraform configuration](../assets/terraform/main.tf), and [worker setup](../assets/terraform/worker.sh). Budget for the NAT gateway and data processing, two public IPv4 addresses, a `t3.micro` relay, three `m6i.xlarge` workers, EBS, EKS, logs, and data transfer. [Clean up](../09-cleanup/README.md) even if setup fails.

## 1. Check your local tools and account

Use a fresh checkout on Linux or WSL. Install Git, AWS CLI v2, the [Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html), Terraform 1.6 or later in the 1.x series, Helm 3, and kubectl compatible with Kubernetes 1.35. Use a profile that can manage the stack, IAM roles and instance profiles, VPC, EC2, EKS, and CloudWatch Logs, pass the roles, read public SSM parameters, and start Session Manager sessions.

In **terminal A**, start at the repository root. Paste the entire block, including the braces, then enter the profile name when prompted. This example uses `us-east-1`.

```bash
{
  aws configure list-profiles
  read -rp 'Lab AWS profile: ' AWS_PROFILE
  export AWS_PROFILE AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
  export REGION="$AWS_REGION" LAB="$PWD/workshop/02-5g-core-on-eks" NS=free5gc
  export TF="$LAB/assets/terraform"
  test -f "$TF/main.tf" && echo "Terraform files found"
  aws sts get-caller-identity
  session-manager-plugin --version
  terraform version
  helm version --short
  kubectl version --client
}
```

Confirm the identity and local tools. Choose two different [EKS-compatible Availability Zones](https://docs.aws.amazon.com/eks/latest/userguide/network-reqs.html) in your account. Check that Kubernetes 1.35 and the Metrics Server add-on are available.

```bash
aws ec2 describe-availability-zones --query 'AvailabilityZones[].[ZoneName,ZoneId,State]' --output table
aws eks describe-cluster-versions --cluster-versions 1.35 --query 'clusterVersions[0].[clusterVersion,versionStatus || status]'
aws eks describe-addon-versions --addon-name metrics-server --kubernetes-version 1.35 \
  --query 'addons[0].addonVersions[0].addonVersion'
```

## 2. Launch the prerequisites

Adjust the example zones if needed. Save the profile, Region, and generated name. The stack and cluster share this name. `CAPABILITY_IAM` acknowledges the roles and instance profile created by the stack.

```bash
export STACK="camera-eks-$(date -u +%Y%m%d%H%M%S)"
export CLUSTER="$STACK"
echo "$STACK"
aws cloudformation create-stack --stack-name "$STACK" \
  --template-body "file://$LAB/assets/prerequisites.yaml" \
  --parameters ParameterKey=ZoneA,ParameterValue=us-east-1a ParameterKey=ZoneB,ParameterValue=us-east-1b \
  --capabilities CAPABILITY_IAM --tags Key=Lab,Value="$STACK"
aws cloudformation wait stack-create-complete --stack-name "$STACK"
aws cloudformation describe-stacks --stack-name "$STACK" \
  --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output table
```

Save the outputs privately for cleanup. If creation fails, check CloudFormation events and go to [chapter 09](../09-cleanup/README.md#4-check-for-remaining-costs).

## 3. Prepare the Terraform inputs

Resolve the [EKS-optimized Amazon Linux 2023 image](https://docs.aws.amazon.com/eks/latest/userguide/retrieve-ami-id.html) once and keep it in the local variables file. The launch template runs `worker.sh` on first boot to build gtp5g against each worker's kernel.

```bash
stack_output() {
  aws cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text
}
RELAY_ID=$(stack_output RelayId)
export RELAY_ID
AMI=$(aws ssm get-parameter --output text --query Parameter.Value \
  --name /aws/service/eks/optimized-ami/1.35/amazon-linux-2023/x86_64/standard/recommended/image_id)
(
  set -eC
  umask 077
  cat > "$TF/terraform.tfvars" <<EOF
account_id              = "$(aws sts get-caller-identity --query Account --output text)"
region                  = "$REGION"
cluster_name            = "$CLUSTER"
kubernetes_version      = "1.35"
subnet_ids              = ["$(stack_output PrivateA)", "$(stack_output PrivateB)"]
cluster_role_arn        = "$(stack_output ClusterRoleArn)"
node_role_arn           = "$(stack_output NodeRoleArn)"
admin_security_group_id = "$(stack_output AdminGroup)"
ami_id                  = "${AMI:?}"
build_gtp5g             = true
EOF
)
```

The subshell protects an existing file from overwrite. If one exists, stop and confirm you have a fresh lab directory. Check the values against the stack outputs and confirm the image ID starts with `ami-`. Keep this file and the Terraform state private. Continue in terminal A.

**[Next · Review and apply the Terraform plan →](README.md#3-review-and-apply)**

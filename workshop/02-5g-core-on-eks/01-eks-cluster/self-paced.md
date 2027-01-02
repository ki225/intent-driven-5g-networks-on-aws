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
  aws sts get-caller-identity --query "{Account: Account, Caller: Arn, Root: ends_with(Arn, ':root')}"
  session-manager-plugin --version
  terraform version
  helm version --short
  kubectl version --client
}
```

Check that `Account` and `Caller` identify your lab account and intended IAM role or user. Expect `Root` to be `false`. If it is `true`, switch to the workshop role or user before continuing. Check the tool versions against the prerequisites.

In `us-east-1`, [EKS excludes the zone with ID `use1-az3`](https://docs.aws.amazon.com/eks/latest/userguide/network-reqs.html). Zone names such as `us-east-1a` can map to different IDs across accounts. Select two available zones by filtering out the unsupported ID first.

```bash
read -r ZONE_A ZONE_B <<< "$(aws ec2 describe-availability-zones \
  --filters Name=state,Values=available Name=zone-type,Values=availability-zone \
  --query 'sort_by(AvailabilityZones[?ZoneId != `"use1-az3"`], &ZoneName)[:2].ZoneName' \
  --output text)"
echo "Lab zones: ${ZONE_A:?} ${ZONE_B:?}"
aws eks describe-cluster-versions --cluster-versions 1.35 --query 'clusterVersions[0].[clusterVersion,versionStatus || status]'
aws eks describe-addon-versions --addon-name metrics-server --kubernetes-version 1.35 \
  --query 'addons[0].addonVersions[0].addonVersion'
```

Stop unless you see two different zone names, a supported Kubernetes 1.35 release and a Metrics Server add-on version. The central and `edge-a` workers will use the first zone. The receiver on `edge-b` will use the second.

## 2. Launch the prerequisites

Generate one name for both stages. CloudFormation creates the network, relay and IAM resources. Terraform creates the EKS cluster later using the same name.

```bash
export STACK="camera-eks-$(date -u +%Y%m%d%H%M%S)"
export CLUSTER="$STACK"
printf 'export AWS_PROFILE=%q AWS_REGION=%q AWS_DEFAULT_REGION=%q AWS_PAGER=""\n' \
  "$AWS_PROFILE" "$AWS_REGION" "$AWS_DEFAULT_REGION"
printf 'export REGION=%q STACK=%q CLUSTER=%q LAB=%q TF=%q NS=%q KUBECONFIG=%q\n' \
  "$REGION" "$STACK" "$CLUSTER" "$LAB" "$TF" "$NS" "$HOME/.kube/$CLUSTER-workshop"
```

Save both printed lines privately for cleanup. If you lose terminal A, paste them into a new Bash session on the same host and confirm the account and stack. Keep the original Terraform state. Never generate a second name or repeat stack creation to reconnect.

If the cluster already exists, follow [Verify the cluster](README.md#4-verify-the-cluster) to restore the dedicated kubeconfig, look up the relay from the original stack, and restart forwarding if needed. Confirm the lab context before using Helm or kubectl.

In the original terminal A, launch the stack once. `CAPABILITY_IAM` acknowledges the roles and instance profile created by the stack.

```bash
aws cloudformation create-stack --stack-name "$STACK" \
  --template-body "file://$LAB/assets/prerequisites.yaml" \
  --parameters ParameterKey=ZoneA,ParameterValue="${ZONE_A:?}" ParameterKey=ZoneB,ParameterValue="${ZONE_B:?}" \
  --capabilities CAPABILITY_IAM --tags Key=Lab,Value="$STACK"
aws cloudformation wait stack-create-complete --stack-name "$STACK"
aws cloudformation describe-stacks --stack-name "$STACK" \
  --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output table
```

Expect nine outputs. Save them privately for cleanup. If the waiter stops before you see them, check the original stack.

```bash
aws cloudformation describe-stacks --region "${REGION:?}" --stack-name "${STACK:?}" \
  --query 'Stacks[0].{State:StackStatus,Outputs:Outputs}' --output json
```

For `CREATE_IN_PROGRESS`, repeat only the wait and output checks. Continue at `CREATE_COMPLETE` once you have all nine outputs. If creation failed, check CloudFormation events and go to [chapter 09](../09-cleanup/README.md#4-check-for-remaining-costs).

## 3. Prepare the Terraform inputs

Resolve the [EKS-optimized Amazon Linux 2023 image](https://docs.aws.amazon.com/eks/latest/userguide/retrieve-ami-id.html) once and keep it in the local variables file. The launch template runs `worker.sh` on first boot to build gtp5g against each worker's kernel.

```bash
stack_output() {
  aws cloudformation describe-stacks --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text
}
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

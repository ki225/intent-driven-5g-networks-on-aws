[Workshop 2 home](../README.md) · 09 · 5 min

# Clean up resources

Save the reports you need, then remove the lab in reverse order. Allow extra time for AWS to finish deleting resources. If you joined a facilitated event, follow your organizer's cleanup instructions and leave shared infrastructure in place.

## 1. Confirm ownership

Stop the UE in terminal B and any Webconsole port forwarding with **Ctrl+C**. Keep the self-paced stack's API relay on port 16443 running through step 2. If the cluster never became available, skip the Kubernetes commands and inspect the Terraform state in step 3. If you created only the prerequisite stack, go to step 4.

<details><summary>If the self-paced relay stops working</summary>

Restore the [saved terminal settings](../01-eks-cluster/self-paced.md#2-launch-the-prerequisites) and restart [port forwarding](../01-eks-cluster/README.md#4-verify-the-cluster). If the API is still unreachable, verify the AWS account, Region, stack and cluster in the AWS console. Check the lab VPC for load balancers and the cluster's tags on EBS volumes.

You can continue at step 3 only for your dedicated self-paced cluster with the original Terraform state, the workshop workloads alone, and no external load balancers, Ingress resources or persistent storage to remove. Terraform uses the AWS APIs directly. If you added other resources or cannot confirm ownership, restore cluster access before proceeding.

</details>

In terminal A, confirm the account, cluster, namespace, and releases before deleting anything.

```bash
aws sts get-caller-identity
echo "$REGION $CLUSTER $NS"
kubectl config current-context
helm list -a -n "$NS"
kubectl -n "$NS" get all,pvc,ingress
```

Expect the dedicated lab context, namespace `free5gc`, and releases `fru` and `free5gc-helm`. For a partial application install, remove only the workloads that exist.

## 2. Remove lab workloads

```bash
kubectl -n "$NS" delete -f "$LAB/assets/receiver.yaml" --ignore-not-found --wait
helm uninstall fru -n "$NS" --wait --ignore-not-found
helm uninstall free5gc-helm -n "$NS" --wait --ignore-not-found
helm list -a -n "$NS"
kubectl -n "$NS" get all,pvc,ingress
```

The UE and UPF routes and translation rule disappear with their Pods. Removing MongoDB erases the temporary subscriber. If you created the dedicated namespace in chapter 03 and confirmed it contains no other resources you need, delete it.

```bash
kubectl delete namespace "$NS" --wait
```

**Event participants stop here.** If your organizer provided the namespace, leave it in place unless instructed otherwise.

## 3. Review the infrastructure removal

Only continue if **you created this cluster with chapter 01**. Use the same Terraform directory, state, account, and Region. Follow the [Amazon EKS deletion guidance](https://docs.aws.amazon.com/eks/latest/userguide/delete-cluster.html) for any extra load balancers or Ingress resources you added.

**Prepared infrastructure** — Skip the stack lookup below and continue at [Review the Terraform plan](#review-the-terraform-plan). Leave the supplied infrastructure in place.

**Self-paced stack only** — Stop the API relay with **Ctrl+C** in its terminal. Keep the prerequisite stack in place until Terraform finishes. Before removing the workers, record the three workers and the relay, including their instance IDs, volume IDs, and IAM instance profile names. Use the part after the final slash in each profile ARN. A partial deployment may have fewer instances.

```bash
VPC_ID=$(aws cloudformation describe-stacks --region "$REGION" --stack-name "${STACK:?}" \
  --query "Stacks[0].Outputs[?OutputKey=='VpcId'].OutputValue | [0]" --output text)
aws ec2 describe-instances --region "$REGION" \
  --filters "Name=vpc-id,Values=${VPC_ID:?}" "Name=instance-state-name,Values=running,stopped" \
  --query 'Reservations[].Instances[].[InstanceId,IamInstanceProfile.Arn,BlockDeviceMappings[].Ebs.VolumeId]' \
  --output json
```

### Review the Terraform plan

For either Terraform path, inspect the resources that will be removed.

```bash
terraform -chdir="$TF" state list
terraform -chdir="$TF" plan -destroy -out=cleanup.tfplan
```

Check the plan for the lab's Metrics Server add-on, node groups, launch template, API access rule, cluster, and log group. Stop if it includes unrelated resources. Applying the saved plan deletes these resources immediately, including the cluster logs.

```bash
terraform -chdir="$TF" apply cleanup.tfplan
terraform -chdir="$TF" state list
aws eks list-clusters --region "$REGION" --query clusters
aws logs describe-log-groups --region "$REGION" \
  --log-group-name-prefix "/aws/eks/$CLUSTER/cluster" --query 'logGroups[].logGroupName'
```

## 4. Check for remaining costs

Verify that the Terraform state is empty and the cluster and exact log group names are absent. In the EC2 console, check for remaining lab instances, volumes, and network interfaces. If deletion failed, keep the state, address the reported dependency, and generate a fresh plan.

**Prepared infrastructure** — The VPC, subnets, IAM roles, worker AMI, management host, and any NAT gateways or endpoints supplied before the workshop remain under their owner's control. Review ongoing charges with that owner. Skip to [Finish local cleanup](#finish-local-cleanup).

### Delete the self-paced prerequisite stack

Only for the [chapter 01 stack](../01-eks-cluster/self-paced.md), confirm the recorded account, Region, stack name, and outputs. If you opened a new terminal, restore the original profile, Region, and stack name first.

```bash
aws sts get-caller-identity
echo "${REGION:?} ${STACK:?Use the original stack name}"
aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
  --query 'Stacks[0].{ID:StackId,State:StackStatus,Outputs:Outputs}' --output json
```

Record `VpcId`, `NatId`, `Allocation`, and `RelayId`. If creation rolled back and outputs are unavailable, inspect the stack's **Resources** and **Events** tabs. After confirming that the stack belongs to this run and no Terraform resources remain, delete it.

```bash
aws cloudformation delete-stack --region "$REGION" --stack-name "${STACK:?}"
aws cloudformation wait stack-delete-complete --region "$REGION" --stack-name "$STACK"
```

Confirm **DELETE_COMPLETE** in the CloudFormation **Deleted** view. If deletion fails, review **Events** for the blocking resource. Retry stack deletion once the dependency is resolved.

If a network interface remains `available`, open **EC2 → Network Interfaces**. Match its owner, VPC and subnet to the stack. Check the description, requester ID and [Requester-managed](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/requester-managed-eni.html) field to identify the service that created it. Check the parent resource's deletion status. Never detach or delete an interface based on its status alone.

Check the recorded IDs in the same Region.

| Console | Expected result |
| --- | --- |
| VPC → Your VPCs and NAT gateways | The lab VPC is gone and the NAT gateway is deleted or absent. |
| EC2 → Elastic IPs | The NAT gateway's allocation ID is absent. |
| EC2 → Instances, Volumes, and Network Interfaces | The workers and relay are terminated or absent. Their volumes and lab network interfaces are gone. |
| IAM → Roles | The stack's cluster, worker, and relay roles are gone. |

Verify each of the four recorded instance profiles after deleting the stack. Paste the entire block, then enter the profile names separated by spaces. For a partial deployment, check only the profiles that were created.

```bash
{
  read -r -p 'Recorded instance profile names: ' -a PROFILES
  for profile in "${PROFILES[@]}"; do
    echo "Checking $profile"
    aws iam get-instance-profile --instance-profile-name "$profile" \
      --query 'InstanceProfile.InstanceProfileName'
  done
}
```

Expect `NoSuchEntity` for each profile. A returned name means the profile still exists. An access error leaves cleanup unverified.

### Finish local cleanup

After verifying removal, check your saved measurements. Confirm the paths of the dedicated workshop kubeconfig, chart checkout, rendered manifests, Terraform files generated during the lab, and temporary run directories before removing your lab copies. Leave any existing kubeconfig and shared files untouched.

**Checkpoint** — Account for every billable lab resource. Report whether the camera met the receiver target for each placement you tested. With one placement, leave the effect of moving the UPF unresolved.

[← Previous](../08-deployment-comparison/README.md) · [Return to all workshops](../../README.md)

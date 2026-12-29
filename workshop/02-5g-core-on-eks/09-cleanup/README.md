[Workshop 2 home](../README.md) · 09 · 5 min

# Clean up resources

Save the reports you need, then remove the lab in reverse order. Allow extra time for AWS to finish deleting resources. If you joined a facilitated event, follow your organizer's cleanup instructions and leave shared infrastructure in place.

## 1. Confirm ownership

Stop the UE in terminal B and any Webconsole port forwarding with **Ctrl+C**. Keep the self-paced stack's API relay on port 16443 running through step 2. In terminal A, confirm the account, cluster, namespace, and releases before deleting anything. If the cluster never became available, skip the Kubernetes commands and inspect the Terraform state in step 3. If you created only the prerequisite stack, go to step 4.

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

For the self-paced stack, stop the API relay with **Ctrl+C** in its terminal. Keep the prerequisite stack in place until Terraform finishes. Before removing the workers, record the three workers and the relay, including their instance IDs, volume IDs, and IAM instance profile names. Use the part after the final slash in each profile ARN. A partial deployment may have fewer instances.

```bash
VPC_ID=$(aws cloudformation describe-stacks --region "$REGION" --stack-name "${STACK:?}" \
  --query "Stacks[0].Outputs[?OutputKey=='VpcId'].OutputValue | [0]" --output text)
aws ec2 describe-instances --region "$REGION" \
  --filters "Name=vpc-id,Values=${VPC_ID:?}" "Name=instance-state-name,Values=running,stopped" \
  --query 'Reservations[].Instances[].[InstanceId,IamInstanceProfile.Arn,BlockDeviceMappings[].Ebs.VolumeId]' \
  --output json
```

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

**Prepared infrastructure** — The VPC, subnets, IAM roles, worker AMI, management host, and any NAT gateways or endpoints supplied before the workshop remain under their owner's control. Review ongoing charges with that owner. Skip the stack deletion below.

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

Confirm **DELETE_COMPLETE** in the CloudFormation **Deleted** view. If deletion fails, review **Events** for dependencies such as EKS network interfaces. Wait for those resources to finish deleting, then retry stack deletion.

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

Keep saved plans, state, and rendered files private and dispose of temporary copies according to your lab's policy.

**Checkpoint** — Account for every billable lab resource. You have compared two deployment models and tested what the city actually receives.

[← Previous](../08-deployment-comparison/README.md) · [Return to all workshops](../../README.md)

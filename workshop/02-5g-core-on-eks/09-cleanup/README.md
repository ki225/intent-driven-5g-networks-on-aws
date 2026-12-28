[Workshop 2 home](../README.md) · 09 · 5 min

# Clean up resources

Save the reports you need, then remove the lab in reverse order. Allow extra time for AWS to finish deleting resources. If you joined a facilitated event, follow your organizer's cleanup instructions and leave shared infrastructure in place.

## 1. Confirm ownership

Stop the UE in terminal B and any port forwarding with **Ctrl+C**. In terminal A, confirm the account, cluster, namespace, and releases before deleting anything.

```bash
aws sts get-caller-identity
echo "$REGION $CLUSTER $NS"
kubectl config current-context
helm list -a -n "$NS"
kubectl -n "$NS" get all,pvc,ingress
```

Expect the dedicated lab context, namespace `free5gc`, and releases `fru` and `free5gc-helm`. For a partial application install, remove only the workloads that exist. If the cluster never became available, go to step 3 and inspect the Terraform state.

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

The VPC, subnets, IAM roles, worker AMI, management host, and any NAT gateways or endpoints supplied before the workshop remain under their owner's control. Review ongoing charges with that owner. Keep saved plans and rendered files private and dispose of temporary copies according to your lab's policy.

**Checkpoint** — Account for every billable lab resource. You have compared two deployment models and tested what the city actually receives.

[← Previous](../08-deployment-comparison/README.md) · [Return to all workshops](../../README.md)

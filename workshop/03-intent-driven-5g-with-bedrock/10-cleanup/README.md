[Workshop 3 home](../README.md) · 10 · 10 min

# Clean up resources

End the exercise by checking local evidence, cloud resources, and the Workshop 2 environment separately. If you leave early, skip resources you never created. Follow the steps that apply to resources you own.

If you lost terminal A, restore the [case and workshop paths](../01-environment-setup/README.md#1-prepare-the-cli) in a new Bash shell on the same host. For the AWS lab, restore the original AWS profile or instance role and any [table settings](../01-environment-setup/README.md#4-prepare-the-results-table-aws-only). For a self-paced EKS cluster, restore the [Workshop 2 shell settings](../../02-5g-core-on-eks/01-eks-cluster/self-paced.md#2-launch-the-prerequisites) and verify the dedicated kubeconfig and API relay before using kubectl.

## 1. Save the reports

```bash
echo "${CASES:?Use the original lab shell}"
find "$CASES" -name report.json -print
```

Review each case directory and any model readiness checks. Retain the request, intent, gap, plan, decision if applicable, and receiver evidence according to lab policy. Keep topology files, raw probe output and model responses private. Copy only the selected files to approved storage and check that you can open them. The directory under `$HOME` remains on the host until you remove it.

Return to the repository. Keep your local evidence until you have verified any AWS cleanup.

```bash
cd "$WS3/../.."
```

**Offline-only participants** can remove the reviewed case directories using a file manager and finish here. Live participants who also ran chapter 09 replay must still complete the following steps.

## 2. Check the table owner (AWS only)

Do not delete an event table or a table shared with another team. If you created a new table for this workshop, first export any reports you need. Compare the following output with the account, Region, and table ARN recorded in chapter 01.

```bash
aws sts get-caller-identity
echo "$AWS_REGION $TABLE_NAME"
aws dynamodb describe-table --region "$AWS_REGION" --table-name "$TABLE_NAME" \
  --query '[Table.TableArn,Table.TableStatus,Table.CreationDateTime]'
```

Only after confirming that this is your dedicated, disposable table, run the following block. [Deleting the table](https://docs.aws.amazon.com/cli/latest/reference/dynamodb/delete-table.html) removes every stored report in it.

```bash
aws dynamodb delete-table --region "$AWS_REGION" --table-name "$TABLE_NAME" \
  --query TableDescription.TableStatus
aws dynamodb wait table-not-exists --region "$AWS_REGION" --table-name "$TABLE_NAME"
```

The first command should report `DELETING`. After the waiter succeeds, check the same name and Region again.

```bash
aws dynamodb describe-table --region "$AWS_REGION" --table-name "$TABLE_NAME" \
  --query Table.TableStatus
```

Expect `ResourceNotFoundException`. A returned table status means the table still exists. An access error leaves deletion unverified.

## 3. Stop publishing and review charges

The CLI publishes only when you run `lab publish`. There is no recurring job or dedicated model endpoint. Stop submitting measurements. CloudWatch [retains metric data](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/cloudwatch_concepts.html) according to its retention policy. Review custom metric, inference, and storage charges. Remove only workshop-specific IAM grants that you created and are authorized to remove.

## 4. Release the 5G environment

Removing the results table leaves the cluster and its workers running. Wait for any active 30-second test to finish.

- **Continuing directly to the live [Workshop 4 lab](../../04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md)** — Keep the dedicated cluster, UE, and any API relay running. Preserve the original shell and finish infrastructure cleanup after that lab. Charges continue while the resources exist.
- **Finished with your own EKS lab** — Stop the UE in terminal B. Keep the API relay active until you remove the workloads. Follow [Workshop 2 cleanup](../../02-5g-core-on-eks/09-cleanup/README.md) using the original `TF`, `KUBECONFIG`, and `NS`. If you created a prerequisite CloudFormation stack, remove it **after** Terraform finishes and verify the NAT gateway, public IP allocation, relay, and worker resources are gone.
- **Hosted event** — Follow the organizer's instructions and leave shared infrastructure in place.

After verifying cleanup, check that the reports you saved are readable. Remove only the reviewed Workshop 3 case and preflight directories under `$CASES` using your file manager.

**Checkpoint** — Account for the results table, any lab-only grants, and the EKS workers. You have translated one request, examined a plan, and reported what the receiver actually measured.

## Next workshop

Continue with [Workshop 4 · Agentic 5G with Bedrock AgentCore](../../04-agentic-5g-with-bedrock-agentcore/README.md). Check its prerequisites before you release an environment you plan to reuse, since a running cluster keeps incurring charges. You will take new measurements there.

[← Previous](../09-smart-city-scenarios/README.md) · [Return to all workshops](../../README.md)

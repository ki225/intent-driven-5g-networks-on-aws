[Workshop 3 home](../README.md) · 10 · 10 min

# Clean up resources

End the exercise by checking local evidence, cloud resources, and the Workshop 2 environment separately. Follow the steps that apply to resources you own.

## 1. Save the reports

```bash
echo "${CASES:?Use the original lab shell}"
find "$CASES" -name report.json -print
```

Review each case directory. Retain the request, intent, gap, plan, decision if applicable, and receiver evidence according to lab policy. Keep topology files, raw probe output and model responses private. Copy only the selected files to approved storage and check that you can open them. Temporary directories may be cleared when the host restarts.

**Offline-only participants** can finish here. To remove local files, return to the repository and remove only your reviewed case directories using your file manager. Live participants who also ran chapter 09 replay must still complete the following steps.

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

The first command should report `DELETING`. Check that the waiter finishes successfully. If the table belongs to the organizer, leave it in place.

## 3. Stop publishing and review charges

The CLI publishes only when you run `lab publish`. There is no recurring job or dedicated model endpoint. Stop submitting measurements. CloudWatch [retains metric data](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/cloudwatch_concepts.html) according to its retention policy. Review custom metric, inference, and storage charges. Remove only workshop-specific IAM grants that you created and are authorized to remove.

## 4. Release the 5G environment

If you are proceeding directly to the live [Workshop 4 lab](../../04-agentic-5g-with-bedrock-agentcore/assets/NETWORK.md), keep the dedicated cluster and UE running, and complete cluster cleanup after that lab. Otherwise, wait for any active 30-second test to finish. Stop the UE in terminal B. If you created the EKS lab, return to your repository and follow [Workshop 2 cleanup](../../02-5g-core-on-eks/09-cleanup/README.md) with its original `TF`, `KUBECONFIG`, and namespace. For a hosted event, follow the organizer's instructions. Removing the results table leaves the cluster and its workers running.

```bash
cd "$WS3/../.."
```

**Checkpoint** — Account for the results table, any lab-only grants, and the EKS workers. You have translated one request, examined a plan, and reported what the receiver actually measured.

## Next workshop

Continue with [Workshop 4 · Agentic 5G with Bedrock AgentCore](../../04-agentic-5g-with-bedrock-agentcore/README.md). Check its prerequisites before you release an environment you plan to reuse, since a running cluster keeps incurring charges. You will take new measurements there.

[← Previous](../09-smart-city-scenarios/README.md) · [Return to all workshops](../../README.md)

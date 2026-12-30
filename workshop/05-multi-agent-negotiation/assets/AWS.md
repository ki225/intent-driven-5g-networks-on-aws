[Workshop 5](../README.md) · Live setup

# Deploy the negotiation agents

Use this page on your second pass after completing the chapter 06 replay and returning to chapter 04. Stay in `CASES5` in the controller terminal. Keep the network terminal, API relay and two UE sessions open. Use the same Region and a lab profile with deployment and controller permissions. See the [Workshop 4 permissions and tool versions](../../04-agentic-5g-with-bedrock-agentcore/assets/CLOUD.md#prerequisites). This path uses an already authorized operator. Never attach controller permissions to the relay or worker roles.

## 1. Build the two archives

Use Linux or WSL with AWS CLI v2, Python 3.10+, uv, zip and a model approved for regional streaming tool use and temperature zero. The example uses Amazon Nova Pro in `us-east-1`. Check the model ID with the organizer before running a billable test.

```bash
aws sts get-caller-identity
echo "${AWS_REGION:?Use the EKS Region}"
export MODEL_ID=amazon.nova-pro-v1:0
aws bedrock get-foundation-model --model-identifier "$MODEL_ID" \
  --query 'modelDetails.[modelLifecycle.status,inferenceTypesSupported]'
```

Check the account and Region. Look for `ACTIVE` and `ON_DEMAND`. The smoke test checks actual access. The [package script](package.sh) copies the Workshop 4 signed MCP client into the runtime alongside the [five roles](agent.py). It builds for Linux ARM64, even on an x86 laptop.

```bash
export BUILD5=$(mktemp -d "$HOME/city5-build.XXXXXX")
bash "$W5/assets/package.sh" "${BUILD5:?}"
uv venv --python 3.13 "$BUILD5/controller"
source "$BUILD5/controller/bin/activate"
uv pip install 'boto3==1.45.9'
```

## 2. Deploy a dedicated stack

Use the [Workshop 4 template](../../04-agentic-5g-with-bedrock-agentcore/assets/aws/template.yaml) with a fresh runtime, table, tool and Gateway. Leave any earlier stack untouched. Record the names and paths for cleanup. Run each block only once and stop on any failure.

```bash
SUFFIX5=$(python3 -c 'import secrets; print(secrets.token_hex(5))')
export STACK5="city5-${SUFFIX5:?}"
export BUCKET5="$STACK5-$AWS_REGION"
RECORD5=$(mktemp "${CASES5:?}/deployment.XXXXXX")
echo "Private deployment record: ${RECORD5:?}"
printf 'Region=%s\nStack=%s\nBucket=%s\nBuild=%s\n' \
  "$AWS_REGION" "$STACK5" "$BUCKET5" "$BUILD5" | tee "$RECORD5"
aws s3 mb "s3://$BUCKET5" --region "$AWS_REGION"
```

If bucket creation fails, do not use or remove that bucket.

```bash
aws s3 cp "$BUILD5/agent.zip" "s3://$BUCKET5/agent.zip"
aws s3 cp "$BUILD5/tool.zip" "s3://$BUCKET5/tool.zip"
aws s3 ls "s3://$BUCKET5/"
```

Confirm both uploads before deploying. The stack creates one table for all smoke and live cases. Reuse the stack if you repeat a case.

```bash
aws cloudformation deploy --region "$AWS_REGION" --stack-name "$STACK5" \
  --template-file "$W4/aws/template.yaml" --capabilities CAPABILITY_IAM \
  --parameter-overrides ModelId="$MODEL_ID" RuntimeName="city5_$SUFFIX5" \
    CodeBucket="$BUCKET5" CodeKey=agent.zip ToolKey=tool.zip
```

Do not proceed until the stack reports `CREATE_COMPLETE`. For a failed deployment, inspect stack events and [remove your resources](#4-delete-the-stack-and-archives).

```bash
output5() {
  aws cloudformation describe-stacks --stack-name "$STACK5" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text
}
export CITY5G_TABLE=$(output5 TableName)
export CITY5G_RUNTIME_ARN=$(output5 RuntimeArn)
TOOL5=$(aws cloudformation describe-stack-resource --stack-name "$STACK5" \
  --logical-resource-id Tool --query StackResourceDetail.PhysicalResourceId --output text)
SID5=$(aws cloudformation describe-stacks --stack-name "$STACK5" \
  --query 'Stacks[0].StackId' --output text)
printf 'StackId=%s\nFunction=%s\nTable=%s\nRuntime=%s\n' \
  "$SID5" "$TOOL5" "$CITY5G_TABLE" "$CITY5G_RUNTIME_ARN" | tee -a "${RECORD5:?}"
```

Check that all four values belong to this deployment. Stop if any are empty or `None`. Keep the values private. An existing operator needs `dynamodb:PutItem` on this table and `bedrock-agentcore:InvokeAgentRuntime` on this runtime and its endpoints. The generated host policy lists the resources. If you lack access, ask the organizer for a lab identity.

## 3. Check the five roles

```bash
python3 -B "$W5/assets/lab.py" smoke
```

This uses a fictional snapshot and real, billable agents. No traffic runs. Check that the top-level `snapshot` in `negotiation.json` matches `snapshot.json` and that its ID matches the report's `snapshot_id`. Votes can differ from [the replay](../README.md#06--follow-a-negotiation).

Expect `AGREED` when both owners accept the same offer in the same round. Confirm that `agreement_id` matches the snapshot ID before continuing. A valid `REJECT` ends the negotiation with `ESCALATED` and no agreement file. Review the votes and stop before the live trial. A smoke test produces no receiver verification.

The controller allows a 110-second Runtime read timeout. The 180-second snapshot age limit also includes operator review. A timeout produces `INCONCLUSIVE`. The controller does not restart the negotiation. Within a vote, Strands may ask the model again to obtain a structured answer.

### Troubleshoot an inconclusive smoke test

For a Runtime error, compare the recent Runtime and Lambda logs. Keep the output private. A missing Lambda log group can mean the request never reached the tool.

```bash
RUNTIME5=${CITY5G_RUNTIME_ARN##*/}
LOG5=$(aws logs describe-log-groups \
  --log-group-name-prefix "/aws/bedrock-agentcore/runtimes/${RUNTIME5:?}" \
  --query 'logGroups[].logGroupName' --output text)
aws logs tail "${LOG5:?Check the Runtime log group}" --since 10m --format short
aws logs tail "/aws/lambda/${TOOL5:?}" --since 10m --format short
```

Look for `role`, `round`, `stage`, `reason` and the error type. Round 0 covers the RAN and core checks.

| Stage | Reason | Check |
| --- | --- | --- |
| `read` | `gateway`, `tool_status`, `call_id` | Gateway access, Lambda execution and tool response ID |
| `snapshot` | `decode`, `snapshot_id`, `changed` | Tool response format, saved snapshot ID and values |
| `model` | `structured_output` | Model access, Region and structured response |
| `vote` | `not_allowed` | The vote must belong to the allowed choices for that role and round. |

After correcting the issue, rerun only the smoke command to create a fresh snapshot.

[Continue to the live trial →](../README.md#07--review-and-run-the-agreement)

## 4. Delete the stack and archives

Complete this after [chapter 10](../README.md#10--clean-up) tells you to return here. Export any evidence you need first. If the shell closed, use the private `deployment.*` file in `CASES5` to restore `AWS_REGION`, `STACK5`, `BUCKET5`, `BUILD5`, `SID5`, `TOOL5`, `CITY5G_TABLE`, and `CITY5G_RUNTIME_ARN`. If deployment stopped before recording the stack ID, check the stack's **Resources** and **Events** tabs to recover the ID and physical names. Operate only on resources you created.

```bash
aws sts get-caller-identity
echo "$AWS_REGION ${STACK5:?} ${BUCKET5:?}"
aws cloudformation describe-stacks --stack-name "$STACK5" \
  --query 'Stacks[0].[StackId,StackStatus,Outputs]'
aws s3 ls "s3://$BUCKET5/"
```

Match the original stack ID, account, Region, table and bucket. Only after confirming ownership, delete the stack by ID. This deletes every stored snapshot.

```bash
aws cloudformation delete-stack --stack-name "${SID5:?}"
aws cloudformation wait stack-delete-complete --stack-name "$SID5"
aws cloudformation list-stack-resources --stack-name "$SID5" \
  --query 'StackResourceSummaries[].[LogicalResourceId,ResourceStatus]' --output table
```

Expect `DELETE_COMPLETE` for all nine resources after a full deployment. Verify the Runtime, its identity, Gateway, function, table, roles and managed policy are absent. On failure inspect stack events before retrying. Remove only the two uploaded objects and the empty lab bucket.

```bash
aws s3 rm "s3://${BUCKET5:?}/agent.zip"
aws s3 rm "s3://$BUCKET5/tool.zip"
aws s3 rb "s3://$BUCKET5"
aws s3api head-bucket --bucket "$BUCKET5"
```

Expect a `404` on the last call. A permissions error leaves deletion unverified. Look for the two log groups by their original names.

```bash
RUNTIME5=${CITY5G_RUNTIME_ARN##*/}
for prefix in "/aws/lambda/${TOOL5:?}" "/aws/bedrock-agentcore/runtimes/${RUNTIME5:?}"; do
  aws logs describe-log-groups --log-group-name-prefix "$prefix" --query 'logGroups[].logGroupName'
done
```

For each confirmed lab group, use `aws logs delete-log-group --log-group-name NAME` with its exact name. Repeat the listing and check that the groups are gone. Run `deactivate`, remove only your recorded build directory and [finish the network cleanup](../README.md#10--clean-up).

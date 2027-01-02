[Workshop 5 · Chapter 04](../README.md#04--give-the-agents-the-same-evidence) · Second pass · Live setup

# Deploy the negotiation agents

This page is for your second pass only. Start from [chapter 04](../README.md#04--give-the-agents-the-same-evidence) after you complete the [chapter 06 replay](../README.md#06--follow-a-negotiation). Stay in `CASES5` in the controller terminal. Keep the network terminal, API relay and two UE sessions open. Use the same Region and a lab profile with deployment and controller permissions. See the [Workshop 4 permissions and tool versions](../../04-agentic-5g-with-bedrock-agentcore/assets/CLOUD.md#prerequisites). This path uses an already authorized operator. Never attach controller permissions to the relay or worker roles.

## 1. Build the two archives

Use Linux or WSL with AWS CLI v2, Python 3.10+, uv, zip and a model approved for regional streaming tool use and temperature zero. This example calls OpenAI gpt-oss-120b directly through Amazon Bedrock in `us-east-1` using your AWS identity. No separate OpenAI API key is needed. Use only a model your lab is authorized to invoke in its Region. Confirm access with the organizer before running a billable test.

Check the local tools first. The block should print no `Missing` or `CRLF` lines.

```bash
for tool in aws python3 uv zip; do
  command -v "$tool" >/dev/null || echo "Missing: $tool"
done
aws --version
python3 --version
if grep -q $'\r' "$W5/assets/package.sh"; then echo "CRLF in package.sh"; fi
export AWS_PAGER=""
```

Install any missing tool before continuing. `AWS_PAGER=""` stops the AWS CLI from opening a pager.

A `CRLF` line means that the script has Windows line endings, and Bash fails at `set -euo pipefail`. Clone the repository again into a new directory in the WSL file system with `git clone -c core.autocrlf=false <repository-url>`. From its root, set `W5` and `W4` again as in [chapter 01](../README.md#01--prepare-the-lab). Keep your `CASES5` value and run `cd "${CASES5:?}"`.

Then check the account, Region and model.

```bash
aws sts get-caller-identity
echo "${AWS_REGION:?Use the EKS Region}"
export MODEL_ID=openai.gpt-oss-120b-1:0
aws bedrock get-foundation-model --model-identifier "$MODEL_ID" \
  --query 'modelDetails.[modelLifecycle.status,inferenceTypesSupported]'
```

Check the account and Region. Look for `ACTIVE` and `ON_DEMAND`. The smoke test checks actual access. The [package script](package.sh) copies the Workshop 4 signed MCP client into the runtime alongside the [five roles](agent.py). It builds for Linux ARM64, even on an x86 laptop.

For this exact model ID, Workshop 5 sets `reasoning_effort` to `low` and allows up to 2,048 output tokens per model call. This leaves room for a complete structured answer while limiting time spent on reasoning. Other model IDs keep the Workshop 4 settings.

Build the archives. If Python 3.13 is not installed, `uv venv` may download it, which needs network access.

```bash
export BUILD5=$(mktemp -d "$HOME/city5-build.XXXXXX")
bash "$W5/assets/package.sh" "${BUILD5:?}"
uv venv --python 3.13 "$BUILD5/controller"
source "$BUILD5/controller/bin/activate"
uv pip install 'boto3==1.45.9'
```

## 2. Deploy a dedicated stack

Use the [Workshop 4 template](../../04-agentic-5g-with-bedrock-agentcore/assets/aws/template.yaml) with a fresh runtime, table, tool and Gateway. Leave any earlier stack untouched. Record the names and paths for cleanup. Run each block only once and stop on any failure.

Use the default IAM-authenticated Gateway for this exercise. Skip the optional Workshop 4 policy lab. The deployment below creates its own Gateway and needs no Policy Engine from another workshop. The Runtime uses one IAM role to call `get_snapshot` for all five agents. The controller keeps the Kubernetes credentials on the operator's host.

```bash
SUFFIX5=$(python3 -c 'import secrets; print(secrets.token_hex(5))')
export STACK5="city5-${SUFFIX5:?}"
export BUCKET5="$STACK5-$AWS_REGION"
RECORD5=$(mktemp "${CASES5:?}/deployment.XXXXXX")
echo "Private deployment record: ${RECORD5:?}"
printf '%s=%s\n' AWS_REGION "$AWS_REGION" SUFFIX5 "$SUFFIX5" STACK5 "$STACK5" \
  BUCKET5 "$BUCKET5" BUILD5 "$BUILD5" | tee "$RECORD5"
unset BUCKET_CREATED
if aws s3 mb "s3://$BUCKET5" --region "$AWS_REGION"; then
  BUCKET_CREATED=yes
  echo "BUCKET_CREATED=$BUCKET_CREATED" | tee -a "$RECORD5"
fi
```

Continue only if the output includes `BUCKET_CREATED=yes`. If bucket creation fails, do not use or remove that bucket. The record uses the same names as your shell variables, so you can [restore them](#restore-the-variables) later. Do not add credentials to it.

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
printf '%s=%s\n' SID5 "$SID5" TOOL5 "$TOOL5" CITY5G_TABLE "$CITY5G_TABLE" \
  CITY5G_RUNTIME_ARN "$CITY5G_RUNTIME_ARN" | tee -a "${RECORD5:?}"
```

Check that all four values belong to this deployment. Stop if any are empty or `None`. Keep the values private. An existing operator needs `dynamodb:PutItem` on this table and `bedrock-agentcore:InvokeAgentRuntime` on this runtime and its endpoints. The generated host policy lists the resources. If you lack access, ask the organizer for a lab identity.

## 3. Check the five roles

```bash
python3 -B "$W5/assets/lab.py" smoke
```

This uses a fictional snapshot and real, billable agents. No traffic runs. Keep the directory printed after `Case`. Offers, counteroffers and votes can differ from [the replay](../README.md#06--follow-a-negotiation).

The last line reports the status. A smoke test produces no receiver verification.

| Status | Meaning | Next step |
| --- | --- | --- |
| `AGREED` | Both owners accepted the same pair in the same round. | Check the saved agreement below before continuing. |
| `ESCALATED` | An owner rejected, three rounds ended without agreement, or a domain check returned `HOLD`. There is no agreement file. | Review `negotiation.json`. This can be a valid decision. You may try one new billable smoke test on the same stack. If there is still no agreement, [clean up](../README.md#10--clean-up). |
| `REMEASURE` | The snapshot was more than 180 seconds old when the agreement was checked. | Run the smoke command again. |
| `INCONCLUSIVE` | The test did not finish. The error is printed above the status. | Follow [the troubleshooting steps](#troubleshoot-an-inconclusive-smoke-test). |

**Only for `AGREED`**, run the [chapter 06 helper](../README.md#06--follow-a-negotiation) and paste the smoke case directory at the prompt. If you reopened your shell, repeat the function definition first.

```bash
inspect_trial
```

Expect `smoke AGREED`, matching snapshot and agreement IDs, two final acceptances on the same offer, and no receiver measurement. Keep the controller environment active. [Continue to chapter 07 for a fresh live negotiation →](../README.md#07--review-and-run-the-agreement)

### Invalid numbers from an agent

For the [single correction allowed in chapter 03](../README.md#03--inspect-the-five-roles), look for the following reasons in the Runtime logs.

| Rule | The proposed pair |
| --- | --- |
| `repeated_offer` | Was already offered. |
| `over_budget` | Totals more than 7,200 Kbit/s. |
| `outside_limits` | Has a rate below its minimum or above its request. |

If a run stops on a numeric rule, keep the logs private and run the smoke command once more. This is a new billable run. If it stops again, report the diagnostic to the organizer and [clean up](../README.md#10--clean-up). Do not relax the limits or edit an agent's rates.

### Troubleshoot an inconclusive smoke test

Start with the error printed by the controller. It allows a 110-second Runtime read timeout and does not restart the negotiation. Within a vote, Strands may ask the model again to obtain a structured answer.

| Error text | Check |
| --- | --- |
| `Set CITY5G_TABLE`, `Set CITY5G_RUNTIME_ARN` or `Set AWS_REGION` | [Restore the variables](#restore-the-variables). |
| `ModuleNotFoundError` | Run `source "$BUILD5/controller/bin/activate"`. |
| `MaxTokensReachedException` in the Runtime logs | The model reached its output limit before completing its answer. Check the deployed model ID and [Runtime settings](agent.py). The controller cannot use a partial vote. |
| `AccessDenied` before the Runtime starts | Check the operator's table write and Runtime invocation permissions in step 2. |
| A snapshot read fails inside the Runtime | Check this stack's Runtime → Gateway → Lambda → DynamoDB permissions and the logs below. A failed read stops the vote. Preserve the error separately from an owner's `REJECT`. |
| A Runtime error or a timeout | Read the logs below. |

For a Runtime error, compare the recent Runtime and Lambda logs. Keep the output private. A missing Lambda log group can mean the request never reached the tool.

```bash
RUNTIME5=${CITY5G_RUNTIME_ARN##*/}
LOG5=$(aws logs describe-log-groups \
  --log-group-name-prefix "/aws/bedrock-agentcore/runtimes/${RUNTIME5:?}" \
  --query 'logGroups[].logGroupName' --output text)
aws logs tail "${LOG5:?Check the Runtime log group}" --since 10m --format short
aws logs tail "/aws/lambda/${TOOL5:?}" --since 10m --format short
```

Look for `role`, `round`, `stage`, `reason` and the error type. Round 0 covers the RAN and core checks. A line with `action=correct` records a correction attempt, not a final failure.

| Stage | Reason | Check |
| --- | --- | --- |
| `read` | `gateway`, `tool_status`, `call_id` | Gateway access, Lambda execution and tool response ID |
| `snapshot` | `decode`, `snapshot_id`, `changed`, `expired` | Tool response format, saved snapshot ID and values. `expired` means that the snapshot was too old for a correction. It ends as `INCONCLUSIVE`, not `REMEASURE`. |
| `model` | `structured_output` | Model access, Region and structured response |
| `vote` | A numeric rule or `not_allowed` | For a numeric rule, see [invalid numbers](#invalid-numbers-from-an-agent). Domain advice must be a listed value. `ACCEPT` and `REJECT` must carry zero rates. |

If a response was truncated, the run ends as `INCONCLUSIVE`. The numeric correction applies only to a complete pair. Never reconstruct missing rates or votes from the logs. After correcting a setup or access issue, rerun only the smoke command to create a fresh snapshot.

## 4. Delete the stack and archives

Complete this after [chapter 10](../README.md#10--clean-up) tells you to return here, or after a failed deployment. Export any evidence you need first. Operate only on resources you created.

### Restore the variables

Skip this if your original shell is still open. Otherwise, find your record. Use the `CASES5` path that you saved in chapter 01.

```bash
ls -d "$HOME"/city5-cases.*
ls "$HOME"/city5-cases.*/deployment.*
```

Set `RECORD5` to the one file that belongs to this deployment. The loop reads only the listed names as text. It does not execute the file.

```bash
RECORD5="$HOME/city5-cases.REPLACE/deployment.REPLACE"
unset AWS_REGION SUFFIX5 STACK5 BUCKET5 BUCKET_CREATED BUILD5 SID5 TOOL5 CITY5G_TABLE CITY5G_RUNTIME_ARN RUNTIME5
unset GATEWAY5 GATEWAY_IDENTITY5 RUNTIME_IDENTITY5
while IFS='=' read -r key value; do
  case $key in
    AWS_REGION|SUFFIX5|STACK5|BUCKET5|BUCKET_CREATED|BUILD5|SID5|TOOL5|CITY5G_TABLE|CITY5G_RUNTIME_ARN|GATEWAY5|RUNTIME5|GATEWAY_IDENTITY5|RUNTIME_IDENTITY5)
      printf -v "$key" '%s' "$value"
      export "$key" ;;
  esac
done < "${RECORD5:?}"
export CASES5=$(dirname "$RECORD5") AWS_PAGER=""
```

Select your AWS profile or role again. To run the smoke or live command, also set `W5` and `W4` from the repository root as in [chapter 01](../README.md#01--prepare-the-lab), activate `"$BUILD5/controller/bin/activate"`, and return to `CASES5`. For a live run, also [set `KUBECONFIG`, `CTX` and the other Workshop 2 exports again](../README.md#aws-only--prepare-the-network-on-the-second-pass).

### Find what was created

```bash
aws sts get-caller-identity
echo "${AWS_REGION:?} ${STACK5:?} ${BUCKET5:?} ${BUCKET_CREATED:-not recorded}"
aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$STACK5" \
  --query 'Stacks[0].[StackId,StackStatus,Outputs]'
aws s3 ls "s3://$BUCKET5/"
```

| What you find | What to do |
| --- | --- |
| Bucket creation failed | Leave the bucket alone. Go to [local files](#remove-local-files). |
| The bucket is yours, and the stack `does not exist` | Check the account, Region and CloudFormation console. If you never created the stack, skip to [the bucket](#delete-the-archives-and-bucket). |
| The stack exists, including a failed or rolled-back stack | Delete the stack, then the bucket. |
| Access denied or another error | Stop. This does not prove that a resource is absent. |

Delete the bucket only if you created it, shown by `BUCKET_CREATED=yes` or your original terminal output.

### Record the Gateway and Runtime identities

If `SID5` was not recorded, check the stack's name, creation time, **Resources** and **Events**. Then set `SID5` to its stack ID. Note the physical names, including the function and Runtime, before you delete it.

Check the Gateway and Runtime separately. Each has a workload identity. Use the controller's boto3 environment for these lookups because some AWS CLI versions lack the AgentCore commands. For a partial deployment, run only the lookups for components you created. If a component already rolled back, keep any earlier record of its identity.

```bash
identity5() {
  "${BUILD5:?}/controller/bin/python" -I -B - "${AWS_REGION:?}" "$1" "${2:?}" <<'PY'
import sys
import boto3

region, kind, resource_id = sys.argv[1:]
client = boto3.client("bedrock-agentcore-control", region_name=region)
if kind == "Gateway":
    reply = client.get_gateway(gatewayIdentifier=resource_id)
elif kind == "Runtime":
    reply = client.get_agent_runtime(agentRuntimeId=resource_id)
else:
    raise SystemExit("Expected Gateway or Runtime")
print(reply["workloadIdentityDetails"]["workloadIdentityArn"])
PY
}
```

For the Gateway, record its physical ID and identity ARN.

```bash
GATEWAY5=$(aws cloudformation describe-stack-resource --stack-name "${SID5:?}" \
  --logical-resource-id Gateway --query StackResourceDetail.PhysicalResourceId --output text) &&
  GATEWAY_IDENTITY5=$(identity5 Gateway "$GATEWAY5") &&
  printf '%s=%s\n' GATEWAY5 "$GATEWAY5" GATEWAY_IDENTITY5 "$GATEWAY_IDENTITY5" | tee -a "${RECORD5:?}"
```

For the Runtime, use the ID at the end of the saved ARN. If the ARN was never recorded, set `RUNTIME5` to the Runtime ID from the stack first.

```bash
if [[ -n ${CITY5G_RUNTIME_ARN:-} ]]; then RUNTIME5=${CITY5G_RUNTIME_ARN##*/}; fi
RUNTIME_IDENTITY5=$(identity5 Runtime "${RUNTIME5:?}") &&
  printf '%s=%s\n' RUNTIME5 "$RUNTIME5" RUNTIME_IDENTITY5 "$RUNTIME_IDENTITY5" | tee -a "${RECORD5:?}"
```

Check that both workload identity ARNs match your account and Region. If a lookup fails, inspect the corresponding resource in the AgentCore console and check its identity before proceeding. A missing ARN leaves identity cleanup unverified.

### Delete the stack

Match the stack ID, account, Region, table and bucket with your record. Only after confirming ownership, delete the stack by ID. This deletes every stored snapshot.

```bash
aws cloudformation delete-stack --stack-name "${SID5:?}"
aws cloudformation wait stack-delete-complete --stack-name "$SID5"
aws cloudformation list-stack-resources --stack-name "$SID5" \
  --query 'StackResourceSummaries[].[LogicalResourceId,ResourceStatus]' --output table
```

Expect `DELETE_COMPLETE` for all nine resources after a full deployment. A partial deployment lists fewer. On failure inspect stack events before retrying.

Check the physical names in the console, including the roles and managed policy. Verify the function and table by name. Each command should report `ResourceNotFoundException`. Skip a command if that resource was never created.

```bash
aws lambda get-function --function-name "${TOOL5:?}"
aws dynamodb describe-table --table-name "${CITY5G_TABLE:?}"
```

Verify the recorded Gateway, Runtime and both workload identities. The identity name is the last part of its ARN.

```bash
"${BUILD5:?}/controller/bin/python" -I -B - "${AWS_REGION:?}" "${GATEWAY5:-}" "${RUNTIME5:-}" \
  "${GATEWAY_IDENTITY5:-}" "${RUNTIME_IDENTITY5:-}" <<'PY'
import sys

import boto3
from botocore.exceptions import ClientError

region, gateway, runtime, gateway_arn, runtime_arn = sys.argv[1:]
client = boto3.client("bedrock-agentcore-control", region_name=region)

def check(label, lookup, **params):
    if any(value in ("", "None") for value in params.values()):
        print(label, "SKIPPED (missing identifier)")
        return
    try:
        lookup(**params)
    except ClientError as error:
        code = error.response["Error"]["Code"]
        print(label, "ABSENT" if code == "ResourceNotFoundException" else f"UNVERIFIED: {code}")
    else:
        print(label, "STILL PRESENT")

check("Gateway", client.get_gateway, gatewayIdentifier=gateway)
check("Runtime", client.get_agent_runtime, agentRuntimeId=runtime)
for label, arn in (("Gateway identity", gateway_arn), ("Runtime identity", runtime_arn)):
    name = arn.rsplit("/", 1)[-1] if "/workload-identity/" in arn else ""
    check(label, client.get_workload_identity, name=name)
PY
```

Expect four `ABSENT` results after a full deployment. Only `ResourceNotFoundException` confirms removal for each recorded name. Investigate any other result for a component you created. Leave shared identities untouched.

### Delete the archives and bucket

List the bucket first. Run this command on its own and read the result.

```bash
aws s3 ls "s3://${BUCKET5:?}/"
```

Continue only if the bucket is yours and the list is empty or shows only `agent.zip` and `tool.zip`. If the command fails or you see any other object, stop and check ownership. Then remove only those two objects and the empty lab bucket.

```bash
aws s3 rm "s3://${BUCKET5:?}/agent.zip"
aws s3 rm "s3://$BUCKET5/tool.zip"
aws s3 rb "s3://$BUCKET5"
aws s3api head-bucket --bucket "$BUCKET5"
```

Expect a `404` on the last call. A permissions error leaves deletion unverified.

### Delete the log groups

Check each log group separately, even if only the function or the Runtime was created. If a name was not recorded, set `TOOL5` or `RUNTIME5` from the physical names that you noted from the stack. Skip the check for a resource that was never created.

For the function:

```bash
aws logs describe-log-groups --log-group-name-prefix "/aws/lambda/${TOOL5:?}" \
  --query 'logGroups[].logGroupName'
```

For the Runtime:

```bash
aws logs describe-log-groups \
  --log-group-name-prefix "/aws/bedrock-agentcore/runtimes/${RUNTIME5:?}" \
  --query 'logGroups[].logGroupName'
```

For each confirmed lab group, use `aws logs delete-log-group --log-group-name NAME` with its exact name. Repeat the listing and check that the groups are gone.

### Remove local files

If the virtual environment is active, run `deactivate`. Remove only your recorded build directory. Keep the deployment record until you have verified every deletion. Then [finish the network cleanup](../README.md#10--clean-up).

**Cleanup is complete when** the stack shows `DELETE_COMPLETE` or was never created, your bucket returns `404` or was never created, the listed resources and log groups are absent, and the local directories are gone.

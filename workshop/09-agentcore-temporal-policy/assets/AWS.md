[Workshop 9](../README.md) · [Read the permit](../README.md#05-read-the-permit) · [Clean up](#5-clean-up)

# Test a change with two AWS identities

Use a disposable stack for one pair of learners. All calls in this guide
target the same AWS account and Region. Budget for AgentCore Gateway and
Policy, Lambda, CloudWatch Logs and DynamoDB. Allow five uninterrupted
minutes for each request and review.

## 1. Prepare the two callers

Choose two different IAM role or user ARNs in the sandbox. Give the
operator and reviewer separate authenticated shells. Use the underlying
IAM ARN, including any path, for each trusted principal. An STS session
ARN cannot be used as a template parameter.

| Caller | Required access |
| --- | --- |
| Deployer | Create and remove the resources in [template.yaml](aws/template.yaml), pass the service roles, manage the Gateway and [policies](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html) and inspect the workload identity |
| Operator | Describe this stack and assume its `Operator` role |
| Reviewer | Describe this stack and assume its `Approver` role |

Use a separate deployment identity if possible. Keep deployment permissions
away from both test roles. The stack rejects identical trusted ARNs. The
organizer must also ensure the two people cannot switch into each other's
identities. If you have only one identity, complete [replay](../README.md#04-replay-the-changes).

**Each participant** starts in `workshop/09-agentcore-temporal-policy/assets`
with Bash, AWS CLI v2, Python 3.11 and their own authenticated lab profile.
Choose a [supported Region](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html).
This example uses US East (N. Virginia).

```bash
umask 077
export AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
aws sts get-caller-identity
WORK9=$(mktemp -d "$HOME/city9.XXXXXX")
python3 -m venv "${WORK9:?}/env"
PY9="$WORK9/env/bin/python"
"$PY9" -m pip install boto3==1.45.11
declare -p WORK9 PY9 AWS_REGION AWS_DEFAULT_REGION
if [[ -n ${AWS_PROFILE:-} ]]; then declare -p AWS_PROFILE; else echo 'unset AWS_PROFILE'; fi
```

Check the account and principal. Save the printed declarations privately
for reconnection. Stop on any unexpected result. Keep the identities separate
when reopening shells. Never exchange credentials.

## 2. Deploy the stack

**Deployer only.** Start in `assets` with the same setup. Record the stack
name before creation so that you can find a partial deployment.

```bash
STACK9="w9$("$PY9" -c 'import uuid; print(uuid.uuid4().hex[:12])')"
echo "$STACK9"
"$PY9" -B aws/render.py > "$WORK9/stack.yaml"
aws cloudformation validate-template --template-body "file://$WORK9/stack.yaml"
```

Open the generated file. [render.py](aws/render.py) embeds the Lambda code
and three Dogwood statements. Check the following before deploying.

1. `SessionAccess` grants the Gateway [workload token access](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html)
   after the Gateway ID is known. Inspect both the directory and identity ARNs.
2. `Target` declares the two required output fields. `Apply` and `LimitAttempts`
   use [Definition.Policy](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-bedrockagentcore-policy-policydefinition.html).
   All rules must validate before the operator receives Gateway access.
3. The reviewer reads `change#` records and writes `approval#` records.
   The Lambda role can read approvals but cannot write them.

Paste the block, then enter both trusted IAM ARNs.

```bash
{
  read -r -p 'Operator IAM ARN: ' TESTER9
  read -r -p 'Reviewer IAM ARN: ' APPROVER9
  SID9=$(aws cloudformation create-stack --stack-name "${STACK9:?}" \
    --template-body "file://$WORK9/stack.yaml" --capabilities CAPABILITY_IAM \
    --parameters "ParameterKey=TesterArn,ParameterValue=${TESTER9:?}" \
                 "ParameterKey=ApproverArn,ParameterValue=${APPROVER9:?}" \
    --query StackId --output text) &&
  declare -p SID9
}
```

Record the ARN immediately. Keep the stack name if the call failed.

```bash
aws cloudformation wait stack-create-complete --stack-name "${SID9:?}" &&
  aws cloudformation describe-stacks --stack-name "$SID9" \
    --query 'Stacks[0].[StackStatus,Outputs]' --output json
```

Expect `CREATE_COMPLETE` and six outputs. If creation fails, inspect
`aws cloudformation describe-stack-events --stack-name "$STACK9"`.
Find the first failed resource, then [clean up](#5-clean-up). Keep
`FAIL_ON_ANY_FINDINGS`. A local template check cannot validate the
service's Dogwood parser.

```bash
GATEWAY9=$(aws cloudformation describe-stacks --stack-name "$SID9" \
  --query 'Stacks[0].Outputs[?OutputKey==`GatewayId`].OutputValue | [0]' --output text)
aws bedrock-agentcore-control get-gateway --gateway-identifier "${GATEWAY9:?}" \
  --query '[status,policyEngineConfiguration,workloadIdentityDetails.workloadIdentityArn]'
```

Confirm `READY`, `ENFORCE` and the matching engine ID. Keep the Gateway ID,
engine ID and workload identity ARN for cleanup. Give each participant
the stack ARN. Each enters it once in their own shell.

```bash
read -r -p 'Workshop 9 stack ARN: ' SID9
```

## 3. Reject the first change

Read [probe9.py](probe9.py) together before starting the clock. The operator
uses the [signed MCP client](../../07-agentcore-policy/assets/aws/probe.py).
It adds `x-amzn-bedrock-agentcore-policy-session-id` before signing and waits
for each tool response. A separate client tests a new session.

**Operator** — start one request. Check the baseline and give the printed
change ID to the reviewer. Leave the prompt open.

```bash
"$PY9" -B probe9.py request "${SID9:?}"
```

**Reviewer** — enter that ID. Check the proposed rates and UTC deadline.
Type `REJECT` followed by a space and that ID.

```bash
"$PY9" -B probe9.py review "${SID9:?}"
```

**Operator** — after the reviewer confirms the write, type `REJECTED`.
Look for a false approval result, two denials and the unchanged 6,000/6,000
profile. The operator's answer specifies the expected outcome for the probe.
It cannot grant permission. A timeout, validation error or missing response
does not count as a denial.

## 4. Approve a new request

Repeat both commands in step 3 with a **new change ID**. This time the
reviewer types `APPROVE` followed by the new ID. After confirmation the
operator types `APPROVED`. Finish within five minutes of snapshot creation.

| Checkpoint | Expected evidence |
| --- | --- |
| Approval read | `approved` is true |
| New session | DENIED before the backend |
| 5,500/1,600 | Backend returns CHANGE_MISMATCH and the baseline remains |
| 5,500/1,700 | APPLIED, followed by a read of the same pair |
| Third apply | DENIED by the attempt limit |
| Restore and readback | RESTORED, then 6,000/6,000 |

Compare the two calls that reached Lambda with the [request count](aws/policies/limit.dogwood).
For further evidence, inspect `TemporalLatency` in CloudWatch under
`AWS/Bedrock-AgentCore`. Use `SampleCount` for the probe window. It counts
evaluations, including multiple checks of a single request. It cannot
establish which rule decided a particular call.

| Symptom | Check |
| --- | --- |
| AssumeRole fails | Compare each current principal with its trusted IAM ARN and role permissions. |
| Error minting a workload token | Check `SessionAccess` and both resource ARNs. |
| Session or validation error | Check the signed header and policy version. [Changing a temporal policy](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html) ends open sessions. Start a fresh request after recovery. |
| Status is false | Compare change IDs, the deadline and the recorded decision. A rejected, consumed or expired request cannot be applied. |
| The second write fails unexpectedly | Verify the first read completed, the clock is correct and the approval is still current. Check the Lambda logs privately. |

## 5. Clean up

**Operator.** The probe normally restores in a `finally` block. If you lost
the terminal after a write or the last readback failed, reconnect in `assets`,
restore the saved paths, profile and stack ARN. Renew the lab session if
needed and verify the original account and role before the recovery call.

```bash
aws sts get-caller-identity
"${PY9:?}" -B probe9.py restore "${SID9:?}"
```

Expect `RESTORED` and 6,000/6,000. The call opens a new policy session and
needs no earlier approval. If recovery fails, record the result as unverified
and tell the deployer to remove the isolated stack.

**Deployer.** Check the account, full ARN and physical resources. If you
lost the ARN, find the exact saved `STACK9` in CloudFormation and copy the
ARN back into `SID9`. If no stack was created, skip deletion.

```bash
aws sts get-caller-identity
aws cloudformation list-stack-resources --stack-name "${SID9:?}" \
  --query 'StackResourceSummaries[].[LogicalResourceId,PhysicalResourceId]' --output table
```

Keep the resource list privately. Delete only this lab stack, including
after a rollback.

```bash
aws cloudformation delete-stack --stack-name "${SID9:?}" &&
  aws cloudformation wait stack-delete-complete --stack-name "$SID9" &&
  aws cloudformation list-stack-resources --stack-name "$SID9" \
    --query 'StackResourceSummaries[].[LogicalResourceId,ResourceStatus]' --output table
```

Confirm deletion of the created resources, including the table, function,
log group, policies, IAM roles and Gateway. Use the recorded IDs to check the
Gateway, engine and workload identity in the AgentCore console. Investigate
any remaining identity with the organizer. An access error leaves removal
unverified. When the last probe has finished, each participant can remove
their own recorded `city9.` directory.

[Workshop 9](../README.md) · [Read the permit](../README.md#05-read-the-permit) · [Clean up](#5-clean-up)

# Test a change with two AWS identities

With one identity, check the template in step 1 and stop before deployment.
For the full lab, reserve a disposable stack for one pair of learners in the
same account and Region. Budget for [AgentCore Gateway and Policy](https://aws.amazon.com/bedrock/agentcore/pricing/),
Lambda, CloudWatch Logs and DynamoDB. Allow five uninterrupted minutes
for each request and review.

## 1. Prepare

Start in `workshop/09-agentcore-temporal-policy/assets` on Linux or WSL.
Use Bash, AWS CLI v2 and Python 3.11+. Choose a [supported Region](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html).
This example uses US East (N. Virginia).

Each person uses a separate terminal and their own authenticated profile.

```bash
read -r -p 'Lab AWS profile: ' AWS_PROFILE
```

```bash
umask 077
export AWS_PROFILE="${AWS_PROFILE:?}" AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
aws sts get-caller-identity
```

Stop unless the account and principal match your lab. Create a private
directory and save the printed declarations for reconnection.

```bash
WORK9=$(mktemp -d "$HOME/city9.XXXXXX") &&
  declare -p WORK9 AWS_PROFILE AWS_REGION AWS_DEFAULT_REGION
```

### Check the template

**Template check or deployer only.** Operators and reviewers can go to
[prepare the two callers](#prepare-the-two-callers). You need
`cloudformation:ValidateTemplate` for this check.

```bash
python3 -B aws/render.py > "${WORK9:?}/stack.yaml" &&
  aws cloudformation validate-template --template-body "file://$WORK9/stack.yaml"
```

Look for `TesterArn` and `ApproverArn` in the parameters and `CAPABILITY_IAM`
in the capabilities. [render.py](aws/render.py) embeds the Lambda code and
three Dogwood statements in `stack.yaml`. Inspect the generated file.

1. `SessionAccess` grants the Gateway [workload token access](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html)
   after the Gateway ID is known. Find the directory and identity ARNs.
2. `Target` declares both response fields. `Apply` and `LimitAttempts` use
   [Definition.Policy](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-bedrockagentcore-policy-policydefinition.html).
3. The reviewer reads `change#` records and writes `approval#` records.
   The Lambda role can read approvals but cannot write them.

**One identity? Stop here.** CloudFormation checked the template. This
does not test the service's Dogwood parser, permissions or signed calls.
No stack was created. [Remove the local files](#local-files).

### Prepare the two callers

Choose two different IAM role or user ARNs in the sandbox. Give the
operator and reviewer separate authenticated shells. Use the underlying
IAM ARN, including any path, for each trusted principal. An STS session
ARN cannot be used as a template parameter.

| Caller | Required access |
| --- | --- |
| Deployer | Create and remove the resources in [template.yaml](aws/template.yaml), pass the service roles, manage the Gateway and [policies](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html) and inspect the workload identity. For diagnostics, read CloudWatch metrics and the tool's logs. |
| Operator | Describe this stack and assume its `Operator` role |
| Reviewer | Describe this stack and assume its `Approver` role |

Use a separate deployment identity if possible. Keep deployment permissions
away from both test roles. The stack rejects identical trusted ARNs. The
organizer must also ensure the two people cannot switch into each other's
identities. Never exchange credentials.

**Everyone in the full lab** installs the SDK in their own private directory.

```bash
python3 -m venv "${WORK9:?}/env"
PY9="$WORK9/env/bin/python"
"$PY9" -m pip install boto3==1.45.11
declare -p PY9
```

Save `PY9` with your declarations. If disconnected, return to `assets` and
paste your own declarations. Renew your session if needed and verify the
original identity with `aws sts get-caller-identity`. Stop on errors and
[clean up](#5-clean-up) if you leave the lab.

## 2. Deploy the stack

**Deployer only.** Use the template you checked in step 1. Record the stack
name before creation so that you can find a partial deployment.

```bash
STACK9="w9$("$PY9" -c 'import uuid; print(uuid.uuid4().hex[:12])')"
declare -p STACK9
```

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
aws cloudformation wait stack-create-complete --stack-name "${SID9:?}"
```

The waiter returns without output on success. If creation fails, inspect
`aws cloudformation describe-stack-events --stack-name "$STACK9"`.
Find the first failed resource, then [clean up](#5-clean-up). Keep
`FAIL_ON_ANY_FINDINGS`. All three policies must validate before the
operator receives Gateway access.

Compare the stack outputs with the live Gateway.

```bash
"$PY9" -B - "${SID9:?}" <<'PY'
import sys
import boto3

stack = boto3.client("cloudformation").describe_stacks(StackName=sys.argv[1])["Stacks"][0]
out = {row["OutputKey"]: row["OutputValue"] for row in stack["Outputs"]}
print(stack["StackStatus"], out)
gateway = boto3.client("bedrock-agentcore-control").get_gateway(gatewayIdentifier=out["GatewayId"])
config = gateway["policyEngineConfiguration"]
print(gateway["status"], config)
print(gateway["workloadIdentityDetails"]["workloadIdentityArn"])
if (stack["StackStatus"] != "CREATE_COMPLETE" or gateway["status"] != "READY"
        or config["mode"] != "ENFORCE" or config["arn"].rsplit("/", 1)[-1] != out["EngineId"]):
    raise SystemExit("Check the stack, Gateway and policy engine")
PY
```

Expect `CREATE_COMPLETE`, six outputs, `READY`, `ENFORCE` and an engine ARN
ending in `EngineId`. Keep the Gateway ID, engine ID and workload identity
ARN privately for cleanup. Stop if any check fails.

**Operator and reviewer.** Get only the full stack ARN from the deployer.
Enter it once in your own terminal. Save it as `SID9` for reconnection.

```bash
read -r -p 'Workshop 9 stack ARN: ' SID9
```

## 3. Reject the first change

Read [probe9.py](probe9.py) together before starting the clock. The operator
uses the [signed MCP client](../../07-agentcore-policy/assets/aws/probe.py).
It adds `x-amzn-bedrock-agentcore-policy-session-id` before signing and waits
for each tool response. A separate client tests a new session.

Wait until both people are ready. The five-minute window starts when the
operator takes the snapshot. Record the UTC times printed by the client
if you plan to inspect metrics.

**Operator** — start one request. Check the baseline and give the printed
change ID to the reviewer. Leave the prompt open.

```bash
"$PY9" -B probe9.py request "${SID9:?}"
```

**Reviewer** — enter that change ID. Check the snapshot ID, the proposed
5,500/1,700 Kbit/s and the UTC deadline. Type `REJECT` followed by a space
and the **change ID**. Tell the operator when you see `REJECTED`.

```bash
"$PY9" -B probe9.py review "${SID9:?}"
```

**Operator** — after the reviewer confirms the write, type `REJECTED`.
Look for a false approval result, two denials and a readback of 6,000/6,000.
The operator's answer checks the recorded decision. Only the reviewer can
record it. A timeout, validation error or missing response does not count
as a denial.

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

Compare the two **apply** calls that reached Lambda in the original session
with the [request count](aws/policies/limit.dogwood). Why did the rejected
pair use one attempt?

**Optional · Deployer.** In CloudWatch open **Metrics → All metrics →
AWS/Bedrock-AgentCore** in the lab Region. Find `TemporalLatency` for the
probe window. Use `SampleCount`. It counts evaluations, including multiple
checks of a single request. It cannot identify the rule that decided a call.

### If a check fails

| Symptom | Check |
| --- | --- |
| AssumeRole fails | Compare each current principal with its trusted IAM ARN and role permissions. |
| Error minting a workload token | Check `SessionAccess` and both resource ARNs. |
| Reviewer sees `Cancelled without recording a decision` | Rerun `review` with the same change ID before the deadline. Keep the operator prompt open. |
| `No open request` or operator sees `Cancelled before apply` | Close any pending prompt with Enter. Start a new `request` and review the new ID. |
| Operator sees `RuntimeError` after restore and readback | Compare the operator's answer with the reviewer's confirmation and the deadline. A mismatch raises an error after the probe attempts recovery. |
| Session or validation error | Check the signed header and policy version. [Changing a temporal policy](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-temporal.html) ends open sessions. Start a fresh request after recovery. |
| Status is false | Compare change IDs, the deadline and the recorded decision. A rejected, consumed or expired request cannot be applied. |
| The approved pair fails unexpectedly | Verify both reads completed and the approval is still current. Ask the deployer to check `/aws/lambda/<stack-name>-tool` privately. |

## 5. Clean up

**Template check only?** Go to [local files](#local-files). For a deployed
lab, stop both probes. If disconnected, [restore your terminal settings](#prepare-the-two-callers)
and the original stack ARN before continuing.

**Operator.** The probe normally restores in a `finally` block. If you saw
`RESTORED` and the baseline readback, tell the deployer to proceed. If a
write may have occurred and the readback is missing, check your identity.

```bash
aws sts get-caller-identity
```

Confirm the original account, role and stack ARN before restoring the profile.

```bash
"${PY9:?}" -B probe9.py restore "${SID9:?}"
```

Expect `RESTORED` and 6,000/6,000. The call opens a new policy session and
needs no earlier approval. If recovery fails, record the result as unverified
and tell the deployer to remove the isolated stack.

**Deployer.** Check the account, full ARN and physical resources. If you
lost the ARN, find the exact saved `STACK9` in CloudFormation and copy the
ARN back into `SID9`. If no stack was created, skip to [local files](#local-files).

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

Expect `DELETE_COMPLETE` for the resources created, including the table,
function, log group, policies, IAM roles and Gateway. For a partial deployment,
check only resources that were created. In the AgentCore console in the same
Region, confirm that the recorded Gateway, policy engine and workload identity
are gone. Investigate any remaining identity with the organizer. An access
error leaves removal unverified.

### Local files

Once the template check or stack cleanup is complete, each participant
uses a file manager to remove only the `city9.` directory recorded in
`WORK9`. Verify the directory is gone. Return to
[chapter 08](../README.md#08-count-attempts).

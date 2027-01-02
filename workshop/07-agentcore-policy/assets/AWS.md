# Try the traffic tools through AgentCore Gateway

[Workshop 7](../README.md) · [Policies](POLICIES.md) · [Clean up](#6-clean-up)

> **Deployment check.** In our `us-east-1` run on 2027-01-02 (UTC), all 14
> CloudFormation resources reached `CREATE_COMPLETE`. All three policies
> passed `FAIL_ON_ANY_FINDINGS` validation and became `ACTIVE`.

After [replay](../README.md#09-investigate-one-decision), follow steps 1–6 here in order. You will sign requests as two IAM roles. Both can invoke the same Gateway. In `ENFORCE`, only the operator should be able to change a profile. The target writes a disposable DynamoDB row. No packets, subscriber records, EKS workloads or Workshop 4–6 stacks change.

## 1. Prepare

Use a private sandbox in a commercial AWS Region with [AgentCore Policy and Gateway](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html). Reserve the stack for one person. Both roles share one profile. Budget for [Gateway and Policy requests](https://aws.amazon.com/bedrock/agentcore/pricing/), Lambda, DynamoDB, S3 and CloudWatch. No Runtime or foundation model is needed.

Use Bash on Linux or WSL with `python3` (3.10+), `venv`, `zip` and AWS CLI v2.
On Windows, use the Linux tools inside WSL. The commands use the Linux
virtual environment path. Start in `workshop/07-agentcore-policy/assets`
and keep the same terminal for cleanup. If you use a named profile, export
`AWS_PROFILE` in this shell so the CLI and Boto3 use the same lab identity.

If a command fails, stop and check the error. Return to `ENFORCE` immediately
if needed. Retry only after correcting the cause. If you stop early or cannot
recover, [clean up](#6-clean-up) even after a partial deployment.

The deployer needs CloudFormation stack permissions, management of this lab's S3 bucket, table, Lambda function, log group, IAM roles and policies (including PassRole), Gateway, target, policy engine and policies. Include the [AgentCore policy management permissions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html). The probe also needs `sts:AssumeRole` on the new roles and `dynamodb:PutItem` to seed the snapshots. Use a dedicated deployer. A principal with `UpdateGateway` can turn off enforcement.

Allow the deployer to read CloudWatch metrics, find and filter events in the
Lambda log group, and inspect the Gateway and its workload identity for cleanup.

```bash
umask 077
export AWS_PAGER=""
export AWS_REGION=us-east-1
export AWS_DEFAULT_REGION="$AWS_REGION"
aws sts get-caller-identity --query "{Account: Account, Caller: Arn, Root: ends_with(Arn, ':root')}"
aws cloudformation describe-type --type RESOURCE \
  --type-name AWS::BedrockAgentCore::Policy --query TypeName
```

Check the account and caller in your chosen Region. Expect `Root` to be `false` and the type to be `AWS::BedrockAgentCore::Policy`. Create a private build directory and save the printed shell settings outside the terminal. They contain no credentials.

```bash
WORK7=$(mktemp -d "$HOME/city7.XXXXXX")
python3 -m venv "${WORK7:?}/env"
PY7="$WORK7/env/bin/python"
declare -p WORK7 PY7 AWS_REGION AWS_DEFAULT_REGION AWS_PAGER
if [[ -n ${AWS_PROFILE:-} ]]; then declare -p AWS_PROFILE; else echo 'unset AWS_PROFILE'; fi
"$PY7" -m pip install boto3
```

Keep `PY7` for the signed probes and cleanup. AWS checks the [Cedar rules](POLICIES.md#add-writes-and-a-hard-limit) against the tool schema during deployment.

<details><summary>Recover after a disconnect</summary>

1. Return to `assets` on the same host. Restore your lab credentials and paste the saved declarations from steps 1 and 2. Confirm the account with `aws sts get-caller-identity` and check `AWS_REGION`.
2. In a new shell, paste **only the function definitions** beginning with `gateway7() {` in [step 2](#2-deploy) and `set_lab_mode() {` in [step 4](#4-compare-modes), each through its closing `}`. Skip the deployment, mode changes and probes.
3. Keep the original stack ARN and bucket name. Continue to [step 6](#6-clean-up) to check the stack and recover its ARN if needed.

</details>

## 2. Deploy

Supply the **IAM ARN** of your current role or user, including its path. For `arn:aws:sts::…:assumed-role/ROLE/SESSION`, find the underlying IAM role ARN in the IAM console or run `aws iam get-role --role-name ROLE --query Role.Arn --output text` with the role name. Never paste a session or root ARN. Paste the entire block before answering the prompt.

```bash
{
  read -r -p "Trusted tester IAM ARN: " TESTER7
  ACCOUNT7=$(aws sts get-caller-identity --query Account --output text)
  STACK7="w7$("$PY7" -c 'import secrets; print(secrets.token_hex(6))')"
  BUCKET7="$STACK7-${ACCOUNT7:?}-$AWS_REGION"
  declare -p TESTER7 ACCOUNT7 STACK7 BUCKET7
}
```

Save the declarations privately. Confirm the IAM ARN belongs to the intended account. Build the template and the Lambda package.

```bash
"$PY7" -B aws/render.py > "$WORK7/stack.yaml"
zip -j "$WORK7/traffic.zip" controller.py aws/tool.py
aws cloudformation validate-template --template-body "file://$WORK7/stack.yaml"
```

Inspect `$WORK7/stack.yaml`. [render.py](aws/render.py) inserts the three Cedar files into [template.yaml](aws/template.yaml). CloudFormation substitutes the generated role names and Gateway ARN. The stack name doubles as the engine name. Keep the generated lowercase letters and digits.

| Policy | Check before deploying |
|---|---|
| [AllowRead](policies/allow-read.cedar) | Reader and operator may see both read tools. The assumed-role IDs omit the STS session name. |
| [AllowOperator](policies/allow-operator.cedar) | Only the operator has a write permit. New actions receive no permit. |
| [ForbidUnsafeRates](policies/forbid-unsafe-rates.cedar) | Only the operator's apply action has rate arguments. Both lower and upper bounds are inclusive. |

Follow `DependsOn` in the template. AgentCore [validates each new rule against existing policies](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-create-update-validation.html), so the operator permit must exist when the rate restriction is checked. CloudFormation attaches `TestAccess` last. Neither lab role gets permission to invoke the Gateway until all three policies are in place.

Create a new private bucket.

```bash
aws s3 mb "s3://${BUCKET7:?}" --region "$AWS_REGION"
```

Continue only after creation succeeds for this lab. A name collision gives you no ownership of an existing bucket.

```bash
aws s3 cp "$WORK7/traffic.zip" "s3://${BUCKET7:?}/traffic.zip"
```

After the upload succeeds, create the stack. Save the printed `SID7` declaration before waiting.

```bash
SID7=$(aws cloudformation create-stack --stack-name "$STACK7" \
  --template-body "file://$WORK7/stack.yaml" --capabilities CAPABILITY_IAM \
  --parameters "ParameterKey=TesterArn,ParameterValue=$TESTER7" \
               "ParameterKey=CodeBucket,ParameterValue=$BUCKET7" \
  --query StackId --output text)
declare -p SID7
```

```bash
aws cloudformation wait stack-create-complete --stack-name "${SID7:?}"
aws cloudformation describe-stacks --stack-name "$SID7" \
  --query 'Stacks[0].[StackStatus,Outputs]' --output json
```

Expect `CREATE_COMPLETE`, seven outputs and mode `ENFORCE`. On failure read `aws cloudformation describe-stack-events --stack-name "$SID7"`. Check the first failing resource. For an overly restrictive policy finding, check that `AllowOperator` precedes `ForbidUnsafeRates` and that both rules use the same operator principal. Regenerate the template after any policy edit. Keep `FAIL_ON_ANY_FINDINGS`. Clean up even after a rollback.

Check the live Gateway against the engine ID and mode in the stack outputs. Record the Gateway ID and workload identity ARN privately for cleanup. Reuse this read-only function after changing modes.

```bash
gateway7() {
  "$PY7" -B - "${SID7:?}" "$1" <<'PY'
import sys
import boto3

stack, expected = sys.argv[1:]
cfn = boto3.client("cloudformation")
gateway_id = cfn.describe_stack_resource(
    StackName=stack, LogicalResourceId="Gateway")["StackResourceDetail"]["PhysicalResourceId"]
gateway = boto3.client("bedrock-agentcore-control").get_gateway(gatewayIdentifier=gateway_id)
config = gateway["policyEngineConfiguration"]
print(gateway_id, gateway["status"], config)
print(gateway["workloadIdentityDetails"]["workloadIdentityArn"])
if gateway["status"] != "READY" or config["mode"] != expected:
    raise SystemExit("Check Gateway status and mode")
PY
}
```

```bash
gateway7 ENFORCE
```

Expect `READY`, an engine ARN ending in the `EngineId` output and mode `ENFORCE`. Stop if any value differs.

### Prepare for tracing

**Optional, 5 min.** Can you tell which rule stopped a single write? For this
exercise use a sandbox where an administrator has already enabled CloudWatch
Transaction Search. You need permission to configure tracing on this Gateway
and query `aws/spans`. Trace ingestion, storage and queries can incur charges.
An X-Ray trace view alone does not confirm that Transaction Search is enabled.
If any prerequisite is missing, leave shared settings alone. Continue to
[step 3](#3-test-enforcement), compare metrics and logs in [step 5](#5-inspect-decisions)
and skip the span queries. Leave trace results unverified.

1. Record the full Gateway ID printed by `gateway7 ENFORCE` and the Region.
2. In the AgentCore console, open **Gateways** and select that ID. Record the
   current [Tracing setting](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-configure.html).
   If it is off, choose **Tracing → Edit → Enable → Save** for this Gateway.
3. Keep the probe output private. Record the UTC window for each mode. Do
   [the trace exercise](#trace-the-two-callers) after the last enforcement probe.

## 3. Test enforcement

The probe signs both listing and invocation requests with
[`MCP-Protocol-Version`](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-using-mcp-call.html)
set to `2025-11-25`, matching the template. A policy evaluation error fails
the probe. It cannot count as evidence that a rule blocked the request.

Predict which calls will change the profile before running [probe.py](aws/probe.py). It assumes each role for its own signed [MCP calls](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html). It seeds `fresh` and `stale` under the deployer identity on each run, then tests both successful and rejected changes. Save the UTC times and caller labels from each probe for [CloudWatch](#5-inspect-decisions).

For separate totals in step 5, keep each probe in a different UTC minute.
Record its first and last timestamps. If a run spans two minutes, include
both in its total. Wait only while the Gateway is in `ENFORCE`.

```bash
"$PY7" -B aws/probe.py "$SID7" ENFORCE
```

| Evidence | What to look for |
|---|---|
| Direct Lambda DryRun | Both roles must receive `AccessDeniedException`. A successful dry run fails the probe without executing Lambda. |
| `tools/list` | Compare the `Reader list` and `Operator list` lines. Both include the two reads. Only the operator sees `traffic___apply_traffic_profile` and `traffic___restore_traffic_profile`. |
| Reader applies 5,500 / 1,700 or restores | `DENIED`. No write permit matches. The client calls the tool by name even when it is hidden. |
| Operator applies 5,500 / 1,700 | `OK`. The two rates use all 7,200 Kbit/s. |
| Operator exceeds an individual bound | Look for four `DENIED` results. The pairs 4,999/1,700 and 5,500/999 test the floors. The pairs 6,001/1,000 and 5,000/2,201 test the ceilings. |
| Operator applies 5,500 / 1,701 | `REJECTED` with `OVER_BUDGET`. Lambda checked the sum after authorization. |
| Operator requests 5,000 / 1,000 with stale evidence | `REJECTED` with `STALE_SNAPSHOT`. The snapshot was already 300 seconds old when seeded. |
| Read back, then restore | First 5,500 / 1,700, then 6,000 / 6,000 with no override. |

Expect `ENFORCE checks passed`. Both callers share one profile throughout this run. After the operator writes 5,500/1,700, the rejected requests leave that pair in place until the operator restores the baseline. Compare this with the [independent replay cases](../README.md#07-test-the-authorization-boundaries).

For an IAM failure check the current identity and trust policy. Direct invocation is tested only for the two lab roles. For an internal policy evaluation error check that the Gateway role covers both the engine ARN and Gateway ARN for the authorization actions. If the machine clock is wrong or the 180-second evidence window elapsed, correct the clock and run the probe again.

## 4. Compare modes

**Only on this isolated stack.** Gateway-wide `LOG_ONLY` lets requests reach Lambda even when a rule would deny them. In [replay](../README.md#08-compare-logging-with-enforcement) the reader applies a pair. Here the reader tries to restore the baseline after the operator applies that pair. The backend still validates data. Keep other callers away during this exercise.

Define the update function once. On reconnect, redefine it and `gateway7` from [step 2](#2-deploy) without repeating the deployment.

```bash
set_lab_mode() {
  aws cloudformation update-stack --stack-name "$1" --use-previous-template \
    --capabilities CAPABILITY_IAM --parameters \
    ParameterKey=TesterArn,UsePreviousValue=true \
    ParameterKey=CodeBucket,UsePreviousValue=true \
    "ParameterKey=Mode,ParameterValue=$2" &&
  aws cloudformation wait stack-update-complete --stack-name "$1" &&
  gateway7 "$2"
}
```

Wait until the UTC minute containing the last enforcement call has ended.
Switch the dedicated Gateway to logging and repeat the reader restore.
Have the next block ready to return to enforcement immediately.

```bash
set_lab_mode "${SID7:?}" LOG_ONLY &&
  "$PY7" -B aws/probe.py "$SID7" LOG_ONLY
```

**Return to enforcement immediately, even if the probe fails.** If the
update itself rolled back (`UPDATE_ROLLBACK_COMPLETE`), go directly to
[step 6 recovery](#6-clean-up) and check the live mode before another update.
If the mode cannot be restored, delete the isolated stack.

```bash
set_lab_mode "${SID7:?}" ENFORCE
```

Confirm `READY` and `ENFORCE`, then look back for the reader's successful
restore and `LOG_ONLY checks passed`. If the last logging call was in the
current UTC minute, let that minute end before running the final probe.

```bash
"$PY7" -B aws/probe.py "${SID7:?}" ENFORCE
```

Confirm the same reader restore now yields `DENIED`. [Per-policy LOG_ONLY](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-test-a-policy.html) is a separate control for trying a single rule while other active policies continue to enforce.

## 5. Inspect decisions

In CloudWatch open **Metrics → All metrics → AWS/Bedrock-AgentCore** in the same Region. Allow time for new metrics to appear.

1. Set the statistic to **Sum** and the period to **1 minute**. Find the UTC minutes containing your probes.
2. For `AllowDecisions` and `DenyDecisions`, select `OperationName=AuthorizeAction`, `PolicyEngine` (the `EngineId` output), `TargetResource` (the Gateway ID) and `Mode`. Keep discovery (`PartiallyAuthorizeActions`) and per-tool or per-policy series separate.
3. For `NoDeterminingPolicies`, use only the first three dimensions. This series has no `Mode`. Probes in the same minute share a data point even when their modes differ.
4. In CloudWatch **Logs → Log groups**, find `/aws/lambda/<function name>`.
   Use the function name at the end of the stack's `ToolArn` output. Search
   all log streams for the same UTC window with the filter pattern
   `"REPORT RequestId"`. Count one matching report per invocation. Why
   might this count exceed the number of allows?

**Observed results.** We ran each probe in a separate UTC minute on the isolated Gateway. The last column counts Lambda `REPORT` lines in the tool's log group. These counts illustrate one run. Use the signed probe output to identify the caller and outcome of an individual request.

| Probe | AllowDecisions | DenyDecisions | NoDeterminingPolicies | Lambda reports |
| --- | ---: | ---: | ---: | ---: |
| Initial `ENFORCE` | 10 | 6 | 2 | 10 |
| `LOG_ONLY` | 4 | 1 | 1 | 5 |
| Back to `ENFORCE` | 10 | 6 | 2 | 10 |

Both roles received `AccessDeniedException` on direct Lambda dry runs. In enforcement mode, the reader saw two tools and the operator saw four. The Gateway denied the reader's apply and restore requests and all four out-of-range requests. Lambda rejected the extra 1 Kbit/s and the stale snapshot after authorization.

Why did five requests reach Lambda in `LOG_ONLY`? The Gateway recorded a denial and still forwarded the reader's restore. It succeeded. After we restored `ENFORCE`, the same request returned `DENIED`. The operator then removed the override. With no `profile` item in DynamoDB, the tool returned its default 6,000/6,000 Kbit/s.

We did not enable tracing for the run above. The next exercise uses the
[documented Policy span fields](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-policy-metrics.html).
Ordinary Gateway application logs omit authorization decisions.
If you skipped tracing, continue to [cleanup](#6-clean-up).

### Trace the two callers

**Optional, 15 min.** If you [prepared for tracing](#prepare-for-tracing),
open CloudWatch **Logs Insights** in the same Region. Select `aws/spans` and
the UTC window for the first `ENFORCE` probe. Choose Logs Insights QL. Replace
`GATEWAY_ID` with the full ID from step 2, including its suffix.

**What did each caller see?** Run this query. Look for the list containing
`traffic___apply_traffic_profile`. Which other tool distinguishes the operator?

```text
fields jsonParse(@message) as s
| filter s.attributes.`aws.agentcore.policy.target_resource.id` = "GATEWAY_ID"
| filter ispresent(s.attributes.`aws.agentcore.policy.allowed_tools`) or ispresent(s.attributes.`aws.agentcore.policy.denied_tools`)
| fields jsonStringify(s.attributes.`aws.agentcore.policy.allowed_tools`) as allowed,
         jsonStringify(s.attributes.`aws.agentcore.policy.denied_tools`) as denied
| sort @timestamp asc
| display @timestamp, s.traceId, s.attributes.`aws.request.id`, allowed, denied
| limit 50
```

Compare the two `tools/list` results with the probe. Look for
`traffic___restore_traffic_profile` alongside apply. An empty array means
the list was empty. Zero rows leave discovery unverified.

**Which write reached Lambda?** Run the second query with the same ID.
Compare the reader's apply, the operator's low rate and the extra 1 Kbit/s.

```text
fields jsonParse(@message) as s
| filter s.attributes.`aws.agentcore.policy.target_resource.id` = "GATEWAY_ID"
| filter ispresent(s.attributes.`aws.agentcore.policy.authorization_decision`)
| fields s.attributes.`aws.agentcore.gateway.policy.mode` as mode,
         s.attributes.`aws.agentcore.policy.authorization_decision` as decision,
         s.attributes.`aws.agentcore.policy.authorization_reason` as reason,
         jsonStringify(s.attributes.`aws.agentcore.policy.determining_policies`) as policies
| sort @timestamp asc
| display @timestamp, s.traceId, s.attributes.`aws.request.id`, mode, decision, reason, policies
| limit 100
```

Copy a `traceId` from either query. In the same log group and time window,
replace the query with `filter traceId = "TRACE_ID"`, substituting the
copied value. Expand the Gateway event for the list or call. Check
`aws.request.id` and, for a call, `tool.name`. Match the ID to the probe's
`request_id` when both are available. A trace can contain several calls.
If the IDs are missing or differ, keep the caller attribution unverified.
Timestamps alone cannot separate rapid calls.

1. Find a denial. Compare a missing permit with the explicit rate restriction.
   A denial can have no determining policy. Use the reason and the
   [rules](POLICIES.md) together.
2. Find an allowed call. Check its tool result and the probe's readback.
   The backend can still reject the pair.
3. Change the window to `LOG_ONLY`. Record the value you actually find for
   the reader's restore, if available. Compare the mode totals with the
   successful restore. Keep missing or deferred decisions separate from
   `ALLOW` and `DENY`.

**No rows?** Check the Region, ID, time range and delivery setting. In a
private sandbox, inspect a lab span to confirm the exact value of
`aws.agentcore.policy.target_resource.id` before retrying the filter. Allow
time for ingestion. Keep the metrics and probe results even if no spans
arrive. Finish [the troubleshooting cases](../README.md#which-check-stopped-the-change).

## 6. Clean up

If you enabled tracing in step 2, return the dedicated Gateway's **Tracing**
setting to its original state before deleting the stack. Check that the
change took effect, including after an interrupted exercise. Leave Transaction
Search and the shared `aws/spans` group alone. Existing spans can outlive the stack.

Check the account, stack ARN, table, Gateway, engine and bucket against your recorded values. Save the list of physical resources, the Gateway workload identity ARN from step 2 and any evidence you need before deletion.

**New shell?** Follow [Recover after a disconnect in step 1](#1-prepare) to restore the declarations and redefine `gateway7` and `set_lab_mode` before continuing.

**Only if you lost the stack ARN** or creation stopped before returning it, look it up by the original generated name in the verified account and Region.

```bash
if [[ -z ${SID7:-} ]]; then
  SID7=$(aws cloudformation describe-stacks --stack-name "${STACK7:?}" \
    --query 'Stacks[0].StackId' --output text) && declare -p SID7
fi
```

Confirm the ARN matches this lab. If the lookup fails, check CloudFormation before continuing. For a partial deployment, check only resources you created. If only the bucket exists, skip to [remove the package](#remove-the-package).

```bash
aws sts get-caller-identity
aws cloudformation describe-stacks --stack-name "${SID7:?}" \
  --query 'Stacks[0].[StackStatus,Outputs[?OutputKey==`Mode`].OutputValue]' --output json
aws cloudformation list-stack-resources --stack-name "${SID7:?}" --output table
aws s3 ls "s3://${BUCKET7:?}/"
```

After confirming ownership, check the profile before deleting a working stack.
Both probe modes use the operator to restore the baseline and read it back
after the write checks, even when a check raises an error. A terminated
process or network outage can still interrupt cleanup.

If the exercise stopped in `LOG_ONLY`, use `set_lab_mode "$SID7" ENFORCE` from
[step 4](#4-compare-modes) first. If an update ended in `UPDATE_ROLLBACK_COMPLETE`,
check which mode CloudFormation restored. In that state use only
`--restore-only` after checking that the live Gateway is ready and enforcing.
The recovery call clears the override, skips the write trials and leaves
both snapshots alone.

```bash
gateway7 ENFORCE &&
  "$PY7" -B aws/probe.py "${SID7:?}" ENFORCE --restore-only
```

Expect `get_traffic_profile` to return 6,000/6,000 Kbit/s and the message
`Baseline restored and verified`. In our run, both snapshot items remained unchanged after `--restore-only`. Restoring the profile does not change the Gateway mode.

If the stack rolled back or the Gateway is unavailable, record the restore
as unverified and continue with cleanup of the confirmed lab resources.
Deleting the disposable table also removes the override. Delete only the confirmed workshop stack.

```bash
aws cloudformation delete-stack --stack-name "${SID7:?}" &&
  aws cloudformation wait stack-delete-complete --stack-name "$SID7"
aws cloudformation describe-stacks --stack-name "$SID7" \
  --query 'Stacks[0].StackStatus' --output text
aws cloudformation list-stack-resources --stack-name "$SID7" \
  --query 'StackResourceSummaries[].[LogicalResourceId,ResourceStatus]' --output table
```

Expect `DELETE_COMPLETE` for the stack and all 14 resources of a full deployment. If deletion failed, inspect the stack events and resolve the failed resource before proceeding.

For a complete deployment, use the two short IDs and the full workload identity ARN you recorded in step 2. Paste the whole block, then enter the three values when prompted.

```bash
{
  read -r -p 'Gateway ID: ' GW7
  read -r -p 'Engine ID: ' ENGINE7
  read -r -p 'Gateway workload identity ARN: ' IDENTITY7
}
```

```bash
"$PY7" -B - "${GW7:?}" "${ENGINE7:?}" "${IDENTITY7:?}" <<'PY'
import sys
import boto3
from botocore.exceptions import ClientError

gateway, engine, identity = sys.argv[1:]
control = boto3.client("bedrock-agentcore-control")
for lookup, args in (
    (control.get_gateway, dict(gatewayIdentifier=gateway)),
    (control.get_policy_engine, dict(policyEngineId=engine)),
    (control.get_workload_identity, dict(name=identity.rsplit("/", 1)[-1])),
):
    try:
        lookup(**args)
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ResourceNotFoundException":
            raise
        print(lookup.__name__, "ABSENT")
    else:
        raise SystemExit(f"Still present: {lookup.__name__}")
PY
```

Expect three `ABSENT` results. An access error leaves verification incomplete. For a partial stack, check the resources that were created in the console. Confirm the recorded Lambda function and log group, DynamoDB table and four IAM roles are gone. If an identity remains, investigate its owner before taking action. Leave shared identities alone.

### Remove the package

For a bucket you created in step 2, remove only the uploaded object. The final bucket removal refuses a nonempty bucket.

```bash
aws s3 rm "s3://${BUCKET7:?}/traffic.zip" &&
  aws s3 rb "s3://$BUCKET7"
aws s3api head-bucket --bucket "$BUCKET7"
```

After successful removal, expect the final check to fail with `404`. A `403` does not confirm deletion. Check the S3 console. Remove the private `$WORK7` directory after verifying its path. CloudWatch metrics can remain visible after deletion.

**Cleanup results.** Both the initial rolled-back stack and the successful deployment reached `DELETE_COMPLETE`. All 14 resources in the successful deployment were deleted. We independently confirmed removal of the Gateway, policy engine, workload identity, four IAM roles, Lambda function, log group and DynamoDB table. Both package buckets returned `404`.

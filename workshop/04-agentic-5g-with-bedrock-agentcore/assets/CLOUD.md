# Agent review on Amazon Bedrock AgentCore

`cloud.decide` asks three [Strands Agents](https://strandsagents.com/) specialists about one measurement snapshot. It never runs commands or changes the network. `lab.py` calls it only with `--live` and checks every answer against its own local policy.


```mermaid
sequenceDiagram
    participant H as Lab controller
    participant D as DynamoDB
    participant A as AgentCore Runtime
    participant G as Gateway and Lambda
    participant B as Bedrock
    H->>D: Write fresh snapshot once
    H->>A: Invoke with snapshot ID
    loop Service, RAN, then Core
        A->>B: Ask specialist for a proposal
        B-->>A: Request get_snapshot
        A->>G: Signed MCP read by ID
        G->>D: GetItem
        D-->>G: Snapshot
        G-->>A: Tool result
        A->>B: Return measured evidence
        B-->>A: Structured vote
    end
    A-->>H: Votes and evidence read by all roles
    H->>D: Record proposal validation result
    Note over H: Check local policy and freshness before any change
```

The host also publishes decision count and latency to CloudWatch. The roles share one runtime. Service and RAN propose independently, then Core reviews their choices. A stored `ACCEPTED` means the response matched the contract. Only the local report records what was executed and measured.

**AWS validation** — We tested the Python 3.13 ARM64 package with regional Amazon Nova Pro in `us-east-1` from WSL. The existing profile had controller permissions, so the optional host policy attachment was untested. The accident, zero-drop, and recovery smoke tests each returned the expected votes in five trials. Both [live decisions](../README.md#check-what-each-stream-lost) were `ACCEPTED` in about 13 seconds each.

DynamoDB and CloudWatch recorded all 17 decisions. We verified deletion of all nine stack resources, the runtime identity, both archives, the bucket, and both lab log groups. Local unit tests use fakes.

Those observations cover the original workflow. The shared template defaults to `SnapshotMode=OFF`. Leave that default in place for Workshop 5.

**Separate Policy run (2027-01-02 UTC)** — In `us-east-1`, we added a Policy Engine and one rule to a dedicated Workshop 4 stack. We [compared both Gateway modes](POLICY.md#observed-results) and ran the live accident with `ENFORCE`. CloudFormation reported `DELETE_COMPLETE` for all 11 resources, including the engine and policy. We confirmed removal of both workload identities, both deployment archives, the bucket, and the Runtime and Lambda log groups. This run did not test tracing or the optional host policy attachment.

## Prerequisites

- A Linux or WSL Bash shell with AWS CLI v2, Python 3.10+, [uv](https://docs.astral.sh/uv/), and `zip`. The CLI manages deployment and cleanup. The controller invokes AgentCore through boto3.
- A Region that offers AgentCore Runtime and Gateway.
- Approved access to a regional foundation model that supports Converse tool use, streaming, and temperature zero. For example, check Amazon Nova Pro (`amazon.nova-pro-v1:0`) in `us-east-1`. Inference profiles need a different IAM resource in the template.
- A deployer role that may manage CloudFormation, IAM roles and policies, Lambda, DynamoDB, S3 and AgentCore, including `s3:GetObject` for the two deployment archives and `iam:PassRole` for the roles in this stack.

If you plan to try the optional Policy exercise, [check CLI support](POLICY.md#check-cli-support) before deployment.

Costs include model tokens for three agents per decision, AgentCore, Lambda, DynamoDB, S3, CloudWatch metrics and logs.

## Deploy

Open a **deployer terminal** at the repository root. Keep Workshop 2's terminal A and its `STACK` unchanged. Choose your approved deployer profile with `export AWS_PROFILE=your-profile` or use your assigned role. Use the same account and Region as the controller. Adjust the example Region if needed.

```bash
cd workshop/04-agentic-5g-with-bedrock-agentcore/assets
export AWS_REGION=us-east-1
export AWS_DEFAULT_REGION="$AWS_REGION" AWS_PAGER=""
aws sts get-caller-identity
pwd
```

Confirm the lab identity and directory. Paste this block in full, then enter your model ID.

```bash
{
  read -rp 'Approved regional Bedrock model ID: ' MODEL_ID
  export MODEL_ID
  SUFFIX=$(python3 -c 'import secrets; print(secrets.token_hex(5))')
  export W4_STACK="city5g-${SUFFIX:?}"
  export BUCKET="$W4_STACK-$AWS_REGION"
  printf 'export AWS_REGION=%q AWS_DEFAULT_REGION=%q W4_STACK=%q SUFFIX=%q BUCKET=%q MODEL_ID=%q\n' \
    "$AWS_REGION" "$AWS_DEFAULT_REGION" "$W4_STACK" "$SUFFIX" "$BUCKET" "${MODEL_ID:?}"
}
```

Save the printed settings privately with the profile name. To reconnect, return to `assets` with the same deployer identity, paste the saved lines, and verify the account and resources. Never regenerate a suffix or create a second bucket to reconnect.

```bash
aws s3 mb "s3://${BUCKET:?}" --region "${AWS_REGION:?}"
```

Stop if bucket creation fails. Package the agent from a private Linux staging directory. The copy mode keeps permission changes inside that directory, including when the repository is on a Windows drive.

```bash
# Target the Linux ARM64 runtime even when the management host is x86.
BUILD=$(mktemp -d "${HOME:?}/city5g-build.XXXXXX")
uv pip install --python-platform aarch64-manylinux_2_28 --python-version 3.13 \
  --only-binary=:all: --link-mode copy --target "${BUILD:?}/pkg" -r aws/requirements.txt
cp aws/agent.py "$BUILD/pkg/"
cp aws/tool.py "$BUILD/tool.py"
chmod -R u+rwX,go+rX "${BUILD:?}/pkg" "$BUILD/tool.py"
(cd "$BUILD/pkg" && zip -qr ../agent.zip .)
zip -j "$BUILD/tool.zip" "$BUILD/tool.py"
export CODE_KEY="agent-$SUFFIX.zip" TOOL_KEY="tool-$SUFFIX.zip"
printf 'export BUILD=%q CODE_KEY=%q TOOL_KEY=%q\n' "$BUILD" "$CODE_KEY" "$TOOL_KEY"
```

Check that packaging succeeded and save the printed paths in your deployer notes. Then upload both archives.

```bash
aws s3 cp "$BUILD/agent.zip" "s3://$BUCKET/$CODE_KEY"
aws s3 cp "$BUILD/tool.zip" "s3://$BUCKET/$TOOL_KEY"
```

Confirm both uploads succeeded before continuing.

```bash
aws cloudformation deploy --region "$AWS_REGION" --stack-name "$W4_STACK" \
  --template-file aws/template.yaml --capabilities CAPABILITY_IAM \
  --parameter-overrides ModelId="${MODEL_ID:?}" RuntimeName="city5g_$SUFFIX" \
    CodeBucket="$BUCKET" CodeKey="$CODE_KEY" ToolKey="$TOOL_KEY"
aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$W4_STACK" \
  --query 'Stacks[0].{ID:StackId,State:StackStatus,Outputs:Outputs}'
```

Stop on any failure. Keep the stack ID and outputs for cleanup. For [direct code deployment](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-get-started-code-deploy-python.html), the archive puts `agent.py` at its root.

In the **deployer terminal**, run this block to look up the Lambda function and prepare the controller settings. You can repeat it after reconnecting to a running stack. Save both printed lines and label the second one **deployer only**.

```bash
output() {
  aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "${W4_STACK:?}" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
HOST_POLICY_ARN=$(output HostPolicyArn)
CITY5G_TABLE=$(output TableName)
CITY5G_RUNTIME_ARN=$(output RuntimeArn)
TOOL_NAME=$(aws cloudformation describe-stack-resource --stack-name "$W4_STACK" \
  --logical-resource-id Tool --query StackResourceDetail.PhysicalResourceId --output text)
printf 'export AWS_REGION=%q CITY5G_TABLE=%q CITY5G_RUNTIME_ARN=%q\n' \
  "$AWS_REGION" "$CITY5G_TABLE" "$CITY5G_RUNTIME_ARN"
printf 'export TOOL_NAME=%q HOST_POLICY_ARN=%q\n' "${TOOL_NAME:?}" "${HOST_POLICY_ARN:?}"
```

Use an approved controller identity with the permissions listed in `HostPolicy` in [the template](aws/template.yaml) and the Kubernetes access from section 8. If your WSL profile already provides those permissions, skip attachment. If you have a dedicated management host role for this lab and need the policy, attach it **once** in the deployer terminal. Save the printed `HOST_ROLE` line with your deployer settings for cleanup. Leave the relay and worker roles unchanged.

```bash
{
  read -rp 'Dedicated management host role name: ' HOST_ROLE
  aws iam attach-role-policy --role-name "${HOST_ROLE:?}" --policy-arn "${HOST_POLICY_ARN:?}" &&
    printf 'export HOST_ROLE=%q\n' "$HOST_ROLE"
}
```

## Connect the controller

In the **controller terminal** from section 2, stay in `assets` and paste only the line containing `CITY5G_TABLE` and `CITY5G_RUNTIME_ARN`. Verify the identity and Kubernetes context from section 8. Create a separate virtual environment under your Linux home directory.

```bash
aws sts get-caller-identity
kubectl config current-context
echo "$CTX $AWS_REGION ${CITY5G_TABLE:?} ${CITY5G_RUNTIME_ARN:?}"
W4_ENV=$(mktemp -d "$HOME/city5g-env.XXXXXX")
printf 'export W4_ENV=%q\n' "${W4_ENV:?}"
uv venv --python 3.13 "${W4_ENV:?}/venv"
source "$W4_ENV/venv/bin/activate"
uv pip install 'boto3==1.45.9'
```

Save the printed `W4_ENV` path with the controller settings. Keep the environment active for the smoke test, optional probes and live run. To reconnect, restore the controller settings from both guides and run `source "$W4_ENV/venv/bin/activate"` again.

Check the agents with a fictional snapshot before the live run. This calls AWS and incurs model costs, but does not touch the cluster.

```bash
python3 -B -c "
import cloud, lab
print(cloud.decide(lab.observe(lab.Replay('accident'), 'accident', 1, False)))
"
```

The expected answer is below. Model answers can differ; the local policy in `lab.py` still decides what may change.

```text
{'service': 'PROTECT', 'ran': 'CLEAR', 'core': 'LIMIT_BACKGROUND'}
```

`decide` receives a flat snapshot: `snapshot_id`, `scenario`, `round`, `captured_at`, `limited`, `ambulance_mbps`, `festival_mbps`, `ran_ready` and `shared_drops`. It returns `service`, `ran` and `core`. Otherwise it raises an error, and `lab.py` reports `UNKNOWN`.

After a successful smoke test, [run the live accident](../README.md#10-run-the-live-accident-15-min) or try the optional [snapshot access exercise](POLICY.md) first. The optional rule never grants permission to change a traffic cap.

## Trace one decision

In the live report choose a `rounds[].snapshot.snapshot_id`. In the DynamoDB console, use a read-authorized observer account to look up that key and then `decision#<snapshot_id>` in the stack table. Compare all three votes with the local report. The acceptance record describes the response even when local policy vetoes the change. Keep the controller role write-only on this table.

In CloudWatch, find `City5G/Agentic` and graph `DecisionLatency` and `Decisions` by status. If the organizer enabled AgentCore observability, locate the runtime session `city5g-<snapshot_id>` and compare its tool calls with the diagram. The aggregate metrics alone cannot identify a single run.

**Optional exercise with additional model charges** — In the smoke test above, set `shared_drops` to zero in a fresh fictional snapshot before calling `cloud.decide`. Compare the core vote with `lab.policy(snapshot)`. Even unanimous support cannot authorize a cap without evidence of drops.

## If a call is slow or fails

- `lab.py` rejects answers for measurements older than 120 seconds (`STALE`), and the host stops waiting after 110 seconds without a response. There is no automatic retry.
- Check `DecisionLatency` in the `City5G/Agentic` CloudWatch namespace.
- `INCONCLUSIVE` means the call failed: read the Runtime and Lambda logs. `REJECTED` means the reply did not match the snapshot or the allowed words.

## What is protected

- The model sees the snapshot fields only. No addresses, context name, subscriber data or credentials.
- The tool role can only `GetItem`. It accepts 32 hexadecimal characters, so it cannot read decision records.
- Snapshots are written once with a condition and no component updates them. This is an application rule: a principal with `PutItem` could overwrite an item by omitting the condition.
- Metrics carry a status and latency, never snapshot IDs. The agent code does not print model text. Review AgentCore and Lambda logs before sharing them.

## Tear down

Use the **deployer terminal**. Confirm the account, Region, exact stack, bucket, and outputs against your saved names. Export any decision records first. Deleting the stack deletes the table. For a partial deployment, perform only the steps for resources you created.

```bash
aws sts get-caller-identity
echo "$AWS_REGION ${W4_STACK:?} ${BUCKET:?}"
aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$W4_STACK" \
  --query 'Stacks[0].[StackId,StackStatus,Outputs]'
aws s3 ls "s3://$BUCKET/"
```

### Record the two workload identities

The Gateway and Runtime each have a workload identity in this lab. Record their ARNs **before** deleting the stack. For a partial deployment, check the stack's **Resources** tab and look up only the components that exist. If a component already rolled back, use its saved identity ARN if available.

```bash
GATEWAY_ID=$(aws cloudformation describe-stack-resource --region "${AWS_REGION:?}" \
  --stack-name "${W4_STACK:?}" --logical-resource-id Gateway \
  --query StackResourceDetail.PhysicalResourceId --output text)
GATEWAY_IDENTITY=$(aws bedrock-agentcore-control get-gateway --region "$AWS_REGION" \
  --gateway-identifier "${GATEWAY_ID:?}" \
  --query workloadIdentityDetails.workloadIdentityArn --output text)
printf 'export GATEWAY_IDENTITY=%q\n' "$GATEWAY_IDENTITY"
```

```bash
RUNTIME_IDENTITY=$(aws bedrock-agentcore-control get-agent-runtime --region "${AWS_REGION:?}" \
  --agent-runtime-id "${CITY5G_RUNTIME_ARN##*/}" \
  --query workloadIdentityDetails.workloadIdentityArn --output text)
printf 'export RUNTIME_IDENTITY=%q\n' "$RUNTIME_IDENTITY"
```

Check that each ARN belongs to the lab account and Region and contains `/workload-identity/`. Save the printed lines privately. A blank value, `None`, or a failed lookup leaves that identity unverified. If your CLI lacks these commands, use an [updated CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) or inspect the lab's Gateway and Runtime details in the AgentCore console and check their identities in AgentCore Identity.

### Delete the stack

**Only if you attached the host policy**, restore the saved `HOST_ROLE` and `HOST_POLICY_ARN` values if needed. Confirm the role and policy belong to this lab, detach the policy, and check that the filtered list is empty.

```bash
aws iam detach-role-policy --role-name "${HOST_ROLE:?}" --policy-arn "${HOST_POLICY_ARN:?}"
aws iam list-attached-role-policies --role-name "$HOST_ROLE" \
  --query "AttachedPolicies[?PolicyArn=='$HOST_POLICY_ARN']"
```

Delete the Workshop 4 stack. If the waiter fails, inspect CloudFormation events and resolve the dependency before proceeding.

```bash
aws cloudformation delete-stack --region "$AWS_REGION" --stack-name "${W4_STACK:?}"
aws cloudformation wait stack-delete-complete --region "$AWS_REGION" --stack-name "$W4_STACK"
```

Verify `DELETE_COMPLETE` in the CloudFormation **Deleted** view. Confirm removal of the Runtime, Gateway, Lambda function, table, and stack IAM resources in their service consoles. If you enabled Policy, [verify removal of the engine and policy](POLICY.md#clean-up).

### Verify the workload identities

For each recorded ARN, use the name after the final slash. Restore the saved lines first if you changed shells.

```bash
for identity in "${GATEWAY_IDENTITY:-}" "${RUNTIME_IDENTITY:-}"; do
  [[ "$identity" == arn:*/workload-identity/?* ]] || continue
  echo "Checking ${identity##*/}"
  if aws bedrock-agentcore-control get-workload-identity --region "${AWS_REGION:?}" \
    --name "${identity##*/}" --query workloadIdentityArn --output text; then
    echo "Identity still present"
  fi
done
```

For a complete deployment, expect **two** [`ResourceNotFoundException` responses](https://docs.aws.amazon.com/bedrock-agentcore-control/latest/APIReference/API_GetWorkloadIdentity.html), one for each name. A skipped check, access error, or other failure cannot confirm removal. If an identity remains, recheck it in AgentCore Identity and investigate its ownership. Leave shared identities untouched.

### Remove the archives and review the logs

Remove the two uploaded objects and the dedicated bucket.

```bash
aws s3 rm "s3://${BUCKET:?}/${CODE_KEY:?}"
aws s3 rm "s3://$BUCKET/${TOOL_KEY:?}"
aws s3 ls "s3://$BUCKET/"
aws s3 rb "s3://$BUCKET"
aws s3api head-bucket --bucket "$BUCKET"
```

Expect the listing to be empty before bucket removal and `404` afterward. An access error leaves deletion unverified. Check for log groups by the exact generated function name and runtime ID.

```bash
RUNTIME_ID=${CITY5G_RUNTIME_ARN##*/}
for prefix in "/aws/lambda/${TOOL_NAME:?}" "/aws/bedrock-agentcore/runtimes/${RUNTIME_ID:?}"; do
  aws logs describe-log-groups --region "$AWS_REGION" --log-group-name-prefix "$prefix" \
    --query 'logGroups[].logGroupName'
done
```

After reviewing each result, delete only a confirmed lab group using `aws logs delete-log-group --region "$AWS_REGION" --log-group-name NAME`. Repeat the listing and verify the lab groups are gone. CloudWatch metrics expire under the service retention policy.

Keep any reports you need. In the **controller terminal**, run `deactivate`. Check the saved paths before removing the controller's `$W4_ENV` and the deployer's `$BUILD` directories. Return to [section 12](../README.md#12-clean-up-5-min) for Workshop 2 cleanup.

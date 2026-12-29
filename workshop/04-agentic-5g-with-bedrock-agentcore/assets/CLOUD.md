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

> [!IMPORTANT]
> The local tests use fakes. This stack, the packaging steps and the live agent calls have **not** been run against AWS. Try them in a disposable lab account first.

## Prerequisites

- A Linux shell with AWS CLI v2 (recent enough for `bedrock-agentcore`), Python 3.10+, [uv](https://docs.astral.sh/uv/), and `zip`.
- A Region that offers AgentCore Runtime and Gateway.
- Approved access to a regional foundation model that supports Converse tool use with streaming. Inference profiles need a different IAM resource in the template.
- A deployer role that may manage CloudFormation, IAM roles and policies, Lambda, DynamoDB, S3 and AgentCore, including `s3:GetObject` for the two deployment archives and `iam:PassRole` for the roles in this stack.

Costs include model tokens for three agents per decision, AgentCore, Lambda, DynamoDB, S3, CloudWatch metrics and logs.

## Deploy

Run from the `assets` directory.

```bash
export AWS_REGION=us-west-2            # your lab Region
SUFFIX=$(python3 -c 'import secrets; print(secrets.token_hex(5))')
export STACK="city5g-$SUFFIX"
read -rp 'Approved Bedrock model ID: ' MODEL_ID
export BUCKET="$STACK-$AWS_REGION"
aws s3 mb "s3://$BUCKET" --region "$AWS_REGION"

# Target the Linux ARM64 runtime even when the management host is x86.
BUILD=$(mktemp -d)
uv pip install --python-platform aarch64-manylinux_2_28 --python-version 3.13 \
  --only-binary=:all: --target "$BUILD/pkg" -r aws/requirements.txt
cp aws/agent.py "$BUILD/pkg/"
(cd "$BUILD/pkg" && zip -qr ../agent.zip .)
zip -j "$BUILD/tool.zip" aws/tool.py
export CODE_KEY="agent-$SUFFIX.zip" TOOL_KEY="tool-$SUFFIX.zip"
aws s3 cp "$BUILD/agent.zip" "s3://$BUCKET/$CODE_KEY"
aws s3 cp "$BUILD/tool.zip" "s3://$BUCKET/$TOOL_KEY"
aws cloudformation deploy --region "$AWS_REGION" --stack-name "$STACK" \
  --template-file aws/template.yaml --capabilities CAPABILITY_IAM \
  --parameter-overrides ModelId="${MODEL_ID:?}" RuntimeName="city5g_$SUFFIX" \
    CodeBucket="$BUCKET" CodeKey="$CODE_KEY" ToolKey="$TOOL_KEY"
aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$STACK" \
  --query 'Stacks[0].Outputs'
```

Stop on any failure. Keep this shell and the stack outputs for cleanup. Use a fresh dedicated bucket and a role assigned only to this lab. For [direct code deployment](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-get-started-code-deploy-python.html), the archive puts `agent.py` at its root.

In the deployer shell, record the table and runtime ARN for the host and grant the generated policy to the dedicated host role.

```bash
output() {
  aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
HOST_POLICY_ARN=$(output HostPolicyArn)
read -rp 'Dedicated management host role name: ' HOST_ROLE
aws iam attach-role-policy --role-name "${HOST_ROLE:?}" --policy-arn "${HOST_POLICY_ARN:?}"
output TableName
output RuntimeArn
```

## Connect the controller

In the management host shell, from the Workshop 4 `assets` directory, use the values printed by the deployer. Use the same Region and the host role.

```bash
uv venv --python 3.13
source .venv/bin/activate
uv pip install 'boto3>=1.45,<2'
read -rp 'Region: ' AWS_REGION
read -rp 'TableName: ' CITY5G_TABLE
read -rp 'RuntimeArn: ' CITY5G_RUNTIME_ARN
export AWS_REGION CITY5G_TABLE CITY5G_RUNTIME_ARN
```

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

## Trace one decision

In the live report choose a `rounds[].snapshot.snapshot_id`. In the DynamoDB console, use a read-authorized observer account to look up that key and then `decision#<snapshot_id>` in the stack table. Compare all three votes with the local report. The acceptance record describes the response even when local policy vetoes the change. Keep the controller role write-only on this table.

In CloudWatch, find `City5G/Agentic` and graph `DecisionLatency` and `Decisions` by status. If the organizer enabled AgentCore observability, locate the runtime session `city5g-<snapshot_id>` and compare its tool calls with the diagram. The aggregate metrics alone cannot identify a single run.

**Exercise** — In the smoke test above, set `shared_drops` to zero in a fresh fictional snapshot before calling `cloud.decide`. Compare the core vote with `lab.policy(snapshot)`. Even unanimous support cannot authorize a cap without evidence of drops. This extra test invokes the model.

## If a call is slow or fails

- `lab.py` rejects answers for measurements older than 120 seconds (`STALE`), and the host stops waiting after 110 seconds without a response. There is no automatic retry.
- Check `DecisionLatency` in the `City5G/Agentic` CloudWatch namespace.
- `INCONCLUSIVE` means the call failed: read the Runtime and Lambda logs. `REJECTED` means the reply did not match the snapshot or the allowed words.

## What is protected

- The model sees the snapshot fields only. No addresses, context name, subscriber data or credentials.
- The tool role can only `GetItem`. It accepts 32 hexadecimal characters, so it cannot read decision records.
- Snapshots are written once with a condition and no component updates them. This is an application rule: a principal with `PutItem` could overwrite an item by omitting the condition.
- Metrics carry a status and latency, never snapshot IDs. The agent code does not print model text. Review AgentCore and Lambda logs before sharing them.

## Test

```bash
python3 -B test_cloud.py -v
```

## Tear down

Use the deployer shell and confirm the stack name. Export any decision records you need first. Deleting the stack deletes the table. Detach the host policy before deleting.

```bash
aws iam detach-role-policy --role-name "${HOST_ROLE:?}" --policy-arn "${HOST_POLICY_ARN:?}"
aws cloudformation delete-stack --region "$AWS_REGION" --stack-name "$STACK"
aws cloudformation wait stack-delete-complete --region "$AWS_REGION" --stack-name "$STACK"
aws s3 rm "s3://${BUCKET:?}/${CODE_KEY:?}"
aws s3 rm "s3://$BUCKET/${TOOL_KEY:?}"
aws s3 rb "s3://$BUCKET"
aws logs describe-log-groups --region "$AWS_REGION" \
  --query "logGroups[?contains(logGroupName,'city5g')].logGroupName"
```

Delete the listed log groups that belong to this stack with `aws logs delete-log-group --log-group-name NAME`. CloudWatch metrics cannot be deleted and expire on their own.

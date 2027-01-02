# Restrict access to network snapshots

[Workshop 4](../README.md#9-deploy-the-role-agents-25-min) · [Cloud setup](CLOUD.md) · [Clean up](#clean-up)

**Optional, 30–45 minutes.** Start after the normal AWS smoke test. Use only
your dedicated Workshop 4 stack, in the same two terminals. Stop any live
runs before updating it. The exercise incurs Policy, Runtime, model, Lambda,
DynamoDB and monitoring charges. It does not send traffic to the UEs.

## Predict the outcome

Open [the template](aws/template.yaml) at `SnapshotRead`. The permit names
the Runtime's assumed role, the exact action `snapshots___get_snapshot` and
this Gateway ARN. It excludes IDs starting with **13 zeros**. A UUIDv4 in
hexadecimal always has a 4 in position 13, so ordinary snapshots never match
the exclusion. The probe will deliberately construct a different valid lab ID.

The prefix is a teaching device. It cannot establish ownership or tenant
identity. The three specialists share a single IAM principal. The tool only
reads snapshots, and its Lambda role has no network control permissions.

**Question.** Will a restricted ID make the tool disappear from `tools/list`?

<details><summary>Show answer</summary>

The list request has no snapshot argument. The role can still call the tool
with an ordinary ID, so the tool remains visible. The Gateway evaluates the
actual ID during `tools/call`. With no matching permit the decision is deny.

</details>

## Check CLI support

In the **deployer terminal**, check that your AWS CLI v2 recognizes the Gateway command. This local check makes no AWS request.

```bash
aws bedrock-agentcore-control get-gateway --generate-cli-skeleton input
```

Expect a JSON object containing `gatewayIdentifier`. For `Invalid choice`, use an [updated CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) in this terminal and repeat the check. The standard lab can proceed without this exercise.

## Set the Gateway to LOG_ONLY

In the **deployer terminal**, confirm the account, Region and stack. The
Region must support AgentCore Policy and these CloudFormation resources.
The deployer needs permission to manage the engine and resource-scoped
policy, update this Gateway and its execution role, and pass the lab roles.
See [AWS permissions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-permissions.html).
Keep deployment access separate from the controller. Anyone able to update
the Gateway can change enforcement. Do not use a shared Gateway.

```bash
aws sts get-caller-identity
aws cloudformation describe-stacks --region "${AWS_REGION:?}" --stack-name "${W4_STACK:?}" \
  --query 'Stacks[0].[StackId,StackStatus,Parameters]'
for kind in PolicyEngine Policy; do
  aws cloudformation describe-type --region "$AWS_REGION" --type RESOURCE \
    --type-name "AWS::BedrockAgentCore::$kind" --query TypeName
done
```

Stop if the resources are unavailable or any identifier differs from the saved stack. From `assets`, reuse the [deployer's output function](CLOUD.md#deploy). CloudFormation reuses the existing package and model parameters on update.

```bash
snapshot_mode() {
  [[ "$#" == 1 && ( "$1" == LOG_ONLY || "$1" == ENFORCE ) ]] || return 1
  [[ "${W4_STACK:?}" == "city5g-${SUFFIX:?}" ]] || return 1
  aws cloudformation deploy --region "${AWS_REGION:?}" --stack-name "$W4_STACK" \
    --template-file aws/template.yaml --capabilities CAPABILITY_IAM \
    --parameter-overrides SnapshotMode="$1" || return 1
  aws bedrock-agentcore-control get-gateway --region "$AWS_REGION" \
    --gateway-identifier "$(output SnapshotGatewayId)" \
    --query '{Status:status,Engine:policyEngineConfiguration}' --output json
}
snapshot_mode LOG_ONLY && output SnapshotEngineId && output SnapshotGatewayId
```

Save the final two lines for the metric checks and cleanup. They show the engine ID, then the Gateway ID. Confirm `Status` is `READY`, the mode is `LOG_ONLY`, and the engine ARN ends in the first ID. Wait for stack updates to finish. On failure inspect stack events before retrying or cleaning up.

### Choose your evidence before running the probes

Use the [default CloudWatch metrics](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-policy-metrics.html) to compare decisions by mode. `LOG_ONLY` evaluates requests without enforcing the decision. It does not turn on tracing.

For request-level evidence, use existing Gateway traces if authorized. Only enable tracing on your dedicated lab Gateway if you have permission and a dedicated destination. Otherwise use metrics and leave shared logging settings unchanged.

## Run a pair of reads

In the **controller terminal** with the environment from [CLOUD.md](CLOUD.md)
active, run both probes. Each call creates a new immutable snapshot and
invokes the role agents. Retain the IDs for tracing.

```bash
probe_snapshots() {
  date -u
  python3 -B - <<'PY'
import cloud, lab
for restricted in (False, True):
    s = lab.observe(lab.Replay("accident"), "accident", 1, False)
    if restricted:
        s["snapshot_id"] = "0" * 13 + s["snapshot_id"][13:]
    print("restricted" if restricted else "ordinary", s["snapshot_id"], flush=True)
    try:
        print(cloud.decide(s))
    except ValueError as error:
        print(error)
PY
}
probe_snapshots
```

In `LOG_ONLY`, expect usable votes for **both** IDs. Record the UTC start and end times and snapshot IDs for each pair. Use the [evidence checks](#inspect-the-evidence) below before switching modes.

In the **deployer terminal**, change the Gateway mode.

```bash
snapshot_mode ENFORCE
```

Confirm `READY`, `ENFORCE`, and the same engine ARN. In the **controller terminal**, repeat the probes with fresh IDs.

```bash
probe_snapshots
```

| Mode | Ordinary ID | Restricted ID |
| --- | --- | --- |
| LOG_ONLY | Allowed, expect votes | Deny recorded, read still runs |
| ENFORCE | Allowed, expect votes | Deny enforced, expect no usable votes |

## Inspect the evidence

In CloudWatch → Metrics → `AWS/Bedrock-AgentCore`, compare the **Sum** of `AllowDecisions` and `DenyDecisions` separately for the two UTC windows. Choose the series with these four dimensions.

| Dimension | Value |
| --- | --- |
| `OperationName` | `AuthorizeAction` for the tool call |
| `Mode` | `LOG_ONLY` for the first pair, `ENFORCE` for the second |
| `PolicyEngine` | The short ID from `SnapshotEngineId` |
| `TargetResource` | The short ID from `SnapshotGatewayId` |

The invocation series can omit `ToolName`. Exclude `PartiallyAuthorizeActions` from these totals because it measures tool discovery. Multiple specialists can read the same snapshot, and a model can request the tool more than once. The counts can therefore vary between runs.

Both modes should have allow and deny decisions. Only `ENFORCE` blocks the restricted read. Metrics aggregate requests, so they cannot identify a single snapshot. If the series is empty, allow for publication delay and recheck the same time window.

If you have tracing, inspect the Policy spans in `aws/spans` for the decision, reason, and Gateway mode. Compare the tool listing with the denied invocation. A controller error, a timeout or a missing model response alone cannot prove a policy denial.
If the ordinary read fails, check the Runtime role, target name and Gateway
permissions before continuing. If a restricted read succeeds in ENFORCE,
stop and check the attached engine, mode and matching policies.

After confirming the ordinary read succeeds, the restricted read fails in `ENFORCE`, and the corresponding deny decisions are visible, return to
[the live accident](../README.md#10-run-the-live-accident-15-min). The controller
still checks evidence and votes before making any local change.

## Observed results

On 2027-01-02 UTC in `us-east-1`, we ran one pair of probes per mode. The last two columns show CloudWatch sums for `AuthorizeAction` on the dedicated Gateway during each probe window.

| Mode | Ordinary ID | Restricted ID | AllowDecisions | DenyDecisions |
| --- | --- | --- | ---: | ---: |
| `LOG_ONLY` | Three votes | Three votes | 3 | 3 |
| `ENFORCE` | Three votes | No usable votes (`INCONCLUSIVE`) | 3 | 1 |

The restricted read returned votes only in `LOG_ONLY`. The counts describe the two probe windows. We did not collect request-level traces.

We then ran the live accident with `ENFORCE`. The ambulance and festival receivers measured 4.235 and 3.600 Mbit/s before the cap, then 6.000 and 1.175 Mbit/s under the cap. Both rates met their targets, but the festival receiver lost 15,055 of 18,747 datagrams. The controller reported `SATISFIED`, recovery `RESTORED`, and `limited=false`. The local controller applied and removed the cap. Gateway Policy governed snapshot reads.

## Clean up

Keep the engine attached until you finish the lab. Follow [the stack teardown](CLOUD.md#tear-down).
In CloudFormation check the deleted stack's events for both `SnapshotRead`
and `SnapshotEngine`. Verify the saved engine ID is absent in the AgentCore
console. Remove only tracing destinations you created exclusively for the
exercise. Never delete a shared log group. The [next authorization lab](../../07-agentcore-policy/README.md)
uses its own resources.

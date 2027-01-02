# Write and test a tool authorization rule

[Return to Workshop 7](../README.md#04-write-a-read-rule) · [AWS lab](AWS.md)

Take one request from the [case file](fixtures/cases.json). Start with
`read`. The caller has assumed the reader role and wants to inspect a
snapshot. Write down the three values you would trust for this decision.

| Cedar field | Value in this lab | Where it comes from |
| --- | --- | --- |
| `principal` | Reader or operator assumed role | IAM-authenticated caller |
| `action` | `traffic___get_snapshot` | Gateway target name, three underscores and MCP tool name |
| `resource` | This Gateway's ARN | CloudFormation stack |
| `context.input` | Tool arguments such as `snapshot_id` | Client request, subject to validation |

## Start with one read

Draft a single permission on paper or in a scratch file outside the package.
Use the assumed-role ARN without a session name. The following placeholders
are resolved by CloudFormation in the live lab.

```cedar
permit(
    principal == AgentCore::IamEntity::"arn:${AWS::Partition}:sts::${AWS::AccountId}:assumed-role/${Reader}",
    action == AgentCore::Action::"traffic___get_snapshot",
    resource == AgentCore::Gateway::"${Gateway.GatewayArn}"
);
```

Which **three other caller–tool pairs** must the lab allow for reads? Extend the rule to cover
them, then compare your version with [allow-read.cedar](policies/allow-read.cedar).
The operator needs both reads and the reader also needs to see the current
profile. The shared rule tests the principal type before comparing its ID.
A field such as `role` supplied by a model cannot change this identity.

## Add writes and a hard limit

1. Open [allow-operator.cedar](policies/allow-operator.cedar). Only the operator
   has a permit for apply and restore. A new action has no permit by default.
2. Find [forbid-unsafe-rates.cedar](policies/forbid-unsafe-rates.cedar).
   Match its principal to the operator in the permit. The reader lacks
   a write permit, so even a valid pair is denied for that caller.
   Predict what happens when an operator requests 4,999/1,700. Even with a
   matching permit, a matching forbid wins in `ENFORCE`.
3. Explain why the forbid names only the apply action. Restore has no rate
   arguments. Its job is to remove the override.
4. Inspect [controller.py](controller.py). It repeats the bounds, checks the
   combined budget and looks up snapshot age. The rules here deliberately
   leave the combined budget to the backend so you can observe that check.

## Test the actual policy text locally

**Optional.** The [renderer](aws/render.py) inserts all three rules as
`!Sub` strings. If you have [uv](https://docs.astral.sh/uv/) and can download
the test dependencies, run the following in `assets` to evaluate the Cedar
text and test signed requests locally. The tests mock the network transport.

```bash
uv run --no-project --with cedarpy==4.12.3 --with boto3 python -B -m unittest -v test_aws
```

Check that `test_cedar` prints `ok`. It evaluates the rule text using
fictional IAM identities and a test Gateway. It covers the lower and upper
limits, a different Gateway, an unrelated principal and an unknown tool.
Local evaluation cannot verify the AWS-generated schema, role trust or the
actual Gateway association. Use [the signed probes](AWS.md#3-test-enforcement)
for those checks on the second pass.

**Review question.** Would the current rate restriction cover another writer
or an unrelated tool? It applies only to the operator's `apply_traffic_profile`.
If you add another writer, review the permit and restriction together.
Rerun the tests whenever a principal or target changes.

See [AWS Gateway policy behavior](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html)
and [enforcement modes](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-enforcement-modes.html).

[Return to chapter 04 and compare the callers](../README.md#04-write-a-read-rule).

# Compare the traffic tool permissions

[Return to Workshop 7](../README.md#04-compare-the-read-permissions) · [AWS lab](AWS.md)

Take one request from the [case file](fixtures/cases.json). Start with
`read`. The caller has assumed the reader role and wants to inspect a
snapshot. Identify the caller, the action and the Gateway. Which values
can the client choose in the tool arguments?

| Cedar field | Value in this lab | Where it comes from |
| --- | --- | --- |
| `principal` | Reader or operator assumed role | IAM-authenticated caller |
| `action` | `traffic___get_snapshot` | Gateway target name, three underscores and MCP tool name |
| `resource` | This Gateway's ARN | CloudFormation stack |
| `context.input` | Tool arguments such as `snapshot_id` | Client request, subject to validation |

## Start with one read

Match the first three rows to this permit for a single read. The assumed-role
ARN omits the session name. CloudFormation resolves the placeholders in
the live lab.

```cedar
permit(
    principal == AgentCore::IamEntity::"arn:${AWS::Partition}:sts::${AWS::AccountId}:assumed-role/${Reader}",
    action == AgentCore::Action::"traffic___get_snapshot",
    resource == AgentCore::Gateway::"${Gateway.GatewayArn}"
);
```

Which **three other caller–tool pairs** must the lab allow for reads?
Compare your prediction with [allow-read.cedar](policies/allow-read.cedar).
The operator needs both reads and the reader also needs to see the current
profile. The shared rule tests the principal type before comparing its ID.
A field such as `role` supplied by a model cannot change this identity.

[Continue to chapter 05 and work out the rate limits](../README.md#05-restrict-the-arguments).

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

**Review question.** Would the current rate restriction cover another writer
or an unrelated tool? It applies only to the operator's `apply_traffic_profile`.
If you add another writer, review the permit and restriction together.
On the second pass, [deploy the rules](AWS.md#2-deploy) and use
[signed probes](AWS.md#3-test-enforcement) to verify the decisions.

See [AWS Gateway policy behavior](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/use-gateway-with-policy.html)
and [enforcement modes](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-enforcement-modes.html).

[Return to chapter 05 and compare the callers](../README.md#05-restrict-the-arguments).

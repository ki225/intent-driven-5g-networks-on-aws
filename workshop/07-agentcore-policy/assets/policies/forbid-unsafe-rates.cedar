forbid(
    principal == AgentCore::IamEntity::"arn:${AWS::Partition}:sts::${AWS::AccountId}:assumed-role/${Operator}",
    action == AgentCore::Action::"traffic___apply_traffic_profile",
    resource == AgentCore::Gateway::"${Gateway.GatewayArn}"
) when {
    context.input.ambulance_kbps < 5000 ||
    context.input.ambulance_kbps > 6000 ||
    context.input.festival_kbps < 1000 ||
    context.input.festival_kbps > 2200
};

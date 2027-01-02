permit(
    principal is AgentCore::IamEntity,
    action in [
        AgentCore::Action::"traffic___get_snapshot",
        AgentCore::Action::"traffic___get_traffic_profile"
    ],
    resource == AgentCore::Gateway::"${Gateway.GatewayArn}"
) when {
    principal.id == "arn:${AWS::Partition}:sts::${AWS::AccountId}:assumed-role/${Reader}" ||
    principal.id == "arn:${AWS::Partition}:sts::${AWS::AccountId}:assumed-role/${Operator}"
};

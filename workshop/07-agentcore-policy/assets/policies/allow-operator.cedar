permit(
    principal == AgentCore::IamEntity::"arn:${AWS::Partition}:sts::${AWS::AccountId}:assumed-role/${Operator}",
    action in [
        AgentCore::Action::"traffic___apply_traffic_profile",
        AgentCore::Action::"traffic___restore_traffic_profile"
    ],
    resource == AgentCore::Gateway::"${Gateway.GatewayArn}"
);

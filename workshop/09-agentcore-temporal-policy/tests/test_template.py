"""Offline checks for the embedded handler, Gateway schema and policy boundaries."""

import json
from pathlib import Path
import re
import sys
import unittest

ASSETS = Path(__file__).resolve().parents[1] / "assets"
sys.path.insert(0, str(ASSETS))

from aws.render import render


class TemplateTests(unittest.TestCase):
    def setUp(self):
        self.template = render()

    def resource(self, name):
        return self.template.split(f"\n  {name}:\n", 1)[1].split("\n\n", 1)[0]

    def test_inline_handler_and_stack_contract(self):
        code = json.loads(re.search(r"ZipFile: (.+)", self.template)[1])
        self.assertEqual(code, (ASSETS / "tool.py").read_text(encoding="utf-8"))
        self.assertIn("Handler: index.handler", self.resource("Tool"))
        self.assertLessEqual(len(self.template.encode()), 51200)
        outputs = self.template.split("\nOutputs:\n")[1]
        self.assertEqual(set(re.findall(r"^  (\w+):", outputs, re.M)),
                         {"Url", "Table", "Operator", "Approver", "EngineId", "GatewayId"})

    def test_approval_and_profile_writes_are_separate(self):
        self.assertIn("!Not [!Equals [!Ref TesterArn, !Ref ApproverArn]]", self.template)
        self.assertIn("AWS: !Ref TesterArn", self.resource("Operator"))
        approver = self.resource("Approver")
        self.assertIn("AWS: !Ref ApproverArn", approver)
        self.assertEqual(re.findall(r"Action: dynamodb:(\w+)", approver), ["GetItem", "PutItem"])
        self.assertEqual(re.findall(r"LeadingKeys: \['(.*?)'\]", approver), ["change#*", "approval#*"])
        self.assertNotIn("InvokeGateway", approver)
        self.assertNotIn("dynamodb:", self.resource("TestAccess"))
        self.assertIn("dynamodb:ConditionCheckItem", self.resource("ToolRole"))
        self.assertIn("LeadingKeys: ['snapshot#*', 'change#*', profile]", self.resource("ToolRole"))

    def test_evidence_and_rate_fields_are_required(self):
        target = self.resource("Target")
        tools = dict(re.findall(r"- Name: (\w+)\n(.*?)(?=- Name: |\Z)", target, re.S))
        self.assertEqual(len(tools), 6)
        for name, key, kind in (("get_snapshot", "snapshot_id", "string"),
                                ("get_approval_status", "approved", "boolean")):
            output = tools[name].split("OutputSchema:")[1]
            self.assertIn(f"{key}: {{Type: {kind}}}", output)
            self.assertIn(f"Required: [{key}]", output)
        for name in ("create_change_request", "apply_traffic_profile"):
            declared = set(re.findall(r"(\w+): \{Type:", tools[name]))
            required = re.search(r"Required: \[(.*?)\]", tools[name])[1].split(", ")
            self.assertEqual(declared, set(required))
            self.assertIn("ambulance_kbps", required)
            self.assertIn("festival_kbps", required)

    def test_only_the_temporal_permit_grants_apply(self):
        self.assertIn("Mode: ENFORCE", self.resource("Gateway"))
        self.assertIn("bedrock-agentcore:GetWorkloadAccessToken", self.resource("SessionAccess"))
        for name, dependency in (("Operate", "Target"), ("Apply", "Operate"),
                                 ("LimitAttempts", "Apply"), ("TestAccess", "LimitAttempts")):
            self.assertIn(f"DependsOn: {dependency}\n", self.resource(name))
        self.assertEqual(self.template.count("ValidationMode: FAIL_ON_ANY_FINDINGS"), 3)
        operate, apply, limit = [json.loads(s) for s in
                                 re.findall(r"Statement: !Sub (.+)", self.template)]
        self.assertNotIn("apply_traffic_profile", operate)
        self.assertIn("restore_traffic_profile", operate)
        self.assertTrue(apply.startswith("permit("))
        self.assertIn('action == AgentCore::Action::"traffic___apply_traffic_profile"', apply)
        self.assertEqual(apply.count("formerly within 5m"), 2)
        self.assertEqual(apply.count("::response{"), 2)
        self.assertIn("output.snapshot_id: context.input.snapshot_id", apply)
        self.assertIn("input.change_id: context.input.change_id", apply)
        self.assertIn("output.approved: true", apply)
        self.assertTrue(limit.startswith("forbid("))
        self.assertIn('traffic___apply_traffic_profile"::request{', limit)
        self.assertIn("&& n > 2", limit)


if __name__ == "__main__":
    unittest.main()

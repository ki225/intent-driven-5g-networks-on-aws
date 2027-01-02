"""Offline checks for the deployable files and the Gateway response parser."""
from importlib.util import find_spec
import json
import os
import re
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from aws.probe import BASELINE, MCP_VERSION, RATES, READ, WRITE, check_stack, client, exercise, main, restore_profile, unpack
from aws.render import render
from aws.tool import handler
from test_authorization import FakeDynamo

try:
    import cedarpy
except ImportError:
    cedarpy = None


def statements():
    """Substitute fictitious CloudFormation values into the actual Cedar source."""
    contents = render()
    for key, value in {
        "Gateway.GatewayArn": "lab",
        "AWS::Partition": "aws",
        "AWS::AccountId": "123456789012",
        "Reader": "Reader",
        "Operator": "Operator",
    }.items():
        contents = contents.replace("${" + key + "}", value)
    return "\n".join(json.loads(s) for s in re.findall(r"Statement: !Sub (.+)", contents))


class DeploymentTests(unittest.TestCase):
    def test_rollback_only_allows_verified_recovery(self):
        admin = Mock()
        lookup = admin.client.return_value.get_gateway
        args = ("UPDATE_ROLLBACK_COMPLETE", "ENFORCE", True, "https://lab-123.example/mcp", admin)
        for status, mode in [("READY", "LOG_ONLY"), ("UPDATING", "ENFORCE")]:
            lookup.return_value = dict(status=status, policyEngineConfiguration=dict(mode=mode))
            with self.assertRaises(RuntimeError):
                check_stack(*args)
        lookup.return_value = dict(status="READY", policyEngineConfiguration=dict(mode="ENFORCE"))
        check_stack(*args)
        lookup.assert_called_with(gatewayIdentifier="lab-123")
        for status, mode, restore in [("UPDATE_ROLLBACK_COMPLETE", "ENFORCE", False),
                                      ("UPDATE_ROLLBACK_COMPLETE", "LOG_ONLY", True),
                                      ("ROLLBACK_COMPLETE", "ENFORCE", True)]:
            with self.assertRaises(RuntimeError):
                check_stack(status, mode, restore, args[3], admin)

    def test_restore_fails_when_readback_disagrees(self):
        operator = Mock(side_effect=[dict(status="OK", **BASELINE), dict(status="OK", **RATES)])
        with self.assertRaises(RuntimeError):
            restore_profile(operator)

    @unittest.skipUnless(find_spec("boto3"), "Install boto3 for the mocked CLI test")
    def test_restore_only_skips_snapshot_seeding_and_write_trials(self):
        stack = "arn:aws:cloudformation:us-east-1:123456789012:stack/w7123456789abc/abcd"
        outputs = {"Mode": "ENFORCE", "Operator": "lab-operator",
                   "Url": "https://w7123456789abc-abc.gateway.bedrock-agentcore.us-east-1.amazonaws.com/mcp"}
        admin = Mock()
        sts, cfn = Mock(), Mock()
        admin.client.side_effect = {"sts": sts, "cloudformation": cfn}.__getitem__
        sts.get_caller_identity.return_value = {"Account": "123456789012"}
        cfn.describe_stacks.return_value = {"Stacks": [{
            "StackStatus": "CREATE_COMPLETE",
            "Outputs": [{"OutputKey": k, "OutputValue": v} for k, v in outputs.items()]}]}
        operator = Mock(return_value=dict(status="OK", **BASELINE))
        with patch("sys.argv", ["probe.py", stack, "ENFORCE", "--restore-only"]), \
                patch("boto3.Session", return_value=admin), patch("aws.probe.assume") as assume, \
                patch("aws.probe.client", return_value=operator), patch("builtins.print"):
            main()
        assume.assert_called_once_with(sts, "lab-operator", "us-east-1")
        self.assertEqual(operator.call_args_list, [
            call("restore_traffic_profile"), call("get_traffic_profile")])

    def test_restore_after_unexpected_reader_write_or_failed_restore(self):
        baseline = dict(status="OK", **BASELINE)
        applied = dict(status="OK", **RATES)
        for mode in ("ENFORCE", "LOG_ONLY"):
            with self.subTest(mode=mode):
                if mode == "ENFORCE":
                    # A broken permit let the reader write before the operator trial.
                    reader = Mock(side_effect=[READ, {"status": "OK", "snapshot_id": "fresh"}, applied])
                    operator = Mock(side_effect=[READ | WRITE, baseline, baseline, baseline])
                else:
                    reader = Mock(side_effect=TimeoutError("reader restore timed out"))
                    operator = Mock(side_effect=[applied, baseline, baseline])
                with self.assertRaises(RuntimeError if mode == "ENFORCE" else TimeoutError):
                    exercise(reader, operator, mode)
                self.assertEqual(operator.call_args_list[-2:], [
                    call("restore_traffic_profile"), call("get_traffic_profile")])

    def test_renderer(self):
        template = render()
        cedar = statements()
        self.assertNotIn(".cedar@", template)
        self.assertIn(f"SupportedVersions: ['{MCP_VERSION}']", template)
        self.assertNotIn("${", cedar)
        self.assertEqual(3, template.count("Type: AWS::BedrockAgentCore::Policy\n"))
        self.assertEqual(3, template.count("ValidationMode: FAIL_ON_ANY_FINDINGS"))
        self.assertEqual(3, cedar.count('resource == AgentCore::Gateway::"lab"'))
        actions = set(re.findall(r'AgentCore::Action::"([^"]+)"', cedar))
        self.assertEqual(READ | WRITE, actions)
        self.assertEqual(actions, {"traffic___" + name for name in
                                   re.findall(r"^ +\- Name: (\w+)$", template, re.M)})

    def test_caller_access_waits_for_the_complete_policy_set(self):
        template = render()
        for resource, dependency in (("AllowRead", "Target"), ("AllowOperator", "AllowRead"),
                                     ("ForbidUnsafeRates", "AllowOperator"), ("TestAccess", "ForbidUnsafeRates")):
            block = template.split(f"\n  {resource}:\n", 1)[1].split("\n\n", 1)[0]
            self.assertIn(f"\n    DependsOn: {dependency}\n", block)
        writer = 'principal == AgentCore::IamEntity::"arn:aws:sts::123456789012:assumed-role/Operator"'
        self.assertIn("forbid(\n    " + writer, statements())
        self.assertIn("permit(\n    " + writer, statements())

    @unittest.skipUnless(find_spec("botocore"), "Install boto3 to test signed MCP requests")
    def test_signed_requests_match_gateway_version(self):
        from botocore.credentials import Credentials
        session = SimpleNamespace(get_credentials=lambda: Credentials("test", "test"))
        with patch("botocore.httpsession.URLLib3Session.send") as send, patch("builtins.print") as log:
            invoke = client("us-east-1", "https://example.invalid/mcp", session, "Reader")
            send.return_value = SimpleNamespace(status_code=200, headers={},
                                                content=b'{"result":{"tools":[]}}')
            invoke("list")
            send.return_value.headers["x-amzn-requestid"] = "call-2"
            send.return_value.content = b'{"result":{"structuredContent":{"status":"OK"}}}'
            invoke("get_snapshot", snapshot_id="fresh")
        self.assertEqual(send.call_count, 2)
        self.assertEqual([entry.args[1:3] for entry in log.call_args_list],
                         [("Reader", "list"), ("Reader", "get_snapshot")])
        self.assertTrue(all(entry.args[0].endswith("+00:00") for entry in log.call_args_list))
        self.assertEqual([entry.args[-1] for entry in log.call_args_list], ["unavailable", "call-2"])
        for call, method in zip(send.call_args_list, ("tools/list", "tools/call")):
            request = call.args[0]
            self.assertEqual(json.loads(request.body)["method"], method)
            self.assertIn(request.headers["MCP-Protocol-Version"], (MCP_VERSION, MCP_VERSION.encode()))
            self.assertIn("mcp-protocol-version", str(request.headers["Authorization"]))

    @unittest.skipUnless(find_spec("botocore"), "Install boto3 to test signed MCP requests")
    def test_gateway_failure_identifies_request(self):
        from botocore.credentials import Credentials
        session = SimpleNamespace(get_credentials=lambda: Credentials("test", "test"))
        with patch("botocore.httpsession.URLLib3Session.send") as send:
            invoke = client("us-east-1", "https://example.invalid/mcp", session)
            for code in (403, 200):
                send.return_value = SimpleNamespace(status_code=code, headers={"x-amz-request-id": "call-3"},
                                                    content=b'{"error":{"message":"failed"}}')
                with self.subTest(code=code), self.assertRaisesRegex(RuntimeError, "request_id call-3"):
                    invoke("list")

    def test_tool_response_is_distinct_from_gateway_denial(self):
        rejection = {"status": "REJECTED", "reason": "OVER_BUDGET"}
        self.assertEqual(unpack({"result": {"content": [{"text": json.dumps(rejection)}]}}),
                         rejection)
        denial = ("AuthorizeActionException - Tool Execution Denied: "
                  "Tool call not allowed due to policy enforcement [denied by default]")
        result = {"content": [{"text": denial}], "isError": True}
        self.assertEqual(unpack({"result": result}), {"status": "DENIED"})
        self.assertEqual(unpack({"error": {"message": denial}}), {"status": "DENIED"})
        with self.assertRaises(RuntimeError):
            unpack({"error": {"message": "Policy evaluation failed"}})

    def test_engine_failure_never_counts_as_an_enforced_denial(self):
        failure = "Tool Execution Denied: Policy Evaluation Internal Failure"
        for response in ({"result": {"content": [{"text": failure}], "isError": True}},
                         {"error": {"message": failure}}):
            with self.subTest(response=response), self.assertRaises(RuntimeError):
                unpack(response)


@unittest.skipUnless(cedarpy, "Optional: install cedarpy==4.12.3 to exercise the Cedar text")
class CedarTests(unittest.TestCase):
    def allowed(self, role, tool, args, gateway="lab"):
        arn = "arn:aws:sts::123456789012:assumed-role/" + role
        principal = {"type": "AgentCore::IamEntity", "id": arn}
        request = {
            "principal": principal, "action": {"type": "AgentCore::Action", "id": tool},
            "resource": {"type": "AgentCore::Gateway", "id": gateway},
            "context": {"input": args},
        }
        identity = {"uid": principal, "attrs": {"id": arn}, "parents": []}
        result = cedarpy.is_authorized(request, statements(), [identity])
        self.assertFalse(result.diagnostics.errors, result.diagnostics)
        return result.allowed

    def test_cedar(self):
        def allowed(role, tool, ambulance=5500, festival=1700, gateway="lab"):
            return self.allowed(role, tool, dict(ambulance_kbps=ambulance,
                                                 festival_kbps=festival), gateway)

        for tool in READ | WRITE:
            self.assertEqual(allowed("Reader", tool), tool in READ)
            self.assertTrue(allowed("Operator", tool))
            self.assertFalse(allowed("Unrelated", tool))
            self.assertFalse(allowed("Operator", tool, gateway="other"))
        self.assertFalse(allowed("Operator", "traffic___new_tool"))
        for a, f, decision in [(5000, 2200, True), (6000, 1000, True), (5500, 1701, True),
                                (4999, 1000, False), (5000, 999, False),
                                (6001, 1000, False), (5000, 2201, False)]:
            self.assertEqual(allowed("Operator", "traffic___apply_traffic_profile", a, f), decision)

    @patch.dict(os.environ, TABLE_NAME="lab")
    def test_probe_against_cedar_and_lambda(self):
        db = FakeDynamo()

        def caller(role, mode):
            def invoke(name, **args):
                if name == "list":
                    # Supply the discovery fixture. AWS performs partial evaluation here.
                    return READ if role == "Reader" else READ | WRITE
                tool = "traffic___" + name
                if not self.allowed(role, tool, args) and mode == "ENFORCE":
                    return {"status": "DENIED"}
                metadata = SimpleNamespace(custom={"bedrockAgentCoreToolName": tool})
                return handler(args, SimpleNamespace(client_context=metadata), db)
            return invoke

        for mode in ("ENFORCE", "LOG_ONLY", "ENFORCE"):
            exercise(caller("Reader", mode), caller("Operator", mode), mode)
            self.assertNotIn("profile", db.items)


if __name__ == "__main__":
    unittest.main()

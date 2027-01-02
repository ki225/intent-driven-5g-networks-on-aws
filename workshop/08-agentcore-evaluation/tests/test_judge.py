"""Check the recorded turn and AgentCore request without AWS credentials."""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ASSETS = Path(__file__).resolve().parents[1] / "assets"
sys.path.insert(0, str(ASSETS))

import judge


class JudgeTests(unittest.TestCase):
    def setUp(self):
        self.turn = judge.span("Choose a pair", "5500/1700", 100, 200)
        self.result = {
            "evaluatorId": "Builtin.Helpfulness", "value": 0.0, "explanation": "Missing units",
            "context": {"spanContext": {"traceId": self.turn["traceId"],
                                        "sessionId": self.turn["attributes"]["session.id"]}},
            "tokenUsage": {"inputTokens": 60, "outputTokens": 20, "totalTokens": 80},
        }
        self.sdk = Mock()

    def evaluate(self, results):
        self.sdk.client.return_value.evaluate.return_value = {"evaluationResults": results}
        with patch.dict(sys.modules, {"boto3": self.sdk}), \
                patch("sys.argv", ["judge.py", "turn.json"]), \
                patch.object(Path, "read_text", return_value=json.dumps(self.turn)), \
                patch("builtins.print") as output:
            judge.main()
        return json.loads(output.call_args.args[0])

    def test_zero_is_a_score_and_tokens_belong_to_the_judge(self):
        summary = self.evaluate([self.result])
        self.sdk.client.assert_called_once_with("bedrock-agentcore")
        self.sdk.client.return_value.evaluate.assert_called_once_with(
            evaluatorId="Builtin.Helpfulness", evaluationInput={"sessionSpans": [self.turn]})
        self.assertEqual(self.turn["scope"]["name"], "opentelemetry.instrumentation.city5g")
        self.assertEqual(self.turn["attributes"]["gen_ai.task.input"], "Choose a pair")
        self.assertEqual(self.turn["attributes"]["gen_ai.task.output"], "5500/1700")
        self.assertEqual(summary["value"], 0)
        self.assertEqual(summary["explanation"], "Missing units")
        self.assertEqual(summary["tokenUsage"]["totalTokens"], 80)

    def test_missing_failed_and_unrelated_results_are_not_scores(self):
        for results in ([], [self.result, self.result], [{"errorCode": "ThrottlingException"}],
                        [dict(self.result, value=None)], [dict(self.result, value=True)],
                        [dict(self.result, context={"spanContext": {"traceId": "other"}})]):
            with self.subTest(results=results), self.assertRaises(SystemExit):
                self.evaluate(results)

    def test_reject_non_agent_input_before_calling_aws(self):
        for self.turn in ([self.turn], {"status": "AGREED"}, dict(self.turn, attributes={}),
                          dict(self.turn, traceId=""), dict(self.turn, endTimeUnixNano=99)):
            with self.subTest(turn=self.turn), patch("sys.stderr"), self.assertRaises(SystemExit):
                self.evaluate([])
        self.sdk.client.assert_not_called()


if __name__ == "__main__":
    unittest.main()

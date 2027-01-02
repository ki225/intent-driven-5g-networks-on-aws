"""Exercise the clock, the reviewer and the signed client without an AWS account."""
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ASSETS = Path(__file__).resolve().parents[1] / "assets"
sys.path.insert(0, str(ASSETS))

import lab
import probe9
import tool


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000
        self.db = lab.Memory()
        self.call = lab.Session(self.db, lambda: self.now)
        self.args = lab.request(self.call)
        self.key = self.args["change_id"]

    def approve(self):
        tool.decision(self.db, self.key, True, self.now)
        self.assertTrue(self.call(lab.STATUS, change_id=self.key)["approved"])

    def test_replay_restores_the_baseline(self):
        run = subprocess.run([sys.executable, "-B", ASSETS / "lab.py", "replay"],
                             text=True, capture_output=True, check=True)
        for line in ("third attempt {'status': 'DENIED'}", "revoked {'status': 'REJECTED'",
                     "wrong ID {'status': 'DENIED'}", "readback {'ambulance_kbps': 6000"):
            self.assertIn(line, run.stdout)

    def test_independent_review_and_read(self):
        tool.decision(self.db, self.key, True, self.now)
        self.assertEqual(self.call(lab.APPLY, **self.args)["status"], "DENIED")
        self.call(lab.STATUS, change_id=self.key)
        self.assertEqual(self.call(lab.APPLY, **self.args)["status"], "APPLIED")
        self.assertEqual(self.call(lab.READ), lab.RATES)
        with self.assertRaises(ValueError):
            tool.decision(self.db, self.key, True, self.now)

    def test_different_session_or_different_snapshot(self):
        self.approve()
        other = lab.Session(self.db, lambda: self.now)
        other(lab.STATUS, change_id=self.key)
        self.assertEqual(other(lab.APPLY, **self.args)["status"], "DENIED")
        different = dict(self.args, snapshot_id="a" * 32)
        self.assertEqual(self.call(lab.APPLY, **different)["status"], "DENIED")
        self.assertEqual(self.call(lab.READ), lab.BASELINE)

    def test_revocation_and_expiration(self):
        self.approve()
        tool.decision(self.db, self.key, False, self.now)
        self.assertEqual(self.call(lab.APPLY, **self.args)["reason"], "NOT_CURRENT")
        self.now += tool.WINDOW + 1
        self.assertEqual(self.call(lab.APPLY, **self.args)["status"], "DENIED")
        with self.assertRaises(ValueError):
            tool.decision(self.db, self.key, True, self.now)

    def test_request_expires_while_the_reviewer_is_typing(self):
        with patch("builtins.print"), patch("builtins.input", return_value="APPROVE " + self.key), \
                patch("time.time", side_effect=[self.now, self.now + tool.WINDOW]), \
                self.assertRaisesRegex(SystemExit, "Start a new request"):
            probe9.review(self.db, self.key)
        self.assertNotIn("approval#" + self.key, self.db)
        self.assertEqual(self.call(lab.READ), lab.BASELINE)

    def test_backend_rejects_substitution_and_reuse(self):
        self.approve()
        altered = dict(self.args, festival_kbps=1600)
        self.assertEqual(self.call(lab.APPLY, **altered)["reason"], "CHANGE_MISMATCH")
        self.assertEqual(self.call(lab.APPLY, **self.args)["status"], "APPLIED")
        self.assertEqual(self.call(lab.APPLY, **self.args)["status"], "DENIED")
        self.call(lab.RESTORE)
        self.assertEqual(tool.execute(self.db, lab.APPLY, self.args, self.now)["reason"], "NOT_CURRENT")
        self.assertEqual(self.call(lab.READ), tool.BASELINE)

    def test_counter_includes_current_and_denied_requests(self):
        for _ in range(2):
            self.assertEqual(self.call(lab.APPLY, **self.args)["status"], "DENIED")
        self.approve()
        self.assertEqual(self.call(lab.APPLY, **self.args)["status"], "DENIED")
        self.assertEqual(self.call(lab.READ), tool.BASELINE)

    def test_invalid_requests_do_not_create_approvals(self):
        for rate in (True, 1701, 1700.0, 999):
            result = self.call("create_change_request", snapshot_id=self.args["snapshot_id"],
                               ambulance_kbps=5500, festival_kbps=rate)
            self.assertEqual(result["status"], "REJECTED")
        with patch("builtins.print"), patch("builtins.input", return_value="APPROVE wrong"), \
                patch("time.time", return_value=self.now), self.assertRaises(SystemExit):
            probe9.review(self.db, self.key)
        self.assertNotIn("approval#" + self.key, self.db)

    @unittest.skipUnless(find_spec("botocore"), "Install boto3 to check SigV4")
    def test_session_header_is_signed(self):
        from botocore.credentials import Credentials
        session = SimpleNamespace(get_credentials=lambda: Credentials("test", "test"))
        reply = SimpleNamespace(status_code=200, headers={}, content=b'{"result":{"structuredContent":{}}}')
        with patch("botocore.httpsession.URLLib3Session.send", return_value=reply) as send, patch("builtins.print"):
            client = probe9.client("us-east-1", "https://example.invalid/mcp", session, policy_session="session-1")
            client(lab.READ)
            headers = send.call_args.args[0].headers
            key = "x-amzn-bedrock-agentcore-policy-session-id"
            self.assertIn(key, str(headers["Authorization"]))
            self.assertIn(headers[key], ("session-1", b"session-1"))


if __name__ == "__main__":
    unittest.main()

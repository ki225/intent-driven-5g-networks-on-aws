"""Run the Lambda adapter against a local DynamoDB emulator when available."""
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))

import lab
import tool


@unittest.skipUnless(find_spec("moto") and find_spec("boto3"), "Requires moto[dynamodb] and boto3")
class TransactionTests(unittest.TestCase):
    def setUp(self):
        import boto3
        from moto import mock_aws
        local = mock_aws()
        local.start()
        self.addCleanup(local.stop)
        db = boto3.client("dynamodb", region_name="us-east-1")
        db.create_table(TableName="Profiles", BillingMode="PAY_PER_REQUEST",
                        KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
                        AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}])
        self.store = tool.Store(db, "Profiles")
        args = lab.request(lab.Session(self.store, lambda: 100))
        self.key = args["change_id"]
        self.pending = self.store.get("change#" + self.key)
        tool.decision(self.store, self.key, True, 101)

    def test_revocation_between_lookup_and_commit(self):
        self.assertEqual(tool.execute(self.store, lab.STATUS, {"change_id": self.key}, 102), {"approved": True})
        tool.decision(self.store, self.key, False, 103)
        self.assertFalse(self.store.activate(self.pending, 104))
        self.assertIsNone(self.store.get("profile"))
        self.assertEqual(self.store.get("change#" + self.key), self.pending)

    def test_expired_or_concurrent_write_cannot_consume_again(self):
        self.assertFalse(self.store.activate(self.pending, self.pending["deadline"]))
        self.assertIsNone(self.store.get("profile"))
        self.assertTrue(self.store.activate(self.pending, 102))
        self.assertEqual(self.store.get("profile"), lab.RATES)
        self.store.restore()
        self.assertFalse(self.store.activate(self.pending, 103))
        self.assertIsNone(self.store.get("profile"))


if __name__ == "__main__":
    unittest.main()

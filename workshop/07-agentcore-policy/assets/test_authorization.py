"""Exercise the deployed handler contract with an in-memory DynamoDB client."""

import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from aws.tool import handler
from controller import BASELINE, execute
from lab import MemoryStore, NOW


APPLY = {"snapshot_id": "fresh", "ambulance_kbps": 5500, "festival_kbps": 1700}


class FakeDynamo:
    def __init__(self):
        self.items = {
            "snapshot#fresh": {"captured_at": {"N": str(int(time.time()) - 10)}},
            "snapshot#stale": {"captured_at": {"N": str(int(time.time()) - 300)}},
        }
        self.writes = []

    def get_item(self, *, TableName, Key, ConsistentRead):
        if TableName != "lab" or ConsistentRead is not True:
            raise ValueError("Read from wrong table or with eventual consistency")
        item = self.items.get(Key["id"]["S"])
        return {} if item is None else {"Item": item}

    def put_item(self, *, TableName, Item):
        key = Item["id"]["S"]
        self.writes.append(("put", TableName, key))
        self.items[key] = Item

    def delete_item(self, *, TableName, Key):
        key = Key["id"]["S"]
        self.writes.append(("delete", TableName, key))
        self.items.pop(key, None)


@patch.dict(os.environ, TABLE_NAME="lab")
class HandlerTests(unittest.TestCase):
    def setUp(self):
        self.client = FakeDynamo()

    def invoke(self, action, **event):
        custom = {"bedrockAgentCoreToolName": action}
        context = SimpleNamespace(client_context=SimpleNamespace(custom=custom))
        return handler(event, context, self.client)

    def test_apply_read_restore(self):
        before = self.invoke("traffic___get_traffic_profile")
        self.assertEqual(before, {"status": "OK", **BASELINE})
        snapshot = self.invoke("get_snapshot", snapshot_id="fresh")
        self.assertEqual(snapshot["captured_at"],
                         int(self.client.items["snapshot#fresh"]["captured_at"]["N"]))
        applied = self.invoke("traffic___apply_traffic_profile", **APPLY)
        self.assertEqual(applied, {"status": "OK", "ambulance_kbps": 5500, "festival_kbps": 1700})
        self.assertEqual(self.invoke("get_traffic_profile"), applied)
        self.assertEqual(self.invoke("restore_traffic_profile"), before)
        self.assertEqual(self.invoke("get_traffic_profile"), before)
        self.assertEqual(self.client.writes, [("put", "lab", "profile"), ("delete", "lab", "profile")])

    def test_invalid_requests_never_write(self):
        for changes, reason in [
            ({"festival_kbps": 1701}, "OVER_BUDGET"),
            ({"ambulance_kbps": 4999}, "OUT_OF_RANGE"),
            ({"festival_kbps": 999}, "OUT_OF_RANGE"),
            ({"festival_kbps": 2201}, "OUT_OF_RANGE"),
            ({"ambulance_kbps": 6001}, "OUT_OF_RANGE"),
            ({"snapshot_id": "stale"}, "STALE_SNAPSHOT"),
            ({"snapshot_id": "profile"}, "INVALID_ARGUMENTS"),
            ({"captured_at": int(time.time())}, "INVALID_ARGUMENTS"),
            ({"role": "operator"}, "INVALID_ARGUMENTS"),
            ({"festival_kbps": 1700.0}, "INVALID_ARGUMENTS"),
            ({"ambulance_kbps": True}, "INVALID_ARGUMENTS"),
            ({"ambulance_kbps": "5500"}, "INVALID_ARGUMENTS"),
        ]:
            with self.subTest(changes=changes):
                result = self.invoke("apply_traffic_profile", **(APPLY | changes))
                self.assertEqual(result, {"status": "REJECTED", "reason": reason})
        del self.client.items["snapshot#fresh"]
        self.assertEqual(self.invoke("apply_traffic_profile", **APPLY)["reason"], "MISSING_SNAPSHOT")
        self.assertEqual(self.client.writes, [])

    def test_dispatch_requires_tool_metadata_and_exact_arguments(self):
        self.assertEqual(handler(APPLY, None, self.client)["status"], "REJECTED")
        self.assertEqual(self.invoke("other___apply_traffic_profile", **APPLY)["reason"], "UNKNOWN_TOOL")
        self.assertEqual(self.invoke("apply_traffic_profile")["reason"], "INVALID_ARGUMENTS")
        self.assertEqual(self.invoke("restore_traffic_profile", role="operator")["status"], "REJECTED")
        self.assertEqual(self.client.writes, [])

    def test_freshness_boundaries_and_future_snapshot(self):
        store = MemoryStore(BASELINE)
        for age, expected in [(-1, "REJECTED"), (0, "OK"), (180, "OK"), (181, "REJECTED")]:
            store.snapshots["fresh"] = NOW - age
            result = execute(store, "apply_traffic_profile", APPLY, clock=lambda: NOW)
            self.assertEqual(result["status"], expected)


if __name__ == "__main__":
    unittest.main()

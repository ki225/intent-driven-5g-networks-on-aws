"""AgentCore Gateway Lambda target. Package alongside controller.py."""

import os

from controller import BASELINE, execute, reject


class DynamoStore:
    """Only the profile row is writable. The deployer seeds the snapshots."""

    def __init__(self, client, table):
        self.client = client
        self.table = table

    def read(self, key):
        return self.client.get_item(
            TableName=self.table, Key={"id": {"S": key}}, ConsistentRead=True
        ).get("Item")

    def captured_at(self, snapshot_id):
        item = self.read("snapshot#" + snapshot_id)
        return None if item is None else int(item["captured_at"]["N"])

    def profile(self):
        item = self.read("profile")
        if item is None:
            return BASELINE.copy()
        return {field: int(item[field]["N"]) for field in BASELINE}

    def apply(self, rates):
        item = {"id": {"S": "profile"}}
        item.update({field: {"N": str(value)} for field, value in rates.items()})
        self.client.put_item(TableName=self.table, Item=item)

    def restore(self):
        self.client.delete_item(TableName=self.table, Key={"id": {"S": "profile"}})


def handler(event, context, client=None):
    # IAM restricts invocation. Tool metadata selects the operation only.
    custom = getattr(getattr(context, "client_context", None), "custom", None)
    name = custom.get("bedrockAgentCoreToolName") if isinstance(custom, dict) else None
    if not isinstance(name, str):
        return reject("INVALID_ARGUMENTS")
    if client is None:
        import boto3
        client = boto3.client("dynamodb")
    store = DynamoStore(client, os.environ["TABLE_NAME"])
    return execute(store, name.removeprefix("traffic___"), event)

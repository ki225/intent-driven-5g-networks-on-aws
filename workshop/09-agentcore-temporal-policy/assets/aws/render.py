"""Embed the Lambda handler and the three Dogwood policies in the lab stack."""

import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent


def render():
    def embed(match):
        if match[1] == "tool.py":
            return json.dumps((HERE.parent / "tool.py").read_text(encoding="utf-8"))
        statement = (HERE / "policies" / match[1]).read_text(encoding="utf-8")
        return json.dumps(statement.strip())

    template = (HERE / "template.yaml").read_text(encoding="utf-8")
    return re.sub(r"'@(tool\.py|[a-z]+\.dogwood)@'", embed, template)


if __name__ == "__main__":
    print(render(), end="")

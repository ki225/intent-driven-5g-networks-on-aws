"""Build the deployable CloudFormation template from the three Cedar files."""
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent


def render():
    def embed(match):
        statement = (HERE.parent / "policies" / match[1]).read_text(encoding="utf-8")
        return json.dumps(statement.strip())

    template = (HERE / "template.yaml").read_text(encoding="utf-8")
    return re.sub(r"'@([a-z-]+\.cedar)@'", embed, template)


if __name__ == "__main__":
    print(render(), end="")

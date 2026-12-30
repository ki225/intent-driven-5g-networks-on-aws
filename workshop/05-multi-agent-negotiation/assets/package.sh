#!/usr/bin/env bash
# Build in a fresh directory. Uploading and stack ownership stay with the operator.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
shared="$here/../../04-agentic-5g-with-bedrock-agentcore/assets/aws"
build=${1:?Pass a new private build directory}
test -d "$build" && test ! -e "$build/pkg" && test ! -e "$build/tool.zip" &&
  test ! -e "$build/agent.zip" || { echo "Choose an empty build directory" >&2; exit 1; }
uv pip install --python-platform aarch64-manylinux_2_28 --python-version 3.13 \
  --only-binary=:all: --link-mode copy --target "$build/pkg" -r "$shared/requirements.txt"
cp "$shared/agent.py" "$build/pkg/transport.py"
cp "$here/agent.py" "$here/contract.py" "$build/pkg/"
cp "$shared/tool.py" "$build/tool.py"
chmod -R u+rwX,go+rX "$build/pkg" "$build/tool.py"
(cd "$build/pkg" && zip -qr ../agent.zip .)
zip -j "$build/tool.zip" "$build/tool.py"

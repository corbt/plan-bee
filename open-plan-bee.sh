#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
echo "Opening Plan Bee. Keep this window open. Press Ctrl+C to stop."
if [ -x "$PWD/apps/python/linux-x64/bin/python3" ]; then
  exec "$PWD/apps/python/linux-x64/bin/python3" -I -B -X utf8 "$PWD/harness/kit.py" "$@"
elif [ -x "$PWD/apps/python/linux-arm64/bin/python3" ]; then
  exec "$PWD/apps/python/linux-arm64/bin/python3" -I -B -X utf8 "$PWD/harness/kit.py" "$@"
else
  exec python3 -B -X utf8 "$PWD/harness/kit.py" "$@"
fi

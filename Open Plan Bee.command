#!/bin/bash
cd "$(dirname "$0")" || exit 1
echo "Opening Plan Bee. Keep this window open. Press Control+C to stop."
if [ -x "$PWD/apps/python/macos-arm64/bin/python3" ]; then
  exec "$PWD/apps/python/macos-arm64/bin/python3" -I -B -X utf8 "$PWD/harness/kit.py" "$@"
elif [ -x "$PWD/apps/python/macos-x64/bin/python3" ]; then
  exec "$PWD/apps/python/macos-x64/bin/python3" -I -B -X utf8 "$PWD/harness/kit.py" "$@"
else
  exec python3 -B -X utf8 "$PWD/harness/kit.py" "$@"
fi

#!/bin/sh
# 저장소 루트에서 실행: sh tools/mock/build.sh
set -e
H=$(dirname "$0"); T=$(mktemp -d)
python3 "$H/data.py" data.json "$T/chs.json" >/dev/null
python3 "$H/build.py" "$T/chs.json" > "$T/q.json"
mkdir -p mock; python3 "$H/assemble.py" "$T/q.json" mock/index.html
rm -r "$T"

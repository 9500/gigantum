#!/bin/bash
# Build a release .prg for every watch in manifest.xml.
#
# Usage: tools/build_all.sh <developer_key.der> [out_dir]     (default out_dir: bin/release)
#
# Needs the Connect IQ SDK (its path is read from ~/.Garmin/ConnectIQ/current-sdk.cfg, or
# set SDK) and the device files of every watch. Set JOBS to change how many builds run at
# once. Every build gets its own working directory: monkeyc keeps intermediate files next
# to its output, and builds that share them break each other.
set -u
cd "$(dirname "$0")/.."
KEY=${1:?usage: tools/build_all.sh <developer_key.der> [out_dir]}
OUT=${2:-bin/release}
SDK=${SDK:-$(cat ~/.Garmin/ConnectIQ/current-sdk.cfg)}
export KEY OUT SDK
rm -rf "$OUT"
mkdir -p "$OUT/logs"
build_one() {
    d=$1
    if "$SDK/bin/monkeyc" -f monkey.jungle -o "$OUT/work/$d/gigantum-$d.prg" -y "$KEY" -d "$d" -r -w \
            > "$OUT/logs/$d.log" 2>&1; then
        cp "$OUT/work/$d/gigantum-$d.prg" "$OUT/"
    else
        echo "FAILED: $d (see $OUT/logs/$d.log)"
    fi
}
export -f build_one
grep -o 'product id="[^"]*"' manifest.xml | cut -d'"' -f2 | xargs -P "${JOBS:-6}" -I{} bash -c 'build_one {}'
rm -rf "$OUT/work"
echo "$(ls "$OUT"/*.prg 2>/dev/null | wc -l) of $(grep -c 'product id=' manifest.xml) watches built in $OUT"

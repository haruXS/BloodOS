#!/bin/sh
# Create a standalone FAT ESP from an already-built tree.
set -eu
cd "$(dirname "$0")/.."
. ./scripts/env.sh
OUTPUT=${1:-build/BloodOS-esp.img}
mkdir -p "$(dirname "$OUTPUT")"
truncate -s 32M "$OUTPUT"
"$BLOOD_TOOLS/usr/sbin/mkfs.fat" "$OUTPUT" >/dev/null
mcopy -i "$OUTPUT" -s build/esp/* ::/
printf 'ESP image: %s\n' "$OUTPUT"

#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
make all
for mode in x2apic xapic; do
 if [ "$mode" = x2apic ]; then feature=+x2apic; expected=1; else feature=-x2apic; expected=0; fi
 QEMU_CPU="max,$feature" ./scripts/test-boot.sh 28
 cp build/logs/boot-28cpu.log "build/logs/$mode-28cpu.log"
 grep -q "unique CPUs=28" "build/logs/$mode-28cpu.log"
 grep -q "x2APIC=$expected" "build/logs/$mode-28cpu.log"
done

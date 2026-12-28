#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
. scripts/env.sh
python3 scripts/make-usb-image.py
mkdir -p build/logs
python3 - <<'PY'
import pathlib,struct,zlib
p=pathlib.Path('build/BloodOS-usb.img')
with p.open('rb') as f:
 for lba in (1,p.stat().st_size//512-1):
  f.seek(lba*512);h=bytearray(f.read(512));assert h[:8]==b'EFI PART'
  crc=struct.unpack_from('<I',h,16)[0];struct.pack_into('<I',h,16,0);assert zlib.crc32(h[:92])==crc
  f.seek(struct.unpack_from('<Q',h,72)[0]*512);assert zlib.crc32(f.read(16384))==struct.unpack_from('<I',h,88)[0]
print('GPT primary/backup CRCs passed')
PY
VARS=$(mktemp /tmp/blood-usb-vars.XXXXXX)
trap 'rm -f "$VARS"' EXIT HUP INT TERM
cp "$BLOOD_TOOLS/usr/share/OVMF/OVMF_VARS_4M.fd" "$VARS"
set +e
timeout 30 qemu-system-x86_64 -L "$BLOOD_TOOLS/usr/share/seabios" -L "$BLOOD_TOOLS/usr/share/qemu" -nic none -machine q35 -cpu max -m 256M -smp 1 -drive if=pflash,format=raw,readonly=on,file="$BLOOD_TOOLS/usr/share/OVMF/OVMF_CODE_4M.fd" -drive if=pflash,format=raw,file="$VARS" -device qemu-xhci -drive if=none,id=usb,format=raw,file=build/BloodOS-usb.img -device usb-storage,drive=usb -display none -serial stdio -monitor none -no-reboot > build/logs/usb-boot.log 2>&1
STATUS=$?
set -e
[ "$STATUS" = 124 ] || [ "$STATUS" = 0 ]
grep -q 'BOOT ExitBootServices OK' build/logs/usb-boot.log
grep -q 'USER RING3 READY' build/logs/usb-boot.log
printf 'xHCI USB image boot passed\n'

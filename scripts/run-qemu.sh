#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
. ./scripts/env.sh
DATA_TEST_ONLY=
if [ "${1:-}" = --test-only-invalid-gpt ]; then
 DATA_TEST_ONLY=--test-only-invalid-gpt; shift
fi
RUN_DIR=$(mktemp -d "${TMPDIR:-/tmp}/bloodos-qemu.XXXXXX")
trap 'rm -rf "$RUN_DIR"' EXIT HUP INT TERM
if [ -n "${ESP_IMAGE:-}" ]; then
 cp "$ESP_IMAGE" "$RUN_DIR/esp.img"
else
 truncate -s 32M "$RUN_DIR/esp.img"
 "$BLOOD_TOOLS/usr/sbin/mkfs.fat" "$RUN_DIR/esp.img" >/dev/null
 mcopy -i "$RUN_DIR/esp.img" -s build/esp/* ::/
fi
cp "$BLOOD_TOOLS/usr/share/OVMF/OVMF_VARS_4M.fd" "$RUN_DIR/OVMF_VARS.fd"
# Only an explicitly supplied regular image is eligible for persistent writes.
if [ -n "${DATA_IMAGE:-}" ]; then
 if [ ! -f "$DATA_IMAGE" ] || [ -L "$DATA_IMAGE" ] || [ -b "$DATA_IMAGE" ] || [ -c "$DATA_IMAGE" ]; then
  echo 'DATA_IMAGE must be an existing regular file (not a symlink or device)' >&2; exit 1
 fi
 case "$DATA_IMAGE" in *,*|*"
"*) echo 'DATA_IMAGE cannot contain commas or newlines' >&2; exit 1;; esac
 set -- -drive "file=$DATA_IMAGE,format=raw,if=none,id=blooddata" -device nvme,drive=blooddata,serial=BLOODOS-DATA "$@"
fi
case "${BLOOD_NET:-0}" in
 0) set -- -nic none "$@" ;;
 1) set -- -netdev user,id=bloodnet -device e1000,netdev=bloodnet,romfile= "$@" ;;
 *) echo 'BLOOD_NET must be 0 or 1' >&2; exit 1 ;;
esac
# Audio is opt-in and captured to a WAV file; it never opens host speakers.
case "${BLOOD_AUDIO:-0}" in
 0) ;;
 1)
  AUDIO_WAV=${BLOOD_AUDIO_WAV:-build/audio.wav}
  case "$AUDIO_WAV" in ''|*,*|*"
"*) echo 'BLOOD_AUDIO_WAV must be a nonempty path without commas or newlines' >&2; exit 1;; esac
  set -- -audiodev "wav,id=bloodaudio,path=$AUDIO_WAV" -device AC97,audiodev=bloodaudio "$@"
  ;;
 *) echo 'BLOOD_AUDIO must be 0 or 1' >&2; exit 1 ;;
esac
set -- qemu-system-x86_64 -L "$BLOOD_TOOLS/usr/share/seabios" -L "$BLOOD_TOOLS/usr/share/qemu" -machine q35 -cpu "${QEMU_CPU:-max}" -m "${MEMORY:-256M}" -object "memory-backend-ram,id=ram0,size=${MEMORY:-256M},reserve=off" -machine memory-backend=ram0 -smp "${CPUS:-4}" -drive if=pflash,format=raw,unit=0,readonly=on,file="$BLOOD_TOOLS/usr/share/OVMF/OVMF_CODE_4M.fd" -drive if=pflash,format=raw,unit=1,file="$RUN_DIR/OVMF_VARS.fd" -drive format=raw,file="$RUN_DIR/esp.img" -display none -serial "${SERIAL_BACKEND:-stdio}" -monitor none -no-reboot -no-shutdown "$@"

if [ -n "${DATA_IMAGE:-}" ]; then
 python3 scripts/validate-data.py ${DATA_TEST_ONLY:+"$DATA_TEST_ONLY"} "$DATA_IMAGE" "$@"
else
 "$@"
fi

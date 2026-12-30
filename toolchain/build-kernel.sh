#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
./toolchain/bootstrap.sh
BLOOD_TOOLCHAIN=${BLOOD_TOOLCHAIN:-/tmp/blood-toolchain}
TOOLS=${TOOLS:-${BLOOD_TOOLS:-${BLOOD_TOOL_CACHE:-/tmp/blood-tools}/root}}
export LD_LIBRARY_PATH="$TOOLS/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
CLANG=${CLANG:-$TOOLS/usr/bin/clang-19}
mkdir -p build
# IR export intentionally has no --opt: Blood rejects that combination.
mkdir -p build/kernel-source/kernel
cp package.blood build/kernel-source/package.blood
case "${BLOOD_XHCI_INTEL:-0}" in
 0) XHCI_INTEL=false ;;
 1) XHCI_INTEL=true ;;
 *) echo 'BLOOD_XHCI_INTEL must be 0 or 1' >&2; exit 1 ;;
esac
case "${BLOOD_AUDIO_QEMU:-0}" in
 0) AUDIO_QEMU=false ;;
 1) AUDIO_QEMU=true ;;
 *) echo 'BLOOD_AUDIO_QEMU must be 0 or 1' >&2; exit 1 ;;
esac
cat kernel/main.blood kernel/audio.blood kernel/ethernet.blood kernel/http.blood kernel/web.blood kernel/xhci.blood kernel/nvme.blood kernel/bloodfs.blood kernel/graphics.blood kernel/desktop.blood kernel/desktop-apps.blood > build/kernel-source/kernel/main.blood
printf '\nfn xhci_intel_enabled() -> bool { %s }\n' "$XHCI_INTEL" >> build/kernel-source/kernel/main.blood
printf '\nfn audio_qemu_enabled() -> bool { %s }\n' "$AUDIO_QEMU" >> build/kernel-source/kernel/main.blood
(cd build/kernel-source && env -u BLOOD_TOOLCHAIN BLOOD_CPU=generic "$BLOOD_TOOLCHAIN/blood" build --emit ir -o ../blood-ir)
python3 toolchain/freestanding.py build/blood-ir build/kernel.ll --exports kernel_main ap_main kernel_syscall kernel_user_fault kernel_tick kernel_console_byte kernel_reschedule kernel_fault_resume
"$CLANG" --target=x86_64-none-elf -ffreestanding -fno-stack-protector -fno-pic -mno-red-zone -mcmodel=kernel -ffunction-sections -fdata-sections -O2 -c build/kernel.ll -o build/kernel.o

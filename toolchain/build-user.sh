#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
./toolchain/bootstrap.sh
BLOOD_TOOLCHAIN=${BLOOD_TOOLCHAIN:-/tmp/blood-toolchain}
TOOLS=${TOOLS:-${BLOOD_TOOLS:-${BLOOD_TOOL_CACHE:-/tmp/blood-tools}/root}}
export LD_LIBRARY_PATH="$TOOLS/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
CLANG=${CLANG:-$TOOLS/usr/bin/clang-19}
mkdir -p build
(cd userspace && env -u BLOOD_TOOLCHAIN BLOOD_CPU=generic "$BLOOD_TOOLCHAIN/blood" build --emit ir -o ../build/user-ir)
python3 toolchain/freestanding.py build/user-ir build/user.ll --exports user_main
"$CLANG" --target=x86_64-none-elf -ffreestanding -fno-stack-protector -fno-pic -mno-red-zone -ffunction-sections -fdata-sections -O2 -c build/user.ll -o build/user.o
"$CLANG" --target=x86_64-none-elf -c userspace/start.S -o build/user-start.o
"$TOOLS/usr/bin/ld.lld-19" -nostdlib --gc-sections -T userspace/linker.ld -o build/user.elf build/user-start.o build/user.o
"$TOOLS/usr/bin/llvm-objcopy-19" -O binary build/user.elf build/user.bin

# Discover independent packages; adding an app requires no kernel source change.
mkdir -p build/apps
for app in userspace/apps/*; do
 [ -d "$app" ] || continue
 name=$(basename "$app")
 (cd "$app" && env -u BLOOD_TOOLCHAIN BLOOD_CPU=generic "$BLOOD_TOOLCHAIN/blood" build --emit ir -o "../../../build/apps/$name-ir")
 python3 toolchain/freestanding.py "build/apps/$name-ir" "build/apps/$name.ll" --exports app_main
 "$CLANG" --target=x86_64-none-elf -ffreestanding -fno-stack-protector -fno-pic -mno-red-zone -O2 -c "build/apps/$name.ll" -o "build/apps/$name.o"
 "$CLANG" --target=x86_64-none-elf -c userspace/app-start.S -o build/apps/start.o
 "$TOOLS/usr/bin/ld.lld-19" -nostdlib --gc-sections -T userspace/app.ld -o "build/apps/$name.elf" build/apps/start.o "build/apps/$name.o"
done
python3 toolchain/archive-apps.py

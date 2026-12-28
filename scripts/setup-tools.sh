#!/bin/sh
# Download Debian tools into a private directory; no root or host installation.
set -eu
DEST=${BLOOD_TOOL_CACHE:-/tmp/blood-tools}
case "$(uname -s):$(uname -m)" in
 Linux:x86_64) ;;
 *) echo 'setup-tools requires an x86-64 Linux host' >&2; exit 1 ;;
esac
for command in apt-get dpkg-deb; do
 command -v "$command" >/dev/null || { echo "Missing prerequisite: $command" >&2; exit 1; }
done
mkdir -p "$DEST"
DEST=$(cd "$DEST" && pwd)
mkdir -p "$DEST/lists/partial" "$DEST/cache/archives/partial"
printf '%s\n' 'deb https://deb.debian.org/debian trixie main' > "$DEST/sources.list"
apt_local() {
 /usr/bin/apt-get -o Dir::Etc::main=- -o Dir::Etc::parts=- -o "Dir::Etc::sourcelist=$DEST/sources.list" -o Dir::Etc::sourceparts=- -o "Dir::State::lists=$DEST/lists" -o "Dir::Cache=$DEST/cache" "$@"
}
apt_local update
cd "$DEST"
apt_local download clang-19 lld-19 llvm-19 libllvm19 libclang-cpp19 libclang1-19 libclang-common-19-dev qemu-system-x86 qemu-system-common qemu-system-data ovmf seabios libfdt1 libslirp0 libcapstone5 libaio1t64 liburing2 libpmem1 libdaxctl1 libndctl6 libvdeplug2t64 mtools dosfstools
for p in ./*.deb; do dpkg-deb -x "$p" root; done
printf 'Tools extracted to %s/root\n' "$DEST"

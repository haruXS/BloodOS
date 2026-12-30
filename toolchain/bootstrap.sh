#!/bin/sh
# Exact upstream binary; compiler is a build dependency, never part of the OS image.
set -eu
version=0.0.26
sha=48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6
binary_sha=f6f1c44da629d35f7fc79dfb3fe16bbc4ed8aaeaba0877659229b579e2413f40
root=${BLOOD_TOOLCHAIN:-/tmp/blood-toolchain}
verify_binary() {
    [ -x "$root/blood" ] && printf '%s  %s\n' "$binary_sha" "$root/blood" | sha256sum --status -c -
}
if verify_binary; then exit 0; fi
archive=$(mktemp /tmp/blood-$version.XXXXXX.tar.gz)
trap 'rm -f "$archive"' EXIT
curl --fail --location --proto '=https' --tlsv1.2 -o "$archive" "https://github.com/anomalyco/blood/releases/download/v$version/blood-$version-linux-x86_64.tar.gz"
printf '%s  %s\n' "$sha" "$archive" | sha256sum -c -
mkdir -p "$root"
tar -xzf "$archive" -C "$root"
verify_binary || { echo "Blood compiler checksum mismatch" >&2; exit 1; }
env -u BLOOD_TOOLCHAIN "$root/blood" --version

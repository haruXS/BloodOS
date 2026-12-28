#!/bin/sh
# Exact upstream binary; compiler is a build dependency, never part of the OS image.
set -eu
version=0.0.25
sha=0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84
root=${BLOOD_TOOLCHAIN:-/tmp/blood-toolchain}
if [ -x "$root/blood" ] && "$root/blood" --version | grep -q '^blood 0.0.25 '; then exit 0; fi
archive=$(mktemp /tmp/blood-0.0.25.XXXXXX.tar.gz)
trap 'rm -f "$archive"' EXIT
curl --fail --location --proto '=https' --tlsv1.2 -o "$archive" "https://github.com/anomalyco/blood/releases/download/v$version/blood-$version-linux-x86_64.tar.gz"
printf '%s  %s\n' "$sha" "$archive" | sha256sum -c -
mkdir -p "$root"
tar -xzf "$archive" -C "$root"
"$root/blood" --version

#!/bin/sh
BLOOD_TOOLS=${BLOOD_TOOLS:-${TOOLS:-${BLOOD_TOOL_CACHE:-/tmp/blood-tools}/root}}
export PATH="$BLOOD_TOOLS/usr/bin:$PATH"
export LD_LIBRARY_PATH="$BLOOD_TOOLS/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export BLOOD_TOOLS
TMPDIR=${TMPDIR:-/tmp}
export TMPDIR

#!/usr/bin/env python3
"""Verify actual high physical allocation/read/write/free and userspace boot."""
import os, pathlib, re, subprocess
root = pathlib.Path(__file__).resolve().parent.parent
for size in ('8G', '16G'):
    subprocess.run(['./scripts/test-boot.sh', '4'], cwd=root,
                   env=dict(os.environ, MEMORY=size), check=True)
    data = (root/'build/logs/boot-4cpu.log').read_bytes()
    address = re.search(rb'MEMORY TEST OK (\d+)', data)
    assert address and int(address[1]) >= 1 << 32, 'high RAM was not tested'
    (root/f'build/logs/memory-{size}.log').write_bytes(data)
    print(size + ': high allocation/read/write/free passed')

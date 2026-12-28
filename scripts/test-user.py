#!/usr/bin/env python3
"""Exercise actual CPL3 code and kernel pointer checks over QEMU serial."""
import os
import re
from pathlib import Path
import select
import signal
import subprocess
import time

os.chdir(Path(__file__).resolve().parent.parent)
Path('build/logs').mkdir(parents=True, exist_ok=True)


def run(name, commands, expected):
    proc = subprocess.Popen(['./scripts/run-qemu.sh'], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            start_new_session=True)
    output = b''
    sent = False
    deadline = time.monotonic() + int(os.environ.get('USER_TIMEOUT', '90'))
    try:
        while time.monotonic() < deadline:
            if select.select([proc.stdout], [], [], .2)[0]:
                block = os.read(proc.stdout.fileno(), 65536)
                if not block:
                    break
                output += block
            if not sent and b'USER RING3 READY' in output:
                proc.stdin.write(commands.encode() + b'\r')
                proc.stdin.flush()
                sent = True
            if sent and all(marker.encode() in output for marker in expected) and (b'scheduler runnable=' not in output or re.search(rb'worker_iterations=\d+\r?\n', output)):
                print(name + ': passed')
                return output
        raise RuntimeError(name + ': missing ' + repr([x for x in expected if x.encode() not in output]))
    finally:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait()
        Path('build/logs/user-' + name + '.log').write_bytes(output)


services = run('services', 'help\rcpuinfo\rmeminfo\rsmpbench\rsyscalltest\rls\rcat note\rwrite note filesystem-ok\rcat note\rps',
    ['USER RING3 READY', 'CPUs online=', 'allocator free pages=',
     'parallel jobs=', 'SMP verified=', 'SYSCALL BOUNDS OK', 'note 16 bytes', 'BloodOS RAM file', 'RAMFS write OK', 'filesystem-ok\r\n', 'scheduler runnable=2 timer_ticks='])
match = re.search(rb'timer_ticks=(\d+) context_switches=(\d+) worker_iterations=(\d+)', services)
assert match and all(int(value) > 0 for value in match.groups()), services.decode(errors='replace')
for command, vector, error in [('faultkernel', 14, 5), ('faultwrite', 14, 7), ('iofault', 13, 0)]:
    run(command, command + '\rps', [f'USER FAULT vector={vector} error={error}', 'USER TASK TERMINATED; restarting shell', 'scheduler runnable=2 timer_ticks='])

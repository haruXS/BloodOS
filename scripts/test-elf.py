#!/usr/bin/env python3
"""Exercise actual CPL3 code and kernel pointer checks over QEMU serial."""
import os
import re
from pathlib import Path
import select
import signal
import shutil
import struct
import tempfile
import subprocess
import time

os.chdir(Path(__file__).resolve().parent.parent)
Path('build/logs').mkdir(parents=True, exist_ok=True)


def run(name, commands, expected, env=None):
    proc = subprocess.Popen(['./scripts/run-qemu.sh'], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            start_new_session=True, env=env)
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


def normal_apps():
    output=run('elf-apps','apps\rrun hello\rrun hello\rrun counter\rrun fault\rrun missing\rps',['Hello from standalone Blood ELF!', 'Independent Blood process complete.', 'ELF load failed', 'USER FAULT vector=14', 'scheduler runnable=2'])
    assert output.count(b'APP EXIT')==4


def malformed_apps():
    """Patch only a temporary ESP: production app archive and kernel stay intact."""
    original = Path('build/apps.bin').read_bytes()
    archive = bytearray(original)
    at = 0
    damaged = set()
    while at < len(archive):
        name = bytes(archive[at:at + 32]).split(b'\0', 1)[0].decode('ascii')
        size, = struct.unpack_from('<Q', archive, at + 32)
        image = at + 40
        if name == 'hello':
            archive[image] = 0  # bad ELF magic
        elif name == 'counter':
            struct.pack_into('<Q', archive, image + 32, size - 1)  # truncated PHDR table
        elif name == 'fault':
            ph, = struct.unpack_from('<Q', archive, image + 32)
            struct.pack_into('<I', archive, image + ph + 4, 7)  # writable executable PT_LOAD
        else:
            at = image + size
            continue
        damaged.add(name)
        at = image + size
    assert damaged == {'hello', 'counter', 'fault'}
    kernel = Path('build/esp/kernel.elf').read_bytes()
    assert kernel.count(original) == 1, 'archive must occur exactly once in kernel'
    with tempfile.TemporaryDirectory(prefix='bloodos-malformed-elf-') as scratch:
        root = Path(scratch)
        shutil.copytree('build/esp', root / 'esp')
        (root / 'esp/kernel.elf').write_bytes(kernel.replace(original, archive))
        image = root / 'esp.img'
        with image.open('wb') as stream:
            stream.truncate(32 * 1024 * 1024)
        tools = Path(os.environ.get('BLOOD_TOOLS', '/tmp/blood-tools/root'))
        subprocess.run([str(tools / 'usr/sbin/mkfs.fat'), str(image)], check=True,
                       stdout=subprocess.DEVNULL)
        env = os.environ.copy()
        env['PATH'] = str(tools / 'usr/bin') + ':' + env['PATH']
        subprocess.run(['mcopy', '-i', str(image), '-s', str(root / 'esp/EFI'),
                        str(root / 'esp/kernel.elf'), '::/'], check=True, env=env)
        env['ESP_IMAGE'] = str(image)
        output = run('elf-malformed', 'run hello\rrun counter\rrun fault\rps',
                     ['scheduler runnable=2'], env=env)
        assert output.count(b'ELF load failed') == 3, 'all malformed apps must fail'
        assert b'APP EXIT' not in output and b'USER FAULT' not in output


if __name__ == '__main__':
    normal_apps()
    malformed_apps()

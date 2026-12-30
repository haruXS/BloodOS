#!/usr/bin/env python3
"""Exercise the real download CLI over local HTTP and private persistent BloodFS."""
import http.server
import os
from pathlib import Path
import select
import shutil
import signal
import struct
import subprocess
import tempfile
import threading
import time
import zlib

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / 'build/logs'
PAYLOAD = b'BloodOS CLI download persistence\n' + bytes(range(256))


def disk_file(image, name):
    raw = image.read_bytes()
    banks = []
    for bank in (0, 1):
        meta = bytearray(raw[(2048 + bank * 16) * 512:][:8192])
        crc = struct.unpack_from('<I', meta, 24)[0]
        struct.pack_into('<I', meta, 24, 0)
        if zlib.crc32(meta) == crc:
            banks.append(meta)
    meta = max(banks, key=lambda b: struct.unpack_from('<Q', b, 16)[0])
    for i in range(60):
        entry = meta[512 + i * 128:640 + i * 128]
        if entry[0] == 2 and entry[32:32 + entry[1]] == name.encode():
            size = struct.unpack_from('<Q', entry, 8)[0]
            offset = (2048 + 32 + i * 128 + entry[2] * 64) * 512
            body = raw[offset:offset + size]
            assert zlib.crc32(body) == struct.unpack_from('<I', entry, 16)[0]
            return body
    return None


def boot(private, image, name, commands):
    proc = subprocess.Popen(['./scripts/run-qemu.sh'], cwd=private,
        env={**os.environ, 'DATA_IMAGE': str(image), 'BLOOD_NET': '1'},
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        start_new_session=True)
    output = b''
    cursor = 0
    results = []
    deadline = time.monotonic() + int(os.environ.get('DOWNLOAD_TIMEOUT', '120'))
    try:
        for command in [None] + commands:
            if command is not None:
                proc.stdin.write(command.encode() + b'\r')
                proc.stdin.flush()
            while b'blood> ' not in output[cursor:]:
                assert time.monotonic() < deadline, 'download CLI timeout'
                if select.select([proc.stdout], [], [], .2)[0]:
                    block = os.read(proc.stdout.fileno(), 65536)
                    assert block, 'QEMU exited before CLI command completed'
                    output += block
            end = output.index(b'blood> ', cursor) + len(b'blood> ')
            results.append(output[cursor:end])
            cursor = end
        assert b'USER FAULT' not in output
        assert b'BLOODFS 1' in output
        return results[1:]
    finally:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
        (LOGS / f'download-{name}.log').write_bytes(output)


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            body = PAYLOAD if self.path == '/payload' else b'replacement must not overwrite'
            self.send_response(200)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix='blood-download-') as directory:
            private = Path(directory)
            for name in ('kernel', 'runtime', 'toolchain', 'boot', 'userspace', 'scripts'):
                shutil.copytree(ROOT / name, private / name)
            for name in ('Makefile', 'package.blood'):
                shutil.copy2(ROOT / name, private / name)
            build = subprocess.run(['make', 'all'], cwd=private, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT)
            (LOGS / 'download-build.log').write_bytes(build.stdout)
            assert build.returncode == 0, 'private build failed; see download-build.log'
            image = private / 'download.img'
            subprocess.run(['python3', 'scripts/make-data.py', str(image)], cwd=private, check=True)
            url = f'http://10.0.2.2:{server.server_port}'
            results = boot(private, image, 'save', [
                'netinfo', f'download {url}/payload /file', 'net on',
                f'download {url}/payload /file', f'download {url}/replacement /file',
                'net off', f'download {url}/offline /offline'])
            assert b'online=0' in results[0], results[0]
            assert b'HTTP error=3' in results[1], results[1]
            assert b'online=1' in results[2], results[2]
            assert b'BLOODFS SAVED' in results[3], results[3]
            assert b'Destination exists' in results[4], results[4]
            assert b'online=0' in results[5], results[5]
            assert b'HTTP error=3' in results[6], results[6]
            assert disk_file(image, '/file') == PAYLOAD, 'download bytes differ'
            assert disk_file(image, '/offline') is None, 'offline download created a file'
            assert requests.count('/payload') == 1 and '/offline' not in requests, requests
            results = boot(private, image, 'reboot', ['netinfo', 'cat /file'])
            assert b'online=0' in results[0], results[0]
            assert b'BloodOS CLI download persistence' in results[1], results[1]
            assert disk_file(image, '/file') == PAYLOAD, 'download did not survive cold reboot'
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    print('PASS: CLI offline default/refusal, local HTTP download, no overwrite and cold reboot persistence')


if __name__ == '__main__':
    main()

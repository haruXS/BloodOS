#!/usr/bin/env python3
"""Test the actual Blood DNS parser and local UDP path in a private QEMU build.
No test responses or fixture hooks are added to the production kernel.
"""
import os
from pathlib import Path
import select
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parent.parent
SYNTHETIC = r'''
@overflow(wrap)
fn net_dns_test() needs {Hw} {
 let p=Hw.netbase()+57344;let id=nets(10);let old=nets(11);netw(10,12345)
 for i in 0..128u64 {Hw.w8(p+i,0)}
 net_put16(p,TEST_DNS_PORT);net_put16(p+2,53000);net_put16(p+4,55)
 let q=p+8;net_put16(q,12345);net_put16(q+2,0x8180);net_put16(q+4,1);net_put16(q+6,1)
 Hw.w8(q+12,1);Hw.w8(q+13,97);Hw.w8(q+14,7);for i in 0..7u64 {Hw.w8(q+15+i,98+i)};Hw.w8(q+22,3);Hw.w8(q+23,99);Hw.w8(q+24,111);Hw.w8(q+25,109)
 net_put16(q+27,1);net_put16(q+29,1);net_put16(q+31,0xc00c);net_put16(q+33,1);net_put16(q+35,1);net_put16(q+41,4);net_put32(q+43,0x0a000202)
 netw(11,0);net_udp_receive(nets(5),nets(3),p,55);let pass=if nets(11)==0x0a000202 {1u64}else{0u64}
 netw(11,0);net_put16(p+4,53);net_udp_receive(nets(5),nets(3),p,53);if nets(11)==0 {pass=pass+1}
 net_put16(p+4,55);net_put16(q+2,0x8183);net_udp_receive(nets(5),nets(3),p,55);if nets(11)==0 {pass=pass+1}
 netw(10,id);netw(11,old);Hw.text([68u8,78,83,32,83,89,78,84,72,69,84,73,67,32]);number(pass);nl()
}
@overflow(wrap)
fn net_live_dns_test() needs {Hw} {
 if net_online()==0 {return};let saved=nets(5);netw(5,0x0a000202);let p=Hw.netbase()+60000
 Hw.w8(p,97);Hw.w8(p+1,46);Hw.w8(p+2,116);Hw.w8(p+3,101);Hw.w8(p+4,115);Hw.w8(p+5,116)
 let result=net_resolve(p,6);netw(5,saved);Hw.text([68u8,78,83,32,76,73,86,69,32]);number(result);nl()
}
'''


def main():
    logdir = ROOT / 'build/logs'
    logdir.mkdir(parents=True, exist_ok=True)
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(('127.0.0.1', 0))
    udp.settimeout(.2)
    port = udp.getsockname()[1]
    stop = threading.Event()
    queries = []

    def serve():
        while not stop.is_set():
            try:
                question, addr = udp.recvfrom(512)
            except socket.timeout:
                continue
            if len(question) < 12:
                continue
            queries.append(question)
            # Echo the exact variable-length question and point the A RR to it.
            answer = (question[:2] + bytes.fromhex('81800001000100000000') +
                      question[12:] + bytes.fromhex('c00c000100010000003c00040a000202'))
            udp.sendto(answer, addr)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    output = b''
    try:
        with tempfile.TemporaryDirectory(prefix='blood-dns-') as directory:
            private = Path(directory)
            for name in ('kernel', 'runtime', 'toolchain', 'boot', 'userspace', 'scripts'):
                shutil.copytree(ROOT / name, private / name)
            for name in ('Makefile', 'package.blood'):
                shutil.copy2(ROOT / name, private / name)
            (private / 'build').mkdir()
            # Reuse immutable boot/user products; the network kernel is rebuilt.
            for name in ('user-image.o', 'user.bin', 'uefi.obj'):
                if (ROOT / 'build' / name).exists():
                    shutil.copy2(ROOT / 'build' / name, private / 'build' / name)
            if (ROOT / 'build/esp').exists():
                shutil.copytree(ROOT / 'build/esp', private / 'build/esp')
            source = private / 'kernel/ethernet.blood'
            text = source.read_text()
            text = text.replace('net_udp_send(nets(5),53000,53,',
                                f'net_udp_send(nets(5),53000,{port},')
            text = text.replace('net_be16(p)!=53 ||', f'net_be16(p)!={port} ||')
            text = text.replace('fn net_info() needs {Hw} {',
                                'fn net_info() needs {Hw} {\n net_dns_test();net_live_dns_test()')
            source.write_text(text + SYNTHETIC.replace('TEST_DNS_PORT', str(port)))
            build = subprocess.run(['make', 'all'], cwd=private, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT)
            (logdir / 'dns-build.log').write_bytes(build.stdout)
            if build.returncode:
                raise RuntimeError('private DNS build failed; see build/logs/dns-build.log')
            proc = subprocess.Popen(['./scripts/run-qemu.sh'], cwd=private,
                                    env={**os.environ, 'BLOOD_NET': '1'},
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, start_new_session=True)
            sent = False
            deadline = time.monotonic() + int(os.environ.get('DNS_TIMEOUT', '90'))
            try:
                while time.monotonic() < deadline:
                    if select.select([proc.stdout], [], [], .1)[0]:
                        block = os.read(proc.stdout.fileno(), 65536)
                        if not block:
                            break
                        output += block
                    if not sent and b'USER RING3 READY' in output:
                        proc.stdin.write(b'netinfo\rnet on\rnetinfo\r')
                        proc.stdin.flush()
                        sent = True
                    if (b'DNS LIVE 167772674\r' in output and
                            b'DHCP=2 txtimeout=0\r' in output):
                        break
            finally:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait()
    finally:
        stop.set()
        thread.join(timeout=1)
        udp.close()
        (logdir / 'dns-qemu.log').write_bytes(output)
    assert b'online=0 IP=10.0.2.15 DHCP=0' in output, 'NIC must begin offline'
    assert b'DNS SYNTHETIC 3\r' in output, 'variable question/truncation/NXDOMAIN tests failed'
    assert b'DHCP=2 txtimeout=0\r' in output, 'DHCP ACK was not applied'
    assert b'DNS LIVE 167772674\r' in output, 'local UDP DNS resolution failed'
    assert queries and queries[0][12:] == b'\x01a\x04test\x00\x00\x01\x00\x01'
    print('DNS: parser bounds, compressed answer, DHCP, offline default and local UDP passed')


if __name__ == '__main__':
    main()

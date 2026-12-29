#!/usr/bin/env python3
"""Launch the graphical desktop; DATA_IMAGE remains an explicit persistent opt-in."""
import os, subprocess, sys
# run-qemu validates DATA_IMAGE and leaves the serial shell default unchanged.
env = dict(os.environ, SERIAL_BACKEND='stdio')
command = ['scripts/run-qemu.sh', '-device', 'qemu-xhci,id=desktopusb',
           '-device', 'usb-kbd,bus=desktopusb.0', '-device', 'usb-mouse,bus=desktopusb.0',
           '-display', os.environ.get('QEMU_DISPLAY', 'none'), *sys.argv[1:]]
if 'QEMU_DISPLAY' not in os.environ:
    address = os.environ.get('DESKTOP_VNC', '127.0.0.1:1')
    command.extend(['-vnc', address])
    print('BloodOS graphical desktop VNC: ' + address + ' (default TCP port 5901)', flush=True)
child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
try:
    ready = False
    line = bytearray()
    while True:
        data = child.stdout.read(1)
        if not data:
            break
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        line.extend(data)
        if len(line) > 512:
            del line[:-256]
        if not ready and b'USER RING3 READY' in line:
            child.stdin.write(b'desktop\r')
            child.stdin.flush()
            ready = True
    raise SystemExit(child.wait())
except KeyboardInterrupt:
    child.terminate()
    child.wait()

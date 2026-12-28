#!/usr/bin/env python3
"""QMP real USB app stress/demo; CPUS=28 by default, --interactive keeps QEMU live.

Serial is output-only. Type shell commands at this program's prompt to send them
through the emulated USB keyboard; :quit exits. Screenshot is a real GOP screen.
"""
import argparse, json, os, pathlib, re, signal, socket, subprocess, tempfile, time
from PIL import Image

root = pathlib.Path(__file__).resolve().parent.parent
os.chdir(root)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--interactive', action='store_true')
parser.add_argument('--repeats', type=int, default=3)
parser.add_argument('--screenshot', default=str(root/'build/logs/BloodOS-v0.4-demo.png'))
args = parser.parse_args()
(root/'build/logs').mkdir(parents=True, exist_ok=True)
cpu = os.environ.get('CPUS', '28')
logpath = root/f'build/logs/demo-usb-{cpu}cpu.log'
with tempfile.TemporaryDirectory(prefix='blood-demo-') as td, logpath.open('wb') as log:
    p = subprocess.Popen(['scripts/run-qemu.sh', '-device', 'qemu-xhci,id=xhci',
        '-device', 'usb-kbd,bus=xhci.0', '-device', 'usb-mouse,bus=xhci.0',
        '-qmp', f'unix:{td}/qmp,server=on,wait=off'], stdin=subprocess.DEVNULL,
        stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, CPUS=cpu), start_new_session=True)
    try:
        def output(): return logpath.read_text(errors='replace')
        deadline = time.monotonic()+180
        while 'blood> ' not in output():
            if p.poll() is not None or time.monotonic()>deadline: raise RuntimeError('boot timeout')
            time.sleep(.2)
        s = socket.socket(socket.AF_UNIX); s.connect(td+'/qmp')
        f = s.makefile('rwb', buffering=0); f.readline()
        def q(name, arguments=None):
            f.write((json.dumps({'execute':name,'arguments':arguments or {}})+'\n').encode())
            while True:
                line = f.readline()
                if not line: raise RuntimeError('QMP disconnected')
                response = json.loads(line)
                if 'error' in response: raise RuntimeError(response)
                if 'return' in response: return response['return']
        q('qmp_capabilities')
        def move(dx=7,dy=3):
            q('input-send-event', {'events':[{'type':'rel','data':{'axis':'x','value':dx}},
                {'type':'rel','data':{'axis':'y','value':dy}}]})
        def command(text):
            before = len(output())
            for i, ch in enumerate(text+'\n'):
                code = {' ':'spc','\n':'ret'}.get(ch,ch)
                q('send-key', {'keys':[{'type':'qcode','data':code}], 'hold-time':40})
                # Exercise mouse reports concurrently with typing and shell/app work.
                if i % 3 == 0: move(2 if i%2 else -2,1 if i%2 else -1)
                time.sleep(.10)
            end = time.monotonic()+120
            while 'blood> ' not in output()[before:].split('\n',1)[-1]:
                if time.monotonic()>end: raise RuntimeError('command timeout: '+text)
                move(1,0); time.sleep(.15)
            return output()[before:]
        assert f'CPUs online={cpu} ACPI enabled={cpu}' in output()
        command('meminfo')
        initial = re.findall(r'allocator free pages=(\d+) allocated pages=(\d+)', output())[-1]
        for _ in range(args.repeats):
            assert 'Hello from standalone Blood ELF!' in command('run hello')
            assert 'Independent Blood process complete.' in command('run counter')
            assert 'USER FAULT vector=14' in command('run fault')
            command('meminfo')
            assert re.findall(r'allocator free pages=(\d+) allocated pages=(\d+)',output())[-1] == initial, 'app page leak'
        # Job address spaces are lazily retained per CPU; compare warmed epochs.
        assert f'Ring3 verified={cpu}' in command('userbench')
        command('meminfo')
        warmed = re.findall(r'allocator free pages=(\d+) allocated pages=(\d+)',output())[-1]
        assert f'Ring3 verified={cpu}' in command('userbench')
        assert f'SMP verified={cpu}' in command('smpbench')
        command('meminfo')
        assert re.findall(r'allocator free pages=(\d+) allocated pages=(\d+)',output())[-1] == warmed, 'repeated job page leak'
        command('run hello'); command('run counter'); command('mouse')
        q('screendump', {'filename':td+'/screen.ppm'})
        Image.open(td+'/screen.ppm').save(args.screenshot)
        print(f'PASS: {cpu} CPUs, USB typing/motion, {args.repeats} app/fault/reap epochs, stable pages {initial}; {args.screenshot}')
        if args.interactive:
            while True:
                text=input('USB> ')
                if text == ':quit': break
                print(command(text))
    finally:
        if p.poll() is None: os.killpg(p.pid,signal.SIGTERM)
        try: p.wait(timeout=3)
        except subprocess.TimeoutExpired: os.killpg(p.pid,signal.SIGKILL);p.wait()

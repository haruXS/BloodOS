#!/usr/bin/env python3
"""Verify repeated ring3 multicore jobs, fault/timeout recovery and SMP reuse."""
import os, pathlib, selectors, signal, subprocess, sys, time
root=pathlib.Path(__file__).resolve().parent.parent
os.chdir(root)
(root/'build/logs').mkdir(parents=True,exist_ok=True)
repeats = int(os.environ.get('JOB_REPEATS', '3'))
assert repeats >= 2
for cpu in map(int,sys.argv[1:] or [1,4]):
    env=dict(os.environ,CPUS=str(cpu))
    proc=subprocess.Popen(['./scripts/run-qemu.sh'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,start_new_session=True)
    sel=selectors.DefaultSelector(); sel.register(proc.stdout,selectors.EVENT_READ)
    data=bytearray(); sent=False; deadline=time.monotonic()+int(os.environ.get("BOOT_TIMEOUT","180"))
    try:
        while time.monotonic()<deadline:
            for key,_ in sel.select(.2):
                chunk=os.read(key.fd,65536)
                if not chunk: raise RuntimeError('QEMU exited before completion')
                data.extend(chunk)
                (root/f'build/logs/userjobs-{cpu}cpu.log').write_bytes(data)
            if b'blood> ' in data and not sent:
                proc.stdin.write((b'userbench\rsmpbench\r' * repeats + b'ticks\rhalt\r'));proc.stdin.flush();sent=True
            if b'System halted' in data: break
        else: raise RuntimeError('boot/shell timeout')
        text=data.decode(errors='replace')
        for marker in ['BOOT ExitBootServices OK','BLOODOS READY',f'CPUs online={cpu} ACPI enabled={cpu}','System halted','TSC=']:
            if marker not in text: raise RuntimeError('missing marker: '+marker)
        if text.count(f'SMP verified={cpu}\r\n') != repeats:
            raise RuntimeError('all SMP epochs must verify every CPU result')
        if text.count('Job fault recovered=1\r\n') != repeats: raise RuntimeError('job fault recovery failed')
        if text.count('Job timeout recovered=1\r\n') != repeats: raise RuntimeError('job timeout recovery failed')
        if text.count(f'Ring3 verified={cpu}\r\n') != repeats: raise RuntimeError('Ring3 results missing for every unique CPU')
        print(f'{cpu} CPUs: repeated ring3 jobs, fault/timeout recovery and SMP passed')
    except Exception:
        print(data.decode(errors='replace'),file=sys.stderr)
        raise
    finally:
        os.killpg(proc.pid,signal.SIGTERM) if proc.poll() is None else None
        try: proc.wait(timeout=3)
        except subprocess.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL);proc.wait()
        (root/f'build/logs/userjobs-{cpu}cpu.log').write_bytes(data)

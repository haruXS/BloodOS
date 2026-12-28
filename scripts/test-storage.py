#!/usr/bin/env python3
"""Exercise dedicated NVMe BloodFS across actual QEMU restarts."""
import os
from pathlib import Path
import select
import signal
import subprocess
import tempfile
import time

os.chdir(Path(__file__).resolve().parent.parent)
Path('build/logs').mkdir(parents=True, exist_ok=True)

def boot(image, name, commands):
    env=os.environ.copy(); env['DATA_IMAGE']=str(image)
    proc=subprocess.Popen(['./scripts/run-qemu.sh'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True,env=env)
    output=b''; sent=False; deadline=time.monotonic()+int(os.environ.get('STORAGE_TIMEOUT','90'))
    try:
        while time.monotonic()<deadline:
            if select.select([proc.stdout],[],[],.2)[0]:
                data=os.read(proc.stdout.fileno(),65536)
                if not data: break
                output+=data
            if not sent and b'blood> ' in output:
                proc.stdin.write(('\r'.join(commands)+'\r').encode());proc.stdin.flush();sent=True
            if sent and output.count(b'blood> ')>=len(commands)+1:
                assert b'BLOODFS 1' in output, output.decode(errors='replace')
                assert b'USER FAULT' not in output, output.decode(errors='replace')
                return output
        raise AssertionError('storage boot timed out: '+output.decode(errors='replace'))
    finally:
        os.killpg(proc.pid,signal.SIGTERM);proc.wait()
        Path('build/logs/storage-'+name+'.log').write_bytes(output)

with tempfile.TemporaryDirectory(prefix='bloodos-storage-') as directory:
    root=Path(directory); image=root/'data.img'; hello=root/'hello.elf'
    binary=Path('build/apps/hello.elf').read_bytes()
    assert b'standalone' in binary
    hello.write_bytes(binary.replace(b'standalone',b'persistent'))
    subprocess.run(['python3','scripts/make-data.py',str(image),'--hello',str(hello)],check=True)
    out=boot(image,'create',['ls /','mkdir /notes','mkdir /notes/nested','write /notes/nested/message first-generation','cat /notes/nested/message','run /bin/hello'])
    assert b'\r\nfirst-generation\r\n' in out and b'Hello from persistent Blood ELF!' in out and b'APP EXIT' in out
    assert out.count(b'BLOODFS OK')==3 and b'VFS error' not in out
    out=boot(image,'overwrite',['cat /notes/nested/message','write /notes/nested/message replacement-generation','cat /notes/nested/message','write /notes/nested/temporary delete-me','rm /notes/nested/temporary','ls /notes/nested'])
    assert b'\r\nfirst-generation\r\n' in out and b'\r\nreplacement-generation\r\n' in out and out.count(b'BLOODFS OK')==3 and b'VFS error' not in out
    out=boot(image,'invalid-paths',['mkdir relative','mkdir /notes//bad','mkdir /notes/../bad','mkdir /notes/./bad','mkdir /missing/child','write /notes invalid','rm /notes','cat /notes','mkdir /bin/hello/x','write /bin/bad malformed-elf','run /bin/bad','rm /bin/bad','run /bin/hello'])
    assert out.count(b'VFS error')==9 and out.count(b'ELF load failed')==1 and out.count(b'BLOODFS OK')==2 and b'Hello from persistent Blood ELF!' in out, out.decode(errors='replace')
    out=boot(image,'delete',['cat /notes/nested/message','cat /notes/nested/temporary','rm /notes/nested/message','rm /notes/nested','rm /notes','run /bin/hello'])
    assert b'\r\nreplacement-generation\r\n' in out and out.count(b'VFS error')==1 and out.count(b'BLOODFS OK')==3 and b'Hello from persistent Blood ELF!' in out
    out=boot(image,'verify',['cat /notes/nested/message','ls /','run /bin/hello'])
    assert out.count(b'VFS error')==1 and b'Hello from persistent Blood ELF!' in out
print('NVMe BloodFS persistence, overwrite, deletion, nested paths and disk ELF: passed')

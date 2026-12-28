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

def boot(image, name, commands, mounted=True):
    env=os.environ.copy(); env['DATA_IMAGE']=str(image)
    proc=subprocess.Popen(['./scripts/run-qemu.sh', '--test-only-invalid-gpt'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True,env=env)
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
                assert (b'BLOODFS 1' in output) == mounted, output.decode(errors='replace')
                assert b'USER FAULT' not in output, output.decode(errors='replace')
                return output
        raise AssertionError('storage boot timed out: '+output.decode(errors='replace'))
    finally:
        os.killpg(proc.pid,signal.SIGTERM);proc.wait()
        Path('build/logs/storage-'+name+'.log').write_bytes(output)

# Every mutation is confined to new regular files under TemporaryDirectory.
import hashlib
import json
import shutil
import struct
import zlib

def metadata(image):
    with image.open('rb') as stream:
        stream.seek(2048*512)
        banks=[stream.read(8192), stream.read(8192)]
    return max(enumerate(banks), key=lambda pair:struct.unpack_from('<Q',pair[1],16)[0])

def flip(image, offset):
    with image.open('r+b') as stream:
        stream.seek(offset); byte=stream.read(1); stream.seek(offset)
        stream.write(bytes([byte[0]^0x80])); stream.flush(); os.fsync(stream.fileno())

with tempfile.TemporaryDirectory(prefix='bloodos-recovery-') as directory:
    root=Path(directory); seed=root/'seed.img'
    subprocess.run(['python3','scripts/make-data.py',str(seed)],check=True)
    # OVMF repairs a single corrupt primary checksum before the kernel runs.
    firmware=root/'firmware.img'; shutil.copyfile(seed,firmware); flip(firmware,528)
    before=firmware.read_bytes(); boot(firmware,'firmware-single-gpt',[])
    after=firmware.read_bytes()
    changed=[i for i,(a,b) in enumerate(zip(before,after)) if a!=b]
    assert changed==[528], 'unexpected firmware disk changes: '+str(changed[:32])
    Path('build/logs/gpt-firmware-repair.json').write_text(json.dumps({'test':'single corrupt primary GPT CRC; no guest shell commands', 'changed_offsets':changed},indent=2)+'\n')
    boot(seed,'recover-seed',['write /recovery previous-generation','write /recovery newest-generation'])
    bank,meta=metadata(seed)
    assert struct.unpack_from('<Q',meta,16)[0]==3
    for damage in ('metadata','data'):
        image=root/(damage+'.img'); shutil.copyfile(seed,image)
        if damage=='metadata':
            offset=(2048+bank*16)*512+24
        else:
            records=[(i,meta[512+i*128:640+i*128]) for i in range(60)]
            index,entry=next((i,e) for i,e in records if e[32:41]==b'/recovery')
            offset=(2048+32+index*128+entry[2]*64)*512
        flip(image,offset)
        out=boot(image,'recover-'+damage,['cat /recovery'])
        assert b'\r\nprevious-generation\r\n' in out, out.decode(errors='replace')
        assert b'\r\nnewest-generation\r\n' not in out
    # Corrupt redundant GPT copies together: OVMF may repair a single bad copy.
    for damage,offsets in [('header-crcs',[512+16,(131072-1)*512+16]),('table-crcs',[2*512,(131072-33)*512]),('mbr',[510]),('reserved',[512+20,(131072-1)*512+20]),('usable-bound',[512+40,(131072-1)*512+40])]:
        image=root/(damage+'.img'); shutil.copyfile(seed,image)
        for offset in offsets: flip(image,offset)
        if damage in ('reserved','usable-bound'):
            with image.open('r+b') as stream:
                for lba in (1,131072-1):
                    stream.seek(lba*512); header=bytearray(stream.read(512))
                    struct.pack_into('<I',header,16,0); struct.pack_into('<I',header,16,zlib.crc32(header[:92]))
                    stream.seek(lba*512); stream.write(header)
                stream.flush(); os.fsync(stream.fileno())
        before=hashlib.sha256(image.read_bytes()).digest()
        out=boot(image,'reject-'+damage,['write /recovery forbidden','mkdir /forbidden'],mounted=False)
        assert out.count(b'VFS error')==2, out.decode(errors='replace')
        assert hashlib.sha256(image.read_bytes()).digest()==before, 'invalid GPT changed disk'
print('BloodFS newest metadata/data corruption recovery and invalid GPT write refusal: passed')

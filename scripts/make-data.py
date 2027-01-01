#!/usr/bin/env python3
"""Create a NEW 64 MiB dedicated BloodFS GPT disk; never overwrites an existing path."""
import argparse, os, re, struct, uuid, zlib
from pathlib import Path
SECTOR=512; SECTORS=131072; START=2048; END=SECTORS-34
TYPE=uuid.UUID('424c4f44-4653-4f53-8000-424c4f4f4401').bytes_le

def snapshot(entries, generation):
    if len(entries)>60 or not 0<=generation<2**64: raise ValueError('invalid snapshot size or generation')
    names={name:kind for name,kind,_ in entries}
    if len(names)!=len(entries): raise ValueError('duplicate BloodFS path')
    meta=bytearray(8192)
    struct.pack_into('<QQQ',meta,0,0x315346444f4f4c42,1,generation)
    for index,(name,kind,data) in enumerate(entries):
        path=name.encode('ascii'); offset=512+index*128
        if not re.fullmatch(r'/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*',name) or any(part in ('.','..') for part in name.split('/')): raise ValueError('invalid BloodFS path')
        parent=name.rsplit('/',1)[0]
        if parent and names.get(parent)!=1: raise ValueError('missing BloodFS parent directory')
        if kind not in (1,2) or (kind==1 and data): raise ValueError('invalid BloodFS entry kind or directory data')
        if len(path)>95 or len(data)>32768: raise ValueError('entry exceeds BloodFS limits')
        struct.pack_into('<BBB5xQI',meta,offset,kind,len(path),0,len(data),zlib.crc32(data))
        meta[offset+32:offset+32+len(path)]=path
    struct.pack_into('<I',meta,24,zlib.crc32(meta))
    return meta

def header(current,backup,table_lba,disk_id,table_crc):
    h=bytearray(512)
    struct.pack_into('<8sIIIIQQQQ16sQIII',h,0,b'EFI PART',0x10000,92,0,0,current,backup,34,SECTORS-34,disk_id,table_lba,128,128,table_crc)
    struct.pack_into('<I',h,16,zlib.crc32(h[:92])); return h

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',nargs='?',default='build/data.img')
    parser.add_argument('--hello',default='build/apps/hello.elf')
    parser.add_argument('--seed', action='append', default=[], metavar='/GUEST/PATH=HOST_FILE', help='seed a file on this NEW disk; repeat as needed (32768 bytes maximum)')
    args=parser.parse_args()
    hello=Path(args.hello).read_bytes()
    if hello[:4]!=b'\x7fELF': raise SystemExit('seed hello is not an ELF executable')
    entries=[('/bin',1,b''),('/bin/hello',2,hello),('/readme',2,b'BloodOS persistent BloodFS volume. Try mkdir /notes and write /notes/hello your text.\n')]
    for spec in args.seed:
        if '=' not in spec: parser.error('--seed requires /GUEST/PATH=HOST_FILE')
        guest,host=spec.split('=',1)
        if len(entries) >= 60: parser.error('BloodFS supports at most 60 entries')
        with Path(host).open('rb') as source:
            data=source.read(32769)
        if len(data)>32768: parser.error('seed file exceeds 32768 bytes')
        entries.append((guest,2,data))
    meta=snapshot(entries,1)
    table=bytearray(16384)
    struct.pack_into('<16s16sQQQ',table,0,TYPE,uuid.uuid4().bytes_le,START,END,0)
    name='BloodFS data'.encode('utf-16le'); table[56:56+len(name)]=name
    disk_id=uuid.uuid4().bytes_le; crc=zlib.crc32(table)
    mbr=bytearray(512); mbr[446+4]=0xee
    struct.pack_into('<II',mbr,446+8,1,SECTORS-1); mbr[510:]=b'\x55\xaa'
    # O_EXCL is intentional: users must choose a fresh path instead of risking data loss.
    fd=os.open(args.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as f:
            f.truncate(SECTORS*SECTOR)
            for lba,data in [(0,mbr),(1,header(1,SECTORS-1,2,disk_id,crc)),(2,table),(SECTORS-33,table),(SECTORS-1,header(SECTORS-1,1,SECTORS-33,disk_id,crc)),(START,meta),(START+16,meta)]:
                f.seek(lba*SECTOR); f.write(data)
            for i,(_,kind,data) in enumerate(entries):
                if kind==2:
                    for slot in range(2):
                        f.seek((START+32+i*128+slot*64)*SECTOR); f.write(data.ljust(32768,b'\0'))
            f.flush(); os.fsync(f.fileno())
    except BaseException:
        os.unlink(args.output); raise
    print(f'Created {args.output}: 64 MiB GPT BloodFS, seeded {len(entries)} entries')
if __name__=='__main__': main()

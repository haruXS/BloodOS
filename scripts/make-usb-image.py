#!/usr/bin/env python3
"""Create a GPT removable-media image; never opens a host block device."""
import pathlib,struct,uuid,zlib,subprocess,tempfile,os
root=pathlib.Path(__file__).resolve().parent.parent
out=root/'build/BloodOS-usb.img';out.parent.mkdir(exist_ok=True)
# Refuse symlink redirection, including a replaced build directory.
if out.parent.is_symlink() or out.is_symlink() or (out.exists() and not out.is_file()):
 raise SystemExit('Refusing non-regular or redirected output path')
tools=pathlib.Path(os.environ.get('BLOOD_TOOLS','/tmp/blood-tools/root'))
sectors=262144; first=2048;last=sectors-2049
entries=bytearray(128*128)
entries[:128]=struct.pack('<16s16sQQQ72s',uuid.UUID('c12a7328-f81f-11d2-ba4b-00a0c93ec93b').bytes_le,uuid.UUID('61e4a662-492b-4890-bd9a-8458f1454c83').bytes_le,first,last,0,'BloodOS ESP'.encode('utf-16-le').ljust(72,b'\0'))
def header(here,backup,table):
 h=bytearray(struct.pack('<8sIIIIQQQQ16sQIII',b'EFI PART',0x10000,92,0,0,here,backup,34,sectors-34,uuid.UUID('691ba440-e561-4b57-a7a3-a1913c0473f7').bytes_le,table,128,128,zlib.crc32(entries)))
 struct.pack_into('<I',h,16,zlib.crc32(h));return h.ljust(512,b'\0')
with tempfile.TemporaryDirectory() as td:
 fat=pathlib.Path(td)/'esp.fat'
 with fat.open('wb') as f:f.truncate((last-first+1)*512)
 subprocess.run([str(tools/'usr/sbin/mkfs.fat'),'-F','32','-i','B100D002','-n','BLOODOS',str(fat)],check=True)
 subprocess.run([str(tools/'usr/bin/mcopy'),'-i',str(fat),'-s',*[str(x) for x in sorted((root/'build/esp').iterdir())],'::/'],check=True)
 with out.open('wb') as f:
  f.truncate(sectors*512);mbr=bytearray(512);mbr[446:462]=struct.pack('<B3sB3sII',0,b'\0\2\0',0xee,b'\xff'*3,1,sectors-1);mbr[510:]=b'\x55\xaa';f.write(mbr);f.write(header(1,sectors-1,2));f.write(entries)
  f.seek(first*512)
  with fat.open('rb') as src:
   while chunk:=src.read(1048576):f.write(chunk)
  f.seek((sectors-33)*512);f.write(entries);f.write(header(sectors-1,1,sectors-33))
print(out)

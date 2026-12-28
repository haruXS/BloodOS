#!/usr/bin/env python3
import subprocess,os,time,signal,select,tempfile
from pathlib import Path
os.chdir(Path(__file__).resolve().parent.parent)
with tempfile.NamedTemporaryFile() as drive:
 drive.truncate(16*1024*1024)
 args=['./scripts/run-qemu.sh','-device','qemu-xhci','-device','e1000,romfile=' ,'-device','intel-hda','-drive',f'file={drive.name},format=raw,if=none,id=nvmedrive','-device','nvme,drive=nvmedrive,serial=BloodOS']
 p=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True,env=dict(os.environ,CPUS='4'))
 out=b''
 try:
  end=time.time()+90
  while time.time()<end:
   if select.select([p.stdout],[],[],.2)[0]:
    block=os.read(p.stdout.fileno(),65536);out+=block
    if not block:break
   if b'USER RING3 READY' in out:break
  Path('build/logs/pci.log').write_bytes(out)
  for marker in ['GPU BDF=', 'USB BDF=', 'NIC BDF=', 'AUDIO BDF=', 'NVME BDF=']:
   assert marker.encode() in out,marker
  print(out.decode(errors='replace')[out.index(b'PCI HARDWARE'):])
 finally:os.killpg(p.pid,signal.SIGTERM);p.wait()

#!/usr/bin/env python3
import os,socket,json,subprocess,time,signal
from pathlib import Path
root=Path(__file__).resolve().parent.parent
os.chdir(root)
(root/'build/logs').mkdir(parents=True,exist_ok=True)
for mode in ('regular','no-serial'):
 path='/tmp/blood-screen-'+mode+'.sock'
 try:os.unlink(path)
 except FileNotFoundError:pass
 args=['./scripts/run-qemu.sh','-qmp','unix:'+path+',server=on,wait=off']
 env=dict(os.environ)
 if mode=='no-serial':env['SERIAL_BACKEND']='none'
 p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,env=env)
 try:
  for _ in range(150):
   try:s=socket.socket(socket.AF_UNIX);s.connect(path);break
   except OSError:time.sleep(.1)
  f=s.makefile('rwb',buffering=0);f.readline()
  def q(command,arguments=None):
   f.write((json.dumps({'execute':command,'arguments':arguments or {}})+'\n').encode())
   while True:
    r=json.loads(f.readline())
    if 'return'in r:return r
    if 'error'in r:raise RuntimeError(r)
  q('qmp_capabilities');time.sleep(int(os.environ.get('SCREEN_WAIT', '12')))
  target=str(root/'build/logs'/('BloodOS-'+mode+'.ppm'));q('screendump',{'filename':target})
  from PIL import Image
  im=Image.open(target);assert len(im.getcolors(im.width*im.height))>2
  im.save(root/'build/logs'/('BloodOS-screen.png' if mode=='regular' else 'BloodOS-screen-no-serial.png'))
  print(mode,'screen passed',im.size)
 finally:os.killpg(p.pid,signal.SIGTERM);p.wait()

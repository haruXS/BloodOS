#!/usr/bin/env python3
"""Drive actual QEMU USB HID via QMP, with no serial input injection."""
import os,pathlib,subprocess,socket,json,time,tempfile,signal
root=pathlib.Path(__file__).resolve().parent.parent;os.chdir(root)
with tempfile.TemporaryDirectory(prefix='blood-xhci-') as td:
 qmp=td+'/qmp';log=root/'build/logs/xhci.log';log.parent.mkdir(exist_ok=True)
 with log.open('wb') as output:
  p=subprocess.Popen(['scripts/run-qemu.sh','-device','qemu-xhci,id=xhci','-device','usb-kbd,bus=xhci.0','-device','usb-mouse,bus=xhci.0','-qmp',f'unix:{qmp},server=on,wait=off'],stdout=output,stderr=subprocess.STDOUT,env=dict(os.environ,CPUS='1'),start_new_session=True)
  try:
   deadline=time.monotonic()+90
   while 'blood> ' not in log.read_text(errors='replace'):
    if p.poll() is not None or time.monotonic()>deadline:raise RuntimeError('boot timeout')
    time.sleep(.2)
   s=socket.socket(socket.AF_UNIX);s.connect(qmp);f=s.makefile('rwb',buffering=0);f.readline()
   def cmd(name,args=None):
    f.write((json.dumps({'execute':name,**({'arguments':args} if args else {})})+'\n').encode())
    while True:
     r=json.loads(f.readline())
     if 'error' in r:raise RuntimeError(r)
     if 'return' in r:return r['return']
   cmd('qmp_capabilities')
   for key in ['h','e','l','p','ret']:
    cmd('send-key',{'keys':[{'type':'qcode','data':key}],'hold-time':50});time.sleep(.15)
   time.sleep(1)
   assert 'blood> help' in log.read_text(errors='replace'),'USB key delivery failed'
   cmd('input-send-event',{'events':[{'type':'rel','data':{'axis':'x','value':12}},{'type':'rel','data':{'axis':'y','value':7}}]})
   time.sleep(.3)
   for key in ['m','o','u','s','e','ret']:
    cmd('send-key',{'keys':[{'type':'qcode','data':key}],'hold-time':50});time.sleep(.15)
   time.sleep(.5)
   import re
   matches=re.findall(r'MOUSE (\d+) (\d+)',log.read_text(errors='replace'))
   assert matches and int(matches[-1][0])>0 and int(matches[-1][1])!=0,'USB mouse report missing'
   print('USB keyboard help and mouse motion report passed:',matches[-1])
  finally:
   os.killpg(p.pid,signal.SIGTERM)
   try:p.wait(timeout=3)
   except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()

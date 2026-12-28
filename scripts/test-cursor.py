#!/usr/bin/env python3
"""Real USB relative HID + GOP save-under regression, including no-serial scroll."""
import json, os, pathlib, signal, socket, struct, subprocess, tempfile, time
from PIL import Image, ImageChops
root=pathlib.Path(__file__).resolve().parent.parent
os.chdir(root)
(root/'build/logs').mkdir(parents=True,exist_ok=True)

def run(scroll_under_cursor):
 with tempfile.TemporaryDirectory(prefix='blood-cursor-') as td:
  path=td+'/qmp'
  log=open(root/f'build/logs/cursor-{int(scroll_under_cursor)}.log','wb')
  p=subprocess.Popen(['scripts/run-qemu.sh','-device','qemu-xhci,id=xhci','-device','usb-kbd,bus=xhci.0','-device','usb-mouse,bus=xhci.0','-qmp',f'unix:{path},server=on,wait=off'],stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,CPUS='1',SERIAL_BACKEND='none'),start_new_session=True)
  try:
   deadline=time.monotonic()+30
   while True:
    try:
     s=socket.socket(socket.AF_UNIX);s.connect(path);break
    except OSError:
     if p.poll() is not None or time.monotonic()>deadline:raise RuntimeError('QMP startup failed')
     time.sleep(.1)
   f=s.makefile('rwb',buffering=0);f.readline()
   def q(name,args=None):
    f.write((json.dumps({'execute':name,'arguments':args or {}})+'\n').encode())
    while True:
     r=json.loads(f.readline())
     if 'return' in r:return r['return']
     if 'error' in r:raise RuntimeError(r)
   q('qmp_capabilities')
   def state():
    q('pmemsave',{'val':0x9000,'size':304,'filename':td+'/state.bin'})
    return struct.unpack('<38Q',pathlib.Path(td+'/state.bin').read_bytes())
   def wait_for(predicate, description):
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
     if predicate():return
     if p.poll() is not None:raise RuntimeError('QEMU exited during '+description)
     time.sleep(.025)
    raise AssertionError('timeout waiting for '+description)
   def shot():
    # Freeze the vCPU so a dump cannot capture hide/draw halfway through.
    q('stop')
    try:
     q('screendump',{'filename':td+'/screen.ppm'})
     return Image.open(td+'/screen.ppm').convert('RGB')
    finally:q('cont')
   time.sleep(float(os.environ.get('CURSOR_BOOT_WAIT','12')))
   wait_for(lambda: state()[24]==104 and state()[34]==1,'initial shell prompt')
   initial=shot();w,h=initial.size
   initial_y=state()[25]
   prompt=initial.crop((20,initial_y,104,initial_y+16))
   assert initial.getpixel((w//2,h//2))==(7,16,19),'cursor tip absent; boot/console failed'
   x,y=w//2,h//2
   def move(dx,dy):
    nonlocal x,y
    # HID reports are signed bytes; one event/report at a time avoids host coalescing.
    while dx or dy:
     a=max(-100,min(100,dx));b=max(-100,min(100,dy))
     q('input-send-event',{'events':[{'type':'rel','data':{'axis':'x','value':a}},{'type':'rel','data':{'axis':'y','value':b}}]})
     x=max(0,min(w-1,x+a));y=max(0,min(h-1,y+b));dx-=a;dy-=b
     wait_for(lambda: (state()[32],state()[33],state()[34])==(x,y,1),'USB mouse report and completed cursor draw')
   move(40,27)
   moved=shot();assert moved.getpixel((x,y))==(7,16,19),'relative USB motion absent'
   move(-40,-27)
   assert ImageChops.difference(initial,shot()).getbbox() is None,'motion left framebuffer trails'
   for tx,ty in [(w-1,h-1),(0,h-1),(w-1,0),(0,0)]:
    move(tx-x,ty-y)
    assert shot().getpixel((tx,ty))==(7,16,19),'edge clipping failed'
   move(w//2-x,h//2-y)
   assert ImageChops.difference(initial,shot()).getbbox() is None,'edge traversal damaged framebuffer'
   if not scroll_under_cursor:move(-x,-y)
   def key(code, expected_x=None):
    q('input-send-event',{'events':[{'type':'key','data':{'down':True,'key':{'type':'qcode','data':code}}}]})
    try:
     if expected_x is not None:
      wait_for(lambda: state()[24]==expected_x and state()[34]==1,'USB key echo '+code)
     else:
      def completed_prompt():
       st=state()
       return st[24]==104 and st[34]==1 and ImageChops.difference(prompt,shot().crop((20,st[25],104,st[25]+16))).getbbox() is None
      wait_for(completed_prompt,'help output and next shell prompt')
    finally:
     q('input-send-event',{'events':[{'type':'key','data':{'down':False,'key':{'type':'qcode','data':code}}}]})
   for _ in range(10):
    for index,code in enumerate(('h','e','l','p')):key(code,104+(index+1)*12)
    key('ret')
   # Identical final pointer and deterministic console, with or without a cursor
   # overlapping all intervening console redraws and scroll copies.
   move(-x,-y)
   final=shot()
   final.save(str(root/f'build/logs/cursor-final-{int(scroll_under_cursor)}.png'))
   assert ImageChops.difference(initial.crop((20,64,w,h)),final.crop((20,64,w,h))).getbbox(), 'USB keyboard did not redraw console'
   if scroll_under_cursor:
    move(w//2,h//2);shot().save(root/'build/logs/BloodOS-v0.4-screen.png')
   return final
  finally:
   os.killpg(p.pid,signal.SIGTERM) if p.poll() is None else None
   try:p.wait(timeout=3)
   except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
   log.close()

a=run(False);b=run(True)
difference=ImageChops.difference(a,b)
if difference.getbbox():
 difference.save(str(root/'build/logs/cursor-difference.png'))
 raise AssertionError('console redraw/scroll corrupted cursor save-under')
print('PASS: no-serial USB relative motion, all edges, exact pixel restoration, redraw and scrolling')

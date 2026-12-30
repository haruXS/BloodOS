#!/usr/bin/env python3
"""Exercise USB input with no UART, GUI save and Files reopen across a cold boot."""
import json, os, pathlib, signal, socket, struct, subprocess, tempfile, time, zlib
from PIL import Image
ROOT=pathlib.Path(__file__).resolve().parent.parent
os.chdir(ROOT)
EXPECTED='こんにちは\nBloodOS desktop\nUSB input and persistent files\n'.encode()

def disk_file(path, name):
    raw=path.read_bytes(); banks=[]
    for bank in (0,1):
        meta=bytearray(raw[(2048+bank*16)*512:(2048+bank*16)*512+8192])
        crc=struct.unpack_from('<I',meta,24)[0]; struct.pack_into('<I',meta,24,0)
        if zlib.crc32(meta)==crc:banks.append(meta)
    meta=max(banks,key=lambda b:struct.unpack_from('<Q',b,16)[0])
    for i in range(60):
        e=meta[512+i*128:640+i*128]
        if e[0]==2 and e[32:32+e[1]]==name.encode():
            n=struct.unpack_from('<Q',e,8)[0]; at=(2048+32+i*128+e[2]*64)*512
            data=raw[at:at+n]; assert zlib.crc32(data)==struct.unpack_from('<I',e,16)[0]
            return data
    raise AssertionError('saved GUI file absent')

class VM:
    def __init__(self, td, disk, boot, serial_ready=False):
        self.path=str(td/f'qmp{boot}'); self.log=open(ROOT/f'build/logs/desktop-{boot}.log','wb')
        self.p=subprocess.Popen(['scripts/run-qemu.sh','-device','qemu-xhci,id=xhci','-device','usb-kbd,bus=xhci.0','-device','usb-mouse,bus=xhci.0','-qmp',f'unix:{self.path},server=on,wait=off'],stdout=self.log,stderr=subprocess.STDOUT,env=dict(os.environ,CPUS='1',DATA_IMAGE=str(disk),SERIAL_BACKEND=f'file:{td / "serial.log"}' if serial_ready else 'none'),start_new_session=True)
        end=time.monotonic()+40
        while True:
            try:self.s=socket.socket(socket.AF_UNIX);self.s.connect(self.path);break
            except OSError:
                if time.monotonic()>end:raise RuntimeError('QMP startup timeout')
                time.sleep(.1)
        self.s.settimeout(40)
        self.f=self.s.makefile('rwb',buffering=0);self.f.readline();self.q('qmp_capabilities');self.x,self.y=640,400
        if serial_ready:
            deadline=time.monotonic()+90
            serial=td/'serial.log'
            while not serial.exists() or b'blood> ' not in serial.read_bytes():
                if self.p.poll() is not None:raise RuntimeError('QEMU exited before shell readiness')
                if time.monotonic()>deadline:raise RuntimeError('shell readiness timeout')
                time.sleep(.1)
        else:time.sleep(14)
        self.type('desktop');self.key('ret');time.sleep(3)
    def q(self,c,a=None):
        self.f.write((json.dumps({'execute':c,'arguments':a or {}})+'\n').encode())
        while True:
            r=json.loads(self.f.readline())
            if 'return' in r:return r['return']
            if 'error' in r:raise RuntimeError(r)
    def key(self,k,shift=False):
        codes=['shift',k] if shift else [k]
        for down in (True,False):
            for code in (codes if down else codes[::-1]):self.q('input-send-event',{'events':[{'type':'key','data':{'down':down,'key':{'type':'qcode','data':code}}}]})
            time.sleep(.25)
    def type(self,s):
        for c in s:self.key({'\n':'ret',' ':'spc','.':'dot','/':'slash'}.get(c,c.lower()),c.isupper())
    def move(self,x,y):
        while (self.x,self.y)!=(x,y):
            dx=max(-80,min(80,x-self.x));dy=max(-80,min(80,y-self.y))
            self.q('input-send-event',{'events':[{'type':'rel','data':{'axis':'x','value':dx}},{'type':'rel','data':{'axis':'y','value':dy}}]});self.x+=dx;self.y+=dy;time.sleep(.25)
    def click(self,x,y):
        self.move(x,y)
        for down in (True,False):self.q('input-send-event',{'events':[{'type':'btn','data':{'down':down,'button':'left'}}]});time.sleep(.5)
    def shot(self,path):
        time.sleep(.5);self.q('stop')
        try:self.q('screendump',{'filename':str(path.with_suffix('.ppm'))});Image.open(path.with_suffix('.ppm')).save(path)
        finally:self.q('cont')
    def close(self):
        os.killpg(self.p.pid,signal.SIGTERM)
        try:self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:os.killpg(self.p.pid,signal.SIGKILL);self.p.wait()
        self.log.close()

(ROOT/'build/logs').mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix='blood-desktop-') as tmp:
    td=pathlib.Path(tmp);disk=td/'desktop.img'
    subprocess.run(['python3','scripts/make-data.py',str(disk)],check=True)
    vm=VM(td,disk,1)
    try:
        vm.click(578,190) # New enters path editing with /new00.txt.
        for _ in range(9):vm.key('backspace')
        vm.type('welcome.txt');vm.key('ret')
        vm.click(650,190);vm.type('konnichiha');vm.key('ret');vm.click(650,190)
        vm.type('BloodOS desktop\nUSB input and persistent files\n')
        vm.click(430,190);time.sleep(1);vm.shot(ROOT/'build/logs/desktop-save.png')
    finally:vm.close()
    assert disk_file(disk,'/welcome.txt')==EXPECTED,'saved UTF-8 bytes differ'
    vm=VM(td,disk,2)
    try:
        # Files is behind Editor. Focus its exposed left edge then open row three.
        vm.click(120,110);vm.click(150,245)
        vm.shot(ROOT/'build/logs/BloodOS-v0.6-desktop.png')
        symbols=subprocess.check_output(['nm','build/kernel.elf'],text=True)
        arena=int(next(line.split()[0] for line in symbols.splitlines() if line.endswith(' b deskapps_arena')),16)
        vm.q('pmemsave',{'val':arena,'size':49152,'filename':str(td/'apps.bin')})
        state=(td/'apps.bin').read_bytes()
        assert struct.unpack_from('<Q',state,16)[0]==1,'Files did not open saved document'
        assert state[512:524]==b'/welcome.txt','Files opened wrong path'
        assert state[4096:4096+len(EXPECTED)]==EXPECTED,'reopened editor bytes differ'
        # Reload through GUI and verify the saved path remains present on disk.
        vm.click(505,190)
        vm.shot(ROOT/'build/logs/desktop-reopened.png')
    finally:vm.close()
    assert disk_file(disk,'/welcome.txt')==EXPECTED
print('PASS: genuine USB romaji, GUI save, cold boot, Files reopen and exact UTF-8 persistence')

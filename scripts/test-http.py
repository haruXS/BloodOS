#!/usr/bin/env python3
"""Real guest TCP/HTTP regression; fixture listens only on host loopback.
No Internet is needed. QEMU's private user network accesses it at 10.0.2.2.
"""
import os, select, signal, socketserver, subprocess, threading, time, secrets
from pathlib import Path
os.chdir(Path(__file__).resolve().parent.parent)
nonce = ('BLOOD-LIVE-' + secrets.token_hex(8)).encode()
large = b'BEGIN-4096-' + b'x' * 4074 + b'-END-4096!!'
assert len(large) == 4096
requests = []
class Fixture(socketserver.BaseRequestHandler):
 def handle(self):
  self.request.settimeout(3)
  data = b''
  while b'\r\n\r\n' not in data and len(data)<4096:
   block=self.request.recv(4096)
   if not block:return
   data+=block
  path=data.split(b' ')[1];requests.append(path)
  if path==b'/bad': response=b'NOT HTTP\r\n\r\n'
  elif path==b'/truncated': response=b'HTTP/1.0 200 OK\r\nContent-Length: 20\r\n\r\nshort'
  elif path==b'/chunk-truncated': response=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n8\r\nshort'
  elif path==b'/bad-version': response=b'HTTP/9.9 200 OK\r\nContent-Length: 0\r\n\r\n'
  elif path==b'/split':
   for block in [b'HTTP/1.0 200 OK\r\nContent-Length: 7\r\n\r\nBLO',b'ODOK']:
    self.request.sendall(block);time.sleep(.05)
   return
  elif path==b'/chunk': response=b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n4\r\nBLOO\r\n3\r\nDOK\r\n0\r\n\r\n'
  else:
   body=large if path==b'/large' else nonce
   code=b'404 Not Found' if path==b'/missing' else b'200 OK'
   response=b'HTTP/1.0 '+code+b'\r\nContent-Length: '+str(len(body)).encode()+b'\r\n\r\n'+body
  self.request.sendall(response)
class Server(socketserver.ThreadingTCPServer):
 allow_reuse_address=True
 daemon_threads=True
with Server(('127.0.0.1',0),Fixture) as server:
 threading.Thread(target=server.serve_forever,daemon=True).start()
 port=server.server_address[1]
 env=dict(os.environ,BLOOD_NET='1',CPUS='2')
 proc=subprocess.Popen(['./scripts/run-qemu.sh'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True,env=env)
 output=b''
 def until(marker,timeout=90,start=0):
  global output
  end=time.monotonic()+timeout
  while time.monotonic()<end:
   if marker in output[start:]:return
   if b'HTTP error=' in output[start:] and not marker.startswith(b'HTTP error='):break
   if select.select([proc.stdout],[],[],.1)[0]:
    block=os.read(proc.stdout.fileno(),65536)
    if not block:break
    output+=block
  raise AssertionError('missing '+repr(marker)+'\n'+output[-2000:].decode(errors='replace'))
 def command(text,marker):
  global output
  start=len(output)
  output+=b'\n[TEST '+text.encode()+b']\n'
  proc.stdin.write(text.encode()+b'\r');proc.stdin.flush()
  until(marker,45,start)
 try:
  until(b'USER RING3 READY')
  command('net on',b'online=1')
  command(f'get http://10.0.2.2:{port}/live',nonce)
  command(f'get http://10.0.2.2:{port}/large',b'-END-4096!!')
  command(f'get http://10.0.2.2:{port}/missing',b'HTTP 404 ')
  command(f'get http://10.0.2.2:{port}/chunk',b'BLOODOK')
  command(f'get http://10.0.2.2:{port}/split',b'BLOODOK')
  for path in ['truncated','chunk-truncated','bad-version']:
   command(f'get http://10.0.2.2:{port}/{path}',b'HTTP error=8')
  command(f'get http://10.0.2.2:{port}/bad',b'HTTP error=8')
  command(f'get https://10.0.2.2:{port}/',b'HTTP error=2')
  command(f'get http://10.0.2.2:1/unavailable',b'HTTP error=')
  command(f'get http://10.0.2.2:{port}/retry',nonce)
  assert requests==[b'/live',b'/large',b'/missing',b'/chunk',b'/split',b'/truncated',b'/chunk-truncated',b'/bad-version',b'/bad',b'/retry'],requests
  print('HTTP real E1000 guest: nonce, 4096-byte multi-segment, 404, chunked, malformed, HTTPS refusal passed')
 finally:
  os.killpg(proc.pid,signal.SIGTERM);proc.wait()
  Path('build/logs').mkdir(parents=True,exist_ok=True)
  Path('build/logs/http.log').write_bytes(output)

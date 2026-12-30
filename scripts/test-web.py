#!/usr/bin/env python3
"""Real USB GUI HTTP navigation and non-destructive BloodFS save on loopback."""
import pathlib,tempfile,subprocess,time,os,http.server,threading,sys
root=pathlib.Path(__file__).resolve().parent.parent;os.chdir(root)
src=(root/'scripts/test-desktop.py').read_text(); ns={'__file__':str(root/'scripts/test-desktop.py')};exec(src[:src.index("(ROOT/'build/logs').mkdir")],ns)
requests=[]
responses={}
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  requests.append(self.path)
  body=(b'<html><h1>BloodOS Web</h1><p>A real page from the host loopback HTTP server.</p>'
        b'<h2>Explore the network</h2><p>Click Follow first link to open the next page. Back returns here.</p>'
        b'<a href="/next">Read the next page</a><h2>Keep a copy</h2>'
        b'<p>Save writes /download.html to your BloodFS disk. Existing files are preserved.</p>'
        b'<p>To browse another HTTP server, press Ctrl+L, type its URL, and press Enter.</p></html>') if self.path=='/' else b'<html><h1>Second page</h1><p>Hyperlink navigation reached this separate HTTP response.</p></html>'
  responses[self.path]=body
  self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def log_message(self,*a):pass
server=http.server.HTTPServer(('127.0.0.1',8000),Handler)
if '--serve' in sys.argv:
 print('BloodOS demo: host http://127.0.0.1:8000/ ; guest http://10.0.2.2:8000/',flush=True)
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 server.server_close();sys.exit(0)
threading.Thread(target=server.serve_forever,daemon=True).start()
os.environ['BLOOD_NET']='1'
(root/'build/logs').mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
 td=pathlib.Path(tmp);disk=td/'data.img';subprocess.run(['python3','scripts/make-data.py',str(disk)],check=True)
 vm=ns['VM'](td,disk,'web',serial_ready=True)
 try:
  vm.click(776,758);time.sleep(1)
  vm.click(818,205);vm.key('ret');time.sleep(4)
  vm.shot(root/'build/logs/BloodOS-v0.7-web.png')
  vm.click(420,205);time.sleep(2)
  vm.click(130,188);time.sleep(2)
  vm.click(260,188);time.sleep(1)
  vm.shot(root/'build/logs/web-saved.png')
  assert ns['disk_file'](disk,'/download.html')==responses['/'], 'GUI download bytes differ'
  vm.click(420,205);time.sleep(2);vm.click(260,188);time.sleep(1)
  assert ns['disk_file'](disk,'/download.html')==responses['/'], 'GUI overwrote existing download'
  assert '/next' in requests and requests.count('/')>=2, requests
 finally:vm.close()
server.shutdown()

print('PASS: real GUI HTTP, first hyperlink, Back, disk save and screenshot')

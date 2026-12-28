#!/usr/bin/env python3
"""Audit built project artifacts and exercise the fail-closed IR boundary."""
from pathlib import Path
import os, re, subprocess, sys, tempfile

root = Path(__file__).resolve().parent.parent
os.chdir(root)
tools = Path(os.environ.get('TOOLS', '/tmp/blood-tools/root')) / 'usr/bin'
def run(*args):
    return subprocess.check_output(args, text=True)
def require(ok, message):
    if not ok:
        raise SystemExit('AUDIT FAIL: ' + message)

app_names = sorted(p.parent.name for p in Path('userspace/apps').glob('*/main.blood'))
require(bool(app_names), 'no independent apps found')
for name in ('kernel', 'user', *('apps/' + app for app in app_names)):
    elf = Path('build') / (name + '.elf')
    require(elf.exists(), 'run make first: ' + str(elf))
    require(not run(str(tools/'llvm-nm-19'), '--undefined-only', str(elf)).strip(), str(elf)+' has unresolved symbols')
    headers = run(str(tools/'llvm-readelf-19'), '-l', '-d', str(elf))
    require('INTERP' not in headers and '(NEEDED)' not in headers, str(elf)+' imports a hosted loader/library')
    names = run(str(tools/'llvm-nm-19'), str(elf))
    require(not re.search(r'\b(?:__blood_\S*|blood\$std\.\S*|malloc|calloc|realloc|free|printf|memcpy|memset|__libc_\S*)$', names, re.M), str(elf)+' contains a hosted runtime symbol')
    require(elf.stat().st_size < 2*1024*1024, str(elf)+' unexpectedly exceeds 2 MiB')
    ir = Path('build', name+'.ll').read_text()
    externals = re.findall(r'^declare .*?@([^ (]+)', ir, re.M)
    require(all(x.startswith(('hw_', 'llvm.')) for x in externals), name+' IR has unknown external')
    if name == 'user' or name.startswith('apps/'):
        allowed = ('hw_app_text', 'hw_app_exit', 'hw_app_bss', 'hw_app_fault') if name.startswith('apps/') else ()
        require(all(x.startswith('llvm.') or x in allowed or (name == 'user' and x.startswith('hw_user_')) for x in externals), name+' IR imports kernel hardware capability')
require(Path('build/esp/EFI/BOOT/BOOTX64.EFI').stat().st_size < 128*1024, 'firmware shim unexpectedly exceeds 128 KiB')
require(not list(root.rglob('node_modules')), 'vendored node_modules found')
require(not list(root.rglob('*.a')) and not list(root.rglob('*.so')), 'vendored library found')

# A minimal authentic-wrapper shape proves rejecting forbidden reachable dependencies.
with tempfile.TemporaryDirectory(prefix='bloodos-audit-') as temp:
    folder = Path(temp)
    for dependency, definition in [('puts', 'declare i8 @puts()'),
            ('__blood_bad', 'define i8 @__blood_bad() {\n ret i8 0\n}'),
            ('blood$std.bad', 'define i8 @blood$std.bad() {\n ret i8 0\n}')]:
        (folder/'test.ll').write_text('define i8 @kernel_main() {\n %r = call fastcc i8 @body()\n ret i8 %r\n}\ndefine fastcc i8 @body() {\n %x = call i8 @'+dependency+'()\n ret i8 %x\n}\n'+definition+'\n')
        result = subprocess.run([sys.executable, 'toolchain/freestanding.py', temp, str(folder/'out.ll'), '--exports', 'kernel_main'], capture_output=True, text=True)
        require(result.returncode != 0 and ('forbidden' in result.stderr or 'forbidden' in result.stdout), 'adapter accepted '+dependency)
print('AUDIT PASS: kernel, shell and '+str(len(app_names))+' independent apps; static ELF, runtime exclusion, user FFI and adapter rejection checks')

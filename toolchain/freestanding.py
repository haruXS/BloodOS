#!/usr/bin/env python3
"""Project-owned, fail-closed adapter for Blood 0.0.26 bootstrap LLVM IR.
Keep compiler-generated kernel bodies; do not link Blood's hosted runtime.
The public C wrapper becomes a direct call to the compiler's fastcc body.
"""
import argparse, pathlib, re
p=argparse.ArgumentParser(); p.add_argument('input'); p.add_argument('output'); p.add_argument('--exports', nargs='+', default=['kernel_main','ap_main']); a=p.parse_args()
sym=re.compile(r'@([A-Za-z0-9_.$-]+)')
defs={}; decl={}; glob={}; types={}; attrs={}; meta={}
for file in sorted(pathlib.Path(a.input).glob('*.ll')):
 lines=file.read_text().splitlines(); i=0
 while i<len(lines):
  line=lines[i]; i+=1
  if line.startswith('define '):
   body=[line]
   while i<len(lines):
    body.append(lines[i]); i+=1
    if body[-1]=='}': break
   name=sym.search(line).group(1); text='\n'.join(body)
   if name not in defs or 'available_externally' not in line: defs[name]=text
  elif line.startswith('declare '): decl[sym.search(line).group(1)]=line
  elif line.startswith('@'):
   name=sym.search(line).group(1)
   if name not in glob or 'external ' not in line: glob[name]=line
  elif line.startswith('%') and ' = type ' in line: types[line.split(' = ')[0]]=line
  elif line.startswith('attributes '): attrs[line.split(' = ')[0]]=line
  elif line.startswith('!'): meta[line.split(' = ')[0]]=line
roots=[]; wrappers=[]
for export in a.exports:
 if export not in defs: raise SystemExit('missing C export '+export)
 wrapper=defs[export]
 call=re.search(r'(%r = )?call fastcc (.+?) @([^ (]+)\((.*?)\)',wrapper)
 if not call: raise SystemExit('ABI changed: no single fastcc export body '+export)
 ret,impl,args=call.group(2,3,4)
 # Export bridges deliberately accept integer arguments and unit/u64 results.
 header=wrapper.splitlines()[0]
 params=re.search(r'@'+re.escape(export)+r'\((.*?)\)',header).group(1)
 if not re.fullmatch(r'(?:i64 %(?:arg_\d+|p\d+)(?:, )?)*',params):
  raise SystemExit('unsupported export parameters: '+header)
 if ret not in ('i8', 'i64'): raise SystemExit('export must return unit or u64: '+export)
 roots.append(impl)
 result = 'void' if ret == 'i8' else ret
 wrappers.append('define '+result+' @'+export+'('+params+') nounwind {\nentry:\n  %value = call fastcc '+ret+' @'+impl+'('+args+')\n  ret '+('void' if ret == 'i8' else ret+' %value')+'\n}')
keep=set(); todo=roots[:]; extern=set()
while todo:
 name=todo.pop()
 if name in keep: continue
 keep.add(name)
 if name in defs:
  if name.startswith('__blood_') or name.startswith('blood$std.'):
   raise SystemExit('host/runtime dependency forbidden: '+name+'; use a hardware FFI primitive')
  todo.extend(sym.findall(defs[name]))
 elif name in glob:
  if 'external ' in glob[name]: raise SystemExit('undefined global forbidden: '+name)
  todo.extend(sym.findall(glob[name]))
 elif name in decl:
  if not (name.startswith('hw_') or name.startswith('llvm.')): raise SystemExit('unknown external forbidden: '+name)
  extern.add(name)
 else: raise SystemExit('missing definition: '+name)
text=['source_filename = "BloodOS"','target triple = "x86_64-unknown-none-elf"']
text.extend(types.values())
for name in sorted(keep):
 if name in glob: text.append(glob[name])
for name in sorted(extern): text.append(decl[name])
for name in sorted(keep):
 if name in defs:
  body=defs[name].replace('available_externally ','').replace('internal ','hidden ')
  body=re.sub(r' !prof ![0-9]+','',body)
  # Disable stack probing and red-zone usage for interrupts and early boot.
  text.append(body)
text.extend(wrappers)
text.append('attributes #0 = { nounwind noredzone "target-cpu"="x86-64" "frame-pointer"="all" }')
text.append('attributes #1 = { cold noreturn nounwind noredzone }')
# Remaining metadata is limited to branch weights.
text.extend(meta.values())
pathlib.Path(a.output).write_text('\n'.join(text)+'\n')
print('freestanding: '+str(len([x for x in keep if x in defs]))+' compiler-generated functions; externals '+', '.join(sorted(extern)))

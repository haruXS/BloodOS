#!/usr/bin/env python3
"""Execute the driver's actual pure capability policy in Blood's VM. No hardware."""
import os, pathlib, subprocess, tempfile
root=pathlib.Path(__file__).resolve().parent.parent
source=(root/'kernel/xhci.blood').read_text()
policy=source.split('// BEGIN pure capability policy')[1].split('\n',1)[1].split('// END pure capability policy.')[0]
with tempfile.TemporaryDirectory(prefix='blood-xhci-caps-') as temp:
    p=pathlib.Path(temp)
    (p/'package.blood').write_text('Package { name: "xhcicaps", entry: "xhcicaps.main" }\n')
    (p/'main.blood').write_text(policy+'\nfn main() {}\n')
    (p/'main_tests.blood').write_text('''test "controller matching is opt in and class qualified" {
 assert xmatch(0x000d1b36,0x0c0330,false)
 assert !xmatch(0x7a608086,0x0c0330,false)
 assert xmatch(0x7a608086,0x0c0330,true)
 assert xmatch(0x7ae08086,0x0c0330,true)
 assert !xmatch(0x12348086,0x0c0330,true)
 assert !xmatch(0x7a608086,0x010601,true)
}
test "scratchpad split field and arena limit" {
 assert xpads(0)==0
 assert xpads(1u64<<27)==1
 assert xpads(1u64<<21)==32
 assert xpads((31u64<<27)|(31u64<<21))==1023
 assert xcaps(0x01000040,0x10000008,1u64<<21,0x2000,0x1000)
 assert !xcaps(0x01000040,0x10000008,(1u64<<21)|(1u64<<27),0x2000,0x1000)
}
test "unsupported capabilities fail closed" {
 assert xcaps(0x01200040,0x10000008,0,0x2000,0x1000)
 assert !xcaps(0x01300040,0x10000008,0,0x2000,0x1000)
 assert !xcaps(0x01000010,0x10000008,0,0x2000,0x1000)
 assert !xcaps(0x01000040,8,0,0x2000,0x1000)
 assert !xcaps(0x01000040,0x10000001,0,0x2000,0x1000)
 assert !xcaps(0x01000040,0x10000008,0,0x10000,0x1000)
 assert !xcaps(0x01000040,0x10000008,0,0x2000,0xffff)
}
''')
    blood=pathlib.Path(os.environ.get('BLOOD_TOOLCHAIN','/tmp/blood-toolchain'))/'blood'
    subprocess.run([str(blood),'test','--engine','vm'],cwd=p,check=True)

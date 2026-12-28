from pathlib import Path
import struct
blob=bytearray()
for source in sorted(Path("userspace/apps").glob("*/main.blood")):
 name=source.parent.name.encode("ascii")
 assert 0<len(name)<32
 data=(Path("build/apps")/(source.parent.name+".elf")).read_bytes()
 blob+=name.ljust(32,b"\0")+struct.pack("<Q",len(data))+data
Path("build/apps.bin").write_bytes(blob)

#!/usr/bin/env python3
"""Validate a dedicated image before firmware can write; keep the checked inode open."""
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
import uuid
import zlib


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate(fd):
    size = os.fstat(fd).st_size
    require(size >= 16384 * 512 and size % 512 == 0, 'invalid disk size')
    sectors = size // 512
    read = lambda offset, count: os.pread(fd, count, offset)
    mbr = read(0, 512)
    require(mbr[510:] == b'\x55\xaa' and mbr[450] == 0xee and struct.unpack_from('<II', mbr, 454) == (1, sectors - 1), 'missing protective MBR')
    tables = []
    ids = []
    for current, backup, table in ((1, sectors-1, 2), (sectors-1, 1, sectors-33)):
        header = bytearray(read(current*512, 512))
        require(len(header) == 512, 'short GPT header')
        fields = struct.unpack_from('<8sIIIIQQQQ16sQIII', header)
        signature, revision, length, crc, reserved, at, other, first, last, disk_id, entries, count, stride, table_crc = fields
        require((signature, revision, length, reserved, at, other, first, last, entries, count, stride) == (b'EFI PART', 65536, 92, 0, current, backup, 34, sectors-34, table, 128, 128), 'invalid GPT geometry')
        struct.pack_into('<I', header, 16, 0)
        require(zlib.crc32(header[:92]) == crc, 'invalid GPT header checksum')
        data = read(table*512, 16384)
        require(len(data) == 16384 and zlib.crc32(data) == table_crc, 'invalid GPT table checksum')
        tables.append(data); ids.append(disk_id)
    require(tables[0] == tables[1] and ids[0] == ids[1], 'GPT copies disagree')
    table = tables[0]
    require(table[:16] == uuid.UUID('424c4f44-4653-4f53-8000-424c4f4f4401').bytes_le and not any(table[128:]), 'not a dedicated BloodFS disk')
    start, end = struct.unpack_from('<QQ', table, 32)
    require(start >= 2048 and end < sectors-33 and end >= start and end-start+1 >= 7712, 'invalid BloodFS partition')
    require(any(read((start+bank*16)*512, 16) == struct.pack('<QQ', 0x315346444f4f4c42, 1) for bank in (0, 1)), 'missing BloodFS signature')


def main():
    test_only = sys.argv[1] == '--test-only-invalid-gpt'
    offset = 2 if test_only else 1
    path = Path(sys.argv[offset])
    require(path.absolute() == path.resolve(strict=True), 'symlink paths are not allowed')
    require(stat.S_ISREG(path.lstat().st_mode), 'DATA_IMAGE must be a regular file')
    fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK)
    info = os.fstat(fd)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'DATA_IMAGE must be a regular file with one link')
    if test_only:
        # Corruption tests alone may bypass GPT checks, within a private temporary directory.
        parent = path.absolute().parent
        parent_info = parent.stat()
        require(parent.parent == Path(tempfile.gettempdir()).resolve() and parent.name.startswith('bloodos-recovery-') and parent_info.st_uid == os.getuid() and stat.S_IMODE(parent_info.st_mode) == 0o700 and not parent.is_symlink(), 'test bypass requires a private recovery temporary directory')
        require(info.st_uid == os.getuid() and info.st_size == 64*1024*1024, 'invalid recovery test image')
    else:
        validate(fd)
    os.set_inheritable(fd, True)
    command = sys.argv[offset+1:]
    original = 'file='+str(path)+',format=raw,if=none,id=blooddata'
    command = ['file=/proc/self/fd/'+str(fd)+',format=raw,if=none,id=blooddata' if arg == original else arg for arg in command]
    require(any('/proc/self/fd/'+str(fd) in arg for arg in command), 'missing data drive argument')
    os.execvp(command[0], command)

if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit('DATA_IMAGE refused: '+str(error))

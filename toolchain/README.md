# Blood compiler boundary

BloodOS pins the authentic anomalyco/blood release **0.0.25**. `bootstrap.sh`
downloads its Linux x86-64 compiler into `/tmp/blood-toolchain` and verifies the
archive against SHA-256 `0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84`.
The compiler is a host build tool and is never included in the boot image.
Source reference: https://github.com/anomalyco/blood/tree/v0.0.25

Upstream supports Linux LLVM IR export, not a freestanding kernel target.
`build-kernel.sh` requests `--emit ir` with generic x86-64 CPU settings.
`freestanding.py`, written for this project, selects the transitive closure of
`kernel_main` and `ap_main`, replaces hosted C export wrappers with direct ABI
bridges to the compiler-generated fastcc bodies, and rejects unknown externals,
undefined globals, hosted runtime and standard-library implementations. Only
`hw_*` hardware primitives and LLVM intrinsics may remain external. Entry exports
must return unit or u64 and accept zero or more u64 parameters. A compiler ABI change
fails the build rather than silently guessing.

Clang 19 compiles the resulting IR with no red zone, no PIC, kernel code model,
and freestanding flags. LLD links solely the resulting project-generated object
and project hardware assembly with `-nostdlib`; no Blood runtime or libc is linked.
Text crosses the FFI as `[u8]` (pointer, length), avoiding hosted string conversion.
Inspect `build/kernel.ll` and `nm -u build/kernel.elf` to audit the boundary.

Prerequisites: x86-64 Linux, Python 3, curl, CA certificates, sha256sum, tar, Clang/LLD 19. The supported extracted-package host is Debian 13 (trixie); see [setup instructions](../scripts/README.md). The default tools
are extracted at `/tmp/blood-tools/root`; override `TOOLS` for another extraction
root, `CLANG` for a compiler, and `BLOOD_TOOLCHAIN` for an installed pinned release.
The upstream compiler binary requires an x86-64 Haswell/Zen-or-newer host; the
produced kernel uses generic x86-64 instructions.


The `userspace/` package is separately compiled through the same adapter and linked
at virtual `0x40000000`. Its `int 0x80` bridge exposes bounded serial write,
nonblocking serial read, and numbered system-information/benchmark services.
The Blood userspace shell parses and edits commands; it cannot import kernel
hardware primitives. `build/user.bin` is embedded as data, copied into separately
allocated user pages at boot, and entered with CPL 3. The code window is read-only;
data and stack pages are writable and non-executable. Other mappings are supervisor
only. `scripts/test-user.py` checks the real privilege transition, syscall pointer
bounds, supervisor reads, code writes, and forbidden port I/O in QEMU.

Independent packages in `userspace/apps/*` pass through the same adapter, are
linked as static ELF64 executables and packed in `build/apps.bin`. The kernel
loads supported PT_LOAD segments into per-process user pages; `apps` and
`run hello` exercise this path. `make audit` checks every app's ELF and IR as
well as the kernel and shell. No host libraries are linked into these apps.

Processes use separate CR3/page allocations with a restricted fixed user window.
RAMFS remains volatile, the executable archive is built in, and there are no
credentials, general disk loader, POSIX environment or complete VM reclamation.
Pointer validation and fault recovery are limited to this experimental design;
it is not a hardened boundary suitable for untrusted third-party programs.

# Blood compiler boundary

BloodOS pins the authentic anomalyco/blood release **0.0.26**. `bootstrap.sh`
downloads its Linux x86-64 compiler into `/tmp/blood-toolchain` and verifies the
archive against SHA-256 `48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6`.
The extracted compiler SHA-256 is `f6f1c44da629d35f7fc79dfb3fe16bbc4ed8aaeaba0877659229b579e2413f40`.
Bootstrap verifies this hash before accepting a cached compiler and after extraction,
before executing it. A mismatched cache is replaced from the verified archive.
The compiler is a host build tool and is never included in the boot image.
Source reference: https://github.com/anomalyco/blood/tree/v0.0.26

The upstream [v0.0.26 release](https://github.com/anomalyco/blood/releases/tag/v0.0.26)
is an early pre-alpha with no backward-compatibility guarantee before 1.0.
Its MIT license and exact attribution are retained in
[Blood-v0.0.26-MIT.txt](../licenses/Blood-v0.0.26-MIT.txt); see
[third-party notices](../THIRD_PARTY_NOTICES.md) for the distribution boundary.

## Upgrading from 0.0.25

Rerun `./toolchain/bootstrap.sh` to replace the cached compiler with the pinned
0.0.26 binary, including when `BLOOD_TOOLCHAIN` selects a custom directory. Rebuild
all kernel, shell and application outputs and run `make audit` and the relevant
QEMU regressions before relying on the new artifacts. The pin identifies the
supported build input; it does not establish compatibility for other Blood
versions or previously built artifacts.

Upstream's release notes link the migration guide and API diff. In particular,
`{ CONST }` in struct/variant patterns now always binds a local; write
`{ CONST: CONST }` to match a constant or unit variant. Package dependency rules,
C extern validation and compiler cache/ABI versions also changed. Review source
semantics as well as compilation: successful IR export alone cannot detect a
silent pattern change. Upstream's package-update/rewrite instructions are for
Blood package migrations; they do not replace BloodOS's pinned bootstrap or its
freestanding audit.

## Freestanding boundary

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

BloodOS standalone application ABI

Add a Blood package in userspace/apps/NAME with main.blood and package.blood.
Export app_main. `make all` discovers the package and links its own ELF64 executable;
no kernel source modification is required. `apps` lists the embedded archive and
`run NAME` starts a process and waits for its exit. hello checks BSS initialization;
counter prints from a second independent executable; fault demonstrates isolation.

The from-scratch loader accepts little-endian x86-64 ET_EXEC with bounded ELF and
program headers, PT_LOAD segments within 0x40000000..0x40020000, and an executable
entry. It rejects writable executable segments, page overlaps, unsupported dynamic
loading, truncated file data, overflow, malformed alignment and invalid entry points.
Segment memory beyond file data is zeroed. Each process owns a CR3, private physical
pages, and a writable NX stack at 0x4002f000 with a guard page below it.

int 0x80 uses rax for syscall number, rdi/rsi for arguments and rax for return.
Application capabilities permit only write (1: pointer,length, at most 4096 bytes)
and exit (9: status). Pointer pages must be user-readable. All other services return
-1 to applications, including administrative commands, filesystem, spawning and
benchmark paths. The trusted shell has additional services: apps (11), spawn by
name (12: pointer,length), and wait (8: pid, returns -2 while running).
Wait reaps process state and frees all process mappings and page tables.

Only Blood app logic and small original assembly ABI stubs are linked; no libc or
third-party OS implementation is embedded. The shell boot image remains a separate
legacy initial task; named applications use the validated ELF path.

App build example: copy userspace/apps/hello to userspace/apps/myapp, edit its Blood
text and keep the bloodos_app.main package entry and exported app_main. Run `make
all`, then `make run` and enter `run myapp`. Shared userspace/app-start.S provides
hw_app_text (write) and hw_app_exit wrappers. The linker script userspace/app.ld
separates executable code from writable data; its PHDRS remain subject to loader
validation. App names use ASCII and are limited to 31 bytes.

Intel xHCI hardware support is experimental and disabled by default. Build with
`BLOOD_XHCI_INTEL=1 make all` to opt in; the Makefile flag stamp rebuilds kernel
objects when switching the flag. QEMU xHCI remains the default supported path.

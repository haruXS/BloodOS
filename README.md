# BloodOS

[日本語](README.ja.md)

![BloodOS boot and shell in QEMU](docs/images/bloodos.png)

An experimental x86-64 UEFI operating system with a kernel and user shell written in **[Blood 0.0.25](https://github.com/anomalyco/blood)**. Version **0.5** adds a dedicated NVMe data disk, persistent BloodFS, and execution of supported ELF applications from disk.

BloodOS uses its own C UEFI loader and assembly hardware boundaries. It does not link an existing OS kernel, libc, or Blood’s host runtime. The official Blood compiler runs on the build host; a freestanding adapter checks the reachable LLVM IR and rejects host dependencies.

## Build and boot

Use an x86-64 Debian 13 (trixie) Linux host with Python 3, GNU make, curl, tar, sha256sum, apt-get, and dpkg-deb. The official Blood binary requires a Haswell / Zen-class or newer CPU. Initial setup needs network access and disk space; screen tests also need Pillow.

From the repository root:

```sh
./scripts/setup-tools.sh
make
make run
```

Tools are extracted into `/tmp/blood-tools/root`, rather than installed system-wide. The Blood compiler is downloaded into `/tmp/blood-toolchain` and checked against a pinned SHA-256. See [advanced setup](docs/history-and-advanced.ja.md) for cache overrides and additional configurations.

The default QEMU session uses software emulation, 256 MiB RAM, and no network. Type at `blood>` using the serial terminal or compatible keyboard input. Press Ctrl-C in the terminal to exit QEMU; `halt` stops the guest only.

```text
help
cpuinfo
meminfo
apps
run hello
userbench
smpbench
```

## Try persistent storage

Create a new dedicated data image after building. The image creator refuses to overwrite an existing file.

```sh
python3 scripts/make-data.py build/my-data.img
DATA_IMAGE="$PWD/build/my-data.img" ./scripts/run-qemu.sh
```

```text
ls /
cat /readme
mkdir /notes
write /notes/hello persistent text
cat /notes/hello
run /bin/hello
```

Changes to this data image survive reboot. `make clean` deletes `build/`, including this example data image; keep valuable images outside `build/` and maintain backups. Without `DATA_IMAGE`, no persistent disk is attached. Absolute paths select BloodFS; `cat note` and `write note ...` use the volatile RAMFS. `run hello` selects a bundled app, while `run /bin/hello` selects a disk app.

## Check the build

```sh
make audit
make test
make test-user
make test-storage
python3 scripts/test-storage-recovery.py
```

These cover dependency and IR auditing, UEFI boot, user protection checks, persistence, and recovery using temporary disks. Logs are written under `build/logs/`. Additional tests cover SMP, process isolation, ELF loading, USB HID, cursor rendering, APIC modes, and high memory; see the [test and release history](docs/history-and-advanced.ja.md). Audit and emulator tests are not a proof of security or real-hardware compatibility.

## Scope and limits

BloodOS includes ACPI CPU discovery, AP startup and parallel jobs, physical page allocation, separate user address spaces, timer-driven user context switching, and `int 0x80` system calls. Supported static ELF apps run in limited process slots. The GOP text display and relative mouse cursor are not a desktop environment.

BloodFS supports up to 60 entries, 32 KiB files, and 95-byte ASCII absolute paths. It uses checksums and two metadata generations; recovery may discard the latest change. Checksums detect corruption, not tampering. There are no credentials, permissions, general POSIX environment, network stack, or arbitrary Linux ELF support. The isolation boundary is experimental and unsuitable for untrusted third-party programs.

NVMe and USB support are limited and tested in QEMU. Real hardware, power-loss durability, and general controller compatibility remain unverified. The default xHCI driver targets QEMU; optional Intel support is experimental. Boot images and data images are separate. Writing a boot image to USB erases the target disk; review the [USB guidance](docs/history-and-advanced.ja.md) first. Project image scripts do not write host block devices.

## Documentation

- [UEFI loader](boot/README.md)
- [Freestanding Blood toolchain](toolchain/README.md)
- [Scripts](scripts/README.md) and [BloodFS format and recovery](scripts/BLOODFS.md)
- [xHCI support and restrictions](kernel/XHCI.md)
- [Advanced configurations and v0.2–v0.5 verification history (Japanese)](docs/history-and-advanced.ja.md)

Build inputs include a hash-pinned Blood compiler and major-version-pinned LLVM; Debian downloads are not snapshot-pinned, so future byte-identical builds are not guaranteed. QEMU benchmark results describe emulation, not hardware performance.

## Licensing

BloodOS is licensed under the [MIT License](LICENSE), copyright © 2026 BloodOS contributors. See [CONTRIBUTING.md](CONTRIBUTING.md) to contribute. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for Blood and third-party notices.

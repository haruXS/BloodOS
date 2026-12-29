# BloodOS

BloodOS v0.5 is an experimental OS for x86-64 UEFI that builds its own kernel and user shell. It does not link to existing OS kernels, libc, or Blood’s host runtime. The UEFI loader is written in the project’s custom C language, and the boundaries between the CPU, interrupts, and I/O are implemented in custom assembly. This does not mean that “all code is written in Blood.”

The Blood compiler itself is a host-side build tool that utilizes the official release. It extracts functions accessible from the LLVM IR output by the official compiler, and a custom [freestanding adapter](../toolchain/freestanding.py) removes host dependencies. The compiler, LLVM, QEMU, and OVMF are not included in the OS image. For details on the boundaries, refer to [toolchain/README.md](../toolchain/README.md) and [boot/README.md](../boot/README.md).

## Building and Running

Requires Linux x86-64 (Debian-based), Python 3 (Pillow for screen verification), GNU make, curl, tar, sha256sum, apt-get, and dpkg-deb. Running the official Blood binaries requires a host CPU equivalent to Haswell / Zen or later. A network connection and free disk space for host tools are required for the initial setup.

```sh
./scripts/setup-tools.sh
make
make run
```

The tools are not installed on the host but are extracted to `/tmp/blood-tools/root`. The Blood compiler is downloaded to `/tmp/blood-toolchain` during the build process, and its fixed SHA-256 checksum is verified. If you wish to use a different location, set `BLOOD_TOOL_CACHE` (download location), `TOOLS` (make tool root), `BLOOD_TOOLS` (run root), and `BLOOD_TOOLCHAIN`. If `/tmp` is deleted, please rerun the process starting from the download step.

```sh
CPUS=8 ./scripts/run-qemu.sh
make clean
make
```

A standalone FAT ESP image for distribution can be generated using `./scripts/make-image.sh`. To boot an existing image, use `ESP_IMAGE=/absolute/path/BloodOS-esp.img ./scripts/run-qemu.sh`. The image is copied temporarily each time the system boots.

QEMU runs with `q35`, `-cpu max`, 256 MiB, no network, and software emulation. Output is displayed on the GOP screen and the serial console; enter `blood>` via serial input from the terminal or a PS/2-compatible keyboard. A temporary FAT image and OVMF variable area are created for each execution. To exit, press Ctrl-C in the terminal. `halt` is a command that displays the guest’s halted state; it does not terminate the QEMU process itself.

## Verification

```sh
make audit
make test
make test-user
./scripts/test-boot.sh 1 2 4 8 16 32
```

`audit` checks for unresolved ELF symbols, dynamic library dependencies, host runtime names, hardware boundaries in user IR, and adapter rejection behavior. This is not a complete safety proof of the code. `test` verifies actual UEFI boot, ACPI CPU count, AP boot, shell commands, and shutdown messages. `test-user` verifies the CPL3 shell, system call argument boundaries, and protection exceptions for kernel read, code write, and port I/O. Logs are stored in `build/logs/`. TCG execution on multi-CPU systems is slow; you can adjust the timeout for each configuration using `BOOT_TIMEOUT`.

## Current Scope and Limitations

We have implemented UEFI ExitBootServices, custom page tables, physical page management derived from the UEFI memory map, CPU detection via ACPI MADT, AP startup via INIT/SIPI, parallel integer jobs to the AP, a serial shell, and system calls via CPL3 and `int 0x80`. We have implemented user context switching via the BSP’s LAPIC timer, as well as per-process CR3 and user pages. You can check the status using `help`, `cpuinfo`, `meminfo`, `smpbench`, `ticks`, and `ps`.

The RAMFS holds a single fixed `note` file (maximum 4096 bytes), which can be manipulated using `ls`, `cat`, and `write`. Its contents are lost upon reboot. Version 0.5 supports BloodFS on a dedicated NVMe data disk and limited ELF execution from that disk. It does not support generic disk formats, networking, credentials, or full virtual memory reclamation. The AP executes fixed user jobs and kernel jobs. It does not perform timer-based preemption during system calls. Pointer checking is based on the assumption of fixed mappings and does not constitute a complete boundary for safely executing untrusted third-party programs. Support for physical devices and various firmware versions has not been verified.

v0.2 supports detection of xAPIC, x2APIC, and MADT types 0 and 9. High-memory support covers physical addresses under 512 GiB, but this does not guarantee compatibility with actual hardware or operation at maximum capacity. Please refer to the following for detailed verification results.

While you can perform a clean build from the source and instructions, the sources for Debian tools are not fixed to specific snapshots. Blood’s artifacts are hash-fixed, and LLVM is fixed to major versions. This does not guarantee that future builds will be identical byte-for-byte. QEMU benchmark values are observations taken within the emulator and do not reflect actual hardware performance.

## v0.2 USB and Hardware Verification

`make usb-image` creates a 128 MiB GPT disk image in `build/BloodOS-usb.img`. It includes a FAT32 ESP for UEFI and the standard path `EFI/BOOT/BOOTX64.EFI`. `make test-usb` verifies the CRC of the GPT primary and secondary headers and tables, and actually boots as QEMU xHCI USB storage.

Please verify the SHA256SUMS of the distributed files using `sha256sum -c SHA256SUMS`. If you are writing to a USB drive, verify the model number, capacity, and serial number of the target USB drive, as well as its mount status, and back up any necessary data. Writing the disk image will erase all existing data on the target disk. The build and verification scripts for this project do not write to the host’s block devices. First, verify the image using QEMU; then, write it to the entire USB drive (which you have already verified using a disk image writing tool), and compare the data after writing.

On physical hardware, x86-64 UEFI and GOP are required. There is no signed Secure Boot chain. The USB drive is a boot medium from which firmware is loaded; this does not imply that the kernel includes generic USB/xHCI storage drivers. Although xHCI USB boot-protocol HID keyboards and mice are implemented—with GOP display and PS/2-compatible input—operation is not guaranteed for arbitrary hubs, models, or controllers. Booting on actual hardware has not been verified.

Additional verification includes `make test-apic` (28 CPUs each for xAPIC and x2APIC), `make test-memory` (reading, writing, and freeing real pages exceeding 4 GiB at 8/16 GiB), `make test-pci` (PCI enumeration), and `CPUS=28 make test-screen` (GOP and screen input). GOP output, CPUID information, and PCI configuration space enumeration have been added; however, the detection of PCI devices does not imply that drivers for each device have been implemented.

High-memory management handles up to 1,024 UEFI conventional-memory ranges. Since the first 2 MiB of the legacy area is used for UC mapping, frequent access to low-memory addresses may affect performance.

## Results of Testing the v0.2 Release

A clean build—where only the source code was copied to an empty separate directory—and `make audit` were successful. In the same build, tests for xAPIC and x2APIC (28 CPUs each), GPT CRC and xHCI USB boot, PCI inventory, high-memory read/write and deallocation of 8/16 GiB, and 28-CPU GOP input tests (with serial and fully disabled) were successful. Separately, regression tests on the final source code for 1, 2, 4, 8, 16, 28, and 32 CPUs, as well as CPL3 protected exception recovery, were also successful.

## v0.3 New Features and Verification

`make test-process` verifies process isolation and failure recovery; `python3 scripts/test-userjobs.py 28` iterates through CPL3 parallel jobs and kernel SMP jobs; and `make test-xhci` verifies actual USB HID keyboard and mouse input from QMP. `userbench` executes fixed user jobs. Processes are limited to embedded images and fixed slots; this is not a fully secure boundary for general-purpose POSIX environments or untrusted code.

Example of testing USB input on the screen (no need to inject characters from the terminal):

```sh
SERIAL_BACKEND=none ./scripts/run-qemu.sh -display gtk -device qemu-xhci,id=xhci -device usb-kbd,bus=xhci.0 -device usb-mouse,bus=xhci.0
```

Select the QEMU screen and type `help`. Moving the mouse and typing `mouse` will display the number of reports and movement statistics following `MOUSE`. This is an observation of HID input; it is not an implementation of a desktop GUI or click operations. The host QEMU requires a GTK display backend.

The default xHCI driver supports only PCI `1b36:000d` (QEMU xHCI) and handles up to two directly connected boot-HID devices. USB hubs, composite devices, storage, hot-plug devices, and other xHCI devices are not supported by default. For details, see [kernel/XHCI.md](../kernel/XHCI.md).

## v0.3 Distribution Verification Results

A clean build and audit were successful using only the source code from a separate directory, and the SHA-256 values for kernel.elf and user.elf matched those of the build from the final working tree. Process isolation, iteration and recovery from failures/timeouts for 28-CPU CPL3 jobs, USB keyboard and mouse, GPT CRC and actual xHCI USB boot, user-protected exceptions, and high-memory regression tests were successful. In separate tests of the final source code, iterations with 16 GiB and up to 32 CPUs, as well as 10 iterations with 32 CPUs in both APIC modes, were also successful.

## v0.4 Standalone ELF Apps, Cursor, and Experimental Intel xHCI

Compile the standalone Blood packages in `userspace/apps/` individually and include them in the embedded archive as static ELF64 files. You can list them with `apps` and run them with `run hello`, `run counter`, or `run fault`. The kernel’s ELF loader places the corresponding PT_LOAD into process-specific pages and returns to the shell after execution. `fault` is an intentional page fault intended to test fault recovery. Adding applications does not require modifying the kernel source. Format, size, and placement are restricted; arbitrary Linux ELF files or programs on disk cannot be executed.

The relative mouse cursor on the GOP saves and restores the background and clips at the screen edges. We have verified USB keyboard input, character drawing, and background restoration during scrolling. This is not a windowing system, and there is no functionality to control apps via clicks.

The default build and `BloodOS-v0.4-usb.img` enable only QEMU xHCI. The separately distributed `BloodOS-v0.4-intel-experimental.img` is generated with the following options and additionally allows Intel PCI IDs `8086:7a60` and `8086:7ae0`.

```sh
BLOOD_XHCI_INTEL=1 make
BLOOD_XHCI_INTEL=1 make test-usb
make                    # Revert to the default QEMU-only configuration
make usb-image
```

The Intel option has not been tested on actual hardware. It searches only Bus 0 and assumes firmware-based BAR assignments. It checks for ownership transfer, support capabilities, a limited number of wait attempts, and dedicated DMA regions; however, it does not guarantee firmware, DMA, or input compatibility on actual hardware. Please ensure you have a serial console or PS/2-compatible input available in case of failure on actual hardware. USB hubs, storage devices, and hot-plugging are not supported. The precautions for writing USB images are the same as those listed above.

```sh
make audit              # Audit ELF/IR files and dependencies for the kernel, shell, and all standalone applications
make test-elf           # hello/counter/fault, re-execution, rejection of invalid formats, and recovery
make test-cursor        # Serial disabled; real USB HID; screen edges, background, and scrolling
make test-xhci-caps     # Perform pure capability testing of real drivers using Blood VM
make test-xhci
make test-usb           # GPT CRC and actual UEFI USB boot
```

The corrupted `test-elf` application is placed only temporarily on the ESP and does not modify the production image. `test-cursor` uses Python Pillow to perform pixel-by-pixel comparisons of screenshots using real HID input via QMP. `test-xhci-caps` is a policy test that does not touch MMIO and is not a substitute for testing on actual Intel hardware. Execution logs are included in the distributed `tests.zip` file.

## Verification of the v0.4 Release

A clean build was performed from a separate source-only directory, and the ELFs for the kernel, shell, and three standalone applications matched the default build byte-for-byte. The audit confirmed that all ELFs and IR files are free of unresolved references, dynamic dependencies, host runtimes, and unauthorized FFI. For both the default and Intel-option GPT images, we verified primary and secondary CRCs as well as UEFI/CPL3 boot via QEMU xHCI USB. Verification of the Intel image was also performed on QEMU and not on actual Intel hardware.

Boots with 1 / 2 / 4 / 8 / 16 / 28 / 32 CPUs, CPL3 protection exceptions, process isolation, valid and corrupted ELFs, USB HID, capability checks, PCI enumeration, 8 / 16 GiB high memory, and xAPIC / x2APIC with 28 CPUs each were successful. The cursor pixel comparison with serial communication disabled succeeded twice—once under a single-CPU load and once under an 8-CPU parallel load—after adding input synchronization to wait for the guest state and vCPU suspension during screen capture (I have also saved the log of the initial failure before the synchronization fix). In the 28-CPU USB input demo, we ran “hello,” “counter,” and “fault” three times, followed by “userbench” and “smpbench.” The number of allocated pages remained constant after the applications were executed. We confirmed that user jobs secure and retain a fixed mapping upon the first startup on each CPU, and that this mapping does not increase in subsequent iterations.

The distributed `BloodOS-v0.4-SHA256SUMS` file refers to the v0.4 filename. Please run `sha256sum -c BloodOS-v0.4-SHA256SUMS` in the same directory. The logs in the `tests.zip` file are based on observations made on an emulator and do not constitute proof of compatibility with physical devices or complete security.


## v0.5 NVMe and Persistent BloodFS

Use a dedicated 64 MiB GPT data image separate from the boot USB/ESP. The distributed `BloodOS-v0.5-data.img` initially contains `/bin/hello` (a standalone ELF) and `/readme`. If you want to preserve the initial state, make a copy and specify that copy. Changes made to the specified data image will persist even after a reboot.

```sh
cp build/data.img build/my-bloodos-data.img
DATA_IMAGE=build/my-bloodos-data.img ./scripts/run-qemu.sh
```

To create a new one yourself, run `python3 scripts/make-data.py build/my-data.img` after the build. Existing files will not be overwritten. The image generation and boot scripts do not target the host’s block devices. `DATA_IMAGE` is restricted to regular files with a link count of 1; the CRC, layout, and consistency of both GPTs, as well as the dedicated partition and BloodFS signature, are verified before the firmware boots. It connects to QEMU NVMe using verified file descriptors to prevent connecting to a different disk via path substitution. If `DATA_IMAGE` is omitted during boot, a persistent disk will not be connected.

```text
ls /
cat /readme
mkdir /notes
write /notes/hello persistent text
cat /notes/hello
run /bin/hello
rm /notes/hello
rm /notes
```

Absolute paths select BloodFS. The traditional `ls`, `cat note`, and `write note ...` commands operate on volatile RAMFS. `run hello` executes an embedded ELF, while `run /bin/hello` executes an ELF located within BloodFS. BloodFS is limited to a maximum of 60 entries, 32 KiB per file, and 95-byte ASCII absolute paths. Non-empty directories cannot be deleted. It does not support permissions, user authentication, the general POSIX API, arbitrary Linux ELF files, or USB/SATA storage. The NVMe driver uses a limited polling implementation and has been verified on a dedicated QEMU data disk. Operation on physical NVMe devices, power-off resilience, and support for all controllers have not been verified.

Writes use a separate data slot and two generations of metadata, and are finalized after an NVMe flush. Upon mounting, the system verifies the GPT, metadata, and reference file checksums to select the most recent, fully valid generation. If the latest generation is corrupted, the system reverts to the previous valid generation, which may result in the loss of the most recent changes. Disks that fail verification are not automatically formatted. Checksums are used for corruption detection, not tamper protection. For details, see [scripts/BLOODFS.md](../scripts/BLOODFS.md).

```sh
make test-storage
python3 scripts/test-storage-recovery.py
CPUS=28 python3 scripts/test-userjobs.py 28
```

The persistence test uses only temporary disks to verify creation, overwriting, and deletion after a reboot, as well as directory paths and disk ELF files. The recovery test corrupts the latest metadata or data in the temporary copy to verify rollback to the previous generation, rejects writes with invalid GPT, and verifies that the entire disk remains unchanged. The distribution data image itself is not modified during testing.

The v0.5 `BloodOS-v0.5-usb.img` uses the default QEMU xHCI configuration, while `BloodOS-v0.5-intel-experimental.img` uses the same Intel experimental option as v0.4. Both are bootable media and do not contain any separately distributed data images. Limitations, such as the lack of verification on actual Intel hardware, remain the same as in v0.4. To verify the distribution, run `sha256sum -c BloodOS-v0.5-SHA256SUMS` in the same directory.


## Verification of the v0.5 Distribution

A clean build and audit were successfully performed from a separate source-only directory, and the ELF files for the kernel, shell, and three standalone applications matched the default build in the working tree. We verified persistence, overwriting, deletion, hierarchical paths, rejection of invalid paths, recovery from disk ELF and invalid ELF states, recovery from the latest generation of corruption, rejection of invalid GPT writes, 28 CPU user jobs, CPL3 protection exceptions, embedded ELF, and USB HID capability detection. Verification of initial data execution and writing was performed using a dedicated copy, and we confirmed that the SHA-256 of the distributed data remained unchanged. Records of the firmware repairing a single corrupted GPT are also stored in the `tests.zip` file. For this reason, the standard boot script verifies both GPTs before the firmware boots.

## v0.6 desktop

See [Desktop usage and limitations](desktop.md) for the window manager, BloodFS editor, hiragana input and the USB save-and-reopen regression test.

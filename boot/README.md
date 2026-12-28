# Firmware boundary

`uefi.c` is the only C in BloodOS. It defines the Microsoft x64 UEFI ABI directly, discovers the boot volume, reads `kernel.elf`, reserves its physical PT_LOAD span, copies and zeroes segments, obtains GOP and ACPI 2.0 pointers, reserves physical 0x8000–0x9fff for the AP trampoline and shell scratch, and obtains the final firmware memory map. It retries ExitBootServices on a stale map key and transfers to the ELF entry with the SysV ABI (`rdi = BootInfo*`). The kernel establishes its own stack and paging.

BootInfo contains little-endian fields at these offsets:

| Offset | Type | Field |
| --- | --- | --- |
| 0 | u64 | magic 0x424c4f4f444f5331 |
| 8 | u64 | framebuffer physical address |
| 16,20,24 | u32 | width, height, pixel stride |
| 28 | u32 | UEFI GOP pixel format |
| 32 | u64 | ACPI RSDP pointer |
| 40,48,56 | u64 | memory map pointer, byte size, descriptor stride |
| 64 | u64 | reserved AP trampoline physical base |

This is a trusted local boot image, not a secure boot chain or a general ELF interpreter. No GNU-EFI, EDK II code, bootloader framework or hosted C runtime is linked. OVMF is used solely as the emulator's firmware. Kernel scheduling, ACPI parsing, memory accounting, SMP and shell policy are in Blood. The small boot image parser currently remains at the firmware boundary; it does not authenticate the kernel.

v0.2 appends framebuffer byte size (`u64`, offset72) and red/green/blue/reserved masks (`u32`, offsets80/84/88/92). Only direct 32-bit RGB/BGR GOP modes are accepted; blit-only and bitmask modes are rejected or replaced with a direct mode. Serial polling is bounded for PCs without COM1. The PE includes a DIR64 relocation and verifies its relocated address before using firmware services. Low memory reservation now covers 0x8000–0xbfff for AP and paging scratch.

`make usb-image` creates `build/BloodOS-usb.img`, a 128MiB GPT disk containing one FAT32 EFI System Partition and `EFI/BOOT/BOOTX64.EFI`. It writes a regular workspace file only. Secure Boot must permit the unsigned locally built EFI image. Actual RTX GOP firmware and USB-controller behavior require physical-machine testing.

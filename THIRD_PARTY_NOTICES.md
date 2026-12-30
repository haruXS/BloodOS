# Third-party notices

This document records third-party tools used to build and test BloodOS. It does not grant a license to BloodOS itself or assert ownership of third-party software.

## Blood compiler 0.0.26

BloodOS uses [anomalyco/blood](https://github.com/anomalyco/blood), release [v0.0.26](https://github.com/anomalyco/blood/releases/tag/v0.0.26), as a host compiler. The upstream tag resolves to `5e39bf1df33b6f948a10ad29dc8060682bf0233d`.

The [LICENSE at the pinned tag](https://github.com/anomalyco/blood/blob/v0.0.26/LICENSE) is the **MIT License**, with the exact attribution **Copyright (c) 2026 Anomaly**. Its complete, unmodified text is retained in [licenses/Blood-v0.0.26-MIT.txt](licenses/Blood-v0.0.26-MIT.txt). This conclusion is specific to this upstream tag; it does not substitute a license from another Blood project or revision.

`toolchain/bootstrap.sh` downloads the official `blood-0.0.26-linux-x86_64.tar.gz` release asset and pins SHA-256 `48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6`. The compiler is downloaded outside the source tree. Its binary and its bundled dependencies are not copied into the BloodOS boot or USB image. Redistributing the compiler itself requires preserving its own accompanying third-party notices as well as the MIT notice; this repository does not purport to replace that distribution's notices.

## Scope of the generated image

The build uses Blood to generate LLVM IR from the project's Blood sources. `toolchain/freestanding.py` retains reachable project functions, rejects Blood hosted-runtime and standard-library implementations, and permits only project hardware entry points and LLVM intrinsics as external declarations. Kernel, shell and apps are linked without host libraries; the UEFI loader is built from `boot/uefi.c` with default libraries disabled. `scripts/audit.py` checks the generated ELF/IR boundary for unresolved and hosted-runtime symbols.

Inspection of the checked-in build inputs found no vendored Blood compiler, standard library, libc, external bootloader or firmware implementation. The build places the project UEFI loader and kernel (including the project shell and app archive) in the ESP. OVMF firmware is used by QEMU outside this image. This describes the current build inputs and checks, not a provenance guarantee for arbitrary future changes or externally supplied artifacts.

## Other host build and test tools

The scripts download Debian packages into an external tool cache. These tools and their libraries are build/test dependencies, not components copied into the BloodOS image:

| Tool | Upstream and license reference | Use |
| --- | --- | --- |
| Clang, LLVM and LLD 19 | [LLVM](https://llvm.org/), [Apache-2.0 with LLVM exception](https://llvm.org/docs/DeveloperPolicy.html#licensing) (individual components may have additional notices) | IR compilation, assembly, linking and ELF inspection |
| QEMU | [QEMU](https://www.qemu.org/), [license information](https://www.qemu.org/docs/master/about/license.html) (primarily GPL-2.0; component exceptions apply) | Emulation and tests |
| OVMF / EDK II | [TianoCore EDK II](https://github.com/tianocore/edk2), [License.txt](https://github.com/tianocore/edk2/blob/master/License.txt) (BSD-2-Clause-Patent and component-specific terms) | Test firmware |
| SeaBIOS | [SeaBIOS](https://www.seabios.org/), [COPYING](https://github.com/coreboot/seabios/blob/master/COPYING) (LGPL-3.0) | QEMU package dependency |
| mtools | [GNU mtools](https://www.gnu.org/software/mtools/), GPL-3.0-or-later | FAT image population |
| dosfstools | [dosfstools](https://github.com/dosfstools/dosfstools), [COPYING](https://github.com/dosfstools/dosfstools/blob/master/COPYING) (component-specific GPL terms) | FAT formatting |
| Python 3 | [Python](https://www.python.org/), [license](https://docs.python.org/3/license.html) | Build scripts and tests |

Other host utilities include the shell, Make, curl, tar and sha256sum. Their licenses and those of transitive Debian package dependencies remain with their respective distributions. Consult each exact downloaded package's `/usr/share/doc/<package>/copyright` for version-specific copyright holders, full terms and source references, especially before redistributing a tool cache, emulator or firmware. The external tool cache is not covered by this notice as a redistributable bundle.

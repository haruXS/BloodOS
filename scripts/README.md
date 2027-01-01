# Building and testing

Run from the repository root on Debian 13 (trixie), x86-64 Linux, with Python 3, GNU make, curl, CA certificates, GNU binutils, coreutils, tar, apt-get and dpkg-deb. Older distributions are not supported by the extracted trixie binaries; they use host libraries and this is not a container or a complete dependency resolver. The pinned Blood compiler requires a Haswell/Zen-or-newer CPU. Graphical regressions also require Python Pillow (`python3-pil` on Debian).

```sh
sudo apt-get install python3 python3-pil make curl ca-certificates binutils coreutils tar
```

Then:

```sh
./scripts/setup-tools.sh
make
make test
./scripts/test-boot.sh 1 2 4 8 16 32
make run
```

Tools are downloaded as Debian trixie packages and extracted under `/tmp/blood-tools/root`, without changing the host installation. `BLOOD_TOOL_CACHE` selects the download directory (keep it exported for subsequent commands); `TOOLS` (make) and `BLOOD_TOOLS` (scripts) select the extracted root. Exact packages currently resolve to LLVM 19.1.7, QEMU 10.0.13 and OVMF 2025.02. This pins tool major versions, not the Debian archive snapshot; future security package updates can change binaries. The source and build commands are reproducible, but byte-for-byte archive reproducibility requires a pinned Debian snapshot and package hashes.

QEMU runs with software emulation, `q35`, `-cpu max`, 256 MiB RAM and fresh OVMF variable storage per run. A FAT boot image is rebuilt from `build/esp` for each launch. Networking is disabled. Serial stdin/stdout hosts the Blood shell. `CPUS=8 ./scripts/run-qemu.sh` selects eight virtual processors.

The automated test waits for the actual shell prompt, runs `help`, `cpuinfo`, `meminfo`, two successive `smpbench` jobs, `ticks`, and `halt`, then checks firmware exit, exact AP count, ready marker, every CPU result against a separate closed-form calculation in both job epochs, TSC response and the final halt message. APs sleep with `HLT` between jobs and wake through an IPI; INIT/SIPI startup uses PIT channel 2 delays and a bounded per-AP online handshake. Logs remain in `build/logs/boot-Ncpu.log`. A 180-second per-machine deadline (`BOOT_TIMEOUT` overrides it) accounts for high CPU counts under software emulation. Each launch creates private FAT and firmware variable images in a temporary directory, allowing independent QEMU launches. Build the ESP before launching; do not rebuild its contents while a launch is copying them.

`make usb-image` produces a regular 128MiB GPT/FAT32 removable-media image. The generator has a fixed workspace output and rejects symlinks/non-regular output; it accepts no device path. `make test-usb` checks primary and backup GPT CRCs, then boots that image on QEMU's xHCI USB storage controller and checks ring3 readiness. The serial trace is `build/logs/usb-boot.log`.

Framebuffer checks: `CPUS=28 SCREEN_WAIT=40 python3 scripts/test-screen.py`
uses QMP screendump with regular serial and `SERIAL_BACKEND=none`. Outputs
`build/logs/BloodOS-screen.png` and `build/logs/BloodOS-screen-no-serial.png`.
The original 5x7 font is rendered at 2x scale; the header survives console scrolling.
Screen state occupies scratch offsets160..216; x2APIC selection occupies224.

PCI checks: `python3 scripts/test-pci.py` injects QEMU xHCI, e1000, HDA and NVMe
and verifies inventory alongside VGA and SATA. The Blood enumerator follows PCI
bridges from bus0, reads configuration through CF8/CFC, and never writes device
configuration or BARs. Vendor/device identifiers are decimal. This test checks inventory only; device drivers have separate opt-ins and regressions.

`python3 scripts/test-cursor.py` boots two real QEMU instances with USB keyboard,
USB relative mouse and `SERIAL_BACKEND=none`. It checks signed motion, all four
clipped edges, exact framebuffer restoration after return paths, and compares
identical console redraw/scroll sequences with the arrow outside versus inside
the console. HID steps wait for guest state acknowledgements and each help command
waits for its completed rendered prompt; QMP pauses the vCPU for coherent screen
captures. It writes `build/logs/BloodOS-v0.4-screen.png` from QMP screendump.
The original 16x24 outlined arrow saves pixels at scratch `0x9600..0x9c00`;
position, visibility, button and event state use scratch offsets 256..296.

Independent ELF regressions: `make test-elf` runs each built-in app, repeats
`hello` to verify fresh BSS, checks fault recovery, and boots a private modified
ESP to reject malformed magic, PHDR bounds and W+X segments. `make audit`
includes every app ELF and checks its IR imports against the app-only ABI.
`make test-xhci-caps` executes the actual pure capability policy in Blood VM;
this is not a physical Intel controller test. Python Pillow is required by
screen/cursor/demo scripts. `python3 scripts/demo-usb.py` captures the v0.4
28-CPU USB-driven app/job demonstration; use `CPUS` to change CPU count.


v0.5 persistence: `python3 scripts/make-data.py build/my-data.img` creates a NEW
64 MiB seeded BloodFS GPT image (requires `build/apps/hello.elf`). It refuses an
existing output. `DATA_IMAGE=/absolute/path/my-data.img ./scripts/run-qemu.sh`
attaches the regular file as a dedicated NVMe disk and persists guest writes.
The boot ESP remains separate. Keep a pristine copy if needed. `make test-storage`
and `python3 scripts/test-storage-recovery.py` create private temporary disks;
they never modify the distributed seed image. See [BLOODFS.md](BLOODFS.md) for
the bounded format, commit protocol and limitations.

Runtime tools: Bash/POSIX shell, Python 3, GNU make, coreutils (`truncate`, `cp`,
`mktemp`), mtools, dosfstools, LLVM 19, QEMU and OVMF. Bootstrap also needs curl,
tar, sha256sum, apt-get and dpkg-deb; graphical tests additionally need Pillow.
No Python package is needed for persistence/recovery tests. Network is needed
only to fetch build tools, not for the guest or regression tests.

`validate-data.py` validates both GPT copies and the dedicated BloodFS signature
before normal firmware launch; symlinks, devices and multiple hard links are
rejected. The runner passes an inherited checked descriptor to QEMU. The
`--test-only-invalid-gpt` runner option is reserved for the recovery regression:
it accepts only owned private temporary recovery images and bypasses GPT checks
so the guest rejection path can be exercised.

## v0.6 graphical desktop

`make run-desktop` starts the desktop with emulated USB keyboard/mouse and VNC bound to `127.0.0.1:5901`. Set `DATA_IMAGE` explicitly to persist editor documents. `make test-desktop` exercises genuine USB Japanese input, GUI Save, exact UTF-8 disk bytes, cold boot and Files reopen. See [desktop operation and limits](../docs/desktop.md).

## v0.7 local networking

`BLOOD_NET=1 make run` or `BLOOD_NET=1 make run-desktop` attaches QEMU E1000 user networking; the guest starts offline until `net on` or Web Online. Defaults have no NIC. `python3 scripts/test-web.py --serve` serves a loopback demo (host `http://127.0.0.1:8000/`, guest `http://10.0.2.2:8000/`). Use trusted local content only. See [network setup and limits](../docs/network.md) for HTTP-only behavior and commands. `make test-http test-web test-dns test-download` runs local integration checks; keep port 8000 free for test-web.

## v0.9 QEMU audio and WAV files

`BLOOD_AUDIO=1 make run` or `BLOOD_AUDIO=1 make run-desktop` enables the QEMU AC97 driver and captures output to `build/audio.wav`. Set `BLOOD_AUDIO_WAV` to an alternate regular output path (without commas or newlines); QEMU finalizes the WAV when it exits. The launcher uses the WAV backend and does not open host speakers. Run `audio info`, `audio volume 100`, `audio unmute`, then `audio test`, or open the Sound window and use its equivalent controls. Defaults have no audio device and a disabled driver.

`BLOOD_AUDIO_QEMU=1 make all` explicitly builds driver support without launching; `BLOOD_AUDIO=1 ./scripts/run-qemu.sh` only attaches the device and needs that enabled build already present. The make flag stamp rebuilds the kernel when the setting changes. `make test-audio` builds with driver support, boots real QEMU captures at full/low/muted volume, checks PCM amplitude, and tests commands with the device absent. Logs and retained WAV files are under `build/logs/audio-*`; `AUDIO_TIMEOUT` overrides the 90-second per-guest deadline. Python's standard library is sufficient. See [audio setup and limits](../docs/audio.md).


`prepare-wav.py` creates a new PCM16 mono WAV, capped at 32768 bytes, from a user-provided PCM16 WAV or original nonmusical calibration noise. It never overwrites a file. Conversion averages channels, trims and linearly downsamples; it is a preview helper, without anti-alias filtering. Input supports 1..8 channels at up to 192000 Hz; output is 8000..48000 Hz and cannot exceed the input rate. Use only audio you provide:

```sh
python3 scripts/prepare-wav.py --input /path/to/your.wav --output /tmp/blood-preview.wav --rate 8000 --seconds 1
# Or generate a nonmusical test without an input file:
# python3 scripts/prepare-wav.py --calibration-noise --output /tmp/blood-preview.wav
python3 scripts/make-data.py /tmp/blood-wav-data.img --seed /preview.wav=/tmp/blood-preview.wav
DATA_IMAGE=/tmp/blood-wav-data.img BLOOD_AUDIO=1 make run-desktop
```

Build first so `build/apps/hello.elf` exists. Both outputs must be fresh paths. `--seed /GUEST/PATH=HOST_FILE` may be repeated; the new disk still includes `/bin/hello` and `/readme`. Guest files are limited to 32768 bytes and 95-byte ASCII paths; nested paths require an existing seeded directory, so use root-level paths in this demo. The helper creates a new disk; it does not import into or edit an existing image. Keep images outside `build/` to retain them across `make clean`.

In the guest, run `audio play /preview.wav`, or click the file in Files and use P to replay. Accepted WAV files are uncompressed PCM16 mono/stereo at 8000..48000 Hz. `make test-wav` checks captured PCM from actual CLI playback, format conversion, malformed files, mute, volume and repeated submissions; `WAV_TIMEOUT` changes its 120-second guest deadline. `make test-wav-gui` exercises the Files playback path. See [audio setup and limits](../docs/audio.md).

# BloodOS

[日本語](README.ja.md)

![BloodOS v0.6 desktop in QEMU](docs/images/desktop.png)

An experimental x86-64 UEFI operating system with a kernel and user shell written in **[Blood 0.0.26](https://github.com/anomalyco/blood)**. Version **0.9** adds real PCM16 WAV file playback through BloodFS, the shell and Files, with opt-in QEMU AC97 output and a Sound window, alongside the E1000 network stack, bounded HTTP client, and Web window to the original graphical desktop, Files, a text editor with limited Japanese input, and a terminal backed by the user shell. Persistent BloodFS and supported ELF applications remain available.

BloodOS uses its own C UEFI loader and assembly hardware boundaries. It does not link an existing OS kernel, libc, or Blood’s host runtime. The official Blood compiler runs on the build host; a freestanding adapter checks the reachable LLVM IR and rejects host dependencies.

## Build and boot

Use an x86-64 Debian 13 (trixie) Linux host with Python 3, GNU make, curl, tar, sha256sum, apt-get, and dpkg-deb. The official Blood binary requires a Haswell / Zen-class or newer CPU. Initial setup needs network access and disk space; screen tests also need Pillow.

From the repository root:

```sh
./scripts/setup-tools.sh
make
make run
```

Tools are extracted into `/tmp/blood-tools/root`, rather than installed system-wide. The Blood compiler is downloaded into `/tmp/blood-toolchain` and checked against a pinned SHA-256. See [advanced setup](docs/history-and-advanced.md) for cache overrides and additional configurations.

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

## Graphical desktop

```sh
make run-desktop
```

Connect a VNC viewer to **127.0.0.1:5901**. The launcher binds VNC to loopback by default, attaches QEMU USB keyboard/mouse, and enters the desktop automatically. Keep it on loopback: the VNC session has no authentication or encryption. A local graphical QEMU window is also available with `QEMU_DISPLAY=gtk make run-desktop` when the host has GTK support. The regular `make run` serial workflow remains available; type `desktop` to enter the GUI and press Escape to return to the console.

Click a window to focus it, drag its title bar to move it, use `_` to minimize and `X` to close it, and click its dock icon to open or restore it. Files opens directories and documents with a single click; UP or Backspace selects the parent. The terminal runs the existing ring-3 user shell. The compositor, window manager, Files and Editor execute in kernel mode, so their windows are not isolated user processes.

Editor appends text at the end; Backspace removes the last UTF-8 codepoint. Use Save, Reload, New and the path line, or Ctrl-S, Ctrl-O, Ctrl-N and Ctrl-L. Press Enter to finish editing an ASCII absolute path. New and Reload require a repeated action to discard unsaved edits. Saving under a different existing path is refused. Enable JP ON for a small romaji-to-hiragana converter (for example `konnichiha` → `こんにちは`); this is not a general Japanese IME. There is no kanji conversion, full Unicode font, selection, undo, clipboard, or arbitrary caret navigation. Unsupported characters display a placeholder while stored UTF-8 bytes are retained. See [desktop limits and safety](docs/desktop.md).

To keep GUI documents across boots, create a dedicated image outside `build/`:

```sh
python3 scripts/make-data.py "$PWD/../BloodOS-my-data.img"
DATA_IMAGE="$PWD/../BloodOS-my-data.img" make run-desktop
```

Without `DATA_IMAGE`, Editor is an in-memory scratchpad and Save reports that a disk is required. Use the same image on later boots and open the saved document through Files. Never share one writable image between running guests.

## Try local HTTP and Web

![BloodOS v0.7 Web window in QEMU](docs/images/web.png)

In one host terminal, start the loopback-only demo server:

```sh
python3 scripts/test-web.py --serve
```

In another terminal, attach an optional dedicated data image and start the guest:

```sh
BLOOD_NET=1 make run-desktop
# For saving: DATA_IMAGE="$PWD/../BloodOS-my-data.img" BLOOD_NET=1 make run-desktop
```

Open Terminal and run `net on`, then click Web. Enter `http://10.0.2.2:8000/` and press Enter. The host URL is `http://127.0.0.1:8000/`; the guest uses QEMU's host gateway `10.0.2.2`. `BLOOD_NET=1` attaches the emulated NIC; the guest still starts offline until `net on`. The default launcher attaches no NIC. The Web window supports an editable address (Ctrl-L), Reload, one-step Back, first-link navigation and `j`/`k` scrolling. Save writes a new `/download.html` on BloodFS and refuses an existing file.

The serial shell also supports `netinfo`, `net on`, `net off`, `get http://10.0.2.2:8000/`, and `download http://10.0.2.2:8000/ /page.html`. Use only trusted local demo content: networking and Web run in the experimental kernel. HTTP is plaintext; HTTPS is explicitly rejected. There is no JavaScript, CSS layout, images, forms, cookies or general browser compatibility. See [network setup, tests and limits](docs/network.md).

## Try audio and Sound

```sh
BLOOD_AUDIO=1 make run-desktop
# Or use the serial shell: BLOOD_AUDIO=1 make run
```

Open Sound from the top bar or speaker dock icon. Adjust the volume bar, toggle Mute/Unmute, and select Test sound. Click a `.wav` file in Files to play it; use Play WAV (P) or P to replay the selection. The shell offers `audio play /file.wav`, `audio info`, `audio test`, `audio volume 0..100`, `audio mute`, and `audio unmute`. The test is an original 250 ms calibration tone; volume and mute apply to it. Settings reset at boot.

Audio is disabled by default. This opt-in enables the QEMU-only driver at build time and attaches emulated AC97 at launch. Output goes to `build/audio.wav`, never directly to host speakers; exit QEMU to finalize the WAV, then play it with a host player. `BLOOD_AUDIO_WAV=/absolute/path/test.wav` selects another output. The Sound window remains available without a supported device and explains that audio is unavailable. WAV playback accepts uncompressed PCM16 mono/stereo at 8000..48000 Hz, up to 32768 bytes including headers. It synchronously blocks the caller until complete (up to about two seconds at 8 kHz mono). MP3, compressed WAV, recording, streaming, playlists and real-hardware audio are unsupported. The [host preparation and fresh-disk demo](docs/audio.md#prepare-a-file-and-a-new-data-disk) explains how to supply a file. See [audio setup, tests and limits](docs/audio.md).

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
make test-desktop
make test-http
make test-web
make test-dns
make test-download
make test-audio
make test-wav
make test-wav-gui
python3 scripts/test-storage-recovery.py
```

These cover dependency and IR auditing, UEFI boot, user protection checks, persistence, and recovery using temporary disks. Logs are written under `build/logs/`. Additional tests cover SMP, process isolation, ELF loading, USB HID, cursor rendering, APIC modes, and high memory; see the [test and release history](docs/history-and-advanced.md). Audit and emulator tests are not a proof of security or real-hardware compatibility.

## Scope and limits

BloodOS includes ACPI CPU discovery, AP startup and parallel jobs, physical page allocation, separate user address spaces, timer-driven user context switching, and `int 0x80` system calls. Supported static ELF apps run in limited process slots. The fixed-size GOP desktop is experimental (1280×800 by default, maximum 1920×1200), with five built-in windows and no general GUI application ABI.

BloodFS supports up to 60 entries, 32 KiB files, and 95-byte ASCII absolute paths. It uses checksums and two metadata generations; recovery may discard the latest change. Checksums detect corruption, not tampering. There are no credentials, permissions, general POSIX environment, TLS, or arbitrary Linux ELF support. The isolation boundary is experimental and unsuitable for untrusted third-party programs.

NVMe and USB support are limited and tested in QEMU. Real hardware, power-loss durability, and general controller compatibility remain unverified. The default xHCI driver targets QEMU; optional Intel support is experimental. Boot images and data images are separate. Writing a boot image to USB erases the target disk; review the [USB guidance](docs/history-and-advanced.md) first. Project image scripts do not write host block devices.

## Documentation

- [Audio and Sound](docs/audio.md)
- [Network and Web](docs/network.md)
- [UEFI loader](boot/README.md)
- [Freestanding Blood toolchain](toolchain/README.md)
- [Scripts](scripts/README.md) and [BloodFS format and recovery](scripts/BLOODFS.md)
- [xHCI support and restrictions](kernel/XHCI.md)
- [Advanced configurations and v0.2–v0.6 verification history](docs/history-and-advanced.md)

Build inputs include a hash-pinned Blood compiler and major-version-pinned LLVM; Debian downloads are not snapshot-pinned, so future byte-identical builds are not guaranteed. QEMU benchmark results describe emulation, not hardware performance.

## Licensing

BloodOS is licensed under the [MIT License](LICENSE), copyright © 2026 BloodOS contributors. See [CONTRIBUTING.md](CONTRIBUTING.md) to contribute. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for Blood and third-party notices.

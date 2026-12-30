# v0.8 audio and Sound

BloodOS provides a small, opt-in AC97 PCM output driver for QEMU's Intel 8086:2415 device. It plays an original calibration tone and exposes volume and mute through the user shell and Sound window. It is not a general audio subsystem.

## Start a capture

```sh
BLOOD_AUDIO=1 make run-desktop
# Serial alternative:
BLOOD_AUDIO=1 make run
# Select a different output (parent directory must exist):
BLOOD_AUDIO=1 BLOOD_AUDIO_WAV="$PWD/build/my-audio.wav" make run
```

`BLOOD_AUDIO=1` makes the kernel opt in and attaches QEMU AC97 with a WAV backend. The default output is `build/audio.wav`. Exit QEMU with Ctrl-C in the launcher terminal to close and finalize the capture, then open it in a host WAV player. No host speaker backend is opened. A later launch can overwrite the same capture; use distinct paths for files you want to retain. Paths containing commas or newlines are rejected.

The build opt-in is `BLOOD_AUDIO_QEMU=1`; it defaults to 1 when make sees `BLOOD_AUDIO=1`, otherwise 0. A configuration stamp rebuilds the kernel when this changes. Calling `BLOOD_AUDIO=1 ./scripts/run-qemu.sh` directly attaches AC97 but does not rebuild: first use `BLOOD_AUDIO_QEMU=1 make all`. Ordinary `make run` restores the disabled build. Do not rebuild a shared ESP while another launcher is copying it.

## Controls

| Shell command | Behavior |
| --- | --- |
| `audio` or `audio info` | Device state, volume, mute, completed play count and error count |
| `audio test` | Play a 250 ms, 1 kHz square calibration tone |
| `audio volume 0..100` | Set the linear PCM amplitude percentage |
| `audio mute` / `audio unmute` | Toggle master mute |

Volume starts at 70 and output starts unmuted on every boot. Volume scales the generated PCM amplitude linearly; 25 produces one quarter of the full-volume sample amplitude. Test uses the current volume and mute, so a muted test completes without audible PCM. Invalid command syntax and values outside 0..100 are rejected.

Open Sound through the top bar or the speaker dock icon. It is the fifth built-in desktop window. A supported device exposes a clickable volume bar and numeric percentage, Mute/Unmute, and Test sound. The window reports output enabled/muted and test feedback. With no supported device, it displays an unavailable explanation instead of active controls. These controls share the shell's state; settings are not persistent. Sound runs in the experimental kernel desktop, not an isolated user application.

![Sound window with volume, mute and test controls](images/sound.png)

`audio info` reports `disabled` when the driver was not enabled at build time, `absent` when an enabled driver could not initialize supported hardware, and `ready AC97 48000Hz stereo s16` when available. Unsupported operations return an unavailable message rather than attempting playback.

## Driver boundaries

Only the explicitly opted-in QEMU AC97 PCI ID on bus 0 is supported, with the CPUID hypervisor bit required. This is not a real-hardware compatibility claim, and the hypervisor bit is not QEMU identity authentication. HDA, USB audio, other AC97 controllers, input/recording, arbitrary PCM uploads, WAV/MP3 decoding, continuous streams, mixing multiple clients, and a general user audio ABI are not implemented.

The fixed output format is 48 kHz, signed 16-bit stereo. A dedicated, page-aligned 64 KiB kernel BSS arena below 4 GiB contains state, one DMA descriptor and 12,000 stereo frames (48,000 bytes). Playback polls completion synchronously, so a test temporarily blocks the calling shell or desktop. Codec readiness and reset waits are bounded. DMA completion uses PIT channel 2 for an approximately one-second deadline, with an additional spin limit. On playback failure the driver stops playback, disables PCI bus mastering, and marks audio unavailable until reboot; the dedicated arena is retained rather than reused for other allocations.

## Verification

```sh
make test-audio
```

This builds the audio-enabled kernel and launches actual QEMU guests. Full-volume, low-volume and muted tests capture WAV PCM; the regression checks stereo 16-bit output, audible full/low output, lower amplitude at low volume, and silence under mute. Another guest omits AC97 and checks absent-device behavior and invalid commands. Captures and serial logs remain in `build/logs/audio-*`. `AUDIO_TIMEOUT` changes the default 90-second per-guest startup deadline. The test uses Python's standard library; no host sound hardware is needed.

`make test-audio-gui` builds the enabled kernel and drives the actual Sound window through QMP USB mouse input. It checks discovery, volume, mute/unmute, successful test feedback, close/reopen and inactive absent-device controls. Full, low and muted GUI tests verify the captured PCM amplitudes; screenshots and WAV files remain in `build/logs/audio-gui-*`. This test also needs Pillow, as used by the desktop regression.

These are emulator integration checks, not proof of DMA safety, real-hardware support, or exhaustive timeout recovery. The CLI and GUI regressions cover separate input paths. `make clean` removes captures under `build/`.

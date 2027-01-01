# v0.9 WAV playback, audio and Sound

BloodOS provides a small, opt-in AC97 PCM output driver for QEMU's Intel 8086:2415 device. It plays actual PCM16 WAV files from the mounted BloodFS volume through `audio play /file.wav` and Files. The original calibration tone, volume and mute remain available through the user shell and Sound window. It is not a general audio subsystem.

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
| `audio` or `audio info` | Device state, volume, mute, completed DMA submission count and error count |
| `audio play /file.wav` | Read, validate and synchronously play a supported BloodFS WAV |
| `audio test` | Play a 250 ms, 1 kHz square calibration tone |
| `audio volume 0..100` | Set the linear PCM amplitude percentage |
| `audio mute` / `audio unmute` | Toggle master mute |

Volume starts at 70 and output starts unmuted on every boot. Volume scales the generated PCM amplitude linearly; 25 produces one quarter of the full-volume sample amplitude. Test and WAV playback use the current volume and mute, so muted playback completes without audible PCM. The `plays` counter counts completed DMA submissions, not files: a longer WAV uses multiple submissions. Invalid command syntax and values outside 0..100 are rejected.

Open Sound through the top bar or the speaker dock icon. It is the fifth built-in desktop window. A supported device exposes a clickable volume bar and numeric percentage, Mute/Unmute, and Test sound. The window reports output enabled/muted and test feedback. With no supported device, it displays an unavailable explanation instead of active controls. These controls share the shell's state; settings are not persistent. Sound runs in the experimental kernel desktop, not an isolated user application.

![Sound window with volume, mute and test controls](images/sound.png)

`audio info` reports `disabled` when the driver was not enabled at build time, `absent` when an enabled driver could not initialize supported hardware, and `ready AC97 48000Hz stereo s16` when available. Unsupported operations return an unavailable message rather than attempting playback.

## Prepare a file and a new data disk

Build once so `build/apps/hello.elf` exists, then choose fresh output paths:

```sh
python3 scripts/prepare-wav.py --input /path/to/your.wav --output /tmp/blood-preview.wav --rate 8000 --seconds 1
# Alternative original nonmusical calibration signal:
# python3 scripts/prepare-wav.py --calibration-noise --output /tmp/blood-preview.wav
python3 scripts/make-data.py /tmp/blood-wav-data.img --seed /preview.wav=/tmp/blood-preview.wav
DATA_IMAGE=/tmp/blood-wav-data.img BLOOD_AUDIO=1 make run-desktop
# Serial alternative: DATA_IMAGE=/tmp/blood-wav-data.img BLOOD_AUDIO=1 make run
```

Supply your own PCM16 WAV. The host helper averages 1..8 input channels to mono, trims with `--start` / `--seconds`, and linearly downsamples input up to 192000 Hz. Output defaults to 8000 Hz and one second, is capped to the BloodFS file limit, and cannot exceed the input rate. This preview conversion has no anti-alias filter. It creates a new output and refuses to overwrite. `--calibration-noise` generates original seeded noise without music.

`make-data.py --seed /GUEST/PATH=HOST_FILE` adds files to a **new** dedicated BloodFS disk; it cannot import into an existing disk. It retains the default `/bin/hello` and `/readme`. Use a root-level guest path for this demo; nested paths require parent directory entries. It rejects duplicate/invalid paths, files over 32768 bytes and an existing output image. Keep persistent images outside `build/`, which `make clean` removes. Never attach one image writable to multiple guests.

Run `audio play /preview.wav` in the shell or Terminal, or click `/preview.wav` in Files. Files detects `.wav` case-insensitively, reports success or a specific error in its footer, and provides Play WAV (P) / P to replay the selection. WAV selection leaves the Editor document, path and unsaved edits intact. Sound controls the same volume/mute state; its Test sound remains a calibration tone.

![Files playing a WAV with Play and replay controls](images/wav.png)

## Supported WAV files

The entire file must fit in 32768 bytes. Accepted input is RIFF/WAVE, uncompressed PCM format 1, a canonical 16-byte `fmt ` chunk, signed 16-bit little-endian samples, one or two channels and sample rates from 8000 through 48000 Hz. Byte rate and frame alignment must agree with that format. One nonempty `data` chunk containing whole frames is required. The RIFF size must exactly match the file. Bounded unknown chunks and odd-byte padding are accepted; truncated chunks, duplicate format/data chunks and missing padding are rejected before DMA begins. WAV extensible, extended `fmt ` headers, float, 8/24/32-bit PCM and compressed WAV are unsupported.

Mono is duplicated to stereo and samples are converted to fixed 48 kHz output using nearest-neighbor sampling. This is basic conversion, without a high-quality resampler. With a minimal 44-byte header the limit allows about 2.04 seconds at 8 kHz mono, 0.34 seconds at 48 kHz mono, or 0.17 seconds at 48 kHz stereo. Extra chunks reduce available audio duration. Playback is synchronous and blocks its shell or desktop caller until finished. There is no pause, seek, playlist or concurrent mixing.

## Driver boundaries

Only the explicitly opted-in QEMU AC97 PCI ID on bus 0 is supported, with the CPUID hypervisor bit required. This is not a real-hardware compatibility claim, and the hypervisor bit is not QEMU identity authentication. HDA, USB audio, other AC97 controllers, input/recording, MP3 and other compressed decoding, continuous streams, mixing multiple clients, and a general user audio ABI are not implemented.

The fixed output format is 48 kHz, signed 16-bit stereo. A dedicated, page-aligned 64 KiB kernel BSS arena below 4 GiB contains state, one DMA descriptor and 12,000 stereo frames (48,000 bytes). Playback polls completion synchronously, in chunks of at most 250 ms, so playback temporarily blocks the calling shell or desktop. A WAV may require several submissions; its source remains in the shared BloodFS read buffer until completion. Codec readiness and reset waits are bounded. DMA completion uses PIT channel 2 for an approximately one-second deadline, with an additional spin limit. On playback failure the driver stops playback, disables PCI bus mastering, and marks audio unavailable until reboot; the dedicated arena is retained rather than reused for other allocations.

## Verification

```sh
make test-audio
make test-wav
make test-wav-gui
```

This builds the audio-enabled kernel and launches actual QEMU guests. Full-volume, low-volume and muted tests capture WAV PCM; the regression checks stereo 16-bit output, audible full/low output, lower amplitude at low volume, and silence under mute. Another guest omits AC97 and checks absent-device behavior and invalid commands. Captures and serial logs remain in `build/logs/audio-*`. `AUDIO_TIMEOUT` changes the default 90-second per-guest startup deadline. The test uses Python's standard library; no host sound hardware is needed.

`make test-audio-gui` builds the enabled kernel and drives the actual Sound window through QMP USB mouse input. It checks discovery, volume, mute/unmute, successful test feedback, close/reopen and inactive absent-device controls. Full, low and muted GUI tests verify the captured PCM amplitudes; screenshots and WAV files remain in `build/logs/audio-gui-*`. This test also needs Pillow, as used by the desktop regression.

These are emulator integration checks, not proof of DMA safety, real-hardware support, or exhaustive timeout recovery. The CLI and GUI regressions cover separate input paths. `make clean` removes captures under `build/`.

`make test-wav` exercises actual BloodFS-to-shell-to-AC97 playback and inspects captured samples for mono/stereo conversion, 8/44.1/48 kHz input, source-content changes, volume, mute, the 32768-byte multi-submission limit, malformed/missing files and repeated playback after rejection. Captures and logs remain in `build/logs/wav-*`; `WAV_TIMEOUT` controls the 120-second guest deadline. `make test-wav-gui` exercises Files selection/replay and GUI feedback using actual emulated input. These checks use nonmusical generated fixtures; they do not fetch music.

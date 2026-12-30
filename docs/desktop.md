# Desktop v0.8: operation, persistence and limits

`make run-desktop` builds and boots the real BloodOS kernel with a QEMU USB keyboard and relative mouse. The launcher waits for the user shell and enters `desktop`. Its default VNC endpoint is `127.0.0.1:5901` (QEMU notation `127.0.0.1:1`). It is unauthenticated and unencrypted; retain the loopback binding. `DESKTOP_VNC` overrides the address; `QEMU_DISPLAY=gtk` selects a local display instead when supported. Ctrl-C stops QEMU. Escape leaves GUI mode and returns to the console.

The desktop uses original Blood framebuffer rendering and window management, with five built-in windows: Files, Editor, Terminal, Web and Sound. See [network and Web](network.md) for the opt-in local HTTP demo and [audio and Sound](audio.md) for QEMU WAV capture. Click the dock to open or restore a window, click a window to focus, drag the title bar, and use `_` / `X` to minimize / close. Window geometry is fixed except for movement. The default screen is 1280×800 and supported framebuffer bounds are at most 1920×1200. There is no accelerated graphics, arbitrary window resizing, general GUI application ABI, network desktop service, or host desktop integration.

The compositor, window manager, Files, Editor, Web and Sound run in **kernel mode**. They are trusted parts of the kernel, not isolated GUI user processes. Terminal forwards input to and displays output from the existing **ring-3 user shell** and its syscall path. A GUI screenshot does not demonstrate application isolation. The experimental user process boundary is unsuitable for untrusted programs.

## Files and Editor

Files shows immediate children of the current BloodFS directory. A single click enters a directory or opens a file in Editor. UP and Backspace navigate to the parent. The listing is limited by the visible rows; the desktop does not provide a general file manager or directory creation UI. Shell commands remain available through Terminal.

Editor is a small append-only text editor. It appends at the end, wraps lines, follows the insertion line and removes the last UTF-8 codepoint with Backspace. Click Save, Reload, New, JP ON/OFF, or the path line. Ctrl-S saves, Ctrl-O reloads, Ctrl-N creates a document and Ctrl-L edits its path. Type an ASCII absolute path and press Enter to finish. New chooses an unused `/newNN.txt` path. Reload or New first warns about unsaved edits; repeating the same operation discards them. Files refuses to replace an edited document. Closing a window retains its in-memory document, but shutting down the guest loses unsaved data. Saving under a different existing path is refused.

A dedicated image must be attached with `DATA_IMAGE` for persistence. Create it with `scripts/make-data.py`; keep it outside `build/`, because `make clean` removes that directory. Without a disk, Editor is a scratchpad and Save reports that persistence is unavailable. Failed saves retain the document in memory. A successful Save writes BloodFS; reopen with Files after a cold boot to check the result. Keep backups and never attach an image writable to multiple simultaneous guests.

BloodFS has 60 entries, 32 KiB per file and 95-byte ASCII absolute paths. These limits also apply to the editor. Checksummed two-generation metadata provides limited recovery, not authentication, encryption or a power-loss guarantee. Recovery can discard the latest change. No credentials, permissions, TLS, general POSIX environment or arbitrary Linux ELF support are provided. USB and NVMe are tested in QEMU; general real hardware compatibility remains unverified. Intel xHCI is experimental. Boot USB images and data images are separate; writing a boot image to a physical disk erases that disk.

## Japanese input

JP ON converts a limited set of lowercase romaji syllables to hiragana. For example, type `konnichiha` then Enter to produce `こんにちは` and a newline. JP OFF returns to direct text input. This is a small deterministic converter, not a complete IME: no kanji candidates, katakana mode, arbitrary Unicode keyboard entry or full Japanese composition rules. The original bitmap font covers basic hiragana and voiced variants; unsupported Unicode displays placeholder boxes. UTF-8 file bytes are preserved even when a glyph cannot be displayed. Selection, copy/paste, undo, search, arbitrary caret placement, and sophisticated text layout are absent.

## Verification

`make test-desktop` drives actual emulated USB input, enters Japanese and ASCII text, clicks GUI Save, verifies exact UTF-8 disk bytes, cold boots, reopens the document using Files and checks the editor buffer. It captures screenshots under `build/logs/`. The published screenshot is an actual QEMU capture at `docs/images/desktop.png`; it is not a mockup. This test is evidence for the exercised path, not a security proof or a guarantee for every controller, input sequence or storage failure.

日本語の制約: GUI はカーネルモードで、Terminal のシェルだけが既存の ring-3 経路を使います。JP ON は限定的なローマ字ひらがな変換であり、漢字変換や汎用 IME ではありません。未対応文字の表示は代替枠です。パスは ASCII のみ、ファイルは32 KiBまでです。文書を永続化するには明示的な `DATA_IMAGE` と成功した Save が必要です。未保存内容は終了時に失われ、回復時にも最新変更を失う可能性があります。VNC は認証・暗号化がないためループバックを維持してください。実機動作、安全な分離、電源断耐性は保証されません。

## Sound

Open Sound with the top-bar Sound button or speaker dock icon. With `BLOOD_AUDIO=1 make run-desktop`, it offers a volume bar (0..100), Mute/Unmute and Test sound. Tests use the current volume and mute; output is captured to `build/audio.wav` and finalized when QEMU exits, rather than played through host speakers. Without supported hardware, the window explains that audio is unavailable and hides playback controls. Settings reset on reboot. Playback is synchronous and briefly blocks desktop interaction. See [audio setup, verification and limits](audio.md).

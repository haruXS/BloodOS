#!/usr/bin/env python3
"""Verify Files WAV playback via USB/QMP, a seeded disk and captured AC97 PCM."""
from pathlib import Path
import os
import struct
import subprocess
import tempfile
import time
import wave

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
# Reuse the acknowledged USB mouse, shell readiness and QMP helpers without
# running the standalone Sound test cases.
helper = (ROOT / 'scripts/test-audio-gui.py').read_text()
ns = {'__file__': str(ROOT / 'scripts/test-audio-gui.py')}
exec(helper[:helper.index('\ncaptures = {}')], ns)
GuiVM, state, audio, LOGS = (ns[k] for k in ('GuiVM', 'state', 'audio', 'LOGS'))
app_arena = int(next(line.split()[0] for line in subprocess.check_output(['nm', 'build/kernel.elf'], text=True).splitlines() if line.endswith(' b deskapps_arena')), 16)
def status(vm, td):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        value = state(vm, td, 'desktop_arena')[47]
        if value != 8:
            return value
        time.sleep(.1)
    raise AssertionError('WAV playback did not finish')

def editor(vm, td):
    path = td / 'editor.bin'
    vm.q('pmemsave', {'val': app_arena, 'size': 49152, 'filename': str(path)})
    data = path.read_bytes()
    return data[:32], data[512:608], data[768:864], data[4096:36864]

with tempfile.TemporaryDirectory(prefix='blood-wav-gui-') as directory:
    td = Path(directory)
    probe = td / 'probe.wav'
    # Original nonmusical calibration: deterministic alternating impulses.
    with wave.open(str(probe), 'wb') as output:
        output.setparams((1, 2, 22050, 0, 'NONE', 'not compressed'))
        output.writeframes(b''.join(struct.pack('<h', 12000 if i % 64 == 0 else -12000 if i % 64 == 32 else 0) for i in range(11025)))
    (td / 'bad.wav').write_bytes(b'not a RIFF WAV file')
    (td / 'note.txt').write_text('Files text still opens in Editor.\n')
    disk = td / 'data.img'
    subprocess.run(['python3', 'scripts/make-data.py', str(disk), '--seed', f'/probe.wav={probe}', '--seed', f'/bad.wav={td / "bad.wav"}', '--seed', f'/note.txt={td / "note.txt"}'], check=True)
    captures = {}
    for name in ('play', 'absent'):
        wav = LOGS / f'wav-gui-{name}.wav'
        os.environ['BLOOD_AUDIO'] = '1' if name == 'play' else '0'
        os.environ['BLOOD_AUDIO_WAV'] = str(wav)
        vm = GuiVM(td, disk, 'wav-' + name)
        try:
            vm.click(550, 750)  # Files dock icon; raises the window over Editor.
            assert state(vm, td, 'desktop_arena')[0] == 1, 'Files did not focus'
            vm.click(580, 151)  # Discoverable Play before selection.
            assert status(vm, td) == 7, 'missing select-WAV hint'
            before = editor(vm, td)
            vm.click(170, 252)  # /probe.wav, third immediate root child.
            expected = 1 if name == 'play' else 2
            assert status(vm, td) == expected, 'WAV click status incorrect'
            assert state(vm, td, 'desktop_arena')[0] == 1, 'WAV opened Editor'
            time.sleep(2)
            vm.shot(LOGS / f'wav-gui-{name}.png')
            vm.click(580, 151)
            assert status(vm, td) == expected, 'Play button replay failed'
            vm.key('p')
            assert status(vm, td) == expected, 'P replay failed'
            if name == 'play':
                vm.click(170, 282)  # malformed WAV reports useful feedback.
                assert status(vm, td) == 5, 'malformed WAV feedback absent'
                vm.shot(LOGS / 'wav-gui-invalid.png')
            assert editor(vm, td) == before, 'WAV playback changed editor document'
            vm.click(170, 312)  # regular text path retains existing editor behavior.
            assert state(vm, td, 'desktop_arena')[0] == 2, 'text no longer opens Editor'
            current = editor(vm, td)
            assert current[1][:9] == b'/note.txt' and current[3][:33] == b'Files text still opens in Editor.', 'text document changed'
        finally:
            vm.close()
        if name == 'play':
            captures[name] = audio.pcm_stats(wav)
    assert captures['play'][0] > 1000 and captures['play'][1] > 100, f'WAV GUI silent: {captures}'
print('PASS: Files WAV click, Play/P replay, malformed/absent feedback, text open, screenshots and actual PCM', captures)

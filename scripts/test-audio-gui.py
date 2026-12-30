#!/usr/bin/env python3
"""Drive the Sound window through USB/QMP and verify captured AC97 PCM.

Requires a BLOOD_AUDIO_QEMU=1 build. Never opens the host speakers.
"""
import importlib.util
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
source = (ROOT / 'scripts/test-desktop.py').read_text()
ns = {'__file__': str(ROOT / 'scripts/test-desktop.py')}
exec(source[:source.index("(ROOT/'build/logs').mkdir")], ns)
spec = importlib.util.spec_from_file_location('audio_test', ROOT / 'scripts/test-audio.py')
audio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audio)
LOGS = ROOT / 'build/logs'
LOGS.mkdir(parents=True, exist_ok=True)
symbols = {}
for line in subprocess.check_output(['nm', 'build/kernel.elf'], text=True).splitlines():
    fields = line.split()
    if len(fields) == 3 and fields[2] in ('desktop_arena', 'audio_arena'):
        symbols[fields[2]] = int(fields[0], 16)
assert len(symbols) == 2, 'kernel ELF lacks desktop/audio arena symbols'


def state(vm, td, name):
    path = td / 'state.bin'
    vm.q('pmemsave', {'val': symbols[name], 'size': 800, 'filename': str(path)})
    return struct.unpack('<100Q', path.read_bytes())


class GuiVM(ns['VM']):
    def key(self, key, shift=False):
        if not getattr(self, '_shell_ready', False):
            path = Path(self.path).with_name('ready.bin')
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                self.q('pmemsave', {'val': 0x9000, 'size': 304, 'filename': str(path)})
                ready = struct.unpack('<38Q', path.read_bytes())
                if ready[24] == 104 and ready[34] == 1:
                    self._shell_ready = True
                    break
                time.sleep(.1)
            assert getattr(self, '_shell_ready', False), 'USB desktop entry: shell prompt did not become ready'
        return super().key(key, shift)

    def move(self, x, y):
        # Read acknowledged HID coordinates rather than assuming delivery timing.
        path = Path(self.path).with_name('pointer.bin')
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            self.q('pmemsave', {'val': 0x9000 + 32 * 8, 'size': 16, 'filename': str(path)})
            self.x, self.y = struct.unpack('<2Q', path.read_bytes())
            if (self.x, self.y) == (x, y):
                return
            dx = max(-80, min(80, x - self.x))
            dy = max(-80, min(80, y - self.y))
            self.q('input-send-event', {'events': [
                {'type': 'rel', 'data': {'axis': 'x', 'value': dx}},
                {'type': 'rel', 'data': {'axis': 'y', 'value': dy}}]})
            time.sleep(.25)
        raise AssertionError('USB pointer did not reach Sound control')


captures = {}
with tempfile.TemporaryDirectory(prefix='blood-audio-gui-') as directory:
    td = Path(directory)
    disk = td / 'data.img'
    subprocess.run(['python3', 'scripts/make-data.py', str(disk)], check=True)
    for name, volume in [('full', 100), ('low', 25), ('muted', 100), ('absent', None)]:
        if os.environ.get('AUDIO_GUI_CASE') and name != os.environ['AUDIO_GUI_CASE']:
            continue
        wav = LOGS / f'audio-gui-{name}.wav'
        os.environ['BLOOD_AUDIO'] = '0' if volume is None else '1'
        os.environ['BLOOD_AUDIO_WAV'] = str(wav)
        vm = GuiVM(td, disk, 'audio-' + name)
        try:
            vm.click(1210, 19)  # Discoverable Sound menu, 1280x800 GOP mode.
            assert state(vm, td, 'desktop_arena')[0] == 5, 'Sound button did not focus window'
            assert state(vm, td, 'desktop_arena')[42] == 1, 'Sound window did not open'
            present = state(vm, td, 'audio_arena')[0]
            assert present == (volume is not None), 'unexpected audio-device presence'
            if volume is None:
                before = state(vm, td, 'audio_arena')
                vm.click(466, 334)  # Controls must be inactive when no device exists.
                assert state(vm, td, 'audio_arena') == before, 'absent controls changed audio state'
            else:
                # Window origin 260,150; client origin 261,190.
                vm.click(281 + volume * 3, 275)
                actual = state(vm, td, 'audio_arena')[3]
                if actual != volume:
                    vm.shot(LOGS / f'audio-gui-{name}-failed.png')
                assert actual == volume, f'GUI volume expected {volume}, got {actual}'
                if name == 'muted':
                    vm.click(311, 334)
                    assert state(vm, td, 'audio_arena')[4] == 1, 'GUI mute failed'
                else:
                    assert state(vm, td, 'audio_arena')[4] == 0, 'output unexpectedly muted'
                vm.click(466, 334)
                time.sleep(2)
                assert state(vm, td, 'audio_arena')[6] == 1, 'GUI tone DMA did not complete'
                assert state(vm, td, 'desktop_arena')[45] == 1, 'GUI test completion feedback absent'
                if name == 'muted':
                    vm.click(311, 334)
                    assert state(vm, td, 'audio_arena')[4] == 0, 'GUI unmute failed'
            vm.shot(LOGS / f'audio-gui-{name}.png')
            vm.click(685, 173)  # Close, then reopen via the fifth dock icon.
            assert state(vm, td, 'desktop_arena')[42] == 0, 'Sound close failed'
            vm.click(859, 750)
            assert state(vm, td, 'desktop_arena')[42] == 1, 'Sound dock reopen failed'
        finally:
            vm.close()
        if volume is not None:
            captures[name] = audio.pcm_stats(wav)
if os.environ.get('AUDIO_GUI_CASE'):
    print('PASS: GUI case', os.environ['AUDIO_GUI_CASE'], captures)
    raise SystemExit(0)
full, low, muted = captures['full'], captures['low'], captures['muted']
assert full[0] > 1000 and full[1] > 500, f'GUI test silent: {captures}'
assert low[0] > 20 and low[1] > 10, f'GUI low volume silent: {captures}'
assert low[0] < full[0] * .7 and low[1] < full[1] * .7, f'GUI volume does not scale PCM: {captures}'
assert muted[0] <= 8, f'GUI mute emits audible PCM: {captures}'
print(f'PASS: Sound discovery, volume, mute/unmute, test feedback, close/reopen, absent controls and actual PCM: {captures}')

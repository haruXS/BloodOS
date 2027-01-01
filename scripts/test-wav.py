#!/usr/bin/env python3
"""Play original nonmusical PCM fixtures through BloodFS, the CLI, and real AC97."""
import array
import os
from pathlib import Path
import runpy
import select
import signal
import struct
import subprocess
import tempfile
import time
import wave

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / 'build/logs'
TIMEOUT = float(os.environ.get('WAV_TIMEOUT', '120'))


def chunk(tag, body):
    return tag + struct.pack('<I', len(body)) + body + (b'\0' if len(body) & 1 else b'')


def riff(body):
    return b'RIFF' + struct.pack('<I', len(body) + 4) + b'WAVE' + body


def fixture(channels, rate, levels=(6000, 12000, 18000), junk=False):
    # Three DC plateaus are a measurement signal, with distinct stereo polarity.
    samples = []
    for level in levels:
        for _ in range(rate // 25):
            samples.extend([level] if channels == 1 else [level, -level // 2])
    pcm = struct.pack('<' + 'h' * len(samples), *samples)
    fmt = struct.pack('<HHIIHH', 1, channels, rate, rate * channels * 2, channels * 2, 16)
    return riff(chunk(b'fmt ', fmt) + (chunk(b'JUNK', b'odd') if junk else b'') + chunk(b'data', pcm))


def seed(image, fixtures):
    maker = runpy.run_path(str(ROOT / 'scripts/make-data.py'))
    subprocess.run(['python3', 'scripts/make-data.py', str(image)], cwd=ROOT, check=True)
    entries = [(name, 2, data) for name, data in fixtures.items()]
    meta = maker['snapshot'](entries, 2)
    with image.open('r+b') as disk:
        for bank in (0, 1):
            disk.seek((2048 + bank * 16) * 512)
            disk.write(meta)
        for index, (_, _, data) in enumerate(entries):
            for slot in (0, 1):
                disk.seek((2048 + 32 + index * 128 + slot * 64) * 512)
                disk.write(data.ljust(32768, b'\0'))


def boot(image, name, commands):
    capture = LOGS / f'wav-{name}.wav'
    capture.unlink(missing_ok=True)
    proc = subprocess.Popen(['./scripts/run-qemu.sh'], cwd=ROOT,
        env={**os.environ, 'DATA_IMAGE': str(image), 'BLOOD_AUDIO': '1',
             'BLOOD_AUDIO_WAV': str(capture)}, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    output = b''
    cursor = 0
    results = []
    deadline = time.monotonic() + TIMEOUT
    try:
        for command in [None] + commands:
            if command is not None:
                proc.stdin.write(command.encode() + b'\r')
                proc.stdin.flush()
            while b'blood> ' not in output[cursor:]:
                assert time.monotonic() < deadline, f'{name}: CLI timeout'
                if select.select([proc.stdout], [], [], .1)[0]:
                    block = os.read(proc.stdout.fileno(), 65536)
                    assert block, f'{name}: QEMU exited early'
                    output += block
            end = output.index(b'blood> ', cursor) + len(b'blood> ')
            results.append(output[cursor:end].decode(errors='replace'))
            cursor = end
        # Allow the host backend to drain the last completed DMA buffer.
        drain = time.monotonic() + 1
        while time.monotonic() < drain:
            if select.select([proc.stdout], [], [], .1)[0]:
                block = os.read(proc.stdout.fileno(), 65536)
                if not block:
                    break
                output += block
        assert b'BLOODFS 1' in output, f'{name}: data disk not mounted'
        assert b'USER FAULT' not in output and b'panic' not in output.lower(), name
        assert b'AUDIO timeout' not in output, name
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
        (LOGS / f'wav-{name}.log').write_bytes(output)
    return results[1:], capture


def pcm(path):
    with wave.open(str(path), 'rb') as capture:
        assert capture.getsampwidth() == 2 and capture.getnchannels() == 2
        values = array.array('h', capture.readframes(capture.getnframes()))
    if os.sys.byteorder != 'little':
        values.byteswap()
    return list(zip(values[::2], values[1::2]))


def check_signal(path, stereo, levels=(6000, 12000, 18000)):
    frames = [(left, right) for left, right in pcm(path) if abs(left) > 100]
    assert len(frames) > 1000, f'{path.name}: insufficient audible PCM'
    # The capture backend can resample transitions, so inspect plateau interiors.
    for level in levels:
        matches = [(left, right) for left, right in frames if abs(left - level) <= 100]
        assert len(matches) > 200, f'{path.name}: missing PCM plateau {level}'
        expected = -level // 2 if stereo else level
        assert sum(abs(right - expected) <= 100 for _, right in matches) > len(matches) * .95, f'{path.name}: channel conversion incorrect'
    assert max(left for left, _ in frames) - min(left for left, _ in frames) > (max(levels) - min(levels)) * .9, 'PCM did not change'


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    fixtures = {
        '/mono8.wav': fixture(1, 8000),
        '/mono48.wav': fixture(1, 48000),
        '/stereo48.wav': fixture(2, 48000),
        '/stereo44.wav': fixture(2, 44100, junk=True),
        '/changed.wav': fixture(2, 48000, (7000, 14000, 21000)),
    }
    valid = fixtures['/stereo48.wav']
    fmt = valid[12:36]
    # Exactly the BloodFS size limit, requiring many AC97 DMA submissions.
    long_pcm = b''.join(struct.pack('<h', level) * 5454 for level in (6000, 12000, 18000))
    fixtures['/long.wav'] = riff(fixtures['/mono8.wav'][12:36] + chunk(b'data', long_pcm))
    assert len(fixtures['/long.wav']) == 32768
    malformed = {
        '/empty.wav': b'', '/short.wav': b'RIFF',
        '/truncated.wav': valid[:-2],
        '/signature.wav': b'NOPE' + valid[4:],
        '/float.wav': valid[:20] + struct.pack('<H', 3) + valid[22:],
        '/bits.wav': valid[:34] + struct.pack('<H', 8) + valid[36:],
        '/channels.wav': valid[:22] + struct.pack('<H', 3) + valid[24:],
        '/rate.wav': valid[:24] + struct.pack('<I', 7999) + valid[28:],
        '/partial.wav': riff(fmt + chunk(b'data', b'\0\1\2')),
        '/duplicate.wav': riff(fmt + fmt + valid[36:]),
        '/nodata.wav': riff(fmt),
        '/zerodata.wav': riff(fmt + chunk(b'data', b'')),
        '/dupdata.wav': riff(fmt + chunk(b'data', b'\0' * 4) * 2),
        '/padding.wav': riff(fmt + b'JUNK' + struct.pack('<I', 3) + b'odd' + valid[36:]),
        '/align.wav': valid[:32] + struct.pack('<H', 2) + valid[34:],
        '/byterate.wav': valid[:28] + struct.pack('<I', 1) + valid[32:],
        '/extent.wav': valid[:4] + struct.pack('<I', len(valid) + 50) + valid[8:],
        '/badchunk.wav': riff(fmt + b'JUNK' + struct.pack('<I', 0xffffffff)),
    }
    fixtures.update(malformed)
    with tempfile.TemporaryDirectory(prefix='blood-wav-') as directory:
        image = Path(directory) / 'data.img'
        seed(image, fixtures)
        for name, stereo in [('mono8', False), ('mono48', False), ('stereo48', True), ('stereo44', True), ('changed', True), ('long', False)]:
            output, capture = boot(image, name, ['audio volume 100', 'audio unmute', f'audio play /{name}.wav', 'audio info'])
            assert 'AUDIO OK' in output[2], output[2]
            assert 'plays=1' in output[3], f'{name}: one completed file must count as one play: {output[3]}'
            check_signal(capture, stereo, (7000, 14000, 21000) if name == 'changed' else (6000, 12000, 18000))
        output, capture = boot(image, 'low', ['audio volume 25', 'audio unmute', 'audio play /stereo48.wav'])
        assert 'AUDIO OK' in output[-1], output[-1]
        check_signal(capture, True, (1500, 3000, 4500))
        output, capture = boot(image, 'muted', ['audio mute', 'audio play /stereo48.wav', 'audio info'])
        assert 'AUDIO OK' in output[1], output[1]
        assert max((abs(value) for frame in pcm(capture) for value in frame), default=0) <= 8, 'muted WAV emitted PCM'
        commands = ['audio volume 100'] + [f'audio play {name}' for name in malformed] + ['audio play /missing.wav', 'audio play /mono8.wav', 'audio play /mono8.wav', 'audio info']
        output, capture = boot(image, 'invalid-repeat', commands)
        output = output[1:]
        for name, result in zip(list(malformed) + ['/missing.wav'], output):
            assert 'AUDIO OK' not in result, f'{name}: invalid file accepted: {result}'
            expected = 'AUDIO file read failed' if name == '/missing.wav' else 'AUDIO unsupported or malformed WAV'
            assert expected in result, f'{name}: wrong failure diagnostic: {result}'
        assert all('AUDIO OK' in result for result in output[-3:-1]), 'playback failed after malformed input'
        assert 'plays=2' in output[-1], 'invalid WAV submitted DMA or repeated playback failed'
        check_signal(capture, False)
    print('WAV: BloodFS PCM16 mono/stereo 8/44.1/48k, sample conversion, file changes, mute, malformed/missing input and repeated AC97 playback passed')


if __name__ == '__main__':
    main()

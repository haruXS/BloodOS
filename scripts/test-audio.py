#!/usr/bin/env python3
"""Exercise the shipped audio CLI and inspect QEMU's actual AC97 PCM output."""
import array
import math
import os
from pathlib import Path
import select
import signal
import subprocess
import tempfile
import time
import wave

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / 'build/logs'
TIMEOUT = float(os.environ.get('AUDIO_TIMEOUT', '90'))


def run_case(name, commands, capture=None):
    args = ['./scripts/run-qemu.sh']
    env = {**os.environ, 'BLOOD_AUDIO': '1' if capture is not None else '0'}
    if capture is not None:
        env['BLOOD_AUDIO_WAV'] = str(capture)
    proc = subprocess.Popen(args, cwd=ROOT,
                            env=env,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, start_new_session=True)
    output = b''
    sent_at = None
    try:
        deadline = time.monotonic() + TIMEOUT
        while time.monotonic() < deadline:
            if select.select([proc.stdout], [], [], .1)[0]:
                block = os.read(proc.stdout.fileno(), 65536)
                if not block:
                    break
                output += block
            if sent_at is None and b'USER RING3 READY' in output:
                proc.stdin.write(commands.encode())
                proc.stdin.flush()
                sent_at = time.monotonic()
            # Let DMA finish and the backend drain before closing the WAV.
            if sent_at is not None and time.monotonic() - sent_at > 5:
                break
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=10)
        (LOGS / f'audio-{name}.log').write_bytes(output)
    assert sent_at is not None, f'{name}: guest did not reach userspace; see build/logs/audio-{name}.log'
    return output.decode(errors='replace')


def pcm_stats(path):
    with wave.open(str(path), 'rb') as wav:
        assert wav.getsampwidth() == 2, 'QEMU capture must be signed 16-bit PCM'
        assert wav.getnchannels() == 2, 'AC97 capture must be stereo'
        samples = array.array('h', wav.readframes(wav.getnframes()))
    if os.sys.byteorder != 'little':
        samples.byteswap()
    peak = max((abs(v) for v in samples), default=0)
    # Average energy over audible frames, avoiding backend startup silence.
    active = [v for v in samples if abs(v) > 8]
    rms = math.sqrt(sum(v * v for v in active) / len(active)) if active else 0
    return peak, rms


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='blood-audio-') as directory:
        captures = {}
        outputs = {}
        for name, commands in (
            ('full', 'audio info\raudio volume 100\raudio unmute\raudio test\raudio test\raudio info\r'),
            ('low', 'audio volume 25\raudio unmute\raudio test\raudio info\r'),
            ('muted', 'audio volume 100\raudio mute\raudio test\raudio info\r'),
        ):
            path = Path(directory) / f'{name}.wav'
            outputs[name] = run_case(name, commands, path)
            assert 'AUDIO ready AC97 48000Hz stereo s16' in outputs[name], f'{name}: AC97 not initialized'
            assert 'AUDIO OK' in outputs[name], f'{name}: audio CLI did not succeed'
            assert 'AUDIO timeout' not in outputs[name], f'{name}: DMA timed out'
            assert path.exists(), f'{name}: no QEMU WAV capture'
            captures[name] = pcm_stats(path)
            # Keep captures alongside logs so failures can be independently inspected.
            (LOGS / f'audio-{name}.wav').write_bytes(path.read_bytes())
        absent = run_case('absent', 'audio info\raudio test\raudio volume 25\raudio mute\raudio unmute\raudio volume 101\raudio volume -1\raudio volume x\raudio volume\raudio bogus\raudio info\r')
        full_peak, full_rms = captures['full']
        low_peak, low_rms = captures['low']
        mute_peak, _ = captures['muted']
        assert full_peak > 1000 and full_rms > 500, f'full volume is silent/too quiet: {captures}'
        assert low_peak > 20 and low_rms > 10, f'low volume is silent: {captures}'
        assert .20 <= low_peak / full_peak <= .30 and .20 <= low_rms / full_rms <= .30, f'25% volume is not linear PCM gain: {captures}'
        assert 'plays=2' in outputs['full'], 'repeated DMA playback did not complete'
        assert mute_peak <= 8, f'mute emits audible PCM: {captures}'
        assert 'AUDIO absent' in absent, 'absent device status missing'
        assert absent.count('audio info | audio test | audio mute | audio unmute | audio volume 0..100') >= 5, 'invalid audio commands were not rejected'
        assert 'AUDIO unavailable or invalid' in absent, 'absent-device operation did not report unavailable'
        assert 'panic' not in absent.lower(), 'absent-device operation panicked'
        print(f'Audio: AC97 PCM, volume scaling, mute and absent-device CLI passed ({captures})')


if __name__ == '__main__':
    main()

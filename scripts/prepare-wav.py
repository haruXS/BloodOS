#!/usr/bin/env python3
"""Prepare a short BloodOS WAV from user PCM16 audio, or original calibration noise.

Creates a NEW output only. Conversion averages channels and uses linear
interpolation; this small preview helper is not a production resampler.
"""
import argparse
import math
import os
import random
import struct
import wave
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument('--input', type=Path, help='user-provided uncompressed PCM16 WAV')
    source.add_argument('--calibration-noise', action='store_true', help='generate original seeded white noise (no music)')
    p.add_argument('--output', type=Path, required=True, help='new output path; never overwritten')
    p.add_argument('--rate', type=int, default=8000, help='output Hz, 8000..48000 (default 8000)')
    p.add_argument('--start', type=float, default=0, help='trim start in seconds')
    p.add_argument('--seconds', type=float, default=1, help='maximum duration (default 1 second)')
    a = p.parse_args()
    if not 8000 <= a.rate <= 48000 or not math.isfinite(a.start) or a.start < 0 or not math.isfinite(a.seconds) or a.seconds <= 0:
        p.error('rate must be 8000..48000; start >= 0 and seconds > 0 must be finite')
    # Clamp before multiplication: even finite floats can overflow when scaled.
    count = int(min(a.seconds, ((32768-44)//2)/a.rate)*a.rate)
    if count < 1: p.error('duration too short')
    if a.calibration_noise:
        if a.start: p.error('--start requires --input')
        rng = random.Random(0xB100D09)
        samples = [rng.randrange(-4096,4097) for _ in range(count)]
    else:
        with wave.open(str(a.input), 'rb') as w:
            if w.getsampwidth() != 2 or w.getcomptype() != 'NONE' or w.getnchannels() < 1:
                p.error('input must be uncompressed PCM16 WAV')
            rate, channels = w.getframerate(), w.getnchannels()
            if not 1 <= channels <= 8 or not 1 <= rate <= 192000:
                p.error('input must have 1..8 channels and a sample rate <= 192000 Hz')
            if a.rate > rate: p.error('--rate must not exceed input sample rate (downsample only)')
            if a.start >= w.getnframes()/rate: p.error('start is beyond input audio')
            start = int(a.start*rate)
            w.setpos(start)
            raw = w.readframes(min(w.getnframes()-start, math.ceil(count*rate/a.rate)+1))
        if len(raw) % (channels*2): p.error('input contains a truncated PCM frame')
        values = struct.unpack('<'+'h'*(len(raw)//2),raw)
        mono = [sum(values[i:i+channels])/channels for i in range(0,len(values),channels)]
        count = min(count, int(len(mono)*a.rate/rate))
        samples = []
        for i in range(count):
            pos=i*rate/a.rate; j=int(pos); frac=pos-j
            samples.append(round(mono[j]*(1-frac)+mono[min(j+1,len(mono)-1)]*frac))
        if not samples: p.error('input segment too short')
    payload=struct.pack('<'+'h'*len(samples),*samples)
    fd=os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'wb') as f:
            with wave.open(f,'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(a.rate); w.writeframes(payload)
    except BaseException:
        a.output.unlink(); raise
    print(f'Created {a.output}: PCM16 mono {a.rate} Hz, {len(samples)/a.rate:.3f}s, {44+len(payload)} bytes')


if __name__ == '__main__': main()

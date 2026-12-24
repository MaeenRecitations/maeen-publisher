#!/usr/bin/env python3
"""FILL LEVEL: is a repaired gap as quiet as the real pauses of the same recording?

  python filllevel.py --before RAW --after REPAIRED --proof verse-joins-proof.json > fill-level.txt
  python filllevel.py --before A.flac --after B.flac --window 4.869 5.051      (seconds, repeatable)

Why: full-band level hides the fault (rumble under 60 Hz masks it), and a fill that climbs to the
next word is heard as a swell. Each fill over --min-ms is read in 30 ms steps in two bands (over
60 Hz, 60-400 Hz). Version 2 (24 Dec, 11:36 AM): the reference is the LAST 90 ms of real sound before
the hole, because in many recordings a pause is an echo that dies away, not steady room sound.
  loudest: at most 4 dB over that reference (--up)
  quietest: at most 6 dB under it (--down), or under the quietest real 30 ms within --reach seconds
Those limits hold for the average of up to 90 ms; one single 30 ms step may be 3 dB further out,
because so short a piece of noise swings by itself (about 2 dB in the 60-400 Hz band).
--ref START END gives another piece of real sound as reference; say why in the report.
Needs numpy, scipy, ffmpeg. Measures only; it does not hear.
"""
import argparse, json, subprocess, sys
import numpy as np
from scipy.signal import butter, sosfiltfilt

ap = argparse.ArgumentParser()
ap.add_argument('--before', required=True); ap.add_argument('--after', required=True)
ap.add_argument('--proof'); ap.add_argument('--window', nargs=2, type=float, action='append', default=[])
ap.add_argument('--min-ms', type=float, default=50); ap.add_argument('--up', type=float, default=4)
ap.add_argument('--down', type=float, default=6); ap.add_argument('--reach', type=float, default=20)
ap.add_argument('--ref', nargs=2, type=float, help='seconds in RAW of a pause chosen by hand, for a place with NO PAUSE; say why in the report')
a = ap.parse_args()
SR = 44100

def load(p):
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', p, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, '<f4')

def db(x): return 20 * np.log10(np.sqrt(np.mean(np.square(x, dtype=np.float64))) + 1e-9)

BANDS = [butter(4, 60, 'hp', fs=SR, output='sos'), butter(4, [60, 400], 'bp', fs=SR, output='sos')]
STEP = int(.03 * SR)

def bands(x, t0, t1):
    """filtered slices with 0.3 s of margin, so long files need no full filtering"""
    m = int(.3 * SR); i, j = max(0, int(t0 * SR) - m), min(len(x), int(t1 * SR) + m)
    off = int(t0 * SR) - i; n = int(t1 * SR) - int(t0 * SR)
    return [sosfiltfilt(b, x[i:j].astype(np.float64))[off:off + n] for b in BANDS]

def steps(z): return np.array([db(z[k:k + STEP]) for k in range(0, len(z) - STEP + 1, STEP)])

def reference(x, t0, t1, wins):
    """(start, end, level per band, quietest real step per band); holes (under -90 dB) never count"""
    e = t0 - .002
    r = a.ref or (max(0, e - .0901), e)
    lev = [np.median(steps(z)) for z in bands(x, *r)]
    lo, hi = max(0, t0 - a.reach), min(len(x) / SR, t1 + a.reach)
    zz = [steps(z) for z in bands(x, lo, hi)]; tt = lo + np.arange(len(zz[0])) * .03
    ok = zz[0] > -90
    for p, q in wins: ok &= ~((tt + .03 > p - .03) & (tt < q + .03))
    return r[0], r[1], lev, [z[ok].min() if ok.any() else l for z, l in zip(zz, lev)]

B, A = load(a.before), load(a.after)
if abs(len(A) - len(B)) > 1: sys.exit('FILL LEVEL FAIL: the two files differ in length')
wins = [tuple(w) for w in a.window]
if a.proof:
    d = json.load(open(a.proof, encoding='utf-8'))
    wins += [(w['s0'] / d['sample_rate'], w['s1'] / d['sample_rate']) for w in d['windows']]
if not wins: sys.exit('FILL LEVEL FAIL: no windows given')
bad = done = 0; worst = -99.
for t0, t1 in sorted(wins):
    if (t1 - t0) * 1000 < a.min_ms: continue
    done += 1; p, q, ref, low = reference(B, t0, t1, wins)
    if min(ref) < -90:
        bad += 1; print(f'FAIL      {t0:9.3f}  {1000*(t1-t0):6.0f} ms  the sound before it is a hole too: widen the window or give --ref'); continue
    FA, FB = bands(A, t0, t1), bands(B, t0, t1); up = down = -99.
    keep = [k for k in range(max(1, len(FA[0]) // STEP))
            if db(FB[0][k * STEP:(k + 1) * STEP]) <= ref[0] - 6]          # elsewhere the original sounds by itself: not fill
    for z, r, l in zip(FA, ref, low):
        v = [db(z[k * STEP:(k + 1) * STEP]) for k in keep]
        for i in range(len(v)):
            m = 10 * np.log10(np.mean(10 ** (np.array(v[max(0, i - 1):i + 2]) / 10)))
            up = max(up, m - r, v[i] - r - 3); down = max(down, min(r, l) - m, min(r, l) - v[i] - 3)
    if not keep: up = down = 0.
    fail = up > a.up or down > a.down; bad += fail; worst = max(worst, up)
    print(f"{'FAIL' if fail else 'ok':9s} {t0:9.3f}  {1000*(t1-t0):6.0f} ms  loudest {up:+5.1f} dB, quietest {-down:+5.1f} dB  (reference {p:.3f}-{q:.3f}, {ref[0]:.0f} dB)")
res = 'PASS' if not bad else 'FAIL'
print(f'FILL LEVEL {res}: {done} fills over {a.min_ms:.0f} ms, {bad} fail, worst {worst:+.1f} dB (v2.1)')
sys.exit(res != 'PASS')

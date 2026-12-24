#!/usr/bin/env python3
"""FILL LEVEL: is a repaired gap as quiet as the real pauses of the same recording?

  python filllevel.py --before RAW --after REPAIRED --proof verse-joins-proof.json > fill-level.txt
  python filllevel.py --before A.flac --after B.flac --window 4.869 5.051      (seconds, repeatable)

Why: full-band level hides the fault (rumble under 60 Hz masks it), and a fill that climbs to the
next word is heard as a swell. Each fill over --min-ms is read in 30 ms steps in two bands (over
60 Hz, 60-400 Hz) and compared with the nearest real pause in RAW: at most 4 dB louder, 6 dB quieter.
The first 60 ms may be the dying echo: louder is allowed there if not louder than the 20 ms before
the gap. Needs numpy, scipy, ffmpeg. Measures only; it does not hear.
"""
import argparse, json, subprocess, sys
import numpy as np
from scipy.signal import butter, sosfiltfilt

ap = argparse.ArgumentParser()
ap.add_argument('--before', required=True); ap.add_argument('--after', required=True)
ap.add_argument('--proof'); ap.add_argument('--window', nargs=2, type=float, action='append', default=[])
ap.add_argument('--min-ms', type=float, default=50); ap.add_argument('--up', type=float, default=4)
ap.add_argument('--down', type=float, default=6); ap.add_argument('--reach', type=float, default=20)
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

def real_pause(x, t0, t1, wins):
    """nearest stretch of 120 ms+ outside every gap that is quiet and not a hole"""
    lo, hi = max(0, t0 - a.reach), min(len(x) / SR, t1 + a.reach)
    f, g = bands(x, lo, hi); n = len(f) // STEP
    lv = np.array([db(f[k * STEP:(k + 1) * STEP]) for k in range(n)])
    lg = np.array([db(g[k * STEP:(k + 1) * STEP]) for k in range(n)])
    tt = lo + np.arange(n) * .03
    voice = np.percentile(lv, 90)
    ok = (lv < voice - 22) & (lv > -75)
    for p, q in wins: ok &= ~((tt + .03 > p - .03) & (tt < q + .06))
    runs, k = [], 0
    while k < n:
        if ok[k]:
            e = k
            while e < n and ok[e]: e += 1
            if e - k >= 4: runs.append((min(abs(tt[k] - t1), abs(tt[e - 1] + .03 - t0)), k, e))
            k = e
        else: k += 1
    if not runs: return None
    d, k, e = min(runs)
    return d, tt[k], tt[e - 1] + .03, np.median(lv[k:e]), np.median(lg[k:e])

B, A = load(a.before), load(a.after)
if abs(len(A) - len(B)) > 1: sys.exit('FILL LEVEL FAIL: the two files differ in length')
wins = [tuple(w) for w in a.window]
if a.proof:
    d = json.load(open(a.proof, encoding='utf-8'))
    wins += [(w['s0'] / d['sample_rate'], w['s1'] / d['sample_rate']) for w in d['windows']]
if not wins: sys.exit('FILL LEVEL FAIL: no windows given')
bad = none = done = 0; worst = -99.
for t0, t1 in sorted(wins):
    if (t1 - t0) * 1000 < a.min_ms: continue
    done += 1; ref = real_pause(B, t0, t1, wins)
    if ref is None:
        none += 1; print(f'NO PAUSE  {t0:9.3f}  {1000*(t1-t0):6.0f} ms  no real pause within {a.reach:.0f} s, raise --reach'); continue
    dist, p, q, r1, r2 = ref
    f, g = bands(A, t0, t1); pre = [db(z[-int(.02 * SR):]) for z in bands(B, max(0, t0 - .05), t0)]
    # the last step stops 31 ms before the end when the original already rises there
    n = max(1, len(f) // STEP); up = down = -99.
    for k in range(n):
        s = slice(k * STEP, (k + 1) * STEP)
        orig = [db(z[s]) for z in bands(B, t0, t1)]
        for z, r, pr, o in zip((f, g), (r1, r2), pre, orig):
            v = db(z[s]); over = v - r
            if o > r - 6: continue                      # original sound is still there, not fill
            if k * .03 < .06 and v <= pr + 1: over = min(over, 0)
            up = max(up, over); down = max(down, r - v)
    fail = up > a.up or down > a.down; bad += fail; worst = max(worst, up)
    print(f"{'FAIL' if fail else 'ok':9s} {t0:9.3f}  {1000*(t1-t0):6.0f} ms  loudest {up:+5.1f} dB, quietest {-down:+5.1f} dB  (pause {p:.2f}-{q:.2f}, {dist:.1f} s away)")
res = 'PASS' if not bad and not none else 'FAIL'
print(f'FILL LEVEL {res}: {done} fills over {a.min_ms:.0f} ms, {bad} fail, {none} without a pause, worst {worst:+.1f} dB')
sys.exit(res != 'PASS')

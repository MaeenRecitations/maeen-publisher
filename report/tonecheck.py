#!/usr/bin/env python3
"""tonecheck.py FILES... [--jobs N]: finds held musical notes in a sound or video file. Read-only.
Counts narrow, steady peaks (60-4000 Hz) that stand >= 12 dB over their surroundings and last >= 1.5 s.
Wind, water, rain and room sound give none. Voices, birds and hums can give some: listen to those.
Output: file, held notes, loudest notes (Hz), share of the file that has held notes, level."""
import sys, subprocess, numpy as np, scipy.signal as ss
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import median_filter
SR = 16000
def an(p):
    x = np.frombuffer(subprocess.run(['ffmpeg','-nostdin','-v','error','-i',p,'-t','90','-map','0:a:0','-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout, np.float32)
    if len(x) < SR: return p, None
    if np.abs(x).max() < 1e-5: return p, 'silent'
    f, t, S = ss.stft(x, SR, nperseg=8192, noverlap=8192-2048, window='blackmanharris', boundary=None, padded=False)
    P = 20*np.log10(np.abs(S)+1e-9); k = (f>=60)&(f<=4000); P = P[k]; f = f[k]
    act = P.max(0) > -100
    D = P - median_filter(P, size=(61,1), mode='nearest')
    H = (D >= 12) & (P == np.maximum(np.maximum(P, np.roll(P,1,0)), np.roll(P,-1,0)))
    H = H | np.roll(H,1,0) | np.roll(H,-1,0)
    need = int(np.ceil(1.5*SR/2048)); notes = []; cover = np.zeros(P.shape[1], bool)
    for i in range(1, len(f)-1):
        run = 0
        for j in range(P.shape[1]+1):
            if j < P.shape[1] and H[i, j]: run += 1; continue
            if run >= need: notes.append((f[i], run*2048/SR, D[i, j-run:j].mean())); cover[j-run:j] = True
            run = 0
    out = []
    for n in sorted(notes, key=lambda n: -n[1]*n[2]):
        if all(abs(n[0]-o[0]) > 6 for o in out): out.append(n)
    rms = 10*np.log10((x**2).mean()+1e-12)
    return p, (len(out), [f'{n[0]:.0f}Hz/{n[1]:.1f}s/{n[2]:.0f}dB' for n in out[:5]], round(float(cover.mean()),2), round(float(rms),1))
if __name__ == '__main__':
    a = sys.argv[1:]; J = 4
    if '--jobs' in a: i = a.index('--jobs'); J = int(a[i+1]); del a[i:i+2]
    with ThreadPoolExecutor(J) as ex:
        for p, r in ex.map(an, a):
            if r is None or r == 'silent': print('NO SOUND ' if r else 'NO AUDIO ', p, flush=True); continue
            tag = 'TONES' if r[0] >= 2 and r[2] >= .15 else ('LOOK ' if r[0] else 'none ')
            print(tag, r[0], r[2], r[3], ' '.join(r[1]), p, sep=' | ', flush=True)

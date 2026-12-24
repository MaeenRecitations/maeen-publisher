#!/usr/bin/env python3
"""Verse joins gate: reads the six files of a surah and says PASS or what is wrong.
usage: joinspack.py FOLDER/<number> ...      (folders under reports/al-afasy-joins)
It checks that the files agree with each other. NOTE lines need no answer. ANSWER and WRONG lines go to the gate. It cannot hear the video; joincheck, mirrorcheck and the words check ran on the PC.
words-check.txt (23 Dec: words on screen = words heard) must hold these lines:
  FILE: <the video file name>
  VERSES: <checked> of <verses in the surah>
  BASMALA CARD: shown <yes|no>, heard <yes|no>
  LOWEST MATCH: <0 to 1> at verse <n>
  LISTEN: <verse and time, what was shown, what was heard>   (one line for each verse that is not certain)
  WORDS PASS   or   WORDS FAIL"""
import sys, os, re, json
V = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
allbad = 0
FN = r'\\((?:video[\w.]*?|\w+_s\d{3}_all)\.mov)'   # old name video*.mov, or <reciter>_murattal_s<number>_all.mov since 23 Dec
for d in sys.argv[1:]:
    n = int(os.path.basename(d.rstrip('/'))); bad = []; note = []; info = []
    R = lambda f: open(os.path.join(d, f), encoding='utf-8-sig').read()
    try: rep, J, mir = R('verse-joins-report.txt'), json.loads(R('verse-joins-proof.json')), R('mirrorcheck.txt')
    except Exception as e: print(f'{n:03d} FAIL cannot read: {e}'); allbad += 1; continue
    times = [float(x.split()[0]) for x in R('joins_video_times.txt').splitlines() if x.strip() and x[0] != '#']
    wt = R('verse-joins-windows.txt'); W = [tuple(map(float, l.split()[:2])) for l in wt.splitlines() if l.strip() and l[0] != '#']
    P = J['windows']; g = lambda p, s=rep: (re.search(p, s) or [None, None])[1]
    chk = g(r'joins checked: (\d+)') or g(r'joincheck: (\d+) verse joins checked')
    if not chk or int(chk) != V[n-1]-1 or J['joins'] != V[n-1]-1 or len(times) != V[n-1]-1: bad.append(f'joins checked {chk}, proof {J["joins"]}, times {len(times)}, verses need {V[n-1]-1}')
    if not (len(W) == len(P) == J['repaired'] == J['verify']['windows']): bad.append(f'repair lists differ: windows {len(W)}, proof {len(P)}, repaired {J["repaired"]}')
    sr = J['sample_rate']; intro = float(g(r'intro ([\d.]+)', wt) or 0)
    if not intro and W and P:   # no intro line: take it from the first repair; every other repair must then fit it
        intro = min(W)[0] - min(p['s0'] for p in P)/sr; info.append(f'no "intro" line; the repairs give {intro:.3f} s')
        if not 2 < intro < 6: bad.append(f'intro worked out as {intro:.3f} s')
    off = [w for w, p in zip(sorted(W), sorted(P, key=lambda p: p['s0'])) if abs(w[0]-intro-p['s0']/sr) > .01 or abs(w[1]-intro-p['s1']/sr) > .01]
    if off: bad.append(f'{len(off)} repair times do not match the proof, first {off[0]}')
    v = J['verify']
    if not v['ok'] or v['max_difference_outside_windows'] > 1.3e-7 or v['samples_compared'] != J['samples']: bad.append(f'proof outside the repairs: {v}')
    voice = [p for p in P if not (('synth' in p.get('fill', '') and (p['ms'] <= 100 or p.get('src_no_voice'))) or ('real pause' in p.get('fill', '') and p.get('src_no_voice')))]   # the voice-free source is a rule for fills over 100 ms
    if voice: bad.append(f'{len(voice)} fills not stated as voice-free (real pause sound, or generated room tone), first at {voice[0]["t"]} s')
    faint = [p for p in P if not p.get('src_no_voice') and p not in voice]
    if faint: info.append(f'{len(faint)} short generated fills (100 ms or less) shaped from a moment that is not proven voice-free; allowed')
    late = [p for p in P if p['src_loudest_db'] > p['voice_level_db']-15]
    if late: note.append(f'{len(late)} source windows less than 15 dB under the voice, first {late[0]["t"]} s ({late[0]["src_loudest_db"]} against {late[0]["voice_level_db"]})')
    if J['listed'] or g(r'unrepaired joins listed: (\d+)') != '0': note.append(f'unrepaired joins: {g(r"unrepaired joins listed: (.*)")} {str(J["listed"])[:300]}')
    if 'SYNC PASS' not in rep and not (re.search(r'^audio position: PASS', rep, re.M) and re.search(r'^audio position at the end: PASS', rep, re.M)): bad.append('no sync pass')
    jc = re.search(r'joincheck: (\d+) verse joins checked, (\d+) with.*?VERSE JOINS (\w+)', rep)
    if not jc or int(jc[1]) != V[n-1]-1 or jc[2] != '0' or jc[3] != 'PASS': bad.append(f'joincheck line: {jc and jc[0]}')
    if 'skip starts after that: yes' not in rep: bad.append('the skip at the end is not shown to start after the last word')
    vf = set(re.findall(FN, rep.split('joincheck:')[-1] + mir.split('traces')[0]))
    if len(vf) != 1: bad.append(f'joincheck and mirrorcheck name different files: {sorted(vf)}')
    wrong = [f for f in vf for m in [re.search(r'_s(\d{3})_all', f)] if m and int(m[1]) != n]
    if wrong: bad.append(f'file of another surah: {wrong}')
    fin = [l for l in mir.splitlines() if l.startswith('MIRROR') and '.mov:' in l]
    if not fin or not fin[0].startswith('MIRROR PASS') or f'{len(W)} repaired places' not in fin[0]: bad.append(f'mirrorcheck: {fin[0] if fin else "no line for the finished video"}')
    lis = [l for l in mir.splitlines() if l.startswith('LISTEN')]
    if lis: note.append(f'{len(lis)} LISTEN lines: ' + ' / '.join(l[25:120] for l in lis[:6]))
    if 'RESULT: PASS' not in rep: bad.append('the report does not say RESULT: PASS')
    try: fl = R('fill-level.txt')
    except Exception: fl = None; bad.append('fill-level.txt is missing (tools/filllevel.py, 24 Dec: no fill louder than the real pause)')
    if fl is not None and 'FILL LEVEL PASS' not in fl: bad.append('fill-level.txt does not say FILL LEVEL PASS')
    try: wd = R('words-check.txt')
    except Exception: wd = None; bad.append('words-check.txt is missing (words on screen = words heard)')
    if wd is not None:
        x = lambda p: re.search(p, wd, re.M)
        a, b, f = x(r'^VERSES: (\d+) of (\d+)'), x(r'^BASMALA CARD: shown (yes|no), heard (yes|no)'), x(r'^FILE: (?:.*[\\/])?([\w.]+\.mov)\s*$')
        if not a or int(a[1]) != V[n-1] or int(a[2]) != V[n-1]: bad.append(f'words check: {a and a[0]}, the surah has {V[n-1]} verses')
        if not b or b[1] != b[2]: bad.append(f'words check: {b[0] if b else "no BASMALA CARD line"}')
        if not f or f[1] not in vf: bad.append(f'words check names {f and f[1]}, the other checks {sorted(vf)}')
        if not x(r'^LOWEST MATCH: ') or not x(r'^WORDS PASS\s*$') or x(r'^WORDS FAIL'): bad.append('words check does not end in WORDS PASS with a LOWEST MATCH line')
        wl = re.findall(r'^LISTEN: .*', wd, re.M)
        if wl: note.append(f'words check, {len(wl)} places: ' + ' / '.join(l[8:120] for l in wl[:6]))
    longest = max((p['ms'] for p in P), default=0)
    print(f'{n:03d} {"FAIL" if bad else "PASS"}: {V[n-1]-1} joins, {len(P)} repairs, {J["repaired_seconds"]} s in all, longest {longest} ms, outside difference {v["max_difference_outside_windows"]:.2g}')
    for b in bad: print('   WRONG:', b)
    for b in note: print('   ANSWER:', b)
    for b in info: print('   NOTE:', b)
    print('   ->', 'SEND TO THE GATE with proof, not public yet' if bad or note else 'RECORD: may be written into the README as a pass by tool')
    allbad += bool(bad)
sys.exit(bool(allbad))

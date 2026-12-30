#!/usr/bin/env python3
"""One routine for every rolling load (person 10 Dec, review item 13). Run every 2-3 days from the posting thread.
usage: tools/load_all.py <from YYYY-MM-DD> <to YYYY-MM-DD> [--dry]
Loads, for the window, every gated series not yet in schedule.json:
  month 3 (package + no-cut + sky + sound-v4 overrides), tasbeeh, affirmations, 2nd daily book quote, A Moment with an Ayah.
Then: add_channels (telegram), extras (alt + first comment), pre-post checks. Media goes to $MEDIA_ROOT
(default: this repo's media/; maeen-media/media once the poster reads from there). Commit/push is done by the caller.
Media source priority for month-3 files (all gated):
  unified-c4c5/m3 (C4/C5 teal tawassul, gate PASS 11 Dec) > sky-glass/m3-swap > fixes-nocut/m3-sound34 > b3 sound-v4 branch > m3-unchanged sound-v4 branch > fixes-nocut/m3 > month-3 package."""
from datetime import datetime, timedelta, timezone
import json, os, re, sys, shutil, subprocess
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
I = '/mnt/project-files/instagram'
MR = os.environ.get('MEDIA_REPO', '/home/user/maeen-media')   # public repo served by Pages (poster reads it since PR 45)
MEDIA = os.path.join(MR, 'media')
a, b = sys.argv[1], sys.argv[2]; DRY = '--dry' in sys.argv
def mgit(*x, **k): return subprocess.run(['git', '-C', MR, *x], **k)
if not os.path.isdir(MR + '/.git'):
    subprocess.run(['git', 'clone', '-q', '--depth', '1', 'https://github.com/MaeenRecitations/maeen-media', MR], check=True)
else:   # history is reset every Sunday: always start from the current tip
    mgit('fetch', '-q', '--depth', '1', 'origin', 'main', check=True); mgit('reset', '-q', '--hard', 'origin/main', check=True)
B3 = ('claude/b3-v4-1796817958', 'sound/b3-v4/')
UNCH = ('claude/sound-m3-unchanged-1796816648', 'sound/m3-unchanged-v4/')
TR = f'{I}/tawassul-reel-build/gated/'   # gate-passed tawassul Reels (Stage B), named <date>-<hhmm>-<code>.mp4
TR2 = f'{I}/tawassul-reel-build/gated2/'   # 21 Dec re-layout (two-screen, lh 2.2; his 9 AM screenshot ask): wins over gated/ where present
def _lufs(f):
    e = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-map', '0:a:0', '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', e); return float(m[-1]) if m else None
SWAP = '/mnt/project-files/quality-gate/swap-2026-12-21/'   # gate re-layout builds (his card 21 Dec "Rebuild all of them"); gate can't push staging branches
def gated_swap(kind, iid, fallback):
    """Use the gate's fixed build for this id if the ledger (state/gate.json) records a Stage B pass for it; else the staging file."""
    f = f'{SWAP}{kind}/{iid}.mp4'
    try: ok = json.load(open(os.path.join(R, 'state/gate.json')))['items'].get(iid, {}).get('stage') == 'B'
    except Exception: ok = False
    if os.path.exists(f):
        v = _lufs(f) if ok and kind == 'affirmations' else None   # Notes are silent (person 22 Dec): a voiced build (~-30) must never load
        if v is not None and v > -42: print(f'{kind}: fixed build for {iid} is voiced ({v} LUFS), using staging'); return fallback
        if ok: return f
        print(f'{kind}: fixed build for {iid} has no ledger pass yet, using staging')
    return fallback
def trsrc(name): return TR2 + name if os.path.exists(TR2 + name) else TR + name
AFF = ('https://github.com/MaeenRecitations/maeen-media.git', 'staging/affirmations', 'affirmations/')
BQR = ('https://github.com/MaeenRecitations/maeen-media.git', 'staging/bookquote-reel')   # gate-passed book quote Reels (Stage B 12 Dec), bookquote-reel/<date>-2pm|5pm.mp4
def L(p):
    d = json.load(open(p)); return d if isinstance(d, list) else d.get('items', d)
_bq = []
NEW = '2027-01-04'   # from this date every month-3 and book quote Reel must be a gate rebuild (spacing + header, gate 22 Dec)
STR_IDS = {'m3-' + e['slot_id'] for e in L(os.path.join(R, 'tools/strangers-swap.json'))}   # these get their strangers Reel later in this run, the m3 file never posts
def rebuilt(it, rel, own_id=True):
    """The gate's rebuilt file for rel, only with a Stage B ledger pass (for this item id if own_id); else False: slot left out and printed."""
    led = json.load(open(os.path.join(R, 'state/gate.json')))['items']
    g = [led.get(it['id'], {})] if own_id else led.values()
    if os.path.exists(SWAP + rel) and any(x.get('stage') == 'B' and rel in (x.get('files') or {}) for x in g): return SWAP + rel
    print(f"HELD BACK: {it['id']} ({it['when'][:16]}, {rel}) has no rebuilt Reel with a gate pass, slot left out"); return False
def bqreel(it, tag):
    """Book quote carousel -> its gated nature glass Reel, if one exists (person 12 Dec: Reels replace carousels once gated)."""
    d = it['when'][:10]
    if d >= NEW:   # never the old Reel or the carousel
        rel = f'bookquote-reel/{d}-{tag}.mp4'; f = rebuilt(it, rel, own_id=False)   # by file: the 10:30 item is m3-<date>-1400 here
        if f: it['files'] = [rel]; it['kind'] = 'reel'; it.pop('alt', None)
        return f
    tmp = '/tmp/bqreel-media'
    if not _bq:
        if os.path.isdir(tmp):
            subprocess.run(['git', '-C', tmp, 'fetch', '-q', '--depth', '1', 'origin', BQR[1]], check=True)
            subprocess.run(['git', '-C', tmp, 'reset', '-q', '--hard', 'FETCH_HEAD'], check=True)
        elif subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', BQR[1], BQR[0], tmp], capture_output=True).returncode:
            print('bookquote Reels: staging branch not available, carousels kept')
        _bq.append(1)
    f = f"{tmp}/bookquote-reel/{it['when'][:10]}-{tag}.mp4"
    if not os.path.exists(f): return None
    it['files'] = [f"bookquote-reel/{it['when'][:10]}-{tag}.mp4"]; it['kind'] = 'reel'; it.pop('alt', None)
    return f

def git(*a, **k): return subprocess.run(['git', '-C', R, *a], capture_output=True, **k)
def inwin(it): return a <= it['when'][:10] <= b
sp = os.path.join(R, 'schedule.json'); sched = json.load(open(sp)); have = {i['id'] for i in sched['items']}
added = []; copied = 0

def put(src_bytes_or_path, rel):
    global copied
    dst = os.path.join(MEDIA, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
    if isinstance(src_bytes_or_path, bytes): open(dst, 'wb').write(src_bytes_or_path)
    else: shutil.copyfile(src_bytes_or_path, dst)
    copied += 1

def add(it):
    it.setdefault('platforms', ['instagram', 'facebook'])
    for k in ('key', 'style'): it.pop(k, None)
    sched['items'].append(it); have.add(it['id']); added.append(it['id'])

# ---------- month 3 ----------
def branch_file(br, path):
    r = git('show', f'origin/{br}:{path}')
    return r.stdout if r.returncode == 0 else None
def m3():
    git('fetch', '-q', 'origin', B3[0], UNCH[0])
    sky = {x['replaces'][6:]: os.path.join(I, x['staged']) for x in L(f'{I}/sky-glass/m3-swap/manifest.json')}
    b3m = json.loads(branch_file(B3[0], B3[1] + 'manifest.json') or b'[]')
    b3 = {x['package_path'][6:]: B3[1] + x['file'] for x in b3m}
    um = json.loads(branch_file(UNCH[0], 'sound/m3-unchanged-v4-manifest.json') or b'[]')
    um = um if isinstance(um, list) else um.get('items', [])
    unch = {x['package_path'][6:]: x.get('file') or UNCH[1] + x['package_path'][6:] for x in um}
    nc = {x['id']: x for x in L(f'{I}/fixes-nocut/m3/manifest.json')}
    def src(rel):
        if 'friday-car' in rel and rel.endswith('-end.jpg'): return SWAP + 'm3/2027-01-08/1100-friday-car-v2-4-end.jpg'   # current end card with the app icons (gate, 25 Dec)
        for p in (f'{I}/unified-c4c5/m3/{rel}', sky.get(rel), f'{I}/branding/end-cards/v2-platforms/carousel-swap/m3pkg/{rel}', f'{I}/fixes-nocut/m3-sound34/{rel}'):   # end card v2 (gate PASS 11 Dec) first
            if p and os.path.exists(p): return p
        if rel in b3: return branch_file(B3[0], b3[rel])
        if rel in unch:
            f = branch_file(UNCH[0], unch[rel] if unch[rel].startswith('sound/') else UNCH[1] + rel)
            if f: return f
        for p in (f'{I}/fixes-nocut/m3/{rel}', f'{I}/month-3/media/{rel}'):
            if os.path.exists(p): return p
        raise SystemExit(f'no source for {rel}')
    new = json.load(open(os.path.join(R, 'tools/m3-replaced.json')))
    sd = json.load(open(os.path.join(R, 'tools/special-days.json')))   # special-day Reels take 8:30 PM on their day (person, 24 Dec)
    for it in L(f'{I}/month-3/schedule-items-m3.json'):
        if it['id'] in sd['replaced']: continue
        it = dict(it); it['when'] = sd['moved'].get(it['id'], it['when'])
        if not inwin(it) or it['id'] in have: continue
        if it['id'] in new: it.update(new[it['id']]); it.pop('alt', None)   # 18 duaas he had already posted by hand -> new ones (his card 25 Dec)
        elif it['id'] in nc:
            x = nc[it['id']]; it['files'] = x['new_files']; it['caption'] = x['new_caption']
            it['caption_fb'] = x.get('new_caption_fb') or it.get('caption_fb')
        if it.get('slot') in ('Tawassul morning', 'Tawassul late night'):   # nature glass tawassul Reel replaces the carousel once gated (person OK 12 Dec)
            m = re.search(r'(\d{4})-tawassul-([mn]\d+)', it['files'][0])
            r = m and f"{it['when'][:10]}-{m.group(1)}-{m.group(2)}"
            if r and os.path.exists(trsrc(r + '.mp4')):
                it['files'] = [f'tawassul-reel/{r}.mp4']; it['kind'] = 'reel'; it.pop('alt', None)
        bq = bqreel(it, '2pm') if it.get('slot') == 'Book quote' else None
        if bq is False: continue
        rb = None
        if it['when'][:10] >= NEW and not bq and it['id'] not in STR_IDS and it['files'][0].endswith('.mp4') and not it['files'][0].startswith('tawassul-reel/'):
            rb = rebuilt(it, it['files'][0])
            if not rb: continue
        for f in it['files']:
            if it['id'] in STR_IDS: continue   # its strangers file is already in media/strangers/
            if not DRY: put(bq or rb if bq or rb else trsrc(os.path.basename(f)) if f.startswith('tawassul-reel/') else src(f), f)
        add(it)

# ---------- tasbeeh (from tasbeeh-counter/beads-v1/load.py) ----------
def tasbeeh():
    S = f'{I}/tasbeeh-counter/series/'
    tpl = {d: [i for i in sched['items'] if i['id'] == k][0] for d, k in (('subhan', 'tasbeeh-2026-12-08'), ('istighfar', 'tasbeeh-2026-12-09'))}
    for d in ('hawqala', 'tahlil'):
        c = open(f'{I}/tasbeeh-counter/beads-v1/caption-{d}.txt').read().strip(); tpl[d] = dict(caption=c, caption_fb=c.rsplit('\n\n', 1)[0])
    for p in json.load(open(S + 'plan.json')):
        iid = 'tasbeeh-' + p['date']
        if not (a <= p['date'] <= b) or iid in have: continue
        n = p['name']; src = S + n + '.mp4'; assert os.path.exists(src), n
        if not DRY:
            out = os.path.join(MEDIA, f'tasbeeh/{n}.mp4'); os.makedirs(os.path.join(MEDIA, 'tasbeeh/story'), exist_ok=True)
            enc = ['-c:v', 'libx264', '-preset', 'slow', '-crf', '22', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart']
            # end card v2 on every post (person 12 Dec 9:07 PM): gated tasbeeh + 3.1 s card tail (tasend.py, gate PASS 12 Dec)
            subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tasend.py'), src, out], check=True)
            if 'teal-jade' in n or 'aqua-teal' in n:   # these two looks carry navy in their dark corners (gate 17 Dec): de-navy LUT, audio copied
                cube = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'endcard/denavy4.cube'); tmp = out + '.dn.mp4'
                subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', out, '-map', '0', '-vf', f'lut3d={cube},colorbalance=rs=0.03:gs=0.01:bs=-0.03,format=yuv420p', '-c:v', 'libx264', '-preset', 'slow', '-crf', '20', '-maxrate', '12M', '-bufsize', '24M', '-c:a', 'copy', '-movflags', '+faststart', tmp], check=True)
                os.replace(tmp, out)
            for k, (ss, t) in enumerate(((0, 42), (42, 42), (84, 50)), 1):   # Stories cut from the carded file: part 3 ends on the card
                subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(ss), '-i', out, '-t', str(t), *enc, os.path.join(MEDIA, f'tasbeeh/story/{n}-{k}.mp4')], check=True)
        T = tpl[p['dhikr']]; key = f"tasbeeh-{p['dhikr']}-{p['date'].replace('-', '')}"
        it = dict(id=iid, when=f"{p['date']}T{p['time']}:00+03:00", slot='Tasbeeh counter (daily)', kind='reel', files=[f'tasbeeh/{n}.mp4'],
                  caption=T['caption'], caption_fb=T['caption_fb'], content_key=key, platforms=['instagram', 'facebook'])
        add(it)
        add(dict(it, id=iid + '-story', slot='Tasbeeh counter story (3 parts, Stories max 60 s)', kind='carousel', platforms=[],
                 story_after_minutes=0, content_key=key + '-story', files=[f'tasbeeh/story/{n}-{k}.mp4' for k in (1, 2, 3, 3)]))

    # tasbeeh v2 (person approved 20 Dec 2026): 16 unique looks, every 3rd day 22 Dec-5 Feb. Files in
    # tasbeeh-counter/v2/final/ already carry the v2 end card and gated sound: byte copy, Stories cut like v1.
    V = f'{I}/tasbeeh-counter/v2/'
    for p in (json.load(open(V + 'plan.json')) if os.path.exists(V + 'plan.json') else []):
        iid = 'tasbeeh-' + p['date']
        if not (a <= p['date'] <= b) or iid in have: continue
        n = p['name']; src = V + 'final/' + n + '.mp4'; assert os.path.exists(src), n
        if not DRY:
            os.makedirs(os.path.join(MEDIA, 'tasbeeh/v2/story'), exist_ok=True); out = os.path.join(MEDIA, f'tasbeeh/v2/{n}.mp4'); shutil.copyfile(src, out)
            enc = ['-c:v', 'libx264', '-preset', 'slow', '-crf', '22', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart']
            for k, (ss, t) in enumerate(((0, 42), (42, 42), (84, 50)), 1):
                subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(ss), '-i', out, '-t', str(t), *enc, os.path.join(MEDIA, f'tasbeeh/v2/story/{n}-{k}.mp4')], check=True)
        key = f"tasbeeh-{p['dhikr']}-{p['date'].replace('-', '')}"
        it = dict(id=iid, when=f"{p['date']}T{p['time']}:00+03:00", slot='Tasbeeh counter (every 3rd day, v2)', kind='reel', files=[f'tasbeeh/v2/{n}.mp4'],
                  content_key=key, platforms=['instagram', 'facebook'], **p['text'])
        add(it)
        add(dict(it, id=iid + '-story', slot='Tasbeeh counter story (3 parts, Stories max 60 s)', kind='carousel', platforms=[],
                 story_after_minutes=0, content_key=key + '-story', files=[f'tasbeeh/v2/story/{n}-{k}.mp4' for k in (1, 2, 3, 3)]))

# ---------- affirmations (captions from affirmations/kit/load.py) ----------
def affirmations():
    A = f'{I}/affirmations/'
    S = {i['n']: i for f in ('set2.json', 'set3.json') for i in json.load(open(A + f))}
    P = json.load(open(A + 'plan2.json')) + json.load(open(A + 'plan3.json'))
    LOW = "If the heaviness won't lift, please talk to someone you trust or a doctor. Asking for help is not weak faith."
    def cap(i, fb=False):
        q = i['kind'] == 'q'; A_ = i.get('cap_anc_ar') or i['anc_ar']; anc = f"﴿{A_}﴾" if q else f"«{A_}»"
        t = [i['aff_ar'], '', f"{anc} ({i['src_ar']})", '', i['aff_en'], '', (i['anc_en'] if '"' in i['anc_en'] else '"' + i['anc_en'] + '"') + f" ({i['src_en']})"]
        if i.get('low_mood'): t += ['', LOW]
        t += ['', "Save it for a heavy day, and send it to someone who needs it today. Follow Ma'een for a note for your heart, every morning and every night."]
        if not fb: t += ['', '#رسالة_لقلبك #ذكر #إيمان #islamicreminder #maeen']
        return '\n'.join(t)
    hold = set(json.load(open(os.path.join(os.path.dirname(__file__), 'aff_hold.json'))))   # ids waiting on a gate re-pass
    todo = [p for p in P if a <= p['date'] <= b and p['id'] not in have and p['id'] not in hold]
    if not todo: return
    tmp = '/tmp/aff-media'
    if os.path.isdir(tmp):   # always use the branch tip (fixed files are pushed to the same paths)
        subprocess.run(['git', '-C', tmp, 'fetch', '-q', '--depth', '1', 'origin', AFF[1]], check=True)
        subprocess.run(['git', '-C', tmp, 'reset', '-q', '--hard', 'FETCH_HEAD'], check=True)
    else:
        r = subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', AFF[1], AFF[0], tmp], capture_output=True)
        if r.returncode: print('affirmations: staging branch not available yet, skipped'); return
    for p in todo:
        f = gated_swap('affirmations', p['id'], f"{tmp}/{AFF[2]}{p['id']}.mp4")   # voiced copies still come later from voiced.py
        if not os.path.exists(f): print('affirmations: missing', p['id']); continue
        if not DRY: put(f, f"affirmations/{p['id']}.mp4")
        i = S[p['n']]
        add(dict(id=p['id'], when=f"{p['date']}T{p['time']}:00+03:00", slot='A Note for Your Heart (morning)' if p['slot'] == 'AM' else 'A Note for Your Heart (night)',
                 kind='reel', files=[f"affirmations/{p['id']}.mp4"], caption=cap(i), caption_fb=cap(i, True),
                 content_key=f"affirmation-set{3 if p['n'] > 100 else 2}-{p['n']}", platforms=['instagram', 'facebook', 'instagram-story']))

# ---------- «أَبْشِرْ» / Abshir (5:30 PM daily Reel, 16 Dec-7 Feb; person OK 12 Dec 4:41 PM; gate Stage B PASS 54/54) ----------
ABS = ('https://github.com/MaeenRecitations/maeen-media.git', 'staging/abshir')
def abshir():
    T = f'{I}/trust-series/'
    P = json.load(open(T + 'plan.json')); C = json.load(open(T + 'captions.json'))
    todo = [p for p in P if a <= p['date'] <= b and p['id'] not in have]
    if not todo: return
    tmp = '/tmp/abshir-media'
    if os.path.isdir(tmp):
        subprocess.run(['git', '-C', tmp, 'fetch', '-q', '--depth', '1', 'origin', ABS[1]], check=True)
        subprocess.run(['git', '-C', tmp, 'reset', '-q', '--hard', 'FETCH_HEAD'], check=True)
    else:
        r = subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', ABS[1], ABS[0], tmp], capture_output=True)
        if r.returncode: print('abshir: staging branch not available, skipped'); return
    for p in todo:
        f = gated_swap('abshir', p['id'], f"{tmp}/abshir/{p['id']}.mp4")
        if not os.path.exists(f): print('abshir: missing', p['id']); continue
        if not DRY: put(f, f"abshir/{p['id']}.mp4")
        c = C[p['id']]; assert c['when'][:16] == f"{p['date']}T{p['time']}", p['id']
        add(dict(id=p['id'], when=f"{p['date']}T{p['time']}:00+03:00", slot='Abshir (daily Reel)', kind='reel', files=[f"abshir/{p['id']}.mp4"],
                 caption=c['caption'], caption_fb=c['caption_fb'], content_key=f"abshir-{p['n']}", platforms=['instagram', 'facebook', 'instagram-story']))

# ---------- 2nd daily book quote ----------
def bookquote2():
    W = f'{I}/book-quotes/second-daily/weeks2-9/'
    for it in L(W + 'schedule-items.json'):
        if not inwin(it) or it['id'] in have: continue
        d = it['when'][:10]; it = dict(it); bq = bqreel(it, '5pm')
        if bq is False: continue
        for k, f in enumerate(it['files'], 1):
            if not DRY: put(bq if bq else f'{W}{d}/{os.path.basename(f)}', f)
        add(it)

# ---------- A Moment with an Ayah ----------
def moment():
    W = f'{I}/illuminated-ayah/series-1/'
    for it in L(W + 'load-items-15dec-7feb.json'):
        if not inwin(it) or it['id'] in have: continue
        for f in it['files']:
            if not DRY and not os.path.exists(os.path.join(MEDIA, f)): put(W + 'web/' + os.path.basename(f), f)
        add(dict(it))

PARKED = 'parked/media'   # maeen-media branch (22 Dec): far-ahead verse Reels wait here, so the Pages site stays small enough to deploy (6.8 GB timed out)
def unpark():
    """Bring back every scheduled file due up to the end of the window that is not on main but is parked. Stops the load if one is nowhere."""
    need = sorted({f for i in sched['items'] if i['id'] not in added and a <= i['when'][:10] <= b for f in i['files'] if not os.path.exists(os.path.join(MEDIA, f))})
    if not need: print('unparked: 0'); return
    mgit('fetch', '-q', '--depth', '1', 'origin', PARKED, check=True)
    tree = set(mgit('ls-tree', '-r', '--name-only', '-z', 'FETCH_HEAD', capture_output=True, text=True).stdout.split('\0'))
    lost = [f for f in need if 'media/' + f not in tree]
    if lost: sys.exit(f'unpark: scheduled files on neither main nor {PARKED}: {lost}')
    if not DRY: mgit('checkout', 'FETCH_HEAD', '--', *['media/' + f for f in need], check=True)
    print(f"unparked: {len(need)}{' (dry)' if DRY else ''}", *need)

for step in (m3, tasbeeh, affirmations, abshir, bookquote2, moment):
    n0 = len(added); step(); print(f'{step.__name__}: +{len(added) - n0}')
unpark()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import strangers   # "for the strangers" run 1 takes its 10:30 PM slots (person 14 Dec)
print('strangers swap:', strangers.apply([i for i in sched['items'] if i['id'] in added]))
import retime   # respaced timetable from 19 Dec (person's card 16 Dec)
print('retimed:', retime.apply(sched['items']))
print('for-you moved for lit-book:', retime.bump_foryou(sched['items']))
import to_reel   # Moment with an Ayah + single duaa image posts -> their gated Reels (his tick 23 Dec)
print('images to Reels:', to_reel.apply(sched['items'], MEDIA, json.load(open(os.path.join(R, 'state/gate.json')))['items'], _lufs, set(added), json.load(open(os.path.join(R, 'state/posted.json'))).get('done', {}), dry=DRY))
if DRY: print('dry run: nothing written', len(added)); sys.exit()
json.dump(sched, open(sp, 'w'), ensure_ascii=False, indent=1)
subprocess.run([sys.executable, os.path.join(R, 'add_channels.py'), sp, '--from', a, '--only', 'telegram', '--write'], check=True)
subprocess.run([sys.executable, os.path.join(R, 'add_channels.py'), sp, '--from', a, '--only', 'threads', '--write'], check=True)   # Threads live 10 Dec
subprocess.run([sys.executable, os.path.join(R, 'tools/extras.py'), sp, a], check=True)
subprocess.run([sys.executable, os.path.join(R, 'tools/stories.py'), sp, max(a, datetime.now(timezone(timedelta(hours=3))).isoformat(timespec='seconds')), '--write'], check=True)   # 5 Stories a day at the prayer times (person, 12 Dec)
subprocess.run([sys.executable, os.path.join(R, 'tools/crosslinks.py'), sp, a, '--write'], check=True)   # cross-platform line (11 Dec, gated)
# Reel sound 80% lower (person 16 Dec 2:40 PM, "Every Ma'een Reel"): 0.2x gain on any loaded Reel still at the old level
# (> -42 LUFS). Video stream copied; already-quiet files are left alone. The gate's soundcheck targets match (-48 bed-only).
if not DRY:
    _quiet = 0
    for rel in sorted({f for it in json.load(open(sp))['items'] if it['id'] in added for f in it['files'] if f.endswith('.mp4')}):
        f = os.path.join(MEDIA, rel); v = _lufs(f) if os.path.exists(f) else None
        tas = 'tasbeeh' in rel   # tasbeeh: clicks dominate integrated LUFS (old -27.4, quiet -41.4); judged by the gap bed
        if v is None or v <= (-34 if tas else -42): continue
        g = -14.0 if tas else min(-14.0, -48.0 - v)   # louder-than-standard files go all the way to -48
        tmp = f + '.q.mp4'   # HP 120 keeps low energy under 1% after AAC (gate 16 Dec: m3 f50 failed at 1.0% with plain 0.2x)
        subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', f, '-map', '0', '-c:v', 'copy', '-af', f'highpass=f=120,volume={g:.1f}dB', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', tmp], check=True)
        os.replace(tmp, f); _quiet += 1
    print(f'sound 0.2x: {_quiet} Reel files')
    # AI-voice Reels (his ask 12 Dec "replace non-voice ASAP"; gate Stage B PASS 18 Dec): swapped in AFTER the sound step
    import voiced; _d = json.load(open(sp)); _st = json.load(open(os.path.join(R, 'state/posted.json'))).get('done', {})
    _sw, _si = voiced.apply(_d['items'], MEDIA, _st); json.dump(_d, open(sp, 'w'), ensure_ascii=False, indent=1)
    print(f'voiced: {len(_sw)} files swapped in, {len(_si)} left silent')
    import tgcopy; tgcopy.run(_d['items'], MEDIA, a, b); json.dump(_d, open(sp, 'w'), ensure_ascii=False, indent=1)   # lighter, checked Telegram copies of Reels over 50 MB
    import threads_short; _n, _odd = threads_short.apply(_d['items'], datetime.now(timezone(timedelta(hours=3))).isoformat(), _st); json.dump(_d, open(sp, 'w'), ensure_ascii=False, indent=1)
    _tbad = list(threads_short.bad); print(f'Threads short text: {_n} items', *_odd)   # one short post, no replies (person, 30 Dec); runs last, over everything still to post
# pre-post checks (same rules the poster applies) + every file present
sys.path.insert(0, R); os.environ.setdefault('META_PAGE_TOKEN', 'x')
import importlib; pub = importlib.import_module('publish')
sched = json.load(open(sp)); bad = [(x, ['Threads short text lost a line that must stay']) for x in _tbad]
for it in sched['items']:
    if it['id'] not in added: continue
    miss = [f for f in it['files'] if not os.path.exists(os.path.join(MEDIA, f))]
    errs = ([] if it['id'].endswith('-story') else pub.checks(it, {'done': {}, 'keys': {}}, MEDIA)) + [f'missing {m}' for m in miss]
    if errs: bad.append((it['id'], errs))
print(f'loaded {len(added)} items, {copied} files; problems: {len(bad)}')
if not bad and '--no-push' not in sys.argv:
    mgit('add', '-A', 'media', check=True)
    if mgit('diff', '--cached', '--quiet').returncode:
        mgit('commit', '-qm', f'load {a}..{b}: {len(added)} items', check=True)
        for t in range(4):
            if mgit('-c', 'push.negotiate=true', 'push', '-q', 'origin', 'HEAD:main').returncode == 0: print('media pushed'); break
            mgit('pull', '-q', '--rebase', '--depth', '1', 'origin', 'main')
        else: sys.exit('media push failed')
for x in bad[:20]: print(' ', x)
_sn = '/mnt/project-files/youtube-api/shorts-new'   # rolling list of new Shorts for the YouTube thread (16 Dec)
if os.path.isdir(_sn): subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shorts_new.py'), sp, _sn + '/list.json'])
_s11 = '/mnt/project-files/youtube/shorts-11-a-day'   # Reels for his 11 daily Shorts (24 Dec); needs the gate's pass, so re-run it after the gate records a load
if os.path.isdir(_s11): subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shorts_11.py'), sp, _s11 + '/list.json'])
sys.exit(1 if bad else 0)

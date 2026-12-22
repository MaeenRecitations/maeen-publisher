"""Ma'een AI-voice Reels (his ask 12 Dec 5:54 PM "replace non-voice ASAP"; gate Stage B PASS 18 Dec, voiced-v2-stageB.tsv).
Swaps the voiced file in at the same media path, sets ai_label (Meta "AI info") and adds the AI-voice line to the
Facebook and Threads text. Only files whose FIRST use (any item, Stories included) is >= 48 h ahead, and never a posted item.
  python3 tools/voiced.py schedule.json <media_root> [--write] [--ids id1,id2]
load_all.py calls apply() after its sound step, so voiced files are never turned down to the -48 bed level."""
import json, os, shutil, sys
from datetime import datetime, timedelta, timezone

V = '/mnt/project-files/ai-voice/voiced-reels/'
LINE = 'صَوْتُ السَّرْدِ مَصْنُوعٌ بِأَدَوَاتِ الذَّكَاءِ الِاصْطِنَاعِيِّ.\nNarration voice made with AI tools.'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from categories import may_voice
BH = timezone(timedelta(hours=3))

HOLD_F = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'voiced_hold.json')
HOLD = set(json.load(open(HOLD_F))['files']) if os.path.exists(HOLD_F) else set()

PAUSED = True   # person 22 Dec 10:41 AM, card "Test on توسل only": the voiced tawassul Reels already loaded (to 3 Jan) post as they are, no new voiced file is swapped in until he decides on 2-3 Jan

def voiced_src(rel):
    if PAUSED: return None
    if rel in HOLD: return None
    if rel.startswith('tawassul-reel/'): p = V + 'tawassul2/' + os.path.basename(rel)   # two-screen layout only (gate 22 Dec); tawassul/ = old tight-line layout, never load
    else: return None   # person 22 Dec 7:36 AM: voice only on duaa and adhkar Reels; Notes (affirmations) are never voiced
    return p if os.path.exists(p) else None

def u16(s): return len(s.encode('utf-16-le')) // 2

def add_line(it):
    if 'caption_fb' in it and 'facebook' in it.get('platforms', []) and LINE not in it['caption_fb']:
        c = it['caption_fb'].rstrip(); parts = c.rsplit('\n\n', 1)
        if len(parts) == 2 and parts[1].lstrip().startswith('#'): it['caption_fb'] = parts[0] + '\n\n' + LINE + '\n\n' + parts[1]
        else: it['caption_fb'] = c + '\n\n' + LINE
    if 'threads_text' in it and 'threads' in it.get('platforms', []):
        allt = [it['threads_text']] + it.get('threads_more', [])
        if not any(LINE in t for t in allt):
            if 'threads_more' in it and it['threads_more']:
                last = it['threads_more'][-1]
                if u16(last + '\n\n' + LINE) <= 500: it['threads_more'][-1] = last + '\n\n' + LINE
                else: it['threads_more'].append(LINE)
            elif u16(it['threads_text'] + '\n\n' + LINE) <= 500: it['threads_text'] += '\n\n' + LINE
            else: it['threads_more'] = [LINE]

def apply(items, media, posted_keys=(), ids=None, now=None, write=True):
    now = now or datetime.now(BH); cut = now + timedelta(hours=48)
    posted_ids = {k.split(':')[0] for k in posted_keys}
    uses = {}
    for it in items:
        for f in it.get('files', []): uses.setdefault(f, []).append(it)
    swapped, silent = [], []
    for rel, its in sorted(uses.items()):
        src = voiced_src(rel)
        if not src: continue
        first = min(datetime.fromisoformat(i['when']) for i in its)
        if ids and not any(i['id'] in ids for i in its): continue
        if not all(may_voice(i) for i in its): silent.append(rel); continue   # his category list, 22 Dec
        if first < cut or any(i['id'] in posted_ids for i in its): silent.append(rel); continue
        dst = os.path.join(media, rel)
        if write:
            os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(src, dst)
        for i in its:
            if i['kind'] == 'reel' and not i['id'].endswith('-story'): i['ai_label'] = True
            add_line(i)
        swapped.append(rel)
    return swapped, silent

if __name__ == '__main__':
    sp, media = sys.argv[1], sys.argv[2]; w = '--write' in sys.argv
    ids = set(sys.argv[sys.argv.index('--ids') + 1].split(',')) if '--ids' in sys.argv else None
    d = json.load(open(sp)); st = os.path.join(os.path.dirname(os.path.abspath(sp)), 'state/posted.json')
    pk = json.load(open(st)).get('done', {}) if os.path.exists(st) else {}
    sw, si = apply(d['items'], media, pk, ids, write=w)
    print(f'voiced: {len(sw)} files swapped, {len(si)} left silent (inside 48 h, posted, or a category without voice)')
    for r in si: print('  silent', r)
    if w: json.dump(d, open(sp, 'w'), ensure_ascii=False, indent=1)

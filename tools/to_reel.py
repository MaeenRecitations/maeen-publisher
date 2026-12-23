"""Image posts that became Reels (his tick 23 Dec 2026, Design Playbook "Week to 20 December": Moment with an Ayah and single
duaa image posts are rebuilt as Reels). load_all.py calls apply() on every run, for new and already loaded items.
A post changes only when its Reel is in SRC as <item id>.mp4 AND the ledger has a Stage B pass for that id listing
reel-conv/<item id>.mp4; an item already in the schedule also needs its slot >= 48 h away. Otherwise the images stay."""
import json, os, re, shutil
from datetime import datetime, timedelta, timezone
SRC = '/mnt/project-files/instagram/reel-conversion/final/'
SWIPE = re.compile(r'^.*(?:اسحب لتقرأها|Swipe to read).*\n*', re.M)   # "swipe to read it all" makes no sense on a Reel
TEXT = ('caption', 'caption_fb', 'caption_tg', 'caption_tg_more', 'threads_text')

def apply(items, media, ledger, lufs, new_ids=(), posted=(), now=None, dry=False, src=SRC):
    now = now or datetime.now(timezone.utc); done = []
    posted = {k.split(':')[0] for k in posted}
    for it in items:
        rel = f"reel-conv/{it['id']}.mp4"; f = f"{src}{it['id']}.mp4"
        if it['kind'] not in ('carousel', 'image') or it['id'] in posted or not os.path.exists(f): continue
        g = ledger.get(it['id'], {})
        if g.get('stage') != 'B' or rel not in (g.get('files') or {}): print('to_reel: no gate pass yet for', it['id'], '(images stay)'); continue
        if it['id'] not in new_ids and datetime.fromisoformat(it['when']) < now + timedelta(hours=48): print('to_reel: too late for', it['id'], '(images stay)'); continue
        v = lufs(f)
        if v is None or v > -42: print(f"to_reel: {it['id']} is at {v} LUFS, silent Reels sit near -48 (images stay)"); continue
        if not dry:
            os.makedirs(os.path.join(media, 'reel-conv'), exist_ok=True); shutil.copyfile(f, os.path.join(media, rel))
        it['files'] = [rel]; it['kind'] = 'reel'; it.pop('alt', None)
        for k in TEXT:
            if it.get(k): it[k] = SWIPE.sub('', it[k]).strip()
        if it.get('threads_more'): it['threads_more'] = [t for t in (SWIPE.sub('', x).strip() for x in it['threads_more']) if t]
        done.append(it['id'])
    return done

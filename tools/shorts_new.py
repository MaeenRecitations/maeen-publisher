"""Reel types that were not on YouTube Shorts (his words 16 Dec 6:17 PM: "for YouTube add the things that are not there
today onwards"): tawassul, book quotes, A Note for Your Heart, Abshir, For the strangers, Friday, lit-book (once loaded).
Tasbeeh + the 18 Dec Friday Reel are already Shorts (YouTube thread). Writes the list the YouTube thread uploads from:
quiet media path (maeen-media main unless noted), IG post time, type, caption. ai_voice true = tick YouTube's altered-content box. Re-run after each load; it lists every
item from 17 Dec whose file is still in the media repo, the YouTube thread skips ids it already uploaded.
Usage: shorts_new.py schedule.json OUT.json [--from ISO]"""
import json, sys, os
TYPES = {'tawassul-reel/': 'Tawassul', 'bookquote-reel/': 'Book quote', 'affirmations/': 'A Note for Your Heart',
         'abshir/': 'Abshir', 'strangers/': 'For the strangers', 'friday/': 'Friday', 'lit-book/': 'Lit-book', 'litbook/': 'Lit-book'}
SKIP = {'friday/friday-2026-12-18.mp4', 'affirmations/aff-20261221-0730.mp4'}   # the Note is the one posted file still with a voice (his 22 Dec ruling: no voice on Notes)
MR = os.path.join(os.environ.get('MEDIA_REPO', '/home/user/maeen-media'), 'media')   # posted files get pruned: list only what is still there
NEAR = 'maeen-media branch gate/sound80-shorts: media/shorts-q80/near/'   # 17-18 Dec files quieted for the swap
NEARSET = {'bookquote-reel/2026-12-17-2pm.mp4', 'bookquote-reel/2026-12-17-5pm.mp4', 'abshir/abshir-20261217-1730.mp4',
           'strangers/fys02.mp4', 'tawassul-reel/2026-12-17-2330-n06.mp4', 'affirmations/aff-20261218-0030.mp4',
           'tawassul-reel/2026-12-18-0630-m07.mp4', 'affirmations/aff-20261218-0730.mp4', 'bookquote-reel/2026-12-18-2pm.mp4'}
a = sys.argv; lo = a[a.index('--from') + 1] if '--from' in a else '2026-12-17T00'
out = []
for i in json.load(open(a[1]))['items']:
    if i['when'] < lo or i.get('prayer_story') or i['id'].endswith(('story', '-fb')) or not i['files'] or not i['files'][0].endswith('.mp4'): continue
    f = i['files'][0]; t = next((v for k, v in TYPES.items() if f.startswith(k)), None)
    if not t or f in SKIP or i.get('gate') == 'hold': continue
    if os.path.isdir(MR) and not os.path.exists(os.path.join(MR, f)): continue
    out.append(dict(id=i['id'], ig_time=i['when'], type=t, slot=i['slot'],
                    media=(NEAR if f in NEARSET else 'maeen-media main: media/') + f, ai_voice=bool(i.get('ai_label')) and f.startswith('tawassul-reel/'), caption=i['caption']))
out.sort(key=lambda x: x['ig_time'])
json.dump(out, open(a[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(out), 'items', out[0]['ig_time'] if out else '', '->', out[-1]['ig_time'] if out else '')

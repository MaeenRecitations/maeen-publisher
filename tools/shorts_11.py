"""List of Reels for the YouTube thread's 11 daily Shorts (Abdullatif's pick 24 Dec 2026, 1:41 PM; places in
/mnt/project-files/youtube/shorts-study-2026-12-24/v2/HANDOVER-11-a-day.md). Only the places that thread said it has no
Reels for yet: the 4 PM duaa from 30 Dec, Abshir from 1 Jan, both book quotes and 10:30 PM from 4 Jan, plus the Friday
salawat Reel from 8 Jan. No Notes, no tawassul. An item is listed only when state/gate.json has a Stage B pass for exactly
the file that is in maeen-media (stream hash, as quality-gate/tools/ledger.py). load_all.py runs it after each load.
Beside it, check-first.json: the other duaa and for-you places (9 AM, 1 PM = Instagram's 8:30 PM Reel of the evening before, 6:30 PM)
from 4 Jan. That thread already has most of them, so it uploads one only when its own records have nothing at that time.
Usage: shorts_11.py schedule.json OUT.json"""
import hashlib, json, os, subprocess, sys
from datetime import datetime, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
MR = os.path.join(os.environ.get('MEDIA_REPO', '/home/user/maeen-media'), 'media')
PLACES = {'16:00': ('Duaa', '2026-12-30'), '14:15': ('Abshir', '2027-01-01'), '10:30': ('Book quote', '2027-01-04'),
          '17:30': ('Book quote', '2027-01-04'), '22:30': ('For you', '2027-01-04'), '13:30': ('Friday salawat', '2027-01-08')}
OTHER = {'09:00': 'Duaa', '20:30': 'Duaa', '18:30': 'For you'}      # lit-book at 6:30 PM is on YouTube to 7 Feb already

def streams(p):
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', p, '-map', '0', '-c', 'copy', '-f', 'streamhash', '-hash', 'md5', '-'], capture_output=True, text=True, check=True)
    return 'streams:' + hashlib.sha256(r.stdout.encode()).hexdigest()

gate = json.load(open(os.path.join(HERE, '..', 'state', 'gate.json')))['items']; out, more, left = [], [], []
for i in json.load(open(sys.argv[1]))['items']:
    d, t = i['when'][:10], i['when'][11:16]; kind, first = PLACES.get(t) or ((OTHER[t], '2027-01-04') if t in OTHER else (None, '9999'))
    if i['kind'] != 'reel' or i.get('prayer_story') or i['id'].endswith(('story', '-fb', '-tg')) or d < first: continue
    f = i['files'][0]
    if f.startswith(('lit-book/', 'special/')): continue   # special-day Reels belong to their own day
    if t == '13:30' and 'friday' not in f: continue          # the for-you Reel that lit-book days push to 1:30 PM is Instagram only
    if f.startswith('strangers/'): kind = 'For the strangers'
    e = gate.get(i['id']) or {}; p = os.path.join(MR, f)
    why = 'on hold' if i.get('gate') == 'hold' else 'file not in maeen-media' if not os.path.exists(p) else 'no Stage B pass' if e.get('stage') != 'B' \
        else 'file differs from the one that passed' if e['files'].get(f) != streams(p) else None
    if why: left.append((i['id'], why)); continue
    yt = (datetime.fromisoformat(i['when']) + timedelta(hours=16, minutes=30)).isoformat() if t == '20:30' else f'{d}T{t}:00+03:00'
    (more if t in OTHER else out).append(dict(id=i['id'], yt_time=yt, ig_time=i['when'], type=kind, slot=i['slot'], media='maeen-media main: media/' + f,
                    ai_voice=bool(i.get('ai_label')), gate_passed=e['passed'], caption=i['caption']))
for L in (out, more): L.sort(key=lambda x: x['yt_time'])
json.dump(more, open(os.path.join(os.path.dirname(sys.argv[2]), 'check-first.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'YouTube 11 a day: {len(out)} items (+{len(more)} to check first)', out[0]['yt_time'][:16] if out else '', '->', out[-1]['yt_time'][:16] if out else '', '| left out:', left or 'none')

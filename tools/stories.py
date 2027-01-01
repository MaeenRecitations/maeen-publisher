"""Stories at the five prayer times (person, 12 Dec 1:39 AM): 5 Stories a day, each at a Bahrain prayer time
(tools/prayer_times.py, Gulf method like the weekly report). Feed items no longer carry their own Story.
Picks (12 Dec study of Story numbers 10-11 Dec + feed results; single-frame items hold Story viewers best):
  25 Dec: every Story comes AFTER its post (he saw Stories at Maghrib and Isha whose post came 6 hours later):
  Fajr    -> last night's 10:30 PM "for you" Reel
  Dhuhr   -> that day's 9 AM duaa Reel
  Asr     -> that day's 2 PM book quote
  Maghrib -> that morning's tawassul duaa (6:30 AM post)
  Isha    -> that morning's «A Note for Your Heart» (the 7:30 AM post)
Each Story is its own item "<source id>-<prayer>-story" (platforms [], story_after_minutes 0, "prayer_story").
Re-running rebuilds the generated items from <from> on, so it is idempotent and picks up newly loaded days.
Usage: stories.py <schedule.json> <from ISO date/time> [--write]"""
import json, sys, os, copy
from datetime import date, datetime, timedelta
sys.path.insert(0, os.path.dirname(__file__))
from prayer_times import times

ORDER = ['fajr', 'dhuhr', 'asr', 'maghrib', 'isha']
NAME = {'fajr': 'Fajr', 'dhuhr': 'Dhuhr', 'asr': 'Asr', 'maghrib': 'Maghrib', 'isha': 'Isha'}

def pick(items, d, prayer):
    ds, dp = d.isoformat(), (d - timedelta(days=1)).isoformat()
    def first(f):
        c = sorted((i for i in items if f(i) and not i['id'].endswith(('-tg', '-story')) and not i.get('prayer_story') and i.get('files')), key=lambda i: i['when'])
        return c[0] if c else None
    if prayer == 'maghrib': return first(lambda i: i['when'][:10] == ds and i.get('slot') == 'Tawassul morning')
    if prayer == 'dhuhr': return first(lambda i: i['when'][:10] == ds and i['when'][11:16] in ('09:00', '09:01') and i['files'][0].endswith('.mp4'))
    if prayer == 'asr': return first(lambda i: i['when'][:10] == ds and i.get('slot') == 'Book quote')
    if prayer == 'fajr': return first(lambda i: i['when'][:10] == dp and i['when'][11:16] == '22:30' and i['files'][0].endswith('.mp4'))
    if prayer == 'isha': return first(lambda i: i['when'][:10] == ds and i['when'][11:16] == '07:30' and i.get('slot', '').startswith('A Note for Your Heart'))

def apply(doc_items, start):
    items = [i for i in doc_items if not (i.get('prayer_story') and i['when'] >= start and not i.get('keep_story'))]   # keep_story: an extra Story added by hand
    removed = 0
    for it in items:       # feed items lose their own Story; old stand-alone story items (tasbeeh) go quiet
        if it['when'] < start or it.get('keep_story'): continue
        if 'instagram-story' in it.get('platforms', []) or it.get('story_after_minutes') is not None:
            it['platforms'] = [p for p in it.get('platforms', []) if p != 'instagram-story']; it.pop('story_after_minutes', None); removed += 1
    d0 = date.fromisoformat(start[:10]); d1 = max(date.fromisoformat(i['when'][:10]) for i in items)
    made, gaps = [], []
    d = d0
    while d <= d1:
        T = times(d)
        for p in ORDER:
            at = T[p]
            if at.isoformat() < start: continue
            src = pick(items, d, p)
            if not src: gaps.append(f'{d} {p}'); continue
            assert src['when'] < at.isoformat(), f"Story before its post: {src['id']} at {at}"   # never again
            s = copy.deepcopy(src)
            for k in ('caption_tg', 'caption_tg_more', 'threads_text', 'threads_more', 'threads_file', 'threads_topic', 'first_comment', 'tg_silent', 'gate'):
                s.pop(k, None)
            s.update(id=f"{src['id']}-{p}-story", when=at.isoformat(), platforms=[], story_after_minutes=0, prayer_story=p,
                     slot=f"Story at {NAME[p]} ({src.get('slot', '')})", content_key=f"{src['content_key']}-{p}-story")
            made.append(s)
        d += timedelta(days=1)
    return items + made, removed, made, gaps

if __name__ == '__main__':
    path, start = sys.argv[1], sys.argv[2]
    doc = json.load(open(path)); items = doc if isinstance(doc, list) else doc['items']
    new, removed, made, gaps = apply(items, start)
    print(f'stories: {len(made)} prayer-time Stories from {start}; {removed} feed items lost their own Story; no source yet: {len(gaps)}' + (f' (first {gaps[:3]})' if gaps else ''))
    if '--write' in sys.argv:
        if isinstance(doc, list): doc = new
        else: doc['items'] = new
        with open(path, 'w') as f: json.dump(doc, f, indent=1, ensure_ascii=False); f.write('\n')

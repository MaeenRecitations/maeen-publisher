"""Stories rule (person ticked next-moves item 2, 12 Dec): only 4 Stories a day.
Kept on Story: the 9 AM duaa Reel (09:00, and 09:01 fixes of it), the 8:30 PM duaa Reel,
the tasbeeh Reel story, and one Names carousel (the first that day). Every other item loses its Story.
Usage: stories.py <schedule.json> <from ISO date/time> [--write]   (idempotent)"""
import json, sys

def cat(it):
    hm, ck = it['when'][11:16], it.get('content_key', '')
    if ck.startswith('names'): return 'names'
    if ck.startswith('tasbeeh'): return 'tasbeeh'
    if hm in ('09:00', '09:01'): return 'duaa-am'
    if hm == '20:30': return 'duaa-pm'
    return None

def has_story(it):
    return 'instagram-story' in it.get('platforms', []) or it.get('story_after_minutes') is not None

def apply(items, start):
    """At most one Story per kept kind per day (the earliest); all others lose the Story."""
    n, seen = 0, set()
    for it in sorted((i for i in items if i['when'] >= start and has_story(i)), key=lambda i: i['when']):
        c = cat(it)
        if c and (it['when'][:10], c) not in seen:
            seen.add((it['when'][:10], c)); continue
        it['platforms'] = [p for p in it['platforms'] if p != 'instagram-story']
        it.pop('story_after_minutes', None)
        n += 1
    return n

if __name__ == '__main__':
    path, start = sys.argv[1], sys.argv[2]
    s = json.load(open(path)); items = s if isinstance(s, list) else s['items']
    n = apply(items, start)
    print(f'stories: removed Story from {n} items from {start}')
    if '--write' in sys.argv:
        with open(path, 'w') as f: json.dump(s, f, indent=1, ensure_ascii=False); f.write('\n')

"""Ma'een daily timetable (his OK 16 Dec 11:05 PM Bahrain, "OK as shown" on
/mnt/project-files/distribution/daily-timetable-17dec-7feb.md; replaces the 16 Dec 5:04 PM respacing).
From 17 Dec: book quote 2 PM -> 10:30 AM, 2nd book quote 5 PM -> 5:30 PM, Abshir 2:15 PM every day,
2nd Names (3 PM) only on Sun/Tue/Thu (the Names keep their order: 12 PM daily + 3 PM Sun/Tue/Thu),
A Note for Your Heart posts on Facebook at its own time (12:30 AM one -> 7 PM, 7:30 AM one -> 12:30 PM,
as a separate Facebook-only item "<id>-fb"). Idempotent; load_all runs it on the whole schedule after every load."""
import json, sys, copy
from datetime import date
START = '2026-12-17'
END = '2027-02-07'
MOVE = {('Book quote', '14:00'): '10:30', ('Book quote (2nd daily)', '17:00'): '17:30', ('For you (Reel)', '14:15'): '13:30'}
FBTIME = {('A Note for Your Heart (night)', '00:30'): '19:00', ('A Note for Your Heart (morning)', '07:30'): '12:30'}

def _names(items):
    ns = sorted((i for i in items if i.get('slot', '').startswith('Name of Allah') and i['when'][:10] >= START
                 and not i['id'].endswith('story')), key=lambda i: i['when'])
    slots = []
    d = date.fromisoformat(START)
    while d.isoformat() <= END:
        slots.append(f'{d}T12:00')
        if d.weekday() in (6, 1, 3): slots.append(f'{d}T15:00')   # Sun, Tue, Thu
        d = date.fromordinal(d.toordinal() + 1)
    n = 0
    for i, sl in zip(ns, slots):
        if i['when'][:16] != sl: i['when'] = sl + i['when'][16:]; n += 1
    if len(ns) != len(slots): print(f'retime: {len(ns)} Names for {len(slots)} slots (check)')
    return n

def apply(items):
    n = 0
    for i in items:
        d, t = i['when'][:10], i['when'][11:16]
        if d < START or i['id'].endswith('story'): continue
        sl = i.get('slot', '')
        nt = '14:15' if sl.startswith('Abshir') else MOVE.get((sl, t))
        if nt and nt != t: i['when'] = f'{d}T{nt}{i["when"][16:]}'; n += 1
    n += _names(items)
    have = {i['id'] for i in items}
    for i in list(items):
        ft = FBTIME.get((i.get('slot'), i['when'][11:16]))
        if not ft or i['when'][:10] < START or 'facebook' not in i['platforms']: continue
        f = copy.deepcopy(i); f['id'] = i['id'] + '-fb'; f['slot'] = i['slot'] + ' (Facebook time)'
        f['when'] = f"{i['when'][:10]}T{ft}{i['when'][16:]}"; f['platforms'] = ['facebook']; f['content_key'] = i['content_key'] + '-fb'
        for k in ('first_comment', 'caption_tg', 'caption_tg_more', 'tg_silent', 'threads_text', 'threads_more', 'threads_topic', 'threads_file', 'story_after_minutes'): f.pop(k, None)
        i['platforms'] = [p for p in i['platforms'] if p != 'facebook']
        if f['id'] not in have: items.append(f); have.add(f['id'])
        n += 1
    return n
if __name__ == '__main__':
    p = sys.argv[1]; s = json.load(open(p)); n = apply(s['items'])
    if '--write' in sys.argv: json.dump(s, open(p, 'w'), ensure_ascii=False, indent=1)
    print('retimed', n)


def bump_foryou(items):
    """16 Dec (his words "As soon as possible fit the schedule"): on a day where a lit-book Reel holds 18:30,
    the For-you Reel it bumps posts the same day at 13:30, (Abshir is fixed at 2:15 PM from 17 Dec).
    Runs after apply(), so Abshir is already in place. Returns the number moved."""
    lit = {i['when'][:10] for i in items if i['id'].startswith('litbook') and i['when'][11:16] == '18:30'}
    taken = {}
    for i in items:
        if not i['id'].endswith('story'): taken.setdefault(i['when'][:10], set()).add(i['when'][11:16])
    n = 0
    for i in items:
        d = i['when'][:10]
        if d in lit and i['when'][11:16] == '18:30' and not i['id'].startswith('litbook') and not i['id'].endswith('story'):
            nt = next(t for t in ('13:30', '13:45', '14:00') if t not in taken[d])
            taken[d].add(nt); i['when'] = f'{d}T{nt}{i["when"][16:]}'; n += 1
    return n

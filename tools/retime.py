"""Respaced daily timetable (person's card 16 Dec 2026, 5:04 PM Bahrain): from 19 Dec,
book quote 2 PM -> 10:30 AM, 2nd book quote 5 PM -> 5:30 PM, Abshir 5:30 PM -> 3 PM.
On days with a 3 PM Names carousel, Abshir goes to 1:30 PM (2:15 PM if 1:30 PM is taken).
Idempotent; run on the whole schedule after every load."""
import json, sys
START = '2026-12-19'
MOVE = {('Book quote', '14:00'): '10:30', ('Book quote (2nd daily)', '17:00'): '17:30', ('Abshir (daily Reel)', '17:30'): '15:00'}
def apply(items):
    taken = {}
    for i in items:
        if not i['id'].endswith('story'): taken.setdefault(i['when'][:10], set()).add(i['when'][11:16])
    n = 0
    for i in items:
        d, t = i['when'][:10], i['when'][11:16]
        if d < START: continue
        nt = MOVE.get((i.get('slot'), t))
        if not nt: continue
        if i.get('slot', '').startswith('Abshir') and '15:00' in taken.get(d, set()):
            nt = '13:30' if '13:30' not in taken[d] else '14:15'
        taken.get(d, set()).discard(t); taken.setdefault(d, set()).add(nt)
        i['when'] = f'{d}T{nt}{i["when"][16:]}'; n += 1
    return n
if __name__ == '__main__':
    p = sys.argv[1]; s = json.load(open(p)); n = apply(s['items'])
    if '--write' in sys.argv: json.dump(s, open(p, 'w'), ensure_ascii=False, indent=1)
    print('retimed', n)


def bump_foryou(items):
    """16 Dec (his words "As soon as possible fit the schedule"): on a day where a lit-book Reel holds 18:30,
    the For-you Reel it bumps posts the same day at 13:30, or 14:15 when 13:30 is taken (Abshir on 3 PM Names days).
    Runs after apply(), so Abshir is already in place. Returns the number moved."""
    lit = {i['when'][:10] for i in items if i['id'].startswith('litbook') and i['when'][11:16] == '18:30'}
    taken = {}
    for i in items:
        if not i['id'].endswith('story'): taken.setdefault(i['when'][:10], set()).add(i['when'][11:16])
    n = 0
    for i in items:
        d = i['when'][:10]
        if d in lit and i['when'][11:16] == '18:30' and not i['id'].startswith('litbook') and not i['id'].endswith('story'):
            nt = next(t for t in ('13:30', '14:15', '14:00') if t not in taken[d])
            taken[d].add(nt); i['when'] = f'{d}T{nt}{i["when"][16:]}'; n += 1
    return n

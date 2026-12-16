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

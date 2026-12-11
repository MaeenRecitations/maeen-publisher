"""Paused slots (person, 12 Dec 12:10 AM, next-moves card "Pause 14 Dec, return as Reels"):
from 14 Dec the tawassul carousels (6:30 AM, 11:30 PM) and the book quote carousels (2 PM, 5 PM)
do not post on any platform. Items stay in the schedule and the files stay in the bank.
A paused item keeps its old platforms/story under "paused" and gets platforms [] so the poster,
add_channels and the daily status skip it silently. To bring one back, restore "paused".
Usage: pause.py <schedule.json> [--write]   (idempotent)"""
import json, sys

FROM = '2026-12-14T00:00'
SLOTS = ('Tawassul morning', 'Tawassul late night', 'Book quote', 'Book quote (2nd daily)')
WHY = 'Paused from 14 Dec by the person: returns only as a Reel after he approves its look'

def apply(items):
    n = 0
    for it in items:
        if it['when'] < FROM or it.get('slot') not in SLOTS or 'paused' in it: continue
        it['paused'] = {'platforms': it.get('platforms', []), 'story_after_minutes': it.get('story_after_minutes'), 'why': WHY}
        it['platforms'] = []; it.pop('story_after_minutes', None)
        n += 1
    return n

if __name__ == '__main__':
    path = sys.argv[1]
    s = json.load(open(path)); items = s if isinstance(s, list) else s['items']
    n = apply(items)
    total = sum('paused' in i for i in items)
    print(f'pause: {n} newly paused, {total} paused in all')
    if '--write' in sys.argv:
        with open(path, 'w') as f: json.dump(s, f, indent=1, ensure_ascii=False); f.write('\n')

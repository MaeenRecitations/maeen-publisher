#!/bin/bash
# Rolling load + every check, in one go. usage: tools/load_and_check.sh <today> <today+16, never past 2027-02-07>
# Does NOT commit or push schedule.json (load_all.py pushes the media itself). Then: tools/watch_deploy.sh
# Good = load exit 0, "problems 0", nothing in "gone", trials 5 a day, cat 0, voicescope PASS, ledger verify PASS, media log = ls-remote.
[ $# = 2 ] || { sed -n 2,4p "$0"; exit 2; }
cd "$(dirname "$0")/.." || exit 1
G=/mnt/project-files/quality-gate/tools; M=${MEDIA_REPO:-/home/user/maeen-media}
export S=$(mktemp -d /tmp/load.XXXX)
git pull -q --rebase origin main || exit 1
git status -sb | head -3; cp schedule.json "$S/before.json"; df -h /home/user | tail -1
python3 tools/load_all.py "$1" "$2" > "$S/load.log" 2>&1; rc=$?; echo "load exit $rc (log $S/load.log)"
grep -v "^ *$" "$S/load.log" | tail -32; [ $rc = 0 ] || exit $rc
du -sh "$M/media"
python3 - <<'P'
import json, os
from collections import Counter
from datetime import date
import sys; sys.path.insert(0, '.')
import trials
a = {i['id']: i for i in json.load(open(os.environ['S'] + '/before.json'))['items']}
b = {i['id']: i for i in json.load(open('schedule.json'))['items']}
print('new', dict(Counter(b[k]['when'][:10] for k in b if k not in a)), 'gone', [k for k in a if k not in b])
print('changed', [(k, [f for f in {*b[k], *a[k]} if a[k].get(f) != b[k].get(f)]) for k in b if k in a and a[k] != b[k]])
print('hold', [(k, b[k]['when']) for k in b if b[k].get('gate') == 'hold'])
print('last day in schedule', max(i['when'][:10] for i in b.values()))
n = Counter(t.date().isoformat() for t, i in trials.plan(list(b.values()), json.load(open('trials.json'))))
print('trials', {d: c for d, c in sorted(n.items()) if d >= date.today().isoformat()})
P
python3 tools/categories.py schedule.json > /dev/null; echo "categories $?"
python3 $G/voicescope.py schedule.json | tail -1
python3 $G/ledger.py verify --pub . --media "$M/media" --hours 400 2>&1 | tail -12
git -C "$M" log --oneline -1; git -C "$M" ls-remote origin main

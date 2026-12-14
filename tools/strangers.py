#!/usr/bin/env python3
""""For the strangers" run 1 (person 14 Dec 6:58 PM: "schedule for tomorrow onwards, where they fit most").
12 gated Reels (Stage B PASS 14 Dec, media/strangers/fys01-12.mp4) take the 10:30 PM "For you (Reel)" slot
on Sun/Tue/Thu 15 Dec - 10 Jan. Manifest: tools/strangers-swap.json (one entry per slot_id).
apply(items) swaps every matching slot already in the list (and its -maghrib-story twin, if present).
load_all.py calls it after month 3 is loaded, so 5, 7, 10 Jan take the swap when they load.
The replaced m2reel files stay in the bank; never-repeat key = strangers-NN."""
import json, os
MAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'strangers-swap.json')
FIELDS = ('caption', 'caption_fb', 'caption_tg', 'caption_tg_more', 'threads_text', 'threads_more', 'threads_topic', 'first_comment')

def apply(items):
    sw = {e['slot_id']: e for e in json.load(open(MAN))}
    done = []
    for it in items:
        base = it['id'][:-len('-maghrib-story')] if it['id'].endswith('-maghrib-story') else it['id']
        e = sw.get(base[3:] if base.startswith('m3-') else base)   # month-3 ids carry an m3- prefix (Jan slots)
        if not e: continue
        key = f"strangers-{e['pos']:02d}"
        it['files'] = ['strangers/' + os.path.basename(e['file'])]; it['kind'] = 'reel'; it.pop('alt', None)
        if it['id'] == base:
            for k in FIELDS:
                if k in e: it[k] = e[k]
                else: it.pop(k, None)
            it['content_key'] = key
        else:
            it['caption'] = e['caption']; it['caption_fb'] = e['caption_fb']; it['content_key'] = key + '-maghrib-story'
        done.append(it['id'])
    return done

if __name__ == '__main__':
    import sys
    p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'schedule.json')
    d = json.load(open(p)); n = apply(d['items'])
    if '--write' in sys.argv:
        json.dump(d, open(p, 'w'), ensure_ascii=False, indent=1)
    print(len(n), 'swapped:', ' '.join(n))

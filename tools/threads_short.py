#!/usr/bin/env python3
"""Short text for the Threads app (person, 30 Dec 2026: "make it shorter so it fits threads style").
  tools/threads_short.py <schedule.json> [--from ISO-time] [--write]
One post, no replies. Every line is copied from the item's own approved caption (caption_fb), nothing is reworded.
A verse, duaa or hadith stands whole in Arabic and English, or whole in English only, or not at all (it is in the picture or video): never a part.
Dropped: save/share/follow lines, the "also on" line, keywords, whatever the post itself already shows.
Always kept: the reference, a care line (doctor / someone you trust), a note on a disputed date, the AI-voice line.
Kinds it doesn't know (announcements) are left alone and printed. Instagram, Facebook and Telegram are never touched."""
import json, re, sys
from datetime import datetime, timedelta, timezone
AIM = 220     # a verse or duaa stands in both languages only up to this length
MAX = 350     # above this the item is printed for a look
CARE = re.compile(r"If the heaviness|[Tt]alk to (someone|a doctor)|a doctor|crisis")
AI = 'Narration voice made with AI tools.'
REF = re.compile(r"\(([^()]*(?:\([^()]*\))?[^()]*\d[^()]*(?:\([^()]*\))?)\)\s*$")
u = lambda t: len(t.encode('utf-16-le')) // 2
J = lambda *p: '\n\n'.join(x.strip() for x in p if x and x.strip())
ar = lambda t: len(re.findall('[\u0621-\u064a]', t)) > len(re.findall('[A-Za-z]', t))

def src(p):
    """The reference line without the series tag and the edition; the page stays."""
    p = re.sub(r" · (?!Hasan|Sahih)[^·|]*\|[^·]*$", "", p.split('\n')[0])
    return re.sub(r", [^,()]* edition(?=[ .]|$)", "", p.replace('📖 Source: ', '📖 ')).rstrip('. ')
def pair(a, e, s, top='', most=AIM):
    full = J(top, f'{a}\n{e}' if u(a) < 60 else J(a, e), s)
    if u(full) <= AIM: return full
    en = J(top, e, s)
    return en if u(en) <= most else None

def short(it):
    P = [p.strip() for p in it['caption_fb'].split('\n\n')]; s = it.get('slot') or ''; i = it['id']
    P = [p for p in P if not p.startswith(('🤍 Be part', '➕'))]
    S = next((src(p) for p in P if p.startswith(('📖', '📜'))), '')
    if any('For the strangers' in p for p in P):   # hook, the message, the reference; the verse or hadith and tonight's step are in the Reel
        k = next(n for n, p in enumerate(P) if '\n📖' in p); r = re.search(r'\n(📖[^\n]*)', P[k])[1]
        t = J(P[0], P[3], P[k - 1], r); return t if u(t) <= 300 else J(P[0], P[k - 1], r)
    if s in ('Reel', 'Carousel') or s.startswith(('For you', 'Duaa', 'Hadith')):
        k = next((n for n, p in enumerate(P) if p.startswith(('📖', '📜'))), None)
        if k is None: return None
        B = P[:k]; top = ''
        if s.startswith('For you') or 'رسالة لك' in P[k]: top, B = B[0], B[1:]
        if len(B) < 2: return None
        a, e = B[0], B[1]; ctx = B[2] if len(B) > 2 else ''
        if '\n' in a and not ar(a.split('\n')[-1]): a, e, ctx = *a.split('\n', 1), B[1]
        return pair(a, e, S, top) or (J(top, ctx, S) if ctx and u(J(top, ctx, S)) <= 260 else pair(a, e, S, top, 300) or J(top or P[k].split(' · ')[-1], S))
    if s.startswith('Book quote'): return J(P[0], S)
    if s.startswith('Name of Allah'):
        return J(P[0], P[1], P[2].split('\n')[-1])
    if s.startswith('Verse'):
        return pair(P[0], P[1], S, '', 300) or S
    if s.startswith('A Moment'):
        k = next(n for n, p in enumerate(P) if p.startswith('📖')); return pair(P[1], P[2], S, '', 300) or J(P[0], S)
    if s.startswith('Lit-book'):
        q = [p for p in P[2:] if p.endswith('?') and not p.startswith('«')]
        return J(f'{P[0]}\n{P[1]}', q[0] if q else '')
    if s.startswith('Tawassul'):
        g = next(p for p in P if p.startswith('🤲')); x = next(p for p in P if p.startswith('✨')).split('\n')
        head = re.split(r' · [«﴿]', x[0])[0]
        return J(g, 'توسّل بأسماء الله الحسنى | Calling on Allah by His Beautiful Names\n' + head)
    if s.startswith('Abshir'):
        k = P.index('—'); r = REF.search(P[k + 3]); return J(P[1], P[k + 2], f'({r[1]})' if r else 'NOREF')
    if s.startswith('A Note'):
        r = REF.search(P[3]); return J(P[0], P[2], f'({r[1]})' if r else 'NOREF')
    if s.startswith('Tasbeeh'):
        r = REF.search(P[1]); return J(P[0].split('\n')[0] + '\n' + P[1].split('\n')[0], f'({r[1]})' if r else 'NOREF')
    if s.startswith('Friday'): return J(P[0], S)
    if s.startswith('Special'):
        k = next(n for n, p in enumerate(P) if p.startswith(('📖', '📜')))
        return J(P[0], *P[3:k], S)
    return None

def apply(items, start, done=()):
    n, odd = 0, []
    for it in items:
        if 'threads' not in it.get('platforms', []) or it['when'] < start or f"{it['id']}:threads" in done or it.get('gate') == 'hold': continue
        try: t = short(it)
        except Exception as e: t = None; odd.append((it['id'], repr(e)))
        if not t: odd.append((it['id'], it.get('slot'), 'left as it was')); continue
        cap = it['caption_fb'] or ''
        for p in cap.split('\n\n'):
            if CARE.search(p) and p.startswith(('If ', '"If')) and p not in t: t = J(t, p)
        if AI in cap: t = J(t, 'صوت السرد بالذكاء الاصطناعي · ' + AI)
        if u(t) > MAX or 'NOREF' in t: odd.append((it['id'], u(t), 'look'))
        if u(t) > 500: continue
        if it.get('threads_text') != t or 'threads_more' in it: n += 1
        it['threads_text'] = t; it.pop('threads_more', None)
    return n, odd

if __name__ == '__main__':
    p = sys.argv[1]; d = json.load(open(p))
    a = [x for x in sys.argv if x.startswith('--from=')]
    n, odd = apply(d['items'], a[0][7:] if a else datetime.now(timezone(timedelta(hours=3))).isoformat())
    print('Threads short text:', n, 'items;', len(odd), 'to look at'); [print(' ', *o) for o in odd]
    if '--write' in sys.argv: open(p, 'w').write(json.dumps(d, ensure_ascii=False, indent=1) + '\n')

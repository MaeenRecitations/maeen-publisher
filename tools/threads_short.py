#!/usr/bin/env python3
"""Short text for the Threads app (person, 30 Dec 2026: "make it shorter so it fits threads style").
  tools/threads_short.py <schedule.json> [--from ISO-time] [--write]
One post, no replies. Every line is copied from the item's own approved caption (caption_fb); only the labels OURS, REFL, POST and AI_AR are added.
Rules agreed with the quality gate: quality-gate/reports/threads-short-2026-12-30.md. Our own sentence never stands alone above a reference (it would read as the verse or hadith).
A verse, duaa or hadith stands whole in Arabic and English, or whole in English only, or not at all (it is in the picture or video): never a part.
Dropped: save/share/follow lines, the "also on" line, keywords, whatever the post itself already shows.
Always kept: the reference, a care line (doctor / someone you trust), a note on a disputed date, the AI-voice line.
Kinds it doesn't know (announcements) are left alone and printed. Instagram, Facebook and Telegram are never touched."""
import json, re, sys
from datetime import datetime, timedelta, timezone
AIM = 220     # a verse or duaa stands in both languages only up to this length
NOTE = {'20261230-1600', 'm3-20270109-1600'}   # unclear without the note
MAX = 400     # above this the item is printed for a look
CARE = re.compile(r"If the heaviness|[Tt]alk to (someone|a doctor)|a doctor|crisis")
AI = 'Narration voice made with AI tools.'
OURS = "دعاء من كتابة معين · A duaa written by Ma'een"
REFL = 'تأمّل في · A reflection on '
POST = 'في هذا المنشور · In this post:\n'
AI_AR = 'صوت السرد بالذكاء الاصطناعي · '
FRAG = {f'bookquote2-{d}' for d in ('2026-12-31', '2027-01-01', '2027-01-05', '2027-01-06', '2027-01-08', '2027-01-09', '2027-01-10', '2027-01-11', '2027-01-12', '2027-01-14', '2027-01-15', '2027-01-16')} | {'m3-20270117-1400'}   # Arabic that starts or ends mid-sentence: left out
OWN = {'m3-20270107-1400': ("In this world there is a paradise; whoever does not enter it will not enter the Paradise of the Hereafter. 🤍", " (saying of Ibn Taymiyya)", "Ibn Taymiyya meant the sweetness of knowing Allah, loving Him and remembering Him."),
       'm3-20270110-1400': ("These are limbs we guarded from sins when we were young, so Allah guarded them for us in old age. 🤍", "", ""),
       'm3-20270116-1400': ("Allah guards the faith of the believer who keeps His limits. He keeps away what would ruin it, in ways the believer may not notice, and may even dislike. 🤍", "", "")}   # the gate's wording, 30 and 31 Dec
NOAR = {'m3-20270116-1400'}   # OWN texts that stand without the Arabic line (gate, 31 Dec)
SWAP = {'reel-744-v2': (('يقولها بين', 'يقول هذا الدعاء بين'), ('said it in prayer', 'said this duaa in prayer'))}   # the duaa is not in the short text (gate, 31 Dec)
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
        r = REFL + r.replace('📖 ', ''); t = J(P[0], P[3], P[k - 1], r); return t if u(t) <= 330 else J(P[0], P[k - 1], r)
    if s in ('Reel', 'Carousel') or s.startswith(('For you', 'Duaa', 'Hadith')):
        k = next((n for n, p in enumerate(P) if p.startswith(('📖', '📜'))), None)
        if k is None: return None
        B = P[:k]; top = ''
        if s.startswith('For you') or 'رسالة لك' in P[k]: top, B = B[0], B[1:]
        if len(B) < 2: return None
        a, e = B[0], B[1]; ctx = B[2] if len(B) > 2 else ''
        if '\n' in a and not ar(a.split('\n')[-1]): a, e, ctx = *a.split('\n', 1), B[1]
        if i == 'm3-20270113-1600': return J(ctx, REFL + S.replace('📜 ', ''))   # the note is our own summary
        if ctx and i in NOTE: return J(top, e, ctx, S)
        kind = P[k].split('\n')[0].split(' · ')[-1]
        for t in (pair(a, e, J(ctx, S), top, 260) if ctx else None, pair(a, e, S, top)):   # with its note where that stays short
            if t and (u(t) <= AIM or ctx): return t
        if top: return (None if ctx else pair(a, e, S, top, 300)) or J(top, ctx, POST + S)   # for you: verse left to the Reel
        return J(top, kind, ctx, S) if ctx and u(J(top, kind, ctx, S)) <= 330 else pair(a, e, S, top, 300) or J(top or kind, S)
    if s.startswith('Book quote'):
        if i == 'm3-20270112-1400': P[0] = "Sha'ban · شعبان\n\n" + P[0]   # which month (gate, 30 Dec)
        if i in OWN: h, by, more = OWN[i]; return J(h, '' if i in NOAR else P[0].split('\n')[0], more, S + by)
        L = P[0].split('\n'); q = [x for x in L if x.startswith('«')]; h = '\n'.join(x for x in L if x not in q)
        return J(h, *q, S) if q and i not in FRAG else J(h, REFL + S.replace('📖 ', ''))
    if s.startswith('Name of Allah'):
        w = next((p for p in P if "written by Ma'een" in p), ''); t = J(P[0], P[1], P[2], w)
        return t if u(t) <= 420 else J(P[0], P[1], POST + ' · '.join(x for x in P[2].split('\n') if not ar(x)), w)   # several Names in one post
    if s.startswith('Verse'):
        return pair(P[0], P[1], S, '', 300) or S
    if s.startswith('A Moment'):
        k = next(n for n, p in enumerate(P) if p.startswith('📖')); return pair(P[1], P[2], S, '', 300) or J(P[0], S)
    if s.startswith('Lit-book'):
        q = [p for p in P[2:] if p.endswith('?') and not p.startswith('«') and 'Which of the five' not in p]
        return J(f'{P[0]}\n{P[1]}', q[0] if q else '')
    if s.startswith('Tawassul'):
        g = next(p for p in P if p.startswith('🤲')); x = next(p for p in P if p.startswith('✨')).split('\n')
        head = re.split(r' · [«﴿]', x[0])[0]
        return J(g, OURS, 'توسّل بأسماء الله الحسنى | Calling on Allah by His Beautiful Names\n' + head)
    if s.startswith('Abshir'):
        k = P.index('—'); r = REF.search(P[k + 3]); return J(P[1], P[k + 2], REFL + r[1] if r else 'NOREF')
    if s.startswith('A Note'):
        r = REF.search(P[3]); return J(P[0], P[2], REFL + r[1] if r else 'NOREF')
    if s.startswith('Tasbeeh'):
        return J(P[0].split('\n')[0], P[1])
    if s.startswith('Friday'): return J(P[0], POST + S)
    if s.startswith('Special'):
        k = next(n for n, p in enumerate(P) if p.startswith(('📖', '📜')))
        return J(P[0], *P[3:k], REFL + S.replace('📜 ', '') if 'midshaban' in i else S)
    return None

bad = []   # ids whose short text dropped something that must stay: old text kept, the script and the load fail
def must(it):
    """What a short text may never lose."""
    cap = it['caption_fb'] or ''; m = [x for x in cap.split('\n') if x.startswith('If the heaviness')]
    if AI in cap: m.append(AI)
    if "written by Ma'een" in cap or (it.get('slot') or '').startswith('Tawassul'): m.append("written by Ma'een")
    m += re.findall(r'\(saying of [^()]*\)', cap)
    if it['id'] in OWN and OWN[it['id']][1]: m.append(OWN[it['id']][1].strip())
    return m

def apply(items, start, done=()):
    n, odd = 0, []; bad.clear()
    for it in items:
        if 'threads' not in it.get('platforms', []) or it['when'] < start or f"{it['id']}:threads" in done or it.get('gate') == 'hold': continue
        try: t = short(it)
        except Exception as e: t = None; odd.append((it['id'], repr(e)))
        if not t: odd.append((it['id'], it.get('slot'), 'left as it was')); continue
        for x, y in SWAP.get(it['id'], ()): t = t.replace(x, y)
        cap = it['caption_fb'] or ''
        for p in cap.split('\n'):
            if CARE.search(p) and p.startswith('If ') and p not in t: t = J(t, p)
        if AI in cap: t = J(t, AI_AR + AI)
        if u(t) > MAX or 'NOREF' in t: odd.append((it['id'], u(t), 'look'))
        lost = [x for x in must(it) if x not in t]
        if lost or u(t) > 500: odd.append((it['id'], 'NOT USED, lost:', lost, u(t))); bad.append(it['id']); continue
        if it.get('threads_text') != t or 'threads_more' in it: n += 1
        it['threads_text'] = t; it.pop('threads_more', None)
    return n, odd

if __name__ == '__main__':
    p = sys.argv[1]; d = json.load(open(p))
    a = [x for x in sys.argv if x.startswith('--from=')]
    n, odd = apply(d['items'], a[0][7:] if a else datetime.now(timezone(timedelta(hours=3))).isoformat())
    print('Threads short text:', n, 'items;', len(odd), 'to look at'); [print(' ', *o) for o in odd]
    if bad: sys.exit(f'FAIL: {bad}')
    if '--write' in sys.argv: open(p, 'w').write(json.dumps(d, ensure_ascii=False, indent=1) + '\n')

#!/usr/bin/env python3
"""Add Instagram alt text + first comment to schedule items (person approved 9 Dec 2026).
usage: tools/extras.py <schedule.json> <from-date YYYY-MM-DD> [--force]
- "alt": English description of the image and its text (carousel/image slides; end card gets its own line in publish.py).
- "first_comment": tied to the post itself, from tools/first_comments.json (person 12 Dec); none if not written yet.
Items that already have alt/first_comment are left alone unless --force. Stories and Facebook are not touched."""
import json, sys, re, hashlib
AR = re.compile(r'[؀-ۿ]')
SRC = re.compile(r'^(📖|📜|✨)\s*|^Source:|^📖 Source:')
def paras(cap): return [p.strip() for p in cap.split('\n\n') if p.strip() and not p.strip().startswith('#')]
def is_ar(s): return len(AR.findall(s)) > len(re.findall(r'[A-Za-z]', s))
def en_lines(p): return [l for l in p.split('\n') if l.strip() and not is_ar(l)]
def ar_lines(p): return [l for l in p.split('\n') if l.strip() and is_ar(l)]
def clip(s, n):
    s = re.sub(r'\s+', ' ', s).strip()
    return s if len(s) <= n else s[:n].rsplit(' ', 1)[0] + '…'
REF = re.compile(r'\b\d+:\d+\b|رواه|Sahih|Sunan|Jami|Bukhari|Muslim|Tirmidhi|Abu Dawud|Ibn Majah|Nasa.i|Musnad')
EMO = re.compile('[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]')
def tidy(t):
    t = re.sub(r'\s{2,}', ' ', EMO.sub('', t)).strip()
    t = re.sub(r'^Source:\s*', '', t)
    return re.sub(r'\s*·\s*[^·]*\|[^·]*$', '', t).strip()   # drop series label "· Athkaar | أذكار"
def source(cap):
    out = []
    ps = paras(cap)
    for p in ps:
        for l in p.split('\n'):
            t = l.strip()
            if SRC.search(t) or t.startswith('Translation:'): out.append(t)
    if not out:   # e.g. Names: "﴿…﴾ · الحشر ٢٤" + "Al-Hashr 59:24"
        for p in ps:
            if REF.search(p) and len(p) < 300: out = [l.strip() for l in p.split('\n') if l.strip()]; break
    return out
def series(it):
    i, k = it['id'], it.get('content_key', '')
    if i.startswith('tawassul'): return 'tawassul'
    if k.startswith('names'): return 'names'
    if i.startswith('bookquote'): return 'book'
    if i.startswith('moment-ayah'): return 'ayah'
    if 'tasbeeh' in i or 'tasbeeh' in k: return 'tasbeeh'
    if i.startswith('fri'): return 'friday'
    return it['kind']
STYLE = {
 'tawassul': "A Ma'een duaa card with a gold Islamic star pattern border",
 'friday': "A Ma'een Friday card in Ma'een colours with a gold Islamic pattern",
 'names': "A Ma'een card for the Beautiful Names of Allah, the Name in gold round Thuluth calligraphy on a sand background",
 'book': "A Ma'een \"From the books\" quote card with a gold frame",
 'ayah': "An illuminated parchment page with gold Islamic ornament, part of Ma'een's \"A Moment with an Ayah\" series",
 'carousel': "A Ma'een card in teal and gold with an Islamic star pattern",
 'image': "A Ma'een card in teal and gold with an Islamic star pattern",
}
LINES = {
 'book': ["Save this 🔖 and come back to it when you need it.", "Share it with someone who would benefit from it 🤍",
          "Which line stayed with you? Save it 🔖 for later."],
 'default': ["احفظها 🔖 وأرسلها لمن تحب\nSave it 🔖 and send it to someone you love",
             "شاركها مع من يحتاجها اليوم 🤍\nShare it with someone who needs it today",
             "احفظها لتعود إليها 🔖\nSave it so you can come back to it",
             "أرسلها لمن تحب، فالدال على الخير كفاعله 🤍\nSend it to someone you love; the one who guides to good is like the one who does it"],
}
def pick(it, opts): return opts[int(hashlib.md5(it['id'].encode()).hexdigest(), 16) % len(opts)]
def make_alt(it):
    ps = paras(it['caption']); s = series(it)
    CTA = re.compile(r'@maeen|YouTube|^(Send|Share|Save|Repost|Pause|Listen|Follow|For anyone|For a |For your)', re.M)
    pure = [p for p in ps if not AR.search(p) and not SRC.search(p) and not REF.search(p) and not CTA.search(p)]
    en = next((p for p in pure if len(p) > 40), pure[0] if pure else '')
    if s == 'book': en = ' '.join(en_lines(ps[0]))
    if s == 'friday':   # greeting + ayah translation share paragraphs with the Arabic
        mixed = [' '.join(en_lines(p)) for p in ps if ar_lines(p) and en_lines(p) and not SRC.search(p) and not CTA.search(p)]
        en = '. '.join(x.rstrip('.') for x in mixed[:2]) + '.' if mixed else en
    if s == 'names':
        en = next((' '.join(en_lines(p)) for p in ps if ar_lines(p) and en_lines(p)), '') + '. ' + en
    en = clip(EMO.sub('', en).replace('"', "'"), 300)
    bits = [STYLE.get(s, STYLE['carousel']) + '.']
    if en: bits.append((f"Quote: \"{en}\"" if s == 'book' else f"Text: {en}" if s == 'names' else f"Arabic text with its English translation: \"{en}\""))
    src = source(it['caption'])
    if src:
        segs = [g.strip() for l in src for g in tidy(l).split(' · ') if g.strip() and not AR.search(g)]
        if s == 'tawassul':
            names, ref = (segs + ['', ''])[:2]
            bits.append(f"A duaa written by Ma'een, calling on Allah by His Name{'s' if ',' in names else ''} {names}" + (f" ({ref})." if ref else '.'))
        elif segs:
            t = clip(' · '.join(segs), 160)
            bits.append('Source: ' + (t if t.endswith('…') else t.rstrip('.') + '.'))
    return clip(' '.join(bits), 950)
ROT = [
 "سُبْحَانَ اللهِ وَبِحَمْدِهِ 🤍\nSubhanAllahi wa bihamdihi\nSend it to someone you love · Follow · Like · Share · Save",
 "الْحَمْدُ لِلَّهِ عَلَى كُلِّ حَالٍ\nAlhamdulillah, always 🤍\nSave it 🔖 for a day you need it\nكن جزءًا من الخير · Be part of something good",
 "أَرْسِلْهَا لِمَنْ يَنْتَظِرُ فَرَجًا مِنَ اللهِ\nSend it to someone waiting on Allah's relief 🤍\n«الدال على الخير كفاعله» (الترمذي ٢٦٧٠) · Guiding to good is like doing it",
 "لَا إِلَٰهَ إِلَّا اللهُ 🤍\nKeep your tongue moist with His remembrance\nFollow · Like · Share · Save",
 "احْفَظْهَا 🔖 وَعُدْ إِلَيْهَا\nSave it and come back to it\nWho will you send it to today? 🤍",
 "أَسْتَغْفِرُ اللهَ وَأَتُوبُ إِلَيْهِ\nAstaghfirullah 🤍\nShare it, and be part of something good · Follow @maeenrecitations",
]
FRI = "اللَّهُمَّ صَلِّ وَسَلِّمْ عَلَى نَبِيِّنَا مُحَمَّدٍ ﷺ\nSend salawat, and send this to someone on Jumu'ah 🤍"
FC_MAP = None
def make_comment(it, k=0):
    """First comment must match its own post (person 12 Dec 2026): written per item in tools/first_comments.json
    (one Arabic line + one English line tied to the post, Instagram action). Friday and tasbeeh keep their own
    content-tied lines. No generic rotating comment: an item with no written comment gets none, and is listed
    so the gate can write one before it posts."""
    global FC_MAP
    if FC_MAP is None:
        import os
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'first_comments.json')
        FC_MAP = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}
    if it['id'] in FC_MAP: return FC_MAP[it['id']]
    s = series(it)
    if s == 'friday': return FRI
    if s == 'tasbeeh':
        first = it['caption'].split('\n')[0].split(' · ')[0].strip()
        return f"{first} 🤍\nFinished your 100? Send it to someone so they can count too"
    MISSING.append(it['id'])
    return ''
MISSING = []
def main():
    p, since = sys.argv[1], sys.argv[2]; force = '--force' in sys.argv
    d = json.load(open(p, encoding='utf-8')); n = 0; k = 0
    for it in sorted(d['items'], key=lambda x: x['when']):
        if it['when'][:10] < since or 'instagram' not in it.get('platforms', []): continue
        if it['kind'] in ('carousel', 'image') and (force or not it.get('alt')): it['alt'] = make_alt(it); n += 1
        if it['id'].endswith('-story'): continue
        if force or not it.get('first_comment'):
            c = make_comment(it, k)
            if c: it['first_comment'] = c
            else: it.pop('first_comment', None)
        k += 1
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'alt added to {n} items')
    if MISSING: print(f'NO FIRST COMMENT (write one in tools/first_comments.json): {len(MISSING)}: ' + ' '.join(MISSING))
if __name__ == '__main__': main()

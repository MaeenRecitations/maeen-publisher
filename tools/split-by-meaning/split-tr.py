"""24 Dec 2026: the cuts now follow the MEANING (align.py: word-by-word glosses + full translations), not the length share. A cut costs what it leaves under the wrong Arabic words, plus the clause cost below.
Usage since 24 Dec: split-tr.py <in.json> <out.json> <surah number>
23 Dec 2026 (gate): shares a verse's translation out over its cards, cut at clause ends near the length share.
Preference near the share: sentence end (always before a joining or relative word); semicolon, colon or "and whoever / and if"; comma, dash; joining word; else the nearest word
boundary (listed). Where the three languages have the same number of sentences, a cut that is a sentence end falls after the same sentence in all three.
Never inside a bracket, never after a small joining word; not inside a fixed pair, no subject left alone at the end of a card, no one or two loose words (listed if the verse leaves no other way).
Where he goes back over 4 words or more (a third of the card or more) the translation goes back too, but only as a whole clause; else it just goes on. A card of up to three Arabic
words with no clause of its own keeps the text of the card before on the screen, rather than running ahead of the recited words.
Proof, blocking: the cards joined (repeated piece taken out) must equal the full translation, word for word, in order.
Usage: split-tr.py <in.json> <out.json>    in: [{aya, nW, parts: [[w0, w1], ...], en, ur, id}]   out: {"cards": {"aya/part": {en, ur, id}}, "listed": [...]}"""
import json, re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align
SURAH = 0; ALPHA = 1.1

JOIN = {'en': 'and but or so then who whom whose which when while if because for except until unless lest nor whereas after before where that as whether though although rather'.split(),
        'ur': 'اور مگر لیکن کہ تو پھر جب جو یا تاکہ بلکہ کیونکہ اگر حالانکہ جن جس جنہیں جنہوں سوائے چنانچہ ورنہ پس جبکہ یہاں جیسے گویا یہی یہ سو وه وہ بیشک بےشک یقیناً'.split(),
        'id': 'dan atau tetapi tapi lalu kemudian maka sehingga agar supaya karena jika apabila ketika yang bahwa kecuali sedang sedangkan padahal sebelum sesudah setelah hingga sampai serta melainkan namun bila sebab untuk sebagaimana seperti bahkan'.split()}
# words that must not END a card (something belongs to them), and words that must not BEGIN one (they belong to the word before)
NOEND = {'en': set(JOIN['en']) | set('the a an of to in on at by with from into upon over under among between through against about is are was were be been has have had will would shall should may might can could not no his her its their your our my this these those every each all any indeed o i we he she they'.split()),
         'ur': set(JOIN['ur']) | set('اس ان اے نہ ایک ہر کسی میری میرے میرا تمہارے تمہاری اپنے اپنی اپنا جنکی و نہیں بے کا کے جسے جنہیں اسے'.split()),
         'id': set(JOIN['id']) | set('di ke dari pada kepada dengan dalam oleh bagi akan telah tidak tidaklah para suatu sebuah seorang setiap semua adalah wahai sangat lebih itu- ini-'.split())}
NOSTART = {'en': set(), 'id': set('itu ini pun lah nya mereka-lah'.split()),
           'ur': set('کا کی کے کو سے میں پر نے ہے ہیں ہو ہوں تھا تھی تھے گا گی گے تک ہی بھی لیے لئے ساتھ پاس بعد والا والے والی والوں کر کرو کرتے کرتا کرتی دیا دی دئیے گیا گئی گئے رہا رہے رہی چکا چکے چکی جائے جاتا جاتے جاتی سکتا سکتے سکتی کرنے کرے کریں کیا کرکے کردیا رہیں رہو رہوں رہتے رہتا رہتی لیا لیتے لے گئیں'.split())}
PAIRS = {'en': ['heavens and the earth', 'heavens and earth', 'heaven and earth', 'earth and the heavens', 'night and the day', 'night and day', 'day and night', 'day and the night', 'so that', 'such as', 'as if', 'even if', 'one another', 'each other', 'except that', 'rather than', 'as for', 'as well as', 'east and the west', 'land and sea', 'men and women', 'other than', 'in order'],
         'ur': ['ایک دوسرے', 'اللہ تعالیٰ', 'آسمانوں اور زمین', 'آسمان اور زمین', 'آسمان وزمین', 'زمین اور آسمان', 'زمین و آسمان', 'آسمان و زمین', 'رات اور دن', 'دن اور رات', 'رات دن', 'دن رات', 'مشرق و مغرب', 'کیوں نہ', 'جو کچھ', 'جو کوئی', 'جس طرح', 'اس طرح', 'اسی طرح', 'کسی نہ کسی', 'یہاں تک کہ', 'اس لئے کہ', 'اس لیے کہ', 'جب تک', 'جب کہ', 'اور نہ', 'سوائے اس', 'نہ کہ'],
         'id': ['langit dan bumi', 'bumi dan langit', 'malam dan siang', 'siang dan malam', 'satu sama lain', 'sebagian yang lain', 'orang yang', 'oleh karena itu', 'selain itu', 'timur dan barat', 'laki-laki dan perempuan', 'apa yang', 'apa saja', 'barang siapa', 'yang lain']}
TRAIL = '"\'”’“‘»«)]}'
OPEN, CLOSE = '([{', ')]}'
ZW = dict.fromkeys(map(ord, '\u200c\u200d\u200e\u200f\ufeff'))


def bare(w): return re.sub(r'^[\W_]+|[\W_]+$', '', w.translate(ZW)).lower()


REL = {'en': set('whoever whatever if when he those as whom for indeed'.split()), 'ur': set('جو جس جسے جن جنہیں اگر جب جنہوں جبکہ بیشک یقیناً'.split()), 'id': set('barang jika apabila ketika siapa orang-orang sesungguhnya bila'.split())}
AND = {'en': {'and', 'but', 'or'}, 'ur': {'اور', 'لیکن', 'مگر', 'یا'}, 'id': {'dan', 'tetapi', 'atau'}}
THEN = {'en': {'then'}, 'ur': {'تو'}, 'id': {'maka', 'niscaya'}}
INF = 1e9
# cost of a cut: sentence end, semicolon/colon, comma/dash or "and whoever", joining word, plain, plain and ugly, fixed pair, after a joining word, inside a bracket
PEN = {0: 0.0, 1: 0.10, 2: 0.25, 3: 0.55, 4: 1.2, 5: 1.7, 6: 6.0, 7: 30.0, 9: 90.0}


def classes(W, lang):
    """For every gap p (before word p) its class (see PEN), and an extra cost for a bare subject or one or two loose words beside it."""
    n = len(W); B = [bare(w) for w in W]; c = [4] * (n + 1); x = [0.0] * (n + 1); depth = 0; J = set(JOIN[lang])
    for p in range(1, n):
        for ch in W[p - 1]:
            if ch in OPEN: depth += 1
            elif ch in CLOSE: depth = max(0, depth - 1)
        if depth: c[p] = 9; continue
        r = W[p - 1].translate(ZW).rstrip(TRAIL) or W[p - 1]; e = r[-1]
        if e in '.!?۔؟…': c[p] = 0
        elif e in ';:؛': c[p] = 1
        elif e in ',،–—-':
            c[p] = 2
            if B[p] in THEN[lang]:                                              # "... and whoever X, | then Y": the cut belongs before "and whoever"
                x[p] = 0.25; k = p - 1
                while k > max(0, p - 9) and c[k] > 1: k -= 1
                if k > 0 and c[k] == 1 and B[k] in AND[lang]: x[p] = 1.1
        elif B[p - 1] in J: c[p] = 7
        elif B[p] in JOIN[lang] and B[p - 1] not in NOEND[lang]: c[p] = 1 if B[p] in AND[lang] and p + 1 < n and B[p + 1] in REL[lang] else 3      # "and whoever ..." opens a new clause: before a comma
        elif B[p - 1] in NOEND[lang] or B[p] in NOSTART[lang]: c[p] = 5
        if B[p - 1] and B[p - 1] == B[p] and c[p] >= 2: c[p] = 6               # بار بار
        if W[p] in ('–', '—', '-') or not B[p]: c[p] = 9                      # a dash or a lone mark stays with the words before it
    for ph in PAIRS[lang]:
        q = ph.split(); k = len(q)
        for i in range(n - k + 1):
            if B[i:i + k] == q:
                for p in range(i + 1, i + k):
                    if c[p] >= 2 and c[p] < 7: c[p] = 6
    last = 0
    for p in range(1, n):
        if c[p] >= 3 and c[p] < 7 and p - last < 4 and last: x[p] += 2.0       # a subject or a loose start alone at the end of a card
        if c[p] == 2 and p - last < 3 and last: x[p] += 1.2                     # "Yes, |"
        if c[p] <= 2: last = p
    nxt = n
    for p in range(n - 1, 0, -1):
        if c[p] >= 3 and c[p] < 7 and nxt - p < 3 and nxt < n: x[p] += 1.5       # "much of | creation, so ..."
        if c[p] <= 2: nxt = p
    return c, x


class Lang:
    def __init__(self, text, parts, nW, lang, aya):
        self.W = text.split(' '); self.n = len(self.W); self.c, self.x = classes(self.W, lang); self.lang = lang; self.nW = nW; self.parts = parts
        self.pos = [0]
        for w in self.W: self.pos.append(self.pos[-1] + len(w) + 1)
        self.T = self.pos[-1]; self.ends = []; self.owner = []
        for w0, w1 in parts:
            if not self.ends or w1 > self.ends[-1]: self.ends.append(w1)
            self.owner.append(len(self.ends) - 1)
        self.ends[-1] = nW; self.m = len(self.ends); P, w8 = align.post(SURAH, aya, lang, self.W); self.P, self.w8 = P, w8; self.M = [align.mis(P, w8, e) for e in self.ends]; self.tg = [self.place(M, e) for M, e in zip(self.M[:-1], self.ends)] + [float(self.T)]; again = [False] * self.m; hi = 0
        for (w0, w1), o in zip(parts, self.owner):
            if hi and w0 <= hi: again[o] = True
            hi = max(hi, w1)
        new = [e - (self.ends[i - 1] if i else 0) for i, e in enumerate(self.ends)]
        self.stay = [i > 0 and new[i] <= 3 for i in range(self.m)]      # this card may keep the clause of the card before
        self.sent = [p for p in range(1, self.n) if self.c[p] == 0]

    def place(self, M, e):
        """24 Dec: where the meaning of the recited words ends in the translation (the gap with the least misplaced meaning; ties: the best clause end, then the length share)"""
        lo = min(M[1:self.n]) if self.n > 1 else 0; near = [p for p in range(1, self.n) if M[p] <= lo + 0.05]
        return float(self.pos[min(near, key=lambda p: (PEN[self.c[p]] + self.x[p] + abs(self.pos[p] - e / self.nW * self.T) / self.T), default=self.n)])

    def cost(self, i, p):
        if p == self.n: return 2.2 + ALPHA * (self.M[i][p] - min(self.M[i]))
        return PEN[self.c[p]] * (1 if self.c[p] > 6 else 0.8) + self.x[p] * 0.6 + ALPHA * (self.M[i][p] - min(self.M[i])) + 0.4 * abs(self.pos[p] - self.tg[i]) / self.T

    def best(self, fix=()):
        fix = dict(fix); n, m = self.n, self.m; few = lambda k: 0 if k >= 3 else 3.0 * (3 - k)
        D = [[INF] * (n + 1) for _ in range(m)]; F = [[0] * (n + 1) for _ in range(m)]
        for i in range(m):
            for p in ([n] if i == m - 1 else [fix[i]] if i in fix else range(1, n + 1)):
                if i < m - 1 and p == n and not all(self.stay[i + 1:]): continue
                own = self.cost(i, p) if i < m - 1 else 0
                if i == 0: D[0][p] = own + few(p); continue
                lo = D[i - 1]
                for q in range(1, p + 1 if self.stay[i] else p):
                    if lo[q] < INF:
                        v = lo[q] + (own + few(p - q) if p > q else 1.9)
                        if v < D[i][p]: D[i][p] = v; F[i][p] = q
        if D[m - 1][n] >= INF: return INF, None
        cut = [n]
        for i in range(m - 1, 0, -1): cut.insert(0, F[i][cut[0]])
        return D[m - 1][n], cut

    def spans(self, cut):
        c, pos, W, n, out, reach, seen = self.c, self.pos, self.W, self.n, [], 0, 0
        for (w0, w1), o in zip(self.parts, self.owner):
            e = cut[o]; s = reach; ov = seen - w0 + 1; seen = max(seen, w1); back = self.place(align.mis(self.P, self.w8, w0 - 1), w0 - 1) if w0 > 1 else 0.0; L = max(24.0, (w1 - w0 + 1) / self.nW * self.T)
            whole = lambda p: p == 0 or (c[p] <= 2 and self.x[p] < 1)
            if e <= reach:                                        # nothing new: the clause of the card before stays on, from a clause start, else the whole card
                e = reach; a0 = out[-1][0]; ok = [p for p in range(a0, e) if whole(p) and e - p >= 3 and self.x[p] < 1]; s = min(ok, key=lambda p: abs(pos[p] - back), default=a0)
            elif reach and ov >= 4 and ov * 3 >= w1 - w0 + 1 and (e == n or c[e] <= 2):
                ok = [p for p in range(0, reach) if whole(p) and abs(pos[p] - back) / L <= 0.35]
                if ok: s = min(ok, key=lambda p: abs(pos[p] - back))
            out.append((s, e)); reach = max(reach, e)
        return out


OPENER = {'en': set('and but or so then while indeed'.split()), 'ur': set('اور لیکن مگر یا تو پھر پس یہی'.split()), 'id': set('dan tetapi atau maka lalu kemudian sedang sedangkan'.split())}


def own_piece(a, cut):
    """23 Dec, 11:20 (gate): a card shows the card before again only when no whole piece of its own exists: one that begins and ends at a clause (or before a joining word), three words or more, near its place."""
    op = OPENER[a.lang]; good = lambda p: p == a.n or (a.x[p] < 1 and (a.c[p] <= 2 or (a.c[p] == 3 and bare(a.W[p]) in op)))
    for i in range(1, a.m):
        if cut[i] != cut[i - 1]: continue
        keep = a.stay[i]; a.stay[i] = False; q = a.best()[1]; a.stay[i] = keep
        if not q: continue
        p, e = q[i - 1], q[i]
        far = (a.pos[p] - a.tg[i - 1]) / a.T; late = (a.pos[e] - a.tg[i]) / a.T if e < a.n else 0
        off = lambda z: sum(a.M[j][z[j]] - min(a.M[j]) for j in range(a.m - 1))
        if off(q) <= off(cut) + 0.25 and p < a.n and good(p) and good(e) and e - p >= 3 and all(y - x >= 3 for x, y in zip(q, q[1:]) if y > x) and -0.2 <= far <= 0.06 and late <= 0.06 and all(good(x) or x in cut for x in q): cut = q
    return cut


def verse(v):
    """-> {lang: (Lang, cuts)}: every language alone first, then the same sentence for all where they have as many sentences."""
    A = {k: Lang(v[k], [tuple(p) for p in v['parts']], v['nW'], k, v['aya']) for k in ('en', 'ur', 'id')}; R = {k: a.best() for k, a in A.items()}; bad = [k for k in R if R[k][1] is None]
    if bad: raise SystemExit(f"verse {v['aya']} {bad}: too few words for {len(v['parts'])} cards")
    S = {len(a.sent) for a in A.values()}; m = A['en'].m
    if len(S) == 1 and max(S) > 0 and m > 1:
        fixed = []; at = lambda i: {k: A[k].sent.index(R[k][1][i]) if R[k][1][i] in A[k].sent else None for k in A}
        for i in range(m - 1):
            now = at(i); want = sorted({x for x in now.values() if x is not None})
            if not want: continue
            if len(set(now.values())) == 1: fixed.append((i, want[0])); continue
            tries = []
            for x in want:
                q = {k: A[k].best([(a, A[k].sent[b]) for a, b in fixed + [(i, x)]]) for k in A}
                if all(z[1] for z in q.values()): tries.append((sum(z[0] for z in q.values()), x, q))
            if tries:
                tot, x, q = min(tries, key=lambda z: z[0])
                if tot <= sum(z[0] for z in R.values()) + 2.5: R = q; fixed.append((i, x))
    return {k: (A[k], own_piece(A[k], R[k][1])) for k in A}


def prove(text, texts, spans):
    """Joined without the repeated piece, the cards are the full text."""
    out = []; r = 0
    for t, (a, b) in zip(texts, spans):
        w = t.split(' '); assert len(w) == b - a and a <= r, 'a gap between two cards'
        out += w[r - a:] if b > r else []; r = max(r, b)
    assert ' '.join(out) == text, 'the joined cards differ from the full translation'


WHY = {3: 'joining word', 4: 'no clause end near', 5: 'no clause end near', 6: 'inside a fixed pair', 7: 'after a joining word', 9: 'inside a bracket'}


def run(rows):
    cards = {}; listed = []
    for v in rows:
        for lang, (a, cut) in verse(v).items():
            W = a.W; sp = a.spans(cut); texts = [' '.join(W[s:e]) for s, e in sp]; prove(v[lang], texts, sp)
            for k, t in enumerate(texts): assert t.strip(); cards.setdefault(f"{v['aya']}/{k + 1}", {})[lang] = t
            for p in dict.fromkeys(cut[:-1]):
                if p < a.n and (a.c[p] >= 4 or a.x[p] >= 1): listed.append(dict(aya=v['aya'], lang=lang, why=WHY.get(a.c[p], 'loose words beside the cut') if a.c[p] >= 4 else 'loose words beside the cut', cut=' '.join(W[max(0, p - 4):p]) + ' | ' + ' '.join(W[p:p + 4])))
            for (s, e), t in zip(sp, texts):
                if e - s < 3: listed.append(dict(aya=v['aya'], lang=lang, why=f'only {e - s} word(s) on a card', cut=t))
    return cards, listed


if __name__ == '__main__':
    SURAH = int(sys.argv[3]); rows = json.load(open(sys.argv[1], encoding='utf-8-sig')); cards, listed = run(rows)
    json.dump(dict(cards=cards, listed=listed), open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'translation split: {len(rows)} verses, joined cards equal the full text in all three languages; no good place: {len(listed)} cuts')
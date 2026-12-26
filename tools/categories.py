"""The one table of Ma'een post categories, and whether the AI voice may read them (categories: his list, 22 Dec 2026
7:42 AM Bahrain; voice: his card, 22 Dec 10:41 AM, "Test on tawassul only" until he decides on 2-3 January).
Slot names say WHEN a post goes out; the category says WHAT it is. load_all, retime and stories depend on the slot
names, so the category is worked out from the item and never stored in the slot.
  python3 tools/categories.py schedule.json [--from ISO_TIME]     counts per category, exits 1 if a voiced item may not be voiced"""
import json, sys
from datetime import datetime, timedelta, timezone

# key: (Arabic name, English name, AI voice allowed). VOICE rule: Quran text is never read by the AI voice.
CATS = {
    'tawassul':     ('توسّل', 'Tawassul', True),
    'adhkar':       ('أذكار', 'Adhkar', False),
    'duaa-sunnah':  ('دعاء من السنة', 'Duaa from the Sunnah', False),
    'book':         ('من كتب أهل العلم', 'From the books of the scholars', False),
    'duaa-quran':   ('دعاء من القرآن', 'Duaa from the Quran', False),
    'quran':        ('من القرآن الكريم', 'Verses and dhikr from the Quran', False),
    'hadith':       ('من السنة النبوية', 'Hadith', False),
    'note':         ('رسالة لقلبك', 'A Note for Your Heart', False),
    'for-you':      ('لك', 'For you', False),
    'strangers':    ('للغرباء', 'For the strangers', False),
    'abshir':       ('أبشر', 'Abshir', False),
    'lit-book':     ('الكتاب المضيء', 'Lit book', False),
    'tasbeeh':      ('عدّاد التسبيح', 'Tasbeeh counter', False),
    'friday':       ('الجمعة', 'Friday', False),
    'names':        ('أسماء الله الحسنى', 'Names of Allah', False),
    'special':      ('مناسبات', 'Special days', False),
    'announce':     ('إعلان سلسلة', 'Film series announcement', True),   # his words, 26 Dec 7:39 PM: the film narrator reads it
}
SLOTS = (('Tawassul', 'tawassul'), ('Book quote', 'book'), ('A Note for Your Heart', 'note'), ('Abshir', 'abshir'),
         ('Lit-book', 'lit-book'), ('For you', 'for-you'), ('Tasbeeh', 'tasbeeh'), ('Friday', 'friday'),
         ('Name of Allah', 'names'), ('Verse Reel', 'quran'), ('A Moment with an Ayah', 'quran'), ('Special', 'special'), ('Announcement', 'announce'))
# the type tag printed on every daily duaa caption
TAGS = (('| دعاء من القرآن', 'duaa-quran'), ('| دعاء من السنة', 'duaa-sunnah'), ('| أذكار', 'adhkar'), ('| من السنة النبوية', 'hadith'))

def category(it):
    """Category key of a schedule item (feed post, -fb copy or Story), or None if it can't be told."""
    if any(f.startswith('strangers/') for f in it.get('files', [])): return 'strangers'
    slot, cap = it.get('slot', ''), it.get('caption', '')
    if slot.startswith('Story at '): slot = slot.split('(', 1)[-1]
    for s, k in SLOTS:
        if slot.startswith(s): return k
    for t, k in TAGS:
        if t in cap:
            # adhkar whose words are themselves a verse (e.g. At-Tawbah 9:129) count as Quran, so they are never voiced
            return 'quran' if k == 'adhkar' and (cap.startswith('﴿') or '\n📖' in cap) else k
    return 'quran' if cap.startswith('﴿') else None

def may_voice(it):
    k = category(it)
    return bool(k and CATS[k][2])

if __name__ == '__main__':
    a = sys.argv[1:]
    frm = datetime.fromisoformat(a[a.index('--from') + 1]) if '--from' in a else datetime.now(timezone(timedelta(hours=3)))
    items = [i for i in json.load(open(a[0], encoding='utf-8'))['items'] if datetime.fromisoformat(i['when']) >= frm]
    n, bad = {}, []
    for i in items:
        k = category(i); r = n.setdefault(k, [0, 0]); r[0] += 1; r[1] += bool(i.get('ai_label'))
        if k is None or (i.get('ai_label') and not may_voice(i)): bad.append(i)
    for k, (t, v) in sorted(n.items(), key=lambda x: -x[1][0]):
        name = CATS[k][1] if k else 'UNKNOWN'
        print(f"{name:34} {t:4} items, {v:3} voiced, voice {'allowed' if k and CATS[k][2] else 'never'}")
    for i in bad: print('FAIL', i['when'][:16], i['id'], category(i))
    sys.exit(1 if bad else 0)

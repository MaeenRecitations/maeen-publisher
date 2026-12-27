"""One-off announcement Reel on all four apps (his ask 26 Dec: the By Measure series). Prepares only; you push.
Usage: announce.py ID "2026-12-26T21:00:00+03:00" reel.mp4 caption.txt [first_comment.txt] [--cover=SECOND] [--ai] [--story=FILE] [--alt=TEXT] [--write]
caption.txt: the full caption with exactly 5 hashtags as the last paragraph. Facebook, Telegram and Threads get it without the hashtags;
long text goes to a reply (Telegram 1024, Threads 500). --write copies the file to the media repo and adds the item; without it only the checks run."""
import json, os, shutil, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R)
import publish, add_channels as ac
MR = os.path.join(os.environ.get('MEDIA_REPO', '/home/user/maeen-media'), 'media')
alt = [x[6:] for x in sys.argv if x.startswith('--alt=')]; cov = [x for x in sys.argv if x.startswith('--cover=')]; a = [x for x in sys.argv[1:] if not x.startswith('--')]; iid, when, f, cap = a[:4]
cap = open(cap, encoding='utf-8').read().strip()
AI = 'صوت السرد مصنوع بأدوات الذكاء الاصطناعي.\nNarration voice made with AI tools.'
if '--ai' in sys.argv and 'AI tools' not in cap: h, t = cap.rsplit('\n\n', 1); cap = f'{h}\n\n{AI}\n\n{t}'
paras = cap.split('\n\n')
assert paras[-1].startswith('#'), 'hashtags must be the last paragraph'
img = not f.endswith('.mp4'); rel = f'ads/{iid}' + ('.jpg' if img else '.mp4'); CH = '' if 'youtu.be/' in cap else '\nhttps://youtube.com/@MaeenRecitations'   # no film link in the caption: the channel's
paras = [q.replace('\nوالرابط في نبذة الحساب أيضًا.', CH).replace(' والرابط في نبذة الحساب أيضًا.', CH).replace(' Link in bio.', '') for q in paras]   # the link can be tapped outside Instagram
body = '\n\n'.join(paras[:-1]); u = lambda t: len(t.encode('utf-16-le')) // 2
it = dict(id=iid, when=when, slot='Announcement', kind='image' if img else 'reel', files=[rel], caption=cap, caption_fb=body, content_key=iid, own_text=True,
          platforms=['instagram', 'facebook', 'telegram', 'threads'], story_after_minutes=3, fb_story_after_minutes=3, threads_topic='Islam')
if len(a) > 4: it['first_comment'] = open(a[4], encoding='utf-8').read().strip()
if '--ai' in sys.argv: it['ai_label'] = True   # AI voice or images
sf = [x[8:] for x in sys.argv if x.startswith('--story=')]; sec = lambda x: float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', x]))
if sf: it['story_file'] = f'ads/{iid}-story' + os.path.splitext(sf[0])[1]
assert img or sec(sf[0] if sf else f) <= 60, 'over 60 s: a Story needs its own copy, --story=FILE'
if alt: it['alt'] = alt[0]
if cov: it['cover_ms'] = int(float(cov[0][8:]) * 1000)
th = ac.th_chunks(paras[:-1]); it['threads_text'] = th[0]
if len(th) > 1: it['threads_more'] = th[1:]
if u(body) <= 1024: it['caption_tg'] = body
else:
    c, r = [], paras[:-1]
    while r and u('\n\n'.join(c + [r[0]])) <= 1000: c.append(r.pop(0))
    it['caption_tg'] = '\n\n'.join(c); it['caption_tg_more'] = '\n\n'.join(r)
if '--write' in sys.argv: os.makedirs(MR + '/ads', exist_ok=True); shutil.copyfile(f, os.path.join(MR, rel)); [shutil.copyfile(x, os.path.join(MR, it['story_file'])) for x in sf]
st = json.load(open(R + '/state/posted.json')); errs = publish.checks(it, st, MR if '--write' in sys.argv else None)
print(json.dumps(it, ensure_ascii=False, indent=1)); print('size MB', round(os.path.getsize(f) / 1e6, 1), 'Telegram limit 50'); print('PROBLEMS', errs)
if '--write' in sys.argv and not errs:
    p = R + '/schedule.json'; d = json.load(open(p)); assert iid not in {i['id'] for i in d['items']}
    d['items'].append(it); open(p, 'w').write(json.dumps(d, ensure_ascii=False, indent=1) + '\n'); print('added to schedule.json')

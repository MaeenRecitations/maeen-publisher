"""Telegram bots can send files up to 50 MB; a bigger Reel fails with 413 (verse-2026-12-22-2300 missed there on 22 Dec).
For every coming Telegram Reel above LIMIT, write a lighter copy at media/tg/<same path>: same picture size and frame rate,
sound copied untouched, video re-encoded in two passes to fit. channels.tg_post sends the copy when it is there.
Gate rule 23 Dec: each copy is checked over the whole file (SSIM >= 0.985, same size, frame count and length, identical
decoded audio, under 47 MB). Under 0.985 it is encoded once more, finer (gate, 24 Dec). A copy that still fails is deleted and the item gets "tg_hold": Telegram is held, send it to the gate.
  python3 tools/tgcopy.py schedule.json <media_root> <from> <to> [--dry]      (load_all.py runs it for each window)"""
import json, os, re, subprocess, sys, tempfile
LIMIT, TARGET, MAXCOPY, MINSSIM = 47 * 2**20, 44 * 2**20, 47_000_000, 0.985

def make(src, dst, preset='medium', extra=()):
    q = lambda *a: subprocess.check_output(['ffprobe', '-v', 'error', *a, '-of', 'csv=p=0', src], text=True).strip().split('\n')[0].strip(',')
    dur = float(q('-show_entries', 'format=duration')); abr = int(q('-select_streams', 'a:0', '-show_entries', 'stream=bit_rate') or 192000)
    vbr = int(TARGET * 8 / dur - abr - 20000); os.makedirs(os.path.dirname(dst), exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        v = ['-c:v', 'libx264', '-preset', preset, *extra, '-pix_fmt', 'yuv420p', '-b:v', str(vbr), '-maxrate', str(int(vbr * 1.6)), '-bufsize', str(vbr * 2), '-passlogfile', t + '/p']
        ff = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', src, '-map', '0:v:0']
        subprocess.run([*ff, *v, '-pass', '1', '-an', '-f', 'null', '-'], check=True)
        subprocess.run([*ff, '-map', '0:a:0', *v, '-pass', '2', '-c:a', 'copy', '-movflags', '+faststart', dst], check=True)

def check(src, dst):
    """Reasons the copy fails; empty = pass."""
    def info(f):
        j = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate,nb_read_packets:format=duration', '-of', 'json', f]))
        return {**j['streams'][0], 'duration': round(float(j['format']['duration']), 2)}
    pcm = lambda f: subprocess.check_output(['ffmpeg', '-nostdin', '-loglevel', 'error', '-i', f, '-map', '0:a:0', '-c:a', 'pcm_s16le', '-f', 'md5', '-'])
    bad = []; n = os.path.getsize(dst); x, y = info(src), info(dst)
    if n >= MAXCOPY: bad.append(f'{n / 1e6:.1f} MB')
    if x != y: bad.append(f'picture {x} vs {y}')
    if pcm(src) != pcm(dst): bad.append('audio differs')
    e = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-i', dst, '-i', src, '-lavfi', '[0:v][1:v]ssim', '-an', '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = re.findall(r'All:([\d.]+)', e); v = float(m[-1]) if m else 0
    if v < MINSSIM: bad.append(f'SSIM {v}')
    return bad, v

def run(items, media, a, b, dry=False):
    failed = []
    use = {}
    for i in items:
        if i['kind'] == 'reel' and 'telegram' in i.get('platforms', []) and a <= i['when'][:10] <= b: use.setdefault(i['files'][0], []).append(i)
    for f in sorted(use):
        src, dst = os.path.join(media, f), os.path.join(media, 'tg', f)
        if not os.path.exists(src) or os.path.getsize(src) <= LIMIT or os.path.exists(dst): continue
        if dry: print('telegram copy needed:', f); continue
        make(src, dst); bad, v = check(src, dst)
        if v < MINSSIM: make(src, dst, 'slower', ('-tune', 'ssim')); bad, v = check(src, dst)   # gate, 24 Dec: one finer try before holding
        for i in use[f]:
            if bad: i['tg_hold'] = 'Telegram copy failed: ' + ', '.join(bad)
            else: i.pop('tg_hold', None)
        if bad: failed.append(f); os.remove(dst); print(f'TELEGRAM HELD: {f}: {bad} ' + ('(send to the gate to look at)' if v >= 0.98 else '(stays held: under 0.98)'))
        else: print(f'telegram copy: {f} {os.path.getsize(src) / 1e6:.1f} -> {os.path.getsize(dst) / 1e6:.1f} MB, SSIM {v:.4f}, checks pass')
    return failed

if __name__ == '__main__':
    d = json.load(open(sys.argv[1])); run(d['items'], *sys.argv[2:5], dry='--dry' in sys.argv)
    if '--dry' not in sys.argv: json.dump(d, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)

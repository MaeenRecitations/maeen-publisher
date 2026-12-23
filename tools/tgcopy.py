"""Telegram bots can send files up to 50 MB; a bigger Reel fails with 413 (verse-2026-12-22-2300 missed there on 22 Dec).
For every coming Telegram Reel above LIMIT, write a lighter copy at media/tg/<same path>: same picture size and frame rate,
sound copied untouched, video re-encoded in two passes to fit. channels.tg_post sends the copy when it is there.
  python3 tools/tgcopy.py schedule.json <media_root> <from> <to> [--dry]      (load_all.py runs it for each window)"""
import json, os, subprocess, sys, tempfile
LIMIT, TARGET = 47 * 2**20, 44 * 2**20

def make(src, dst):
    q = lambda *a: subprocess.check_output(['ffprobe', '-v', 'error', *a, '-of', 'csv=p=0', src], text=True).strip().split('\n')[0].strip(',')
    dur = float(q('-show_entries', 'format=duration')); abr = int(q('-select_streams', 'a:0', '-show_entries', 'stream=bit_rate') or 192000)
    vbr = int(TARGET * 8 / dur - abr - 20000); os.makedirs(os.path.dirname(dst), exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        v = ['-c:v', 'libx264', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-b:v', str(vbr), '-maxrate', str(int(vbr * 1.6)), '-bufsize', str(vbr * 2), '-passlogfile', t + '/p']
        ff = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-i', src, '-map', '0:v:0']
        subprocess.run([*ff, *v, '-pass', '1', '-an', '-f', 'null', '-'], check=True)
        subprocess.run([*ff, '-map', '0:a:0', *v, '-pass', '2', '-c:a', 'copy', '-movflags', '+faststart', dst], check=True)
    n = os.path.getsize(dst)
    if n > LIMIT: os.remove(dst); raise SystemExit(f'tgcopy: {dst} still {n} bytes')
    return n

def run(items, media, a, b, dry=False):
    out = []
    for f in sorted({i['files'][0] for i in items if i['kind'] == 'reel' and 'telegram' in i.get('platforms', []) and a <= i['when'][:10] <= b}):
        src, dst = os.path.join(media, f), os.path.join(media, 'tg', f)
        if not os.path.exists(src) or os.path.getsize(src) <= LIMIT or os.path.exists(dst): continue
        n = 0 if dry else make(src, dst); out.append(f); print(f'telegram copy: {f} {os.path.getsize(src) / 2**20:.1f} -> {n / 2**20:.1f} MiB')
    return out

if __name__ == '__main__':
    run(json.load(open(sys.argv[1]))['items'], *sys.argv[2:5], dry='--dry' in sys.argv)

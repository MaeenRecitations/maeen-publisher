# tasend.py in.mp4 out.mp4 : add the v2 end card after a tasbeeh Reel (they had none; rule C6).
# Tail 3.1 s: 0.77 s fade from the last frame to the card (clean teal pattern background of the Reel family + end916_overlay.png), then hold.
# Original frames are stream-copied (bit-identical); audio = original + the same wind bed continued (x0.30), faded out.
import os, sys, subprocess, numpy as np, tempfile, shutil
from PIL import Image, ImageFilter
inp, out = sys.argv[1:3]; W, H, FPS = 1080, 1920, 30; TL, FL = 3.1, 0.77; SR = 48000
D = tempfile.mkdtemp()
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-sseof', '-0.2', '-i', inp, '-update', '1', '-q:v', '1', D + '/last.png'], check=True)
L = Image.open(D + '/last.png').convert('RGB')
bg = np.asarray(Image.open(os.environ.get('CARDBG', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'endcard/cardbg.png'))).convert('RGB'), np.float32) / 255   # clean teal pattern bg of the month-3 Reels
o = np.asarray(Image.open(os.environ.get('OV', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'endcard/v2.png'))).convert('RGBA'), np.float32) / 255
card = bg * (1 - o[..., 3:]) + o[..., :3] * o[..., 3:]
Lf = np.asarray(L, np.float32) / 255
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
    '-vf', 'format=yuv420p', '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-maxrate', '12M', '-bufsize', '24M', '-profile:v', 'high', D + '/t.mp4'], stdin=subprocess.PIPE)
N = round(TL * FPS)
for i in range(N):
    k = min(1.0, (i + 1) / (FL * FPS)); k = k * k * (3 - 2 * k)
    enc.stdin.write((np.clip(Lf * (1 - k) + card * k, 0, 1) * 255 + .5).astype(np.uint8).tobytes())
enc.stdin.close(); enc.wait()
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', inp, '-an', '-c', 'copy', D + '/h.mp4'], check=True)
open(D + '/l.txt', 'w').write(f"file '{D}/h.mp4'\nfile '{D}/t.mp4'\n")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', D + '/l.txt', '-c', 'copy', D + '/v.mp4'], check=True)
ld = lambda p: np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True).stdout, np.float32).reshape(-1, 2).astype(np.float64)
a = ld(inp); n = len(a)
b = ld('/mnt/project-files/instagram/sound-v2/library/04-nasim-soft-wind.wav')
while len(b) < n + SR * 8: b = np.concatenate([b, b])
nv = int(subprocess.check_output(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', D + '/v.mp4']))
m = int(nv / FPS * SR) - n
fo = int(1.2 * SR)
if os.environ.get('SELFBED'):   # Reels with their own bed: continue it with a segment from 4 s earlier, equal-power crossfade 0.5 s
    X = SR // 2; s0 = n - m - 4 * SR; seg = a[s0 - X:s0 + m].copy(); r = np.linspace(0, np.pi / 2, X)[:, None]
    a = a.copy(); a[n - X:] = a[n - X:] * np.cos(r) + seg[:X] * np.sin(r); tail = seg[X:]
else: tail = b[n:n + m] * 0.30
tail[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 2
aud = np.concatenate([a, tail])
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'pcm_s16le', D + '/a.wav'], input=aud.astype(np.float32).tobytes(), check=True)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', D + '/v.mp4', '-i', D + '/a.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], check=True)
print('frames', nv, 'dur', subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', out]).decode().strip())
shutil.rmtree(D)

#!/bin/bash
# Append end card v2 (4 s) to a 1080x1920 film-type Reel (trailer / film clips, Dec 2026).
# Last frame blurred (gblur 28) + House Teal wash 0x0F3735@0.55, icon-row overlay fades in at 0.2 s over 0.7 s.
# Audio: HP 120 x2, -30 LUFS, limiter 0.16 (TP <= -15), padded + faded over the card.
# Optional de-navy: DENAVY=1 applies denavy4.cube + colorbalance rs=.03 gs=.01 bs=-.03 to the whole clip.
#   tools/endcard/append_endcard.sh in.mp4 out.mp4
set -e
IN=$1; OUT=$2; D=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d)
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")
G=""; [ "$DENAVY" = 1 ] && G="lut3d=$D/denavy4.cube,colorbalance=rs=0.03:gs=0.01:bs=-0.03,"
ffmpeg -nostdin -loglevel error -y -sseof -0.1 -i "$IN" -frames:v 1 "$T/last.png"
ffmpeg -nostdin -loglevel error -y -loop 1 -t 4 -i "$T/last.png" -loop 1 -t 4 -i "$D/end916_overlay.png" -filter_complex \
 "[0:v]scale=1080:1920,${G}gblur=sigma=28,drawbox=c=0x0F3735@0.55:t=fill,format=yuv420p[b];[1:v]format=rgba,fade=in:st=0.2:d=0.7:alpha=1[o];[b][o]overlay,fps=30,format=yuv420p[v]" \
 -map "[v]" -c:v libx264 -crf 16 -pix_fmt yuv420p "$T/card.mp4"
ffmpeg -nostdin -loglevel error -y -i "$IN" -vf "${G}scale=1080:1920,fps=30,format=yuv420p" -an -c:v libx264 -crf 16 "$T/body.mp4"
printf "file '%s'\nfile '%s'\n" "$T/body.mp4" "$T/card.mp4" > "$T/l.txt"
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i "$T/l.txt" -c copy "$T/v.mp4"
TOT=$(echo "$DUR + 4" | bc)
ffmpeg -nostdin -loglevel error -y -i "$IN" -af "highpass=f=120,highpass=f=120,loudnorm=I=-30:TP=-9,alimiter=limit=0.16:level=false,apad,afade=t=out:st=$DUR:d=3.5" -t "$TOT" -ar 48000 -c:a aac -b:a 192k "$T/a.m4a"
ffmpeg -nostdin -loglevel error -y -i "$T/v.mp4" -i "$T/a.m4a" -map 0:v -map 1:a -c copy -shortest -movflags +faststart "$OUT"
rm -rf "$T"; echo "made $OUT"

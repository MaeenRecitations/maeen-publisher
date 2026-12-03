#!/usr/bin/env python3
"""Turn a month package (day folders + captions.txt) into schedule.json for publish.py.

Usage: python3 build_schedule.py <month-folder> <out.json>
Times in captions.txt headers are Bahrain time (UTC+03:00).
"""
import json, os, re, sys, hashlib
from datetime import datetime

MONTHS = {m: i for i, m in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
HEAD = re.compile(r"^===== (\d\d):(\d\d) (AM|PM) · ([^·]+?) · (.+?) =====$", re.M)
TAG = re.compile(r"#\S+")

KIND = {"Reel": "reel", "For you (Reel)": "reel", "Name of Allah (post)": "image",
        "Name of Allah (carousel)": "carousel",
        "For you (post)": "image", "Carousel": "carousel"}
# Threads: 3 a day (decided 2 Dec): the Name, carousel first slide, the "for you" post
THREADS = {"Name of Allah (post)", "Name of Allah (carousel)", "Carousel", "For you (post)"}
# Daily Story: share the 9 AM Reel to Stories 2 hours later (extra feature 2)
STORY_SLOT = "09:00 AM"

def topic_for(label, caption):
    if label.startswith("Name"): return "Asma ul Husna"
    if "📖" in caption: return "Quran"
    return "Islam"

def threads_text(body, topic):
    # Arabic text, English meaning, source line; no hashtags/CTAs; <= 500 chars
    keep = []
    for line in body.split("\n"):
        s = line.strip()
        if not s: keep.append(""); continue
        if s.startswith(("➕", "🎧", "#")) or "@maeenrecitations" in s: continue
        keep.append(s)
    txt = re.sub(r"\n{3,}", "\n\n", "\n".join(keep)).strip()
    if len(txt) > 500:  # drop trailing paragraphs until it fits
        # never drop the source line: remove other paragraphs from the end first
        paras = txt.split("\n\n")
        is_src = lambda p: p.lstrip().startswith(("📖", "📜")) or "﴾ ·" in p
        i = len(paras) - 1
        while len("\n\n".join(paras)) > 500 and i > 0:
            if not is_src(paras[i]): paras.pop(i)
            i -= 1
        txt = "\n\n".join(paras)
        if len(txt) > 500:  # still long: shorten the first (main text) paragraph
            cut = len(txt) - 499
            paras[0] = paras[0][: max(40, len(paras[0]) - cut - 1)].rstrip() + "…"
            txt = "\n\n".join(paras)
    return txt

def fb_text(body):
    # Facebook: same caption without the hashtag line
    lines = [l for l in body.split("\n") if not l.strip().startswith("#")]
    return "\n".join(lines).strip()

def main(month_dir, out):
    items = []
    for day in sorted(os.listdir(month_dir)):
        p = os.path.join(month_dir, day, "captions.txt")
        if not os.path.isfile(p): continue
        _, _, d, mon, y = day.split()[:5]
        text = open(p, encoding="utf-8").read()
        heads = list(HEAD.finditer(text))
        for i, h in enumerate(heads):
            hh, mm, ap, label, files = h.groups()
            label = label.strip()
            body = text[h.end(): heads[i+1].start() if i+1 < len(heads) else len(text)].strip()
            hour = int(hh) % 12 + (12 if ap == "PM" else 0)
            when = datetime(int(y), MONTHS[mon], int(d), hour, int(mm)).strftime("%Y-%m-%dT%H:%M:00+03:00")
            fl = [f.strip() for f in files.split("(")[0].split("+")]
            fl = [os.path.join(day, f) for f in fl if f]
            src = next((l for l in body.split("\n") if l.strip().startswith(("📖", "📜"))), None)
            first = src or next((l for l in body.split("\n") if l.strip()), "")
            it = {
                "id": f"{y}{MONTHS[mon]:02d}{int(d):02d}-{hour:02d}{mm}",
                "when": when, "slot": label, "kind": KIND[label], "files": fl,
                "caption": body, "caption_fb": fb_text(body),
                "content_key": hashlib.sha1(first.strip().encode()).hexdigest()[:16],
                "platforms": ["instagram", "facebook"],
            }
            if label in THREADS:
                it["platforms"].append("threads")
                it["threads_text"] = threads_text(body, None)
                it["threads_topic"] = topic_for(label, body)
                it["threads_file"] = fl[0]
            # every post also goes to the Instagram Story 10 minutes (same time as the post; person, 3 Dec)
            it["story_after_minutes"] = 0
            items.append(it)
    json.dump({"timezone": "Asia/Bahrain", "items": items}, open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"{len(items)} items -> {out}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

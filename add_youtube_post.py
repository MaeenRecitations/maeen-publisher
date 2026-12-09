#!/usr/bin/env python3
"""Add a full-surah YouTube video as a Telegram link post (+ an optional Pinterest Pin of its thumbnail).

  python3 add_youtube_post.py schedule.json --when 2026-12-12T21:00:00+03:00 --url https://youtu.be/ID \
      --surah "Surah Al-Mulk (67)" --arabic "سورة الملك" [--thumb youtube/067.jpg] [--write]

The text it writes is printed for the quality gate; nothing is posted until the item is due.
Telegram shows the video with a large preview above the text (YouTube links can't be uploaded as files:
surah videos are far over Telegram's 50 MB bot limit, and the link keeps the views on YouTube).
"""
import json, sys
a = sys.argv
g = lambda k, d=None: a[a.index(k) + 1] if k in a else d
url, surah, ar, when, thumb = g("--url"), g("--surah"), g("--arabic"), g("--when"), g("--thumb")
if not (url and surah and ar and when): sys.exit(__doc__)
text = (f"🎧 {ar} كاملة بصوت الشيخ محمود خليل الحصري (مرتّل)، بدقة 4K\n"
        f"{surah}, complete, recited by Sheikh Mahmoud Khalil Al-Hussary (Murattal), in 4K\n\n"
        f"الآيات على الشاشة بالرسم العثماني مع الترجمة الإنجليزية والأردية والإندونيسية\n"
        f"On screen: Uthmani Arabic with English, Urdu and Indonesian translations\n\n"
        f"▶️ {url}\n\n🤍 مَعِين | Ma'een")
it = {"id": "yt-" + url.rstrip("/").split("/")[-1].split("=")[-1], "when": when,
      "slot": "Full surah on YouTube (link post)", "kind": "youtube", "youtube_url": url,
      "files": [thumb] if thumb else [], "caption": text, "caption_fb": text, "caption_tg": text,
      "content_key": "yt-" + url, "platforms": ["telegram"]}
if thumb:
    it.update({"platforms": ["telegram", "pinterest"], "pin_board": "Quran Recitation in 4K | تلاوات القرآن",
               "pin_title": f"{surah} · Al-Hussary · Quran Recitation in 4K | {ar}"[:100],
               "pin_description": (f"{surah} ({ar}) complete, recited by Sheikh Mahmoud Khalil Al-Hussary (Murattal), "
                                   f"in 4K with Uthmani Arabic and English, Urdu and Indonesian translations on screen.\n\n"
                                   f"Quran recitation · Al-Hussary · Quran 4K · تلاوة · القرآن الكريم\n"
                                   f"مَعِين | Ma'een: Quran recitations in 4K, duas and reminders")[:800],
               "pin_alt": f"Thumbnail of Ma'een's 4K video of {surah}, recited by Al-Hussary.", "pin_link": url})
print(json.dumps(it, ensure_ascii=False, indent=1))
if "--write" in a:
    doc = json.load(open(a[1], encoding="utf-8"))
    doc["items"] = [x for x in doc["items"] if x["id"] != it["id"]] + [it]
    json.dump(doc, open(a[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)

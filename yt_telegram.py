"""Post new public Ma'een YouTube videos to the Telegram channel as link posts (big preview).

Called by publish.py every run once Telegram is on. Reads the channel's public RSS feed (no key needed).
  * Full surahs (title has "4K", not a verse Short)        -> "watch the full surah" post
  * Verse Shorts (title has "Quran N:N" and "Al-Hussary")  -> the verse, translation and reference
                                                             (text from youtube_shorts.json, the gated
                                                             Shorts descriptions) + the link
  * Duaa / tasbeeh Shorts are skipped: Telegram already gets the same Reels from the schedule.
Each video is posted once (state["yt_seen"]). The first run only records what is already public.
"""
import json, os, re, time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
import requests
import channels

CHANNEL_ID = "UCWWObQZjS2z69m86iv6bSAg"
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
HERE = os.path.dirname(os.path.abspath(__file__))
FOOTER = "🤍 مَعِين | Ma'een\n📸 instagram.com/maeenrecitations"
RECITERS = (("alafasy", "الشيخ مشاري راشد العفاسي", "Sheikh Mishary Rashid Alafasy"),
            ("sudais", "الشيخ عبد الرحمن السديس", "Sheikh Abdur-Rahman As-Sudais"),
            ("hussary", "الشيخ محمود خليل الحصري (مرتّل)", "Sheikh Mahmoud Khalil Al-Hussary (Murattal)"))   # named only from the video's own title
FIX = os.path.join(HERE, "yt_fix.json")   # posted notices whose text must be corrected: [{"id", "mid", "title"}]


def surah_lines(title):
    t = title.lower().replace("-", "").replace(" ", "")
    ar, en = next(((" بصوت " + a, " recited by " + e) for k, a, e in RECITERS if k in t), ("", ""))
    return (f"🎧 سورة كاملة{ar}، بدقة 4K، مع الترجمة الإنجليزية والأردية والإندونيسية",
            f"A complete surah{en}, in 4K, with English, Urdu and Indonesian on screen.")


VERSE_RE = re.compile(r"Quran \d+:\d+.*Al-Hussary")


def feed():
    r = requests.get(FEED, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    out = []
    for e in root.findall("a:entry", NS):
        out.append({"id": e.find("yt:videoId", NS).text, "title": e.find("a:title", NS).text or "",
                    "published": e.find("a:published", NS).text})
    return out


def classify(v, shorts):
    s = shorts.get(v["id"])
    if s: return s["kind"]
    if VERSE_RE.search(v["title"]): return "verse"
    if "4K" in v["title"]: return "surah"
    return "other"


def text_for(v, kind, shorts):
    url = f"https://youtu.be/{v['id']}"
    if kind == "surah":
        ar, en = surah_lines(v["title"])
        return f"{v['title']}\n\n{ar}\n{en}\n\n▶️ {url}\n\n{FOOTER}"
    body = (shorts.get(v["id"]) or {}).get("text") or v["title"]
    return f"{body}\n\n▶️ {url}\n\n{FOOTER}"


def post(tok, chat, text, url):
    lp = {"url": url, "prefer_large_media": True, "show_above_text": True}
    r = channels.tg_call(tok, "sendMessage", {"chat_id": chat, "text": text, "link_preview_options": json.dumps(lp)})
    return r["message_id"]


def correct(tok, chat, state, log, n=12):
    """Edit already posted surah notices listed in yt_fix.json, a few per run, each one once."""
    if not os.path.exists(FIX): return
    done = state.setdefault("yt_fixed", {})
    for v in [v for v in json.load(open(FIX, encoding="utf-8")) if v["id"] not in done][:n]:
        url = f"https://youtu.be/{v['id']}"
        lp = {"url": url, "prefer_large_media": True, "show_above_text": True}
        try:
            channels.tg_call(tok, "editMessageText", {"chat_id": chat, "message_id": v["mid"], "text": text_for(v, "surah", {}), "link_preview_options": json.dumps(lp)})
            done[v["id"]] = "ok"; log(item=f"yt-{v['id']}", platform="telegram", result="text-corrected", post_id=v["mid"])
        except Exception as e:
            done[v["id"]] = "error"; log(item=f"yt-{v['id']}", platform="telegram", result="correct-error", why=str(e)[:200])
        time.sleep(3)


def run(tok, chat, state, log, dry=False):
    if not dry: correct(tok, chat, state, log)
    try:
        shorts = json.load(open(os.path.join(HERE, "youtube_shorts.json"), encoding="utf-8"))
    except FileNotFoundError:
        shorts = {}
    seen = state.setdefault("yt_seen", {})
    vids = feed()
    if not seen:   # first run: what is already public was published before Telegram existed
        for v in vids: seen[v["id"]] = "before-telegram"
        log(item="youtube", platform="telegram", result="started", known=len(vids)); return
    now = datetime.now(timezone.utc)
    for v in reversed(vids):   # oldest first
        if v["id"] in seen: continue
        if now - datetime.fromisoformat(v["published"]) > timedelta(days=3):
            seen[v["id"]] = "too-old"; continue
        kind = classify(v, shorts)
        if kind not in ("surah", "verse"):
            seen[v["id"]] = f"skip-{kind}"; continue
        text = text_for(v, kind, shorts)
        if channels.tg_len(text) > 4096:
            seen[v["id"]] = "held-too-long"; log(item=f"yt-{v['id']}", platform="telegram", result="held"); continue
        if dry:
            log(item=f"yt-{v['id']}", platform="telegram", result="would post", kind=kind); continue
        mid = post(tok, chat, text, f"https://youtu.be/{v['id']}")
        seen[v["id"]] = mid
        log(item=f"yt-{v['id']}", platform="telegram", result="posted", kind=kind, post_id=mid)
        time.sleep(3)

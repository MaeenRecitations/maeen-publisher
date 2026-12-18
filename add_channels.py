#!/usr/bin/env python3
"""Add Telegram + Pinterest to schedule items, writing every word they will post into the item
so the quality gate can review it BEFORE anything goes out.

  python3 add_channels.py schedule.json --from 2026-12-12 [--to 2027-02-07] [--only telegram|pinterest|threads] [--write]
  python3 add_channels.py month-3/schedule-items-m3.json --write          # a weekly package
  python3 add_channels.py schedule.json --report report.md               # text for the gate

Without --write it only prints what it would change. Items already carrying the fields are left
alone unless --redo. Rules (from the Ma'een playbook):
  * Religious text is NEVER cut. Telegram: whole paragraphs go in the 1024-char caption, and any
    paragraph that does not fit goes, whole, into caption_tg_more (posted as a reply under it).
    Pinterest: if the full Arabic + English text does not fit 800 chars, the description uses the
    title, reference and topic only (the image carries the full text).
  * Instagram-only calls to action (link in bio, share to your story, follow @, type Ameen,
    hashtags) are removed; a short Ma'een footer with links is added.
  * Threads: the same whole paragraphs, <= 500 chars per post; whatever does not fit continues in
    replies under the post (threads_more), never cut. Reels go as videos, carousels as carousels.
  * Carousels with more than 5 slides do not go to Pinterest (its limit), Stories never do.
"""
import json, os, re, sys
from datetime import datetime

BOARDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pinterest_boards.json"),
                        encoding="utf-8"))
B = {k.split(" |")[0]: k for k in BOARDS}   # short English name -> full board name

TG_FOOTER = "🤍 مَعِين | Ma'een\n▶️ youtube.com/@MaeenRecitations\n📸 instagram.com/maeenrecitations"
TG_MORE = "⬇️ التتمة في الرد أدناه\ncontinued below"
CTA = re.compile(r"@maeenrecitations|link in bio|in bio\)|قصتك|your story|Ameen”|«آمين»|^➕|^🎧|"
                 r"[Ff]ollow Ma'een|تابع|^Islamic quotes ·|#\w", re.M)
NIGHT = range(0, 7)   # Bahrain hours when Telegram posts go out silently (no notification sound)


def tg_len(s): return len(s.encode("utf-16-le")) // 2


def paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]


def body_paras(it):
    return [p for p in paragraphs(it.get("caption_fb") or it.get("caption")) if not CTA.search(p)]


def essential(paras):
    """Text, translation and source; the sharing prompts after the source line are optional."""
    for i, p in enumerate(paras):
        if p.startswith(("📖", "📜", "✨")): return paras[:i + 1]
    return paras


def telegram_fields(it):
    paras = body_paras(it)
    full = "\n\n".join(paras + [TG_FOOTER])
    if tg_len(full) <= 1024:
        return {"caption_tg": full}
    paras = essential(paras)
    full = "\n\n".join(paras + [TG_FOOTER])
    if tg_len(full) <= 1024:
        return {"caption_tg": full}
    if tg_len("\n\n".join(paras)) <= 1024:   # whole text fits without the links footer
        return {"caption_tg": "\n\n".join(paras)}
    cap, rest = [], list(paras)
    while rest and tg_len("\n\n".join(cap + [rest[0], TG_MORE])) <= 1024:
        cap.append(rest.pop(0))
    if not rest:   # all the text fits; only the links footer is left out
        return {"caption_tg": "\n\n".join(cap)}
    if not cap:   # one paragraph longer than a caption: the whole text goes in the reply
        return {"caption_tg": TG_MORE, "caption_tg_more": "\n\n".join(rest + [TG_FOOTER])}
    return {"caption_tg": "\n\n".join(cap + [TG_MORE]), "caption_tg_more": "\n\n".join(rest + [TG_FOOTER])}


# ---------------------------------------------------------------- Threads
TH_MAX = 500   # Threads post limit; counted like Telegram (an emoji can count 2) to stay safe


def th_chunks(paras):
    """Whole paragraphs, in order, packed into posts of <= TH_MAX. A paragraph longer than a post is
    split between whole lines (then words) and continues in the next reply. Nothing is dropped."""
    pieces = []
    for p in paras:
        if tg_len(p) <= TH_MAX: pieces.append(p); continue
        cur = ""
        for line in p.split("\n"):
            for part in ([line] if tg_len(line) <= TH_MAX else re.findall(r"\S+\s*", line)):
                sep = "" if not cur else ("\n" if part is line else "")
                if tg_len(cur + sep + part) > TH_MAX: pieces.append(cur.rstrip()); cur, sep = "", ""
                cur += sep + part
        if cur.strip(): pieces.append(cur.rstrip())
    posts, cur = [], ""
    for p in pieces:
        nxt = p if not cur else cur + "\n\n" + p
        if tg_len(nxt) <= TH_MAX: cur = nxt
        else: posts.append(cur); cur = p
    if cur: posts.append(cur)
    return posts


def threads_fields(it):
    posts = th_chunks(body_paras(it))
    f = {"threads_text": posts[0], "threads_topic": it.get("threads_topic") or "Islam"}
    if len(posts) > 1: f["threads_more"] = posts[1:]
    return f


# ---------------------------------------------------------------- Pinterest
def board_for(it):
    s, i = it.get("slot", "").lower(), it["id"].lower()
    cap = it.get("caption_fb") or it.get("caption") or ""
    if "name of allah" in s or "names" in i: return B["99 Names of Allah"]
    if "tawassul" in s or i.startswith("tawassul"): return B["Calling on Allah by His Names"]
    if "book quote" in s or i.startswith("bookquote"): return B["Quotes from the Scholars"]
    if "moment with an ayah" in s or i.startswith("moment-ayah"): return B["A Moment with an Ayah"]
    if "tasbeeh" in s or i.startswith("tasbeeh"): return B["Dhikr & Tasbeeh"]
    if "friday" in s or i.startswith("fri-"): return B["Friday Salawat"]
    if "verse" in s or "Al-Hussary" in cap or it["kind"] == "youtube": return B["Quran Recitation in 4K"]
    if "for you" in s or "A message for you" in cap: return B["Islamic Reminders"]
    if "Duaa from the Quran" in cap or "Dhikr from the Quran" in cap: return B["Duaa from the Quran"]
    if "📜" in cap or "Athkaar" in cap or "Sunnah" in cap: return B["Sunnah Duas & Athkar"]
    return B["Islamic Reminders"]


def source_line(cap):
    for line in cap.splitlines():
        if line.startswith(("📖", "📜", "✨")): return line.lstrip("📖📜✨ ").strip()
    return ""


def is_ar(s): return bool(re.search(r"[؀-ۿ]", s))


def short(s, n):
    if len(s) <= n: return s
    s = s[:n - 1]
    return s[:s.rfind(" ")].rstrip(" ·|,;:") + "…" if " " in s else s + "…"


def ref_of(cap):
    """The first English reference with a number, e.g. 'Al-Baqarah 2:155' or 'Sahih al-Bukhari 5675'."""
    for seg in re.split(r" · ", source_line(cap)):
        seg = seg.strip().removeprefix("📜 ").removeprefix("Source: ")
        if seg and not is_ar(seg) and re.search(r"\d", seg): return seg.rstrip(".")
    return ""


def pin_title(it, board, cap):
    lines = [l.strip() for l in cap.splitlines() if l.strip()]
    src = source_line(cap)
    en_board, ar_board = board.split(" | ")
    ref = ref_of(cap)
    s = it.get("slot", "").lower()
    if en_board == "99 Names of Allah" and len(lines) > 1:
        t = f"{lines[1]} | {lines[0]} · 99 Names of Allah"
    elif en_board == "Quotes from the Scholars" and len(lines) > 1:
        who = re.search(r"Source: ([^,]+)", cap)
        hook = " ".join(l for l in paragraphs(cap)[0].splitlines() if not is_ar(l)).replace(" 🤍", "").strip()
        t = f"{hook} · {who.group(1) if who else 'Islamic quote'}"
    elif en_board == "Calling on Allah by His Names":
        names = src.split(" · ")[0] if src else ""
        t = f"Dua by Allah's Names: {names} | دعاء بأسماء الله"
    elif en_board == "Dhikr & Tasbeeh":
        t = f"Tasbeeh Counter: {lines[0].split(' · ')[0]} 100 times | عداد تسبيح"
    elif ref:
        t = f"{en_board}: {ref} | {ar_board}"
    else:
        t = f"{en_board} | {ar_board}"
    return short(t.replace("‏", "").replace("‎", ""), 100)


def pin_description(board, cap):
    paras = [p for p in paragraphs(cap) if not CTA.search(p)]
    kw = BOARDS[board]["keywords"]
    tail = f"\n\n{kw}\nمَعِين | Ma'een: Quran recitations in 4K, duas and reminders"
    for ps in (paras, essential(paras), essential(paras)[:-1] + [essential(paras)[-1].splitlines()[0]]):
        full = "\n\n".join(ps) + tail
        if len(full) <= 800:
            return full
    en = board.split(" | ")   # too long: never cut the text, describe it instead
    return f"{en[0]} · {en[1]}\n{source_line(cap)}\nThe full Arabic text and English translation are in the image.{tail}"


def pin_alt(it, board, cap):
    ref = ref_of(cap)
    what = "video" if it["kind"] == "reel" else ("carousel" if it["kind"] == "carousel" else "image")
    return short(f"Ma'een {what} in Arabic and English: {board.split(' | ')[0]}"
                 + (f", {ref}" if ref else "") + ".", 500)


def pinterest_fields(it):
    cap = it.get("caption_fb") or it.get("caption") or ""
    board = board_for(it)
    return {"pin_board": board, "pin_title": pin_title(it, board, cap),
            "pin_description": pin_description(board, cap), "pin_alt": pin_alt(it, board, cap)}


# ---------------------------------------------------------------- main
def wanted(it, plat):
    p = it.get("platforms", [])
    if "instagram" not in p and not (plat == "telegram" and "facebook" in p):
        return False   # feed posts only (Instagram, or the Facebook copy of a hand-scheduled Instagram post)
    if re.search(r"test|story|catch-up", it.get("slot", ""), re.I): return False
    if plat == "telegram" and it["id"].endswith("-fb"): return False   # FB-time copy of a Note: Telegram already has the main post (no repeats)
    if plat == "pinterest" and it["kind"] == "carousel" and not 2 <= len(it["files"]) <= 5: return False
    return True


def main():
    a = sys.argv
    path = a[1]
    doc = json.load(open(path, encoding="utf-8"))
    items = doc["items"] if isinstance(doc, dict) else doc
    lo = a[a.index("--from") + 1] if "--from" in a else "0000"
    hi = a[a.index("--to") + 1] if "--to" in a else "9999"
    plats = [a[a.index("--only") + 1]] if "--only" in a else ["telegram"]   # Pinterest cancelled 9 Dec
    changed, report = 0, []
    for it in items:
        if not lo <= it["when"][:10] <= hi: continue
        for plat in plats:
            if not wanted(it, plat): continue
            key = {"telegram": "caption_tg", "pinterest": "pin_title", "threads": "threads_text"}[plat]
            if key in it and "--redo" not in a and plat in it["platforms"]: continue
            f = {"telegram": telegram_fields, "pinterest": pinterest_fields, "threads": threads_fields}[plat](it)
            if plat == "threads":
                it.pop("threads_more", None); it.pop("threads_file", None)
            if plat == "telegram":
                it.pop("caption_tg_more", None)
                if datetime.fromisoformat(it["when"]).hour in NIGHT: f["tg_silent"] = True
            it.update(f)
            if plat not in it["platforms"]: it["platforms"].append(plat)
            changed += 1
            report.append(f"### {it['id']} · {plat} · {it['when']}\n" + "\n".join(
                f"**{k}** ({len(v) if isinstance(v, str) else ''}):\n```\n{v}\n```" for k, v in f.items()))
    print(f"{changed} item-platform pairs {'updated' if '--write' in a else 'would change'}")
    if "--report" in a:
        open(a[a.index("--report") + 1], "w", encoding="utf-8").write("\n\n".join(report))
    if "--write" in a:
        json.dump(doc, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

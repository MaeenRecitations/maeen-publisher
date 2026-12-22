#!/usr/bin/env python3
"""Cross-platform links: every post quietly points to Ma'een's other platforms (person, 11 Dec 2026).

  tools/crosslinks.py <schedule.json> <from-date YYYY-MM-DD> [--write]

Idempotent (each field carries the line at most once). One short line per platform, after the
text and sharing prompts, before the hashtags:
  Instagram  no clickable links in captions -> names + "(links in bio)"; replaces the old
             "🎧 Full recitations on YouTube (link in bio)" line where there is one.
  Facebook   clickable links (same replacement).
  Telegram   the links footer lists all four (caption_tg, or caption_tg_more when the text overflows).
  Threads    names + @maeenrecitations on the last post, only if it stays <= 500.
Stories carry no caption.
"""
import json, re, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from add_channels import TG_FOOTER, tg_len   # noqa: E402

YT_OLD = re.compile(r"^🎧 Full (recitations|surahs in 4K) on YouTube \(link in bio\)$", re.M)
IG_YT = "🎧 {what} on YouTube · Ma'een is also on Facebook, Threads and Telegram (links in bio)\n🤍 Be part of something good"
IG_LINE = "🤍 Be part of something good · Ma'een is also on YouTube, Facebook, Threads and Telegram (links in bio)"
FB_LINE = ("🤍 Be part of something good · Ma'een on\n▶️ youtube.com/@MaeenRecitations\n📸 instagram.com/maeenrecitations\n"
           "🧵 threads.com/@maeenrecitations\n✈️ t.me/MaeenRecitations")
TG_NEW = TG_FOOTER.replace("🤍 مَعِين | Ma'een", "🤍 مَعِين | Ma'een · Be part of something good") + "\n👍 facebook.com/maeenrecitations\n🧵 threads.com/@maeenrecitations"
TH_LINE = "🤍 Be part of something good · Ma'een is also on YouTube, Instagram, Facebook and Telegram · @maeenrecitations"
MARK = "Ma'een is also on"   # IG / Threads marker


def with_line(text, line, before_tags):
    """Insert line as its own paragraph before a trailing hashtag paragraph (IG), else at the end."""
    paras = text.rstrip().split("\n\n")
    if before_tags and paras and re.search(r"(?<!\S)#\S+", paras[-1]):
        return "\n\n".join(paras[:-1] + [line, paras[-1]])
    return "\n\n".join(paras + [line])


def ig(cap):
    if MARK in cap: return cap
    m = YT_OLD.search(cap)
    if m:
        what = "Full recitations" if m.group(1) == "recitations" else "Full surahs in 4K"
        return cap[:m.start()] + IG_YT.format(what=what) + cap[m.end():]
    return with_line(cap, IG_LINE, True)


def fb(cap):
    if "t.me/MaeenRecitations" in cap: return cap
    cap = YT_OLD.sub("", cap)
    cap = re.sub(r"\n{3,}", "\n\n", cap).strip()
    return with_line(cap, FB_LINE, True)


def tg(it):
    ch = []
    for k in ("caption_tg_more", "caption_tg"):
        v = it.get(k)
        if v and TG_FOOTER in v and TG_NEW not in v:
            new = v.replace(TG_FOOTER, TG_NEW)
            if k == "caption_tg" and tg_len(new) > 1024: continue   # keep the shorter footer rather than overflow
            it[k] = new; ch.append(k)
    return ch


def th(it):
    key = "threads_more" if it.get("threads_more") else "threads_text"
    last = it[key][-1] if key == "threads_more" else it.get(key, "")
    if not last or any(MARK in t for t in [it.get("threads_text", "")] + it.get("threads_more", [])): return False   # once per thread (the AI-voice line may sit last)
    new = last.rstrip() + "\n\n" + TH_LINE
    if tg_len(new) > 500: return False
    if key == "threads_more": it[key][-1] = new
    else: it[key] = new
    return True


def apply(items, start):
    n = {"instagram": 0, "facebook": 0, "telegram": 0, "threads": 0}
    for it in items:
        if it["when"][:10] < start or it["id"].endswith("-story") or it["id"].endswith("-tg"): continue
        p = it.get("platforms", [])
        if "instagram" in p and it.get("caption"):
            new = ig(it["caption"]); n["instagram"] += new != it["caption"]; it["caption"] = new
        if "facebook" in p and it.get("caption_fb"):
            new = fb(it["caption_fb"]); n["facebook"] += new != it["caption_fb"]; it["caption_fb"] = new
        if "telegram" in p: n["telegram"] += bool(tg(it))
        if "threads" in p: n["threads"] += th(it)
    return n


if __name__ == "__main__":
    path, start = sys.argv[1], sys.argv[2]
    raw = json.load(open(path)); items = raw["items"] if isinstance(raw, dict) else raw
    print(apply(items, start))
    if "--write" in sys.argv:
        with open(path, "w") as f: json.dump(raw, f, indent=1, ensure_ascii=False); f.write("\n")

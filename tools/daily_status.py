#!/usr/bin/env python3
"""Daily status message to the person's private Telegram chat (review item 2, 11 Dec 2026).

Runs from .github/workflows/daily-status.yml at 8 AM Bahrain. No Claude involved: it only reads
schedule.json, state/log.jsonl, state/posted.json and (when the YouTube thread has committed it)
state/youtube-status.json, then sends one plain message via the alert bot.

  python3 tools/daily_status.py [--print]     (--print: show the message, send nothing)

state/gate.json (written by the quality gate, his tick 21 Dec 2026): {"items": {"<item id>": {"files": {"<media path>":
  "<sha256>"}, "stage": "B", "passed": "<ISO time>", "report": "<project-files path>"}}}. The message counts items due
  in the next 48 hours whose files have no recorded pass.

state/youtube-status.json (written by the YouTube side), all fields optional:
  {"updated": "2026-12-11T20:00:00+03:00", "surahs_public": 72, "surahs_total": 114,
   "captions_done": 70, "quota_used": 6400, "quota_total": 10000, "note": "..."}
"""
import json, os, sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BH = timezone(timedelta(hours=3))
NAMES = {"instagram": "Instagram", "facebook": "Facebook", "instagram-story": "Stories",
         "telegram": "Telegram", "threads": "Threads"}


def load(p, default):
    try: return json.load(open(os.path.join(HERE, p), encoding="utf-8"))
    except (FileNotFoundError, ValueError): return default


def bh(ts): return datetime.fromisoformat(ts).astimezone(BH)


def message(now=None):
    now = (now or datetime.now(timezone.utc)).astimezone(BH)
    y0 = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0); y1 = y0 + timedelta(days=1)
    raw = load("schedule.json", []); items = raw["items"] if isinstance(raw, dict) else raw
    done = load("state/posted.json", {}).get("done", {})
    logs = []
    try:
        for l in open(os.path.join(HERE, "state/log.jsonl"), encoding="utf-8"):
            try: logs.append(json.loads(l))
            except ValueError: pass
    except FileNotFoundError: pass

    errs = {(x.get("item"), x.get("platform")) for x in logs if x.get("result") == "error"}
    extra = Counter(x["platform"] for x in logs if x.get("result") == "posted" and x.get("platform") in NAMES
                    and y0 <= bh(x["at"]) < y1 and (x.get("item") == "youtube" or str(x.get("item", "")).endswith("-tg")))

    # what yesterday's schedule asked for, what went out, and what never did
    due = Counter(); posted = Counter(); retried = Counter(); lost = []
    for it in items:
        w = bh(it["when"])
        if not (y0 <= w < y1) or it["id"].endswith("-tg"): continue
        plats = list(it.get("platforms", [])) + (["instagram-story"] if it.get("story_after_minutes") is not None and "instagram-story" not in it.get("platforms", []) else [])
        for p in plats:
            if p not in NAMES: continue
            v = done.get(f"{it['id']}:{p}")
            if v and str(v).endswith("-off"): continue
            due[p] += 1
            if v and v not in ("missed", "held"):
                posted[p] += 1; retried[p] += (it["id"], p) in errs
            elif v in ("missed", "held") or now - w > timedelta(hours=2):
                resent = done.get(f"{it['id']}-tg:{p}") not in (None, "missed", "held")
                lost.append(f"{w:%-I:%M %p} {it.get('slot', it['id'])} on {NAMES[p]}: {'sent late' if resent else (v or 'not posted')}")

    lines = [f"Ma'een daily status, {now:%a %-d %b}", "", f"Yesterday ({y0:%a %-d %b}):"]
    for p in NAMES:
        if due[p] or posted[p]:
            lines.append(f"• {NAMES[p]}: {posted[p]} of {due[p]} posted" + (f", {retried[p]} after a retry" if retried[p] else "")
                         + (f" (+{extra[p]} extra: re-sends or YouTube links)" if extra[p] else ""))
    if not any(due.values()): lines.append("• nothing was scheduled")
    lines += ["", "Missed or held yesterday:"] + ([f"• {l}" for l in lost[:10]] or ["• none"])

    # gate ledger (his tick 21 Dec 2026): every pass is recorded in state/gate.json by the quality gate
    ledger = load("state/gate.json", {}).get("items", {})
    soon = [it for it in items if now <= bh(it["when"]) < now + timedelta(hours=48) and not it["id"].endswith("-tg")
            and it.get("gate") != "hold" and any(p in NAMES for p in it.get("platforms", []))]
    unpassed = [it for it in soon if not (ledger.get(it["id"]) and set(ledger[it["id"]].get("files", {})) >= set(it.get("files", [])))]
    lines.append(f"Due in the next 48 hours with no recorded gate pass: {len(unpassed)} of {len(soon)}"
                 + (" (first: " + ", ".join(f"{bh(u['when']):%-d %b %-I:%M %p} {u.get('slot', u['id'])}" for u in unpassed[:3]) + ")" if unpassed else ""))

    holds = [it for it in items if it.get("gate") == "hold" and bh(it["when"]) >= now]
    lines.append(f"On hold by the quality gate: {len(holds)}" + (" (next: " + ", ".join(f"{bh(h['when']):%-d %b %-I:%M %p}" for h in holds[:3]) + ")" if holds else ""))

    def last_of(pre):
        d = [bh(it["when"]) for it in items if it["id"].startswith(pre) and not it["id"].endswith("-story")]
        return max(d) if d else None
    daily = [d for d in (last_of("tasbeeh-"), last_of("aff-"), last_of("moment-ayah-")) if d]
    per_day = Counter(bh(it["when"]).date() for it in items if not it["id"].endswith("-story"))
    full = [d for d, n in per_day.items() if n >= 5]
    if full: lines.append(f"Main schedule runs through {max(full):%a %-d %b}")
    if daily:
        d = min(daily); days = (d.date() - now.date()).days
        lines.append(f"Daily series (tasbeeh, notes for your heart, ayah) loaded through {d:%a %-d %b}, {days} days ahead"
                     + ("  ⚠️ load due" if days < 5 else ""))

    yt = load("state/youtube-status.json", None)
    if not yt:
        lines.append("YouTube: no data")
    else:
        parts = []
        if "surahs_public" in yt: parts.append(f"{yt['surahs_public']} of {yt.get('surahs_total', 114)} surahs public")
        if "captions_done" in yt: parts.append(f"captions on {yt['captions_done']}")
        if "quota_used" in yt: parts.append(f"quota used {yt['quota_used']:,} of {yt.get('quota_total', 10000):,}")
        upd = f" (as of {bh(yt['updated']):%-d %b %-I:%M %p})" if yt.get("updated") else ""
        lines.append("YouTube: " + (", ".join(parts) or "no data") + upd + (f". {yt['note']}" if yt.get("note") else ""))
    return "\n".join(lines)


if __name__ == "__main__":
    text = message()
    if "--print" in sys.argv: print(text); sys.exit(0)
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_ALERT_CHAT")
    if not tok or not chat: sys.exit("TELEGRAM_BOT_TOKEN / TELEGRAM_ALERT_CHAT not set")
    import requests
    r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      data={"chat_id": chat, "text": text[:4000], "disable_web_page_preview": "true"}, timeout=60)
    if not r.ok: sys.exit(f"Telegram {r.status_code} {r.text[:200]}")
    print(text)

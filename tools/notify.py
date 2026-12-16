"""Send one message from Claude to the person's private Telegram chat (see .github/workflows/notify.yml).
Reads KIND, TEXT, LINK from the environment. Updates between midnight and 7 AM Bahrain arrive silently;
asks, results and problems always ring. Never prints the message text (the repo is public)."""
import os, sys
from datetime import datetime, timedelta, timezone
import requests

HEAD = {"ask": "❓ Ma'een needs your answer", "done": "✅ Ma'een: ready for you",
        "problem": "⚠️ Ma'een problem", "update": "ℹ️ Ma'een update"}

def build(kind, text, link):
    kind = kind if kind in HEAD else "update"
    now = datetime.now(timezone.utc) + timedelta(hours=3)
    msg = f"{HEAD[kind]}\n\n{text.strip()}"
    if link.strip(): msg += f"\n\nOpen: {link.strip()}"
    msg += f"\n\n({now:%-d %b %-I:%M %p} Bahrain. Reply in the Claude thread, not here.)"
    silent = kind == "update" and now.hour < 7
    return msg[:4000], silent

if __name__ == "__main__":
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_ALERT_CHAT")
    if not tok or not chat: sys.exit("TELEGRAM_BOT_TOKEN / TELEGRAM_ALERT_CHAT not set")
    text = os.environ.get("TEXT", "")
    if not text.strip(): sys.exit("empty message")
    msg, silent = build(os.environ.get("KIND", "update"), text, os.environ.get("LINK", ""))
    r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", timeout=60,
                      data={"chat_id": chat, "text": msg, "disable_web_page_preview": "true",
                            "disable_notification": "true" if silent else "false"})
    if not r.ok: sys.exit(f"Telegram {r.status_code} {r.text[:200]}")
    print(f"sent ({len(msg)} chars, silent={silent})")

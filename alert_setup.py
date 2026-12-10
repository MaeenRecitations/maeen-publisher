#!/usr/bin/env python3
"""One-time setup for poster alerts on the person's own Telegram.

1. On your phone, open the Ma'een bot in Telegram and send it the word: alerts
2. Within 24 hours, run the "Ma'een publisher" workflow with mode = alertsetup.
This finds your private chat with the bot, saves it as the secret TELEGRAM_ALERT_CHAT
(needs the GH_PAT secret; otherwise it prints the number to add by hand) and sends a test message.
"""
import os, subprocess, sys
import channels

tok = os.environ.get("TELEGRAM_BOT_TOKEN")
if not tok: sys.exit("TELEGRAM_BOT_TOKEN secret is missing")
ups = channels.tg_call(tok, "getUpdates", {"allowed_updates": '["message"]'})
chats = [u["message"]["chat"] for u in ups
         if u.get("message", {}).get("chat", {}).get("type") == "private"
         and "alert" in (u["message"].get("text") or "").lower()]
if not chats: sys.exit("No private 'alerts' message found. Send the bot the word alerts, then run this again.")
chat = chats[-1]
cid = str(chat["id"])
who = chat.get("username") or chat.get("first_name") or "you"
print(f"Found the private chat with {who}")
pat = os.environ.get("GH_PAT")
if pat:
    r = subprocess.run(["gh", "secret", "set", "TELEGRAM_ALERT_CHAT", "--body", cid, "--repo", os.environ["GITHUB_REPOSITORY"]],
                       env={**os.environ, "GH_TOKEN": pat}, capture_output=True, text=True)
    if r.returncode: sys.exit(f"Could not save the secret ({r.stderr.strip()[:200]}). Add secret TELEGRAM_ALERT_CHAT = {cid} by hand.")
    print("Saved secret TELEGRAM_ALERT_CHAT")
else:
    print(f"GH_PAT is missing: add the secret TELEGRAM_ALERT_CHAT = {cid} by hand")
channels.tg_call(tok, "sendMessage", {"chat_id": cid, "text": "Ma'een poster alerts are on. You will get a message here when a post fails, is held or misses its slot."})
print("Test message sent")

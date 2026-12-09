#!/usr/bin/env python3
"""Pinterest keys for the Ma'een publisher (prints KEY=value lines for the workflow to save as secrets).

  python3 pinterest_token.py exchange <code>   # once: code from pinterest-connect.html -> tokens
  python3 pinterest_token.py refresh           # weekly: new 30-day access token (+ refresh token)
  python3 pinterest_token.py sandboxtest       # demo video: makes a sandbox board + Pin (Trial access)

Needs PINTEREST_APP_ID, PINTEREST_APP_SECRET (and PINTEREST_REFRESH_TOKEN for refresh,
PINTEREST_SANDBOX_TOKEN for sandboxtest). Tokens are printed only for the workflow, which masks them.
"""
import base64, os, sys, requests

API = "https://api.pinterest.com/v5"
REDIRECT = "https://maeenrecitations.github.io/maeen-publisher/pinterest-connect.html"


def token(**form):
    basic = base64.b64encode(f"{os.environ['PINTEREST_APP_ID']}:{os.environ['PINTEREST_APP_SECRET']}".encode()).decode()
    r = requests.post(f"{API}/oauth/token", data=form, timeout=60,
                      headers={"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"})
    j = r.json()
    if r.status_code >= 400 or "access_token" not in j:
        sys.exit(f"Pinterest token call failed: {r.status_code} {j.get('message', j)}")
    print(f"PINTEREST_ACCESS_TOKEN={j['access_token']}")
    if j.get("refresh_token"): print(f"PINTEREST_REFRESH_TOKEN={j['refresh_token']}")
    print(f"# access token valid {int(j.get('expires_in', 0)) // 86400} days; scopes: {j.get('scope')}", file=sys.stderr)


def sandboxtest():
    tok = os.environ["PINTEREST_SANDBOX_TOKEN"]
    sb = "https://api-sandbox.pinterest.com/v5"
    h = {"Authorization": f"Bearer {tok}"}
    me = requests.get(f"{sb}/user_account", headers=h, timeout=60).json()
    print("Sandbox account:", me.get("username"), me.get("account_type"))
    b = requests.post(f"{sb}/boards", headers=h, timeout=60, json={
        "name": "Islamic Reminders | تذكير", "privacy": "PUBLIC",
        "description": "Gentle daily reminders from the Quran and Sunnah, in Arabic and English. By Ma'een | مَعِين"}).json()
    print("Board:", b.get("id"), b.get("name"), b.get("message", ""))
    p = requests.post(f"{sb}/pins", headers=h, timeout=60, json={
        "board_id": b.get("id"), "title": "Welcome to Ma'een | مرحباً بكم في مَعِين",
        "description": "A daily duaa and dhikr from the Quran and the authentic Sunnah, and complete Quran recitations. "
                       "\"Then who could bring you flowing water?\" Al-Mulk 67:30",
        "alt_text": "Ma'een welcome image in Arabic and English.",
        "link": "https://www.instagram.com/maeenrecitations/",
        "media_source": {"source_type": "image_url",
                         "url": "https://maeenrecitations.github.io/maeen-publisher/media/test/welcome.jpg"}}).json()
    print("Pin:", p.get("id"), p.get("title"), p.get("message", ""))


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "exchange":
        token(grant_type="authorization_code", code=sys.argv[2].strip(), redirect_uri=REDIRECT)
    elif mode == "refresh":
        token(grant_type="refresh_token", refresh_token=os.environ["PINTEREST_REFRESH_TOKEN"],
              scope="boards:read,boards:write,pins:read,pins:write,user_accounts:read")
    elif mode == "sandboxtest":
        sandboxtest()

#!/usr/bin/env python3
"""Keep the Threads token alive and print the new one to stdout (the workflow saves it as THREADS_TOKEN).
- A fresh short-lived token (1 hour) is first exchanged for a long-lived one (60 days); needs THREADS_APP_SECRET.
- A long-lived token is renewed for another 60 days (allowed once it is 24 hours old)."""
import os, sys, requests
tok = os.environ["THREADS_TOKEN"]
secret = os.environ.get("THREADS_APP_SECRET")
if secret:
    r = requests.get("https://graph.threads.net/access_token", timeout=60,
                     params={"grant_type": "th_exchange_token", "client_secret": secret, "access_token": tok}).json()
    if "access_token" in r:
        print(r["access_token"]); sys.exit(0)
r = requests.get("https://graph.threads.net/refresh_access_token", timeout=60,
                 params={"grant_type": "th_refresh_token", "access_token": tok}).json()
if "access_token" not in r:
    sys.exit(f"Threads token renewal failed: {r.get('error', r)}")
print(r["access_token"])

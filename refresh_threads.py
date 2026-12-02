#!/usr/bin/env python3
"""Refresh the Threads long-lived token (valid 60 days) and print the new one to stdout.
The weekly workflow saves it back as the THREADS_TOKEN secret. Meta allows a refresh once the
token is at least 24 hours old and not yet expired."""
import os, sys, requests
r = requests.get("https://graph.threads.net/refresh_access_token",
                 params={"grant_type": "th_refresh_token", "access_token": os.environ["THREADS_TOKEN"]}, timeout=60)
j = r.json()
if "access_token" not in j:
    sys.exit(f"Threads token refresh failed: {j.get('error', j)}")
print(j["access_token"])

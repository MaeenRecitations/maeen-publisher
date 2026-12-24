#!/usr/bin/env python3
"""One-off, read only: status and file details of every upload (YouTube Data API, about 25 units).
Used by the 24 Dec 2026 Shorts schedule study to see what differs between Shorts the feed shows and Shorts it does not.
  python3 report/yt_meta.py out.json      (needs YT_TOKEN_JSON)"""
import json, os, sys
from datetime import datetime, timezone
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

D = "https://www.googleapis.com/youtube/v3/"
c = Credentials.from_authorized_user_info(json.loads(os.environ["YT_TOKEN_JSON"])); c.refresh(Request())
S = requests.Session(); S.headers.update({"Authorization": f"Bearer {c.token}"})
out = {"made": datetime.now(timezone.utc).isoformat(timespec="seconds"), "errors": [], "videos": {}}

def get(path, **p):
    r = S.get(D + path, params=p, timeout=60)
    if r.status_code != 200:
        out["errors"].append([path, r.status_code, r.text[:300]]); return {}
    return r.json()

ch = get("channels", part="contentDetails,status,statistics", mine="true")
out["channel"] = [{k: i.get(k) for k in ("status", "statistics")} for i in ch.get("items", [])]
up = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
ids, tok = [], None
while True:
    p = dict(part="contentDetails", playlistId=up, maxResults=50)
    if tok: p["pageToken"] = tok
    r = get("playlistItems", **p)
    ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
    tok = r.get("nextPageToken")
    if not tok: break
PARTS = "snippet,status,contentDetails,fileDetails,processingDetails,statistics,topicDetails"
for i in range(0, len(ids), 50):
    r = get("videos", part=PARTS, id=",".join(ids[i:i + 50]), maxResults=50)
    if not r:
        r = get("videos", part="snippet,status,contentDetails,statistics", id=",".join(ids[i:i + 50]), maxResults=50)
    for v in r.get("items", []):
        sn = v.get("snippet", {})
        for k in ("thumbnails", "localized", "description"): sn.pop(k, None)
        out["videos"][v["id"]] = {k: v.get(k) for k in ("snippet", "status", "contentDetails", "fileDetails", "processingDetails", "statistics", "topicDetails")}
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False)
print(json.dumps({"ids": len(ids), "videos": len(out["videos"]), "errors": out["errors"][:5]})[:3000])

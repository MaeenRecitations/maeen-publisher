#!/usr/bin/env python3
"""One-off YouTube study pull (read only, YouTube Analytics API only: its allowance is separate from uploads).
Used by the 24 Dec 2026 Shorts schedule study. Writes one JSON file; the workflow prints it encrypted like the weekly report.
  python3 report/yt_study.py out.json      (needs YT_TOKEN_JSON)"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

A = "https://youtubeanalytics.googleapis.com/v2/reports"
START = "2026-11-20"; END = str(datetime.now(timezone.utc).date())
out = {"made": datetime.now(timezone.utc).isoformat(timespec="seconds"), "errors": {}, "q": {}, "video": {}}
c = Credentials.from_authorized_user_info(json.loads(os.environ["YT_TOKEN_JSON"])); c.refresh(Request())
S = requests.Session(); S.headers.update({"Authorization": f"Bearer {c.token}"})

def q(name, **p):
    p = {"ids": "channel==MINE", "startDate": START, "endDate": END, **p}
    for attempt in range(3):
        try:
            j = S.get(A, params=p, timeout=60).json()
            if "error" in j:
                msg = j["error"].get("message", "")
                if j["error"].get("code") in (429, 500, 503) and attempt < 2: time.sleep(3 * (attempt + 1)); continue
                out["errors"][name] = msg[:200]; return None
            return {"cols": [h["name"] for h in j.get("columnHeaders", [])], "rows": j.get("rows", [])}
        except Exception as e:
            if attempt == 2: out["errors"][name] = str(e)[:200]
            time.sleep(2)
    return None

def keep(name, **p):
    r = q(name, **p)
    if r is not None: out["q"][name] = r

SH = "creatorContentType==shorts"; LG = "creatorContentType==videoOnDemand"
PERIODS = {"all": (START, END), "p1": ("2026-12-03", "2026-12-08"), "p2": ("2026-12-09", "2026-12-16"), "p3": ("2026-12-17", END)}
for k, (a, b) in PERIODS.items():
    keep(f"country_shorts_{k}", startDate=a, endDate=b, dimensions="country", filters=SH, metrics="views,engagedViews,estimatedMinutesWatched,subscribersGained", sort="-views", maxResults=40)
    keep(f"traffic_shorts_{k}", startDate=a, endDate=b, dimensions="insightTrafficSourceType", filters=SH, metrics="views,engagedViews,estimatedMinutesWatched", sort="-views")
    keep(f"substatus_shorts_{k}", startDate=a, endDate=b, dimensions="subscribedStatus", filters=SH, metrics="views,engagedViews,estimatedMinutesWatched")
keep("country_long", dimensions="country", filters=LG, metrics="views,estimatedMinutesWatched,averageViewDuration", sort="-views", maxResults=40)
keep("traffic_long", dimensions="insightTrafficSourceType", filters=LG, metrics="views,estimatedMinutesWatched", sort="-views")
keep("traffic_day_shorts", dimensions="day,insightTrafficSourceType", filters=SH, metrics="views,engagedViews", sort="day")
keep("day_shorts", dimensions="day", filters=SH, metrics="views,engagedViews,estimatedMinutesWatched,averageViewPercentage,likes,shares,comments,subscribersGained,subscribersLost", sort="day")
keep("day_long", dimensions="day", filters=LG, metrics="views,estimatedMinutesWatched,averageViewDuration,likes,shares,subscribersGained", sort="day")
keep("search_terms", dimensions="insightTrafficSourceDetail", filters="insightTrafficSourceType==YT_SEARCH", metrics="views,estimatedMinutesWatched", sort="-views", maxResults=25)
keep("search_terms_shorts", dimensions="insightTrafficSourceDetail", filters="insightTrafficSourceType==YT_SEARCH;" + SH, metrics="views,engagedViews", sort="-views", maxResults=25)
keep("device_shorts", dimensions="deviceType", filters=SH, metrics="views,engagedViews", sort="-views")
keep("os_shorts", dimensions="operatingSystem", filters=SH, metrics="views,engagedViews", sort="-views")
keep("age_gender", dimensions="ageGroup,gender", metrics="viewerPercentage")
keep("age_gender_shorts", dimensions="ageGroup,gender", filters=SH, metrics="viewerPercentage")
keep("sharing", dimensions="sharingService", metrics="shares", sort="-shares")
keep("playlist_adds_day", dimensions="day", metrics="videosAddedToPlaylists,videosRemovedFromPlaylists", sort="day")

# every video with at least one view, paged (200 a page)
vids = []; cols = None
for start in range(1, 2001, 200):
    r = q(f"videos_{start}", dimensions="video", metrics="views,engagedViews,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,dislikes,shares,comments,subscribersGained,subscribersLost,videosAddedToPlaylists", sort="-views", maxResults=200, startIndex=start)
    if not r or not r["rows"]: break
    cols = r["cols"]; vids += r["rows"]
    if len(r["rows"]) < 200: break
out["q"]["videos"] = {"cols": cols, "rows": vids}
ids = [r[0] for r in vids]

def per_video(v):
    d = {}
    r = q(f"v_day_{v}", dimensions="day", filters=f"video=={v}", metrics="views,engagedViews,likes,subscribersGained", sort="day")
    if r: d["day"] = r["rows"]
    r = q(f"v_src_{v}", dimensions="insightTrafficSourceType", filters=f"video=={v}", metrics="views,engagedViews", sort="-views")
    if r: d["src"] = r["rows"]
    return v, d

def retention(v):
    r = q(f"v_ret_{v}", dimensions="elapsedVideoTimeRatio", filters=f"video=={v}", metrics="audienceWatchRatio,relativeRetentionPerformance")
    return v, (r["rows"] if r else None)

def country(v):
    r = q(f"v_cty_{v}", dimensions="country", filters=f"video=={v}", metrics="views,engagedViews", sort="-views", maxResults=8)
    return v, (r["rows"] if r else None)

with ThreadPoolExecutor(6) as ex:
    for v, d in ex.map(per_video, ids): out["video"][v] = d
    top = [r[0] for r in vids if r[1] >= 60]
    for v, rows in ex.map(retention, top):
        if rows: out["video"][v]["ret"] = rows
    for v, rows in ex.map(country, top):
        if rows: out["video"][v]["cty"] = rows
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False)
print(json.dumps({"videos": len(ids), "queries": list(out["q"]), "errors": dict(list(out["errors"].items())[:30]), "n_errors": len(out["errors"])}, indent=1)[:6000])

#!/usr/bin/env python3
"""Weekly report data: collects numbers from Instagram, the Facebook Page and YouTube into report-data.json.
Uses META_PAGE_TOKEN (read only calls). Optional YT_TOKEN_JSON (token.json from the PC, with
yt-analytics.readonly) for YouTube likes/comments/watch time; without it, public view counts are read
from the channel pages. Every call that is refused is recorded under "missing" instead of failing."""
import json, os, re, sys, time
from datetime import datetime, timedelta, timezone
import requests

V = os.environ.get("GRAPH_VERSION", "v26.0"); G = f"https://graph.facebook.com/{V}"
TOK = os.environ.get("META_PAGE_TOKEN", "")
PAGE = os.environ.get("FB_PAGE_ID", "1401148983091646"); IG = os.environ.get("IG_USER_ID", "17841448290695901")
MODE = os.environ.get("COLLECT_MODE", "full")      # full = everything; stories = only live Instagram Stories (run every 4 h)
out = {"made": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": MODE, "missing": {}, "ig": {}, "fb": {}, "yt": {}, "tg": {}}

def miss(key, err):
    out["missing"].setdefault(key, str(err)[:300])

def get(path, **p):
    p["access_token"] = TOK
    r = requests.get(path if path.startswith("http") else f"{G}/{path}", params=p if not path.startswith("http") else None, timeout=60)
    j = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in j: raise RuntimeError(j.get("error", {}).get("message", r.text[:200]))
    return j

def pages(path, **p):
    items, j = [], get(path, **p)
    while True:
        items += j.get("data", [])
        nxt = j.get("paging", {}).get("next")
        if not nxt or len(items) > 2000: return items
        r = requests.get(nxt, timeout=60); j = r.json()
        if "error" in j: return items

# ---------- which permissions the key has ----------
if TOK:
    try:
        j = get("debug_token", input_token=TOK)["data"]
        out["key"] = {"scopes": j.get("scopes", []), "expires_at": j.get("expires_at"), "data_access_expires_at": j.get("data_access_expires_at"), "app": j.get("application")}
    except Exception as e: miss("key_check", e)

# ---------- Instagram ----------
if TOK:
    try: out["ig"]["account"] = get(IG, fields="username,followers_count,follows_count,media_count")
    except Exception as e: miss("ig_account", e)
    try:
        media = pages(f"{IG}/media", fields="id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink", limit=100)
    except Exception as e: media = []; miss("ig_media", e)
    ins_ok = True
    WANT = {"REELS": ["reach", "saved", "shares", "views", "total_interactions", "likes", "comments", "ig_reels_avg_watch_time", "ig_reels_video_view_total_time", "follows", "profile_visits"],
            "FEED": ["reach", "saved", "shares", "views", "total_interactions", "likes", "comments", "follows", "profile_visits", "profile_activity"]}
    BAD = {}   # metrics refused for a product type: skipped after the first refusal
    for m in media:
        if not ins_ok or MODE != "full": break
        pt = m.get("media_product_type") if m.get("media_product_type") in WANT else "FEED"
        mets = [x for x in WANT[pt] if x not in BAD.get(pt, set())]
        try:
            j = get(f"{m['id']}/insights", metric=",".join(mets))
            m["insights"] = {d["name"]: (d["values"][0]["value"] if d.get("values") else d.get("total_value", {}).get("value")) for d in j.get("data", [])}
        except Exception as e:
            if "permission" in str(e).lower() or "(#10)" in str(e) or "(#200)" in str(e):
                ins_ok = False; miss("ig_media_insights", e); break
            m["insights"] = {}; refused = []
            for x in mets:   # one by one; a metric counts as refused for this kind of post only if others worked
                try:
                    j = get(f"{m['id']}/insights", metric=x)
                    for d in j.get("data", []): m["insights"][d["name"]] = d["values"][0]["value"] if d.get("values") else d.get("total_value", {}).get("value")
                except Exception as e2: refused.append(x); m["insights_error"] = str(e2)[:150]
            if m["insights"]:
                for x in refused: BAD.setdefault(pt, set()).add(x)
    # Trial Reels (state/posted.json "trials"): read by id, because the media list may leave them out; flagged so reports can split them
    try: trials = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../state/posted.json"), encoding="utf-8")).get("trials", {})
    except Exception as e: trials = {}; miss("ig_trials_record", e)
    listed = {m["id"]: m for m in media}; out["ig"]["trials"] = []
    for iid, r in trials.items():
        if not r.get("media_id"): continue
        row = {"item": iid, **r, "in_media_list": r["media_id"] in listed, "insights": {}}
        if r["media_id"] in listed: listed[r["media_id"]]["trial_of"] = iid
        if MODE == "full":
            for x in WANT["REELS"]:
                try:
                    for d in get(f"{r['media_id']}/insights", metric=x).get("data", []):
                        row["insights"][d["name"]] = d["values"][0]["value"] if d.get("values") else d.get("total_value", {}).get("value")
                except Exception as e: row["insights_error"] = str(e)[:150]
        out["ig"]["trials"].append(row)
    out["ig"]["refused_metrics"] = {k: sorted(v) for k, v in BAD.items()}
    out["ig"]["media"] = media
    # Stories: their numbers disappear 24 h after posting, so this part runs every 4 hours
    try:
        stories = pages(f"{IG}/stories", fields="id,media_type,media_product_type,timestamp,permalink,caption", limit=100)
        for st in stories:
            st["insights"] = {}
            for x in ("reach", "views", "replies", "shares", "follows", "profile_visits", "total_interactions", "navigation"):
                try:
                    j = get(f"{st['id']}/insights", metric=x, **({"breakdown": "story_navigation_action_type"} if x == "navigation" else {}))
                    for d in j.get("data", []):
                        st["insights"][d["name"]] = d["values"][0]["value"] if d.get("values") else (d.get("total_value", {}).get("breakdowns") or d.get("total_value", {}).get("value"))
                except Exception as e: st.setdefault("refused", []).append(x); st["error"] = str(e)[:200]
        out["ig"]["stories"] = stories
    except Exception as e: miss("ig_stories", e)
    if MODE == "full":
        try:
            since = int((datetime.now(timezone.utc) - timedelta(days=29)).timestamp())
            j = get(f"{IG}/insights", metric="reach,follower_count", period="day", since=since)
            out["ig"]["daily"] = j.get("data", [])
        except Exception as e: miss("ig_account_insights", e)
        # account totals per day (Instagram gives these only as day totals, up to ~30 days back)
        out["ig"]["day_totals"] = {}
        for back in range(1, int(os.environ.get("BACKFILL_DAYS", "3")) + 1):
            y0 = (datetime.now(timezone.utc) - timedelta(days=back)).replace(hour=0, minute=0, second=0, microsecond=0)
            rng = dict(period="day", metric_type="total_value", since=int(y0.timestamp()), until=int((y0 + timedelta(days=1)).timestamp()))
            try:
                j = get(f"{IG}/insights", metric="profile_views,accounts_engaged,total_interactions,website_clicks,profile_links_taps,views,likes,comments,shares,saves,reach", **rng)
                row = {d["name"]: d.get("total_value", {}).get("value") for d in j.get("data", [])}
                try:
                    j = get(f"{IG}/insights", metric="follows_and_unfollows", breakdown="follow_type", **rng)
                    row["follows_and_unfollows"] = j["data"][0].get("total_value") if j.get("data") else None
                except Exception as e: miss("ig_follows_unfollows", e)
                out["ig"]["day_totals"][y0.date().isoformat()] = row
            except Exception as e: miss(f"ig_day_totals", e); break
        out["ig"]["yesterday"] = out["ig"]["day_totals"].get((datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat())

# ---------- Facebook Page ----------
FB_POST_METRICS = ["post_media_view", "post_total_media_view_unique", "post_clicks", "post_reactions_by_type_total"]
if TOK and MODE == "full":
    try: out["fb"]["page"] = get(PAGE, fields="name,followers_count,fan_count")
    except Exception as e: miss("fb_page", e)
    try:
        out["fb"]["posts"] = pages(f"{PAGE}/published_posts", fields="id,message,created_time,status_type,permalink_url,shares,reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0)", limit=100)
    except Exception as e: miss("fb_posts", e)
    for p in out["fb"].get("posts", [])[:400]:
        if not FB_POST_METRICS: break
        try:
            p["insights"] = {}
            for met in FB_POST_METRICS:
                try:
                    j = get(f"{p['id']}/insights", metric=met)
                    p["insights"].update({d["name"]: d["values"][0]["value"] for d in j.get("data", [])})
                except Exception as e: miss(f"fb_post_insights_{met}", e); FB_POST_METRICS.remove(met)
        except Exception as e: miss("fb_post_insights", e); break
    try:
        reels = pages(f"{PAGE}/video_reels", fields="id,description,created_time,permalink_url,length", limit=100)
        for r in reels[:400]:
            try:
                j = get(f"{r['id']}/video_insights")
                r["insights"] = {d["name"]: d["values"][0]["value"] for d in j.get("data", []) if d.get("values")}
            except Exception as e: miss("fb_reel_insights", e)
            try:
                j = get(r["id"], fields="likes.summary(true).limit(0),comments.summary(true).limit(0)")
                r["likes"] = j.get("likes", {}).get("summary", {}).get("total_count"); r["comments"] = j.get("comments", {}).get("summary", {}).get("total_count")
            except Exception as e: miss("fb_reel_counts", e)
        out["fb"]["reels"] = reels
    except Exception as e: miss("fb_reels", e)
    try:
        since = int((datetime.now(timezone.utc) - timedelta(days=88)).timestamp())
        j = get(f"{PAGE}/insights", metric="page_follows,page_daily_follows_unique,page_daily_unfollows_unique,page_media_view,page_post_engagements,page_video_views", period="day", since=since)
        out["fb"]["daily"] = j.get("data", [])
    except Exception as e: miss("fb_page_insights", e)

# ---------- prayer times + Hijri dates (Aladhan, Manama, Bahrain) ----------
try:
    if MODE != "full": raise StopIteration
    out["prayer"] = {}
    now = datetime.now(timezone.utc)
    for d in {(now - timedelta(days=40)).strftime("%Y/%m"), (now - timedelta(days=10)).strftime("%Y/%m"), now.strftime("%Y/%m")}:
        y, m = d.split("/")
        j = requests.get(f"https://api.aladhan.com/v1/calendarByCity/{y}/{int(m)}", params={"city": "Manama", "country": "Bahrain", "method": 8}, timeout=60).json()
        for day in j.get("data", []):
            g = day["date"]["gregorian"]["date"]  # DD-MM-YYYY
            key = f"{g[6:10]}-{g[3:5]}-{g[0:2]}"
            h = day["date"]["hijri"]
            out["prayer"][key] = {**{k: day["timings"][k].split(" ")[0] for k in ("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")},
                                  "hijri_day": int(h["day"]), "hijri_month": h["month"]["en"], "hijri_year": h["year"], "holidays": h.get("holidays", [])}
    if not out["prayer"]: miss("prayer_times", "no data")
except StopIteration: pass
except Exception as e: miss("prayer_times", e)

# ---------- YouTube ----------
def yt_public():
    s = requests.Session(); s.headers.update({"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US"}); s.cookies.set("CONSENT", "YES+1", domain=".youtube.com")
    vids = {}
    for tab in ("videos", "shorts"):
        html = s.get(f"https://www.youtube.com/@MaeenRecitations/{tab}", timeout=60).text
        m = re.search(r"var ytInitialData = (\{.*?\});</script>", html)
        if not m: miss(f"yt_public_{tab}", "page not readable"); continue
        data = json.loads(m.group(1))
        def walk(o):
            if isinstance(o, dict):
                if "videoRenderer" in o:
                    v = o["videoRenderer"]; vids[v["videoId"]] = {"id": v["videoId"], "tab": tab, "title": "".join(r.get("text", "") for r in v.get("title", {}).get("runs", [])), "views_text": v.get("viewCountText", {}).get("simpleText", ""), "age": v.get("publishedTimeText", {}).get("simpleText", "")}
                elif "shortsLockupViewModel" in o:
                    v = o["shortsLockupViewModel"]; vid = v.get("onTap", {}).get("innertubeCommand", {}).get("reelWatchEndpoint", {}).get("videoId") or v.get("entityId", "")
                    om = v.get("overlayMetadata", {})
                    vids[vid] = {"id": vid, "tab": tab, "title": om.get("primaryText", {}).get("content", ""), "views_text": om.get("secondaryText", {}).get("content", "")}
                elif "lockupViewModel" in o:
                    v = o["lockupViewModel"]; texts = []
                    def txt(q):
                        if isinstance(q, dict):
                            if isinstance(q.get("content"), str): texts.append(q["content"])
                            for y in q.values(): txt(y)
                        elif isinstance(q, list):
                            for y in q: txt(y)
                    txt(v.get("metadata", {}))
                    vids[v.get("contentId", "")] = {"id": v.get("contentId", ""), "tab": tab, "title": texts[0] if texts else "", "views_text": next((t for t in texts if "view" in t.lower()), texts[1] if len(texts) > 1 and re.fullmatch(r"[\d.,]+[KM]?", texts[1]) else ""), "age": next((t for t in texts if t.endswith("ago")), "")}
                for x in o.values(): walk(x)
            elif isinstance(o, list):
                for x in o: walk(x)
        walk(data)
    return list(vids.values())

def yt_api(tok):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    c = Credentials.from_authorized_user_info(json.loads(tok)); c.refresh(Request())
    h = {"Authorization": f"Bearer {c.token}"}; Y = "https://www.googleapis.com/youtube/v3"
    # Analytics first: it has its own allowance, so it works even when uploads used up the Data API's
    try:
        end = datetime.now(timezone.utc).date(); start = end - timedelta(days=90)
        j = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", headers=h, timeout=60, params={"ids": "channel==MINE", "startDate": str(start), "endDate": str(end), "dimensions": "video", "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,shares,subscribersGained", "sort": "-views", "maxResults": 200}).json()
        if "error" in j: raise RuntimeError(j["error"].get("message"))
        out["yt"]["analytics"] = j
    except Exception as e: miss("yt_analytics", e)
    A = "https://youtubeanalytics.googleapis.com/v2/reports"
    try:   # where viewers came from (Shorts feed, search, suggested, channel page...), last 28 days
        end = datetime.now(timezone.utc).date(); start = end - timedelta(days=28)
        j = requests.get(A, headers=h, timeout=60, params={"ids": "channel==MINE", "startDate": str(start), "endDate": str(end), "dimensions": "insightTrafficSourceType", "metrics": "views,estimatedMinutesWatched", "sort": "-views"}).json()
        if "error" in j: raise RuntimeError(j["error"].get("message"))
        out["yt"]["traffic"] = j.get("rows", [])
    except Exception as e: miss("yt_traffic", e)
    try:   # retention curve (share still watching at each point) for the 10 most viewed videos
        end = datetime.now(timezone.utc).date(); start = end - timedelta(days=90)
        top = [r[0] for r in out["yt"].get("analytics", {}).get("rows", [])[:10]]
        out["yt"]["retention"] = {}
        for vid in top:
            j = requests.get(A, headers=h, timeout=60, params={"ids": "channel==MINE", "startDate": str(start), "endDate": str(end), "dimensions": "elapsedVideoTimeRatio", "metrics": "audienceWatchRatio", "filters": f"video=={vid}"}).json()
            if "error" in j: raise RuntimeError(j["error"].get("message"))
            out["yt"]["retention"][vid] = j.get("rows", [])
    except Exception as e: miss("yt_retention", e)
    try:   # channel per day since the first upload: views, watch time, subscribers (Shorts and long videos apart)
        j = requests.get(A, headers=h, timeout=60, params={"ids": "channel==MINE", "startDate": "2026-11-20", "endDate": str(datetime.now(timezone.utc).date()),
                         "dimensions": "day,creatorContentType", "metrics": "views,estimatedMinutesWatched,averageViewPercentage,subscribersGained,subscribersLost,likes,shares", "sort": "day"}).json()
        if "error" in j: raise RuntimeError(j["error"].get("message"))
        out["yt"]["daily"] = {"columns": [c["name"] for c in j.get("columnHeaders", [])], "rows": j.get("rows", [])}
    except Exception as e: miss("yt_daily", e)
    try:   # Shorts: engaged views (people who stayed) vs all views (includes swipes)
        end = datetime.now(timezone.utc).date()
        j = requests.get(A, headers=h, timeout=60, params={"ids": "channel==MINE", "startDate": "2026-11-20", "endDate": str(end), "dimensions": "video",
                         "metrics": "views,engagedViews,averageViewPercentage,subscribersGained", "sort": "-views", "maxResults": 200}).json()
        if "error" in j: raise RuntimeError(j["error"].get("message"))
        out["yt"]["engaged"] = {"columns": [c["name"] for c in j.get("columnHeaders", [])], "rows": j.get("rows", [])}
    except Exception as e: miss("yt_engaged_views", e)
    ch = requests.get(f"{Y}/channels", params={"part": "contentDetails,statistics", "mine": "true"}, headers=h, timeout=60).json()
    if "error" in ch: raise RuntimeError("channels: " + str(ch["error"].get("message")))
    out["yt"]["channel"] = ch["items"][0]["statistics"]; up = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok2 = [], None
    for _ in range(40):
        j = requests.get(f"{Y}/playlistItems", params={"part": "contentDetails", "playlistId": up, "maxResults": 50, **({"pageToken": tok2} if tok2 else {})}, headers=h, timeout=60).json()
        if "error" in j: raise RuntimeError("playlistItems: " + str(j["error"].get("message")))
        ids += [i["contentDetails"]["videoId"] for i in j.get("items", []) if i["contentDetails"]["videoId"] not in ids]; tok2 = j.get("nextPageToken")
        if not tok2: break
    vids = []
    for i in range(0, len(ids), 50):
        j = requests.get(f"{Y}/videos", params={"part": "snippet,statistics,contentDetails,status", "id": ",".join(ids[i:i+50])}, headers=h, timeout=60).json()
        if "error" in j: raise RuntimeError("videos: " + str(j["error"].get("message")))
        for v in j.get("items", []):
            vids.append({"id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"], "duration": v["contentDetails"]["duration"], "privacy": v["status"]["privacyStatus"], **{k: int(x) for k, x in v["statistics"].items()}})
    out["yt"]["videos"] = vids

# ---------- Telegram channel (public page shows views per post) ----------
def tg_public(channel="MaeenRecitations"):
    posts, before = {}, None
    for _ in range(30):
        html = requests.get(f"https://t.me/s/{channel}", params={"before": before} if before else None, headers={"User-Agent": "Mozilla/5.0"}, timeout=60).text
        found = re.findall(r'data-post="[^/"]+/(\d+)"(.*?)(?=data-post="|$)', html, re.S)
        if not found: break
        for num, body in found:
            v = re.search(r'tgme_widget_message_views">([^<]+)<', body); t = re.search(r'<time datetime="([^"]+)"', body)
            txt = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', body, re.S)
            posts[int(num)] = {"id": int(num), "views_text": v.group(1) if v else "", "time": t.group(1) if t else "",
                               "text": re.sub(r"<[^>]+>", " ", txt.group(1))[:200].strip() if txt else "", "video": "tgme_widget_message_video" in body, "photo": "tgme_widget_message_photo" in body}
        low = min(int(n) for n, _ in found)
        if before and low >= before: break
        before = low
        if low <= 1: break
    subs = re.search(r'tgme_channel_info_counter"><span class="counter_value">([^<]+)</span> <span class="counter_type">subscribers', html) if posts else None
    return {"posts": sorted(posts.values(), key=lambda p: p["id"]), "subscribers_text": subs.group(1) if subs else None}

def threads_data(tok):
    T = "https://graph.threads.net/v1.0"
    def tget(path, **p):
        j = requests.get(f"{T}/{path}", params={**p, "access_token": tok}, timeout=60).json()
        if "error" in j: raise RuntimeError(j["error"].get("message", str(j["error"]))[:200])
        return j
    me = tget("me", fields="id,username"); d = {"user": me, "posts": [], "account": {}}
    url, params = f"{me['id']}/threads", dict(fields="id,text,timestamp,permalink,media_type,media_product_type,is_quote_post", limit=100)
    for _ in range(20):
        j = tget(url, **params); d["posts"] += j.get("data", [])
        nxt = j.get("paging", {}).get("cursors", {}).get("after")
        if not nxt or not j.get("data"): break
        params["after"] = nxt
    for p in d["posts"]:
        p["insights"] = {}
        try:
            for m in tget(f"{p['id']}/insights", metric="views,likes,replies,reposts,quotes,shares").get("data", []):
                p["insights"][m["name"]] = m["values"][0]["value"] if m.get("values") else m.get("total_value", {}).get("value")
        except Exception as e: p["insights_error"] = str(e)[:200]
    since = int((datetime.now(timezone.utc) - timedelta(days=30)).timestamp())
    try:
        for m in tget(f"{me['id']}/threads_insights", metric="views,likes,replies,reposts,quotes", since=since, until=int(datetime.now(timezone.utc).timestamp())).get("data", []):
            d["account"][m["name"]] = m.get("values") or m.get("total_value", {}).get("value")
    except Exception as e: miss("threads_account_insights", e)
    try:
        for m in tget(f"{me['id']}/threads_insights", metric="followers_count").get("data", []):
            d["account"]["followers_count"] = m.get("total_value", {}).get("value")
    except Exception as e: miss("threads_followers", e)
    return d

if MODE == "full" and os.environ.get("THREADS_TOKEN"):
    try: out["threads"] = threads_data(os.environ["THREADS_TOKEN"])
    except Exception as e: miss("threads", e)

if MODE == "full":
    try: out["tg"] = tg_public()
    except Exception as e: miss("telegram_public", e)

yt_tok = os.environ.get("YT_TOKEN_JSON") if MODE == "full" else None
if yt_tok:
    try: yt_api(yt_tok)
    except Exception as e: miss("yt_api", e)
if MODE == "full" and not out["yt"].get("videos"):
    try: out["yt"]["public"] = yt_public()
    except Exception as e: miss("yt_public", e)

json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else "report-data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({"ig_media": len(out["ig"].get("media", [])), "fb_posts": len(out["fb"].get("posts", [])), "fb_reels": len(out["fb"].get("reels", [])), "yt": len(out["yt"].get("videos", out["yt"].get("public", []))), "missing": out["missing"]}, indent=1))

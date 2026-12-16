#!/usr/bin/env python3
"""Small public stats file for Abdullatif's phone widget (16 Dec 2026).

Reads, read-only: followers and total views on Instagram, Facebook, YouTube, Threads and Telegram.
Writes ONE small JSON file (only totals, nothing per post). The workflow widget-stats.yml saves it
on the branch "widget-stats", where the widget reads it.

  python3 tools/widget_stats.py OUT.json [PREVIOUS.json]

If one platform cannot be read in a run, its last good numbers are kept and marked "old_since",
so the widget never shows a wrong zero.

What "views" means on each platform:
  Instagram  account-level "views" (the dashboard figure, Stories included) added up in 29-day blocks;
             if the sum of per-post views is higher, that is used
  Facebook   sum of the Page's daily "page_media_view" (Facebook's own Views for the Page) since it began
  YouTube    channel view count (all videos and Shorts)
  Threads    sum of "views" of every Threads post
  Telegram   sum of the view counts on every channel post (as t.me shows them)
"""
import json, os, re, sys, time
from datetime import datetime, timedelta, timezone
import requests

V = os.environ.get("GRAPH_VERSION", "v26.0"); G = f"https://graph.facebook.com/{V}"
TOK = os.environ.get("META_PAGE_TOKEN", "")
PAGE = os.environ.get("FB_PAGE_ID", "1401148983091646"); IG = os.environ.get("IG_USER_ID", "17841448290695901")
NOW = datetime.now(timezone.utc)
BH = timezone(timedelta(hours=3))
errors = {}


def get(url, **p):
    for i in range(3):
        r = requests.get(url, params=p or None, timeout=60)
        j = r.json() if r.content else {}
        if r.status_code < 400 and "error" not in j: return j
        if r.status_code in (500, 502, 503) and i < 2: time.sleep(5); continue
        raise RuntimeError((j.get("error") or {}).get("message", r.text[:200]) if isinstance(j, dict) else r.text[:200])


def graph(path, **p): return get(f"{G}/{path}", access_token=TOK, **p)


def walk(first):
    """All pages of a Graph list."""
    j, out = first, []
    for _ in range(100):
        out += j.get("data", [])
        nxt = j.get("paging", {}).get("next")
        if not nxt: break
        j = get(nxt)
    return out


def instagram():
    acc = graph(IG, fields="followers_count,media_count")
    total, n, failed = 0, 0, 0
    try:
        media = walk(graph(f"{IG}/media", fields="id,insights.metric(views)", limit=50))
        for m in media:
            n += 1
            d = (m.get("insights") or {}).get("data") or []
            if d: total += int((d[0].get("values") or [{}])[0].get("value") or (d[0].get("total_value") or {}).get("value") or 0)
            else: failed += 1
    except Exception:
        # field expansion refused: one call per post instead
        media = walk(graph(f"{IG}/media", fields="id", limit=100)); total = n = failed = 0
        for m in media:
            n += 1
            try:
                d = graph(f"{m['id']}/insights", metric="views").get("data") or []
                total += int((d[0].get("values") or [{}])[0].get("value") or (d[0].get("total_value") or {}).get("value") or 0) if d else 0
            except Exception: failed += 1
    if n and failed > n // 2: raise RuntimeError(f"views missing on {failed} of {n} posts")
    # Instagram's own account Views (the dashboard figure: posts, Reels and Stories, all viewers).
    # The API gives it for at most 30 days a call, so add up 29-day blocks back as far as Instagram keeps them.
    acct, last30, until, empty = 0, None, NOW, 0
    for _ in range(26):
        since = until - timedelta(days=29)
        try:
            d = graph(f"{IG}/insights", metric="views", period="day", metric_type="total_value",
                      since=int(since.timestamp()), until=int(until.timestamp())).get("data") or []
        except Exception as e:
            if last30 is None: errors["instagram_account_views"] = str(e)[:200]
            break       # older than Instagram keeps
        part = int((d[0].get("total_value") or {}).get("value") or 0) if d else 0
        if last30 is None: last30 = part
        acct += part
        empty = empty + 1 if part == 0 else 0
        if empty >= 2: break
        until = since
    return {"followers": int(acc["followers_count"]), "views": max(acct, total), "views_30d": last30,
            "views_account": acct, "views_posts": total, "posts_no_views": failed, "posts": int(acc.get("media_count") or n)}


def facebook():
    page = graph(PAGE, fields="followers_count,fan_count")
    total, until = 0, NOW
    for _ in range(9):       # 90-day windows back, up to ~2 years (how far Facebook keeps them)
        since = until - timedelta(days=90)
        d = graph(f"{PAGE}/insights", metric="page_media_view", period="day", since=int(since.timestamp()), until=int(until.timestamp())).get("data") or []
        part = sum(v.get("value") or 0 for v in (d[0].get("values") if d else []) if isinstance(v.get("value"), (int, float)))
        total += part
        if part == 0: break
        until = since
    return {"followers": int(page.get("followers_count") or page.get("fan_count") or 0), "views": int(total)}


def youtube():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    c = Credentials.from_authorized_user_info(json.loads(os.environ["YT_TOKEN_JSON"])); c.refresh(Request())
    h = {"Authorization": f"Bearer {c.token}"}
    r = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "statistics", "mine": "true"}, headers=h, timeout=60).json()
    if "items" in r and r["items"]:
        s = r["items"][0]["statistics"]
        return {"followers": int(s.get("subscriberCount", 0)), "views": int(s.get("viewCount", 0)), "videos": int(s.get("videoCount", 0))}
    # The daily allowance is often used up by uploads. Then read the channel's public About page,
    # which shows the same subscriber and view counts. (YouTube Analytics is NOT used: it runs 2-3 days
    # behind and its gained-minus-lost count is far below the real subscriber number.)
    why = str((r.get("error") or {}).get("message", ""))[:150]
    s = requests.Session(); s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36", "Accept-Language": "en-US,en;q=0.9"})
    s.cookies.set("CONSENT", "YES+1", domain=".youtube.com"); s.cookies.set("SOCS", "CAI", domain=".youtube.com")
    html = s.get("https://www.youtube.com/@MaeenRecitations/about", timeout=60).text
    subs = re.search(r'"(?:content|simpleText|text)":"([\d.,]+[KM]?) subscribers?"', html)
    views = re.search(r'"viewCountText":"([\d,]+) views?"', html) or re.search(r'"(?:content|simpleText)":"([\d,]+) views?"', html)
    if not subs or not views: raise RuntimeError("channels: " + why + " / public page: counts not found")
    return {"followers": num(subs.group(1)), "views": int(views.group(1).replace(",", "")), "from": "public page"}


def threads():
    T = "https://graph.threads.net/v1.0"; tok = os.environ["THREADS_TOKEN"]
    tg = lambda path, **p: get(f"{T}/{path}", access_token=tok, **p)
    me = tg("me", fields="id")
    fol = tg(f"{me['id']}/threads_insights", metric="followers_count").get("data") or []
    followers = int((fol[0].get("total_value") or {}).get("value") or 0) if fol else 0
    posts = walk(tg(f"{me['id']}/threads", fields="id", limit=100))
    total, failed = 0, 0
    for p in posts:
        try:
            d = tg(f"{p['id']}/insights", metric="views").get("data") or []
            total += int((d[0].get("values") or [{}])[0].get("value") or (d[0].get("total_value") or {}).get("value") or 0) if d else 0
        except Exception: failed += 1
    if posts and failed > len(posts) // 2: raise RuntimeError(f"views missing on {failed} of {len(posts)} posts")
    return {"followers": followers, "views": total, "posts": len(posts)}


def num(t):
    t = (t or "").strip().replace(",", "")
    m = re.fullmatch(r"([\d.]+)\s*([KkMm]?)", t)
    if not m: return 0
    return int(round(float(m.group(1)) * {"": 1, "k": 1000, "m": 1000000}[m.group(2).lower()]))


def telegram(channel="MaeenRecitations"):
    views, subs, before, seen = {}, None, None, 0
    for _ in range(60):
        html = requests.get(f"https://t.me/s/{channel}", params={"before": before} if before else None, headers={"User-Agent": "Mozilla/5.0"}, timeout=60).text
        if subs is None:
            m = re.search(r'counter_value">([^<]+)</span>\s*<span class="counter_type">subscribers', html)
            subs = num(m.group(1)) if m else None
        found = re.findall(r'data-post="[^/"]+/(\d+)"(.*?)(?=data-post="|$)', html, re.S)
        if not found: break
        for k, body in found:
            v = re.search(r'tgme_widget_message_views">([^<]+)<', body)
            if v: views[int(k)] = num(v.group(1))
        low = min(int(k) for k, _ in found)
        if before and low >= before: break
        before = low
        if low <= 1: break
    if subs is None: raise RuntimeError("t.me page not readable")
    return {"followers": subs, "views": sum(views.values()), "posts": len(views)}


ORDER = [("instagram", "Instagram", instagram), ("facebook", "Facebook", facebook), ("youtube", "YouTube", youtube),
         ("telegram", "Telegram", telegram), ("threads", "Threads", threads)]

prev = {}
if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
    try: prev = json.load(open(sys.argv[2], encoding="utf-8"))
    except ValueError: prev = {}
old = {p["id"]: p for p in prev.get("platforms", [])}

plats = []
for key, name, fn in ORDER:
    try:
        r = fn(); r.update(id=key, name=name, at=NOW.isoformat(timespec="seconds"))
    except Exception as e:
        errors[key] = str(e)[:200]
        r = dict(old.get(key) or {"id": key, "name": name, "followers": None, "views": None})
        r.setdefault("old_since", NOW.isoformat(timespec="seconds"))
    plats.append(r)

ok = [p for p in plats if p.get("followers") is not None]
followers = sum(p["followers"] for p in ok); views = sum(p.get("views") or 0 for p in ok)

# one point a day (Bahrain day), last 35 days: the widget shows the change and a small chart
day = NOW.astimezone(BH).date().isoformat()
hist = [h for h in prev.get("history", []) if h.get("d") != day]
if len(ok) == len(plats): hist.append({"d": day, "f": followers, "v": views})
elif prev.get("history"): hist = prev["history"]
hist = sorted(hist, key=lambda h: h["d"])[-35:]

out = {"at": NOW.isoformat(timespec="seconds").replace("+00:00", "Z"), "followers": followers, "views": views,
       "platforms": plats, "history": hist, "errors": errors}
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({"ok": [p["id"] for p in plats if "old_since" not in p], "errors": errors}))

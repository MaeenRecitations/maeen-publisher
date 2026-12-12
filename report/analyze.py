#!/usr/bin/env python3
"""Turns report-data.json (from collect.py) into the weekly Ma'een performance report.
  python3 analyze.py report-data.json schedule.json posted.json out.html [--days 7] [--notes notes.html] [--summary summary.json]
Posts younger than --mature-hours (default 36) are listed but left out of rankings and averages (their numbers are still growing)."""
import json, re, sys, os, html, argparse
from datetime import datetime, timedelta, timezone
from statistics import mean

ap = argparse.ArgumentParser()
ap.add_argument("data"); ap.add_argument("schedule"); ap.add_argument("posted"); ap.add_argument("out")
ap.add_argument("--days", type=int, default=7); ap.add_argument("--mature-hours", type=int, default=36); ap.add_argument("--notes"); ap.add_argument("--summary"); ap.add_argument("--looks"); ap.add_argument("--titles-cache"); ap.add_argument("--history")
a = ap.parse_args()

D = json.load(open(a.data, encoding="utf-8"))
SCHED = {i["id"]: i for i in json.load(open(a.schedule, encoding="utf-8"))["items"]}
POSTED = json.load(open(a.posted, encoding="utf-8"))["done"]
BH = timezone(timedelta(hours=3))
NOW = datetime.fromisoformat(D["made"]).astimezone(BH)
START = NOW - timedelta(days=a.days)
MATURE = NOW - timedelta(hours=a.mature_hours)

# post id -> schedule item
by_post = {}
for key, pid in POSTED.items():
    item, plat = key.rsplit(":", 1)
    for x in str(pid).split(","):
        by_post[x.strip()] = SCHED.get(item, {"id": item, "slot": "?"})
        if "_" in x: by_post[x.split("_", 1)[1]] = by_post[x.strip()]

TYPES = [("Name of Allah", "Names of Allah carousel"), ("For you", "\"For you\" Reel"), ("Tawassul morning", "Tawassul carousel (6:30 AM)"),
         ("Tawassul late", "Tawassul carousel (11:30 PM)"), ("Book quote", "Book quote carousel"), ("Friday (carousel)", "Friday carousel"),
         ("Friday (Reel)", "Friday Reel"), ("December", "Duaa / dhikr Reel"), ("Reel", "Duaa / dhikr Reel"), ("Carousel", "Duaa carousel"),
         ("Facebook catch-up", "Duaa / dhikr Reel")]

def kind_of(pid, caption, product, mtype):
    it = by_post.get(pid)
    if it:
        slot = it.get("slot", "")
        for k, name in TYPES:
            if slot.startswith(k): return name, it["id"]
    cap = caption or ""
    if "Beautiful Names of Allah" in cap: return "Names of Allah carousel", None
    if "جمعة" in cap or "Jumu'ah" in cap: return ("Friday Reel" if product == "REELS" else "Friday carousel"), None
    if product == "REELS" or mtype == "VIDEO": return "Duaa / dhikr Reel", None
    if mtype == "CAROUSEL_ALBUM": return "Duaa carousel", None
    return "Single image (duaa)", None

LOOKS = json.load(open(a.looks)) if a.looks else {}
def look_of(pid):
    it = by_post.get(pid)
    if not it: return {}
    f = os.path.basename((it.get("files") or [""])[0])
    w = it.get("when", "")[:16]
    return LOOKS.get(f) or LOOKS.get(w) or {}
def topic_of(cap, typ):
    cap = cap or ""
    first = cap.split("\n\n")[0]
    if typ.startswith("Names"): return "Names of Allah"
    if typ.startswith("Tawassul"): return "Tawassul (composed duaa)"
    if typ.startswith("Book"): return "Book quote"
    if typ.startswith("Friday"): return "Friday salawat"
    if "﴿" in first or "Quran" in cap.split("📖")[-1][:40] and "📖" in cap: return "Quran (verse or duaa)"
    if "📜" in cap or re.search(r"Bukhari|Muslim|Tirmidhi|Dawud|Majah|Nasa|Ahmad", cap): return "Prophetic duaa / dhikr"
    return "Other"

PRAY = D.get("prayer", {})
PRAYERS = ("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")
def prayer_tag(t):
    """'0-30 min after Maghrib' style label from that day's Bahrain prayer times."""
    day = PRAY.get(t.strftime("%Y-%m-%d"))
    if not day: return "–"
    mins = t.hour * 60 + t.minute; best = None
    for p in PRAYERS:
        hh, mm = map(int, day[p].split(":")); d = mins - (hh * 60 + mm)
        if d >= 0 and (best is None or d < best[1]): best = (p, d)
    if best is None:   # before Fajr: after the previous night's Isha
        return "Late night (after Isha)"
    p, d = best
    if p == "Isha" and d > 150: return "Late night (after Isha)"
    if p == "Sunrise": return "Morning (after sunrise)"
    b = "0-30 min" if d <= 30 else "30-90 min" if d <= 90 else "1.5 h+"
    return f"{b} after {p}"
def day_tags(t):
    day = PRAY.get(t.strftime("%Y-%m-%d"), {}); tags = []
    if t.weekday() == 4: tags.append("Friday")
    if t.weekday() in (0, 3): tags.append("Monday/Thursday (Sunnah fast)")
    if day.get("hijri_day") in (13, 14, 15): tags.append("White Days (13-15)")
    for hname in day.get("holidays", []):
        if not hname.lower().startswith("urs"): tags.append(hname)
    if day.get("hijri_month"): tags.append("Month: " + day["hijri_month"])
    return tags or ["Ordinary day"]

def when(s): return datetime.fromisoformat(s.replace("+0000", "+00:00")).astimezone(BH)
def slot_of(t):
    m = (t.hour * 60 + t.minute + 7) // 15 * 15   # round to quarter hour
    return f"{(m // 60) % 24:02d}:{m % 60:02d}"
def short(c, n=70):
    c = re.sub(r"\s+", " ", (c or "").split("\n\n")[0]).strip()
    return c[:n] + ("…" if len(c) > n else "")

# ---------- Instagram ----------
ig = []
for m in D["ig"].get("media", []):
    t = when(m["timestamp"]); ins = m.get("insights") or {}
    k, sid = kind_of(m["id"], m.get("caption"), m.get("media_product_type"), m.get("media_type"))
    lk_ = look_of(m["id"])
    ig.append(dict(id=m["id"], t=t, slot=slot_of(t), prayer=prayer_tag(t), days=day_tags(t), hijri=(lambda d: f"{d.get('hijri_day')} {d.get('hijri_month')}" if d else "–")(PRAY.get(t.strftime("%Y-%m-%d"), {})), type=k, family=lk_.get("family", "Month 1 design (before looks)" if not sid else "Not recorded"), look=lk_.get("look") or "–", sound=lk_.get("sound") or "–", topic=topic_of(m.get("caption"), k), title=short(m.get("caption")), link=m.get("permalink", ""),
                   reach=ins.get("reach"), views=ins.get("views"), likes=m.get("like_count", 0), comments=m.get("comments_count", 0),
                   shares=ins.get("shares"), saves=ins.get("saved"), watch=(ins.get("ig_reels_avg_watch_time") or 0) / 1000 or None,
                   follows=ins.get("follows"), pv=ins.get("profile_visits"), recipient=(by_post.get(m["id"]) or {}).get("recipient") or "–",
                   mature=t <= MATURE, api=bool(sid)))
# ---------- Facebook ----------
fb = []
for p in D["fb"].get("posts", []):
    t = when(p["created_time"]); ins = p.get("insights") or {}
    if p.get("status_type") == "added_video": continue      # reels counted below
    k, _ = kind_of(p["id"].split("_")[-1], p.get("message"), None, "CAROUSEL_ALBUM" if "carousel" in str(by_post.get(p["id"].split("_")[-1], {}).get("kind", "")) else "IMAGE")
    fb.append(dict(t=t, slot=slot_of(t), type=k, title=short(p.get("message")), link=p.get("permalink_url", ""), reach=ins.get("post_total_media_view_unique"),
                   likes=p.get("reactions", {}).get("summary", {}).get("total_count", 0), comments=p.get("comments", {}).get("summary", {}).get("total_count", 0),
                   shares=(p.get("shares") or {}).get("count", 0), mature=t <= MATURE, fmt="post"))
for r in D["fb"].get("reels", []):
    t = when(r["created_time"]); ins = r.get("insights") or {}
    k, _ = kind_of(r["id"], r.get("description"), "REELS", "VIDEO")
    link = r.get("permalink_url", ""); link = ("https://www.facebook.com" + link) if link.startswith("/") else link
    fb.append(dict(t=t, slot=slot_of(t), type=k, title=short(r.get("description")), link=link, reach=ins.get("fb_reels_total_plays"),
                   likes=r.get("likes") or 0, comments=r.get("comments") or 0, shares=None,
                   watch=(ins.get("post_video_avg_time_watched") or 0) / 1000 or None, mature=t <= MATURE, fmt="reel"))
# ---------- YouTube ----------
def num(s):
    s = (s or "").replace(",", "").split(" ")[0]
    if not s or s.lower() == "no": return 0
    mult = 1000 if s.endswith("K") else 1_000_000 if s.endswith("M") else 1
    try: return int(float(s.rstrip("KM")) * mult)
    except ValueError: return None
yt = []
if D["yt"].get("videos"):
    an = {row[0]: row for row in D["yt"].get("analytics", {}).get("rows", [])}
    for v in D["yt"]["videos"]:
        if v.get("privacy") != "public": continue
        short_ = bool(re.match(r"PT(\d+S|[0-5]?\dS?)$", v["duration"])) or "M" not in v["duration"] and "H" not in v["duration"]
        yt.append(dict(type="Short" if short_ else "Surah video", title=v["title"], link=f"https://youtu.be/{v['id']}", views=v.get("viewCount", 0),
                       likes=v.get("likeCount"), comments=v.get("commentCount"), t=when(v["published"].replace("Z", "+00:00")),
                       minutes=(an.get(v["id"]) or [None, None, None])[2], pct=(an.get(v["id"]) or [None] * 5)[4]))
elif D["yt"].get("analytics", {}).get("rows"):   # Data API allowance used up: per-video numbers from Analytics
    try: TITLES = json.load(open(a.titles_cache))
    except Exception: TITLES = {}
    for r in D["yt"]["analytics"]["rows"]:
        t = TITLES.get(r[0], {})
        yt.append(dict(type=t.get("type", "Short" if (r[3] or 0) < 70 else "Surah video"), title=t.get("title", r[0]), link=f"https://youtu.be/{r[0]}", views=r[1], likes=r[5], comments=None, minutes=r[2], pct=r[4]))
else:
    for v in D["yt"].get("public", []):
        yt.append(dict(type="Short" if v["tab"] == "shorts" else "Surah video", title=v["title"], link=f"https://youtu.be/{v['id']}", views=num(v.get("views_text"))))

if D["yt"].get("videos") and a.titles_cache:
    try: cache = json.load(open(a.titles_cache))
    except Exception: cache = {}
    cache.update({v["link"].rsplit("/", 1)[1]: {"title": v["title"], "type": v["type"]} for v in yt})
    json.dump(cache, open(a.titles_cache, "w"), ensure_ascii=False)

# ---------- helpers ----------
def avg(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(mean(xs), 1) if xs else None
def fmt(x, d=0):
    if x is None: return "–"
    if isinstance(x, float) and d: return f"{x:,.{d}f}"
    return f"{round(x):,}"
def rate(p):   # sends + saves per 100 reached
    if not p.get("reach"): return None
    return round(100 * ((p.get("shares") or 0) + (p.get("saves") or 0)) / p["reach"], 2)
for p in ig:
    p["ss"] = rate(p); p["sends100"] = round(100 * (p.get("shares") or 0) / p["reach"], 2) if p.get("reach") else None
# Reels have no per-post follows: estimate from that day's account follows per account reach (labelled "estimated")
_dt = D["ig"].get("day_totals", {}) or {}
def _day_follow_rate(day):
    row = _dt.get(day) or {}
    f = None
    for b in ((row.get("follows_and_unfollows") or {}).get("breakdowns") or []):
        for r in b.get("results", []):
            if "FOLLOWER" in r.get("dimension_values", []): f = r.get("value")
    return (f / row["reach"]) if f is not None and row.get("reach") else None
for p in ig:
    p["follows_est"] = None
    if p.get("follows") is None and p.get("reach"):
        r_ = _day_follow_rate(p["t"].astimezone(timezone.utc).strftime("%Y-%m-%d"))
        if r_ is not None: p["follows_est"] = r_ * p["reach"]

win_ig = [p for p in ig if p["t"] >= START]; mat_ig = [p for p in win_ig if p["mature"]]
win_fb = [p for p in fb if p["t"] >= START]; mat_fb = [p for p in win_fb if p["mature"]]

def group(rows, key, fields):
    g = {}
    for r in rows: g.setdefault(r[key], []).append(r)
    out = []
    for k, rs in g.items():
        out.append(dict(name=k, n=len(rs), **{f: avg([r.get(f) for r in rs]) for f in fields}))
    return sorted(out, key=lambda x: -(x.get(fields[0]) or 0))

IGF = ["reach", "likes", "shares", "saves", "ss", "watch"]
ig_types = group(mat_ig, "type", IGF); ig_slots = group(mat_ig, "slot", IGF)
reels = [p for p in mat_ig if p["watch"] is not None or "Reel" in p["type"]]
ig_prayer = group(mat_ig, "prayer", IGF)
_dayrows = [dict(p, dtag=tg) for p in mat_ig for tg in p["days"]]
ig_days = group(_dayrows, "dtag", IGF)
# history across weeks (so the slot recommendation builds up over time)
HIST = []
if a.history:
    try: HIST = [json.loads(l) for l in open(a.history, encoding="utf-8") if l.strip()]
    except FileNotFoundError: HIST = []
    seen = {h["id"]: i for i, h in enumerate(HIST)}
    for p in [p for p in ig if p["t"] <= NOW - timedelta(hours=72) and p["reach"] is not None]:
        row = {k: p[k] for k in ("id", "slot", "prayer", "type", "family", "look", "sound", "topic", "reach", "likes", "shares", "saves", "watch", "follows", "follows_est", "recipient")}
        row.update(t=p["t"].isoformat(), days=p["days"], is_reel=("Reel" in p["type"]))
        if p["id"] in seen: HIST[seen[p["id"]]] = row
        else: HIST.append(row)
    with open(a.history, "w", encoding="utf-8") as f:
        for h in sorted(HIST, key=lambda h: h["t"]): f.write(json.dumps(h, ensure_ascii=False) + "\n")
for h in HIST: h["ss"] = round(100 * ((h.get("shares") or 0) + (h.get("saves") or 0)) / h["reach"], 2) if h.get("reach") else None
hist_reels = [h for h in HIST if h.get("is_reel")]
hist_weeks = len({h["t"][:10] for h in HIST}) / 7
h_slot = group(hist_reels, "slot", IGF); h_prayer = group(hist_reels, "prayer", IGF)
ig_family = group(reels, "family", IGF); ig_look = group(reels, "look", IGF); ig_topic = group(mat_ig, "topic", IGF); ig_sound = group(reels, "sound", IGF)
fb_types = group(mat_fb, "type", ["reach", "likes", "comments", "watch"]); fb_slots = group(mat_fb, "slot", ["reach", "likes"])
fb_fmt = group(mat_fb, "fmt", ["reach", "likes", "watch"])

# ---------- principles scorecard (resonance, consistency, utility) ----------
def per(rows, f, base=1000):
    xs = [r for r in rows if r.get(f) is not None and r.get("reach")]
    return round(base * sum(r[f] for r in xs) / sum(r["reach"] for r in xs), 1) if xs else None
score = []
for g in sorted({p["type"] for p in mat_ig}):
    rs = [p for p in mat_ig if p["type"] == g]
    f1k = per(rs, "follows"); est = False
    if f1k is None: f1k = per(rs, "follows_est"); est = f1k is not None
    score.append(dict(name="Instagram " + g, n=len(rs), reach=avg([r["reach"] for r in rs]), watch=avg([r["watch"] for r in rs]),
                      follows_1k=f1k, follows_est=est, pv_1k=per(rs, "pv"), sends100=per(rs, "shares", 100), util=avg([r["ss"] for r in rs])))
for g in sorted({p["type"] for p in mat_fb}):
    rs = [p for p in mat_fb if p["type"] == g]
    score.append(dict(name="Facebook " + g, n=len(rs), reach=avg([r["reach"] for r in rs]), watch=avg([r.get("watch") for r in rs]), follows_1k=None, pv_1k=None, util=None))
TH = D.get("threads", {}) or {}
th_rows = []
for tp in TH.get("posts", []):
    t = when(tp["timestamp"]); ins = tp.get("insights") or {}
    if t < START or t > MATURE: continue
    mt = {"CAROUSEL_ALBUM": "carousel", "IMAGE": "image", "VIDEO": "video", "TEXT_POST": "text"}.get(tp.get("media_type"), (tp.get("media_type") or "post").lower())
    th_rows.append(dict(type=mt, views=ins.get("views"), likes=ins.get("likes"), spread=sum(ins.get(k) or 0 for k in ("shares", "reposts", "quotes")) if ins else None))
for g in sorted({r["type"] for r in th_rows}):
    rs = [r for r in th_rows if r["type"] == g]; vw = sum(r["views"] or 0 for r in rs)
    score.append(dict(name="Threads " + g, n=len(rs), reach=avg([r["views"] for r in rs]), watch=None, follows_1k=None, pv_1k=None,
                      util=round(100 * sum(r["spread"] or 0 for r in rs) / vw, 1) if vw else None))
_eg = D["yt"].get("engaged", {}); _ec = _eg.get("columns", [])
yt_eng = {}
if _ec:
    for r in _eg.get("rows", []):
        d = dict(zip(_ec, r))
        yt_eng[d["video"]] = d
try: _TT2 = json.load(open(a.titles_cache)) if a.titles_cache else {}
except Exception: _TT2 = {}
for typ in ("Short", "Surah video"):
    rs = [d for v, d in yt_eng.items() if _TT2.get(v, {}).get("type", "Short") == typ]
    if not rs: continue
    vw = sum(d.get("views") or 0 for d in rs)
    score.append(dict(name="YouTube " + typ + "s", n=len(rs), reach=round(vw / len(rs)), watch=None,
                      yt_stayed=round(100 * sum(d.get("engagedViews") or 0 for d in rs) / vw) if vw else None,
                      yt_pct=avg([d.get("averageViewPercentage") for d in rs]),
                      follows_1k=round(1000 * sum(d.get("subscribersGained") or 0 for d in rs) / vw, 1) if vw else None, pv_1k=None, util=None))
# account-level consistency: follows per day (Instagram), followers gained
dt = D["ig"].get("day_totals", {})
def _fu(row, k):
    for b in ((row or {}).get("follows_and_unfollows") or {}).get("breakdowns", []) or []:
        for r in b.get("results", []):
            if k in r.get("dimension_values", []): return r.get("value")
    return None
acct_days = [(d, _fu(r, "FOLLOWER"), _fu(r, "NON_FOLLOWER"), (r or {}).get("profile_views"), (r or {}).get("reach")) for d, r in sorted(dt.items())]
tg = D.get("tg", {}); tg_posts = tg.get("posts", [])
tg_views = [num(p.get("views_text")) for p in tg_posts if p.get("views_text")]
st = D["ig"].get("stories", []) or []

# ---------- page ----------
E = html.escape
def table(head, rows):
    h = "".join(f"<th>{E(x)}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<div class=tw><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"
def lk(p): return f"<a href='{E(p['link'])}' target=_blank rel=noopener>{E(p['title'])}</a>" if p.get("link") else E(p["title"])
def when_s(p): return p["t"].strftime("%a %d %b, %H:%M")

TRAFFIC_NAMES = {"SHORTS": "Shorts feed", "YT_SEARCH": "YouTube search", "RELATED_VIDEO": "Suggested next to other videos", "SUBSCRIBER": "Subscribers' home feed",
    "YT_CHANNEL": "Channel page", "PLAYLIST": "Playlists", "EXT_URL": "Links outside YouTube", "NO_LINK_OTHER": "Direct or unknown", "YT_OTHER_PAGE": "Other YouTube pages",
    "NOTIFICATION": "Notifications", "END_SCREEN": "End screens", "HASHTAGS": "Hashtag pages", "YT_PLAYLIST_PAGE": "Playlist page", "SOUND_PAGE": "Sound pages",
    "SHORTS_CONTENT_LINKS": "Related-video links in Shorts", "VIDEO_REMIXES": "Remixes", "ANNOTATION": "Cards", "CAMPAIGN_CARD": "Campaign cards", "LIVE_REDIRECT": "Live redirects"}
_tr = D["yt"].get("traffic", []); _tot = sum(r[1] for r in _tr) or 1
yt_traffic_rows = [[E(TRAFFIC_NAMES.get(r[0], r[0].replace("_", " ").title())), fmt(r[1]), fmt(r[2]), f"{100 * r[1] / _tot:.0f}%"] for r in _tr]
try: _TT = json.load(open(a.titles_cache)) if a.titles_cache else {}
except Exception: _TT = {}
def _at(rows, x):
    pts = [(float(r[0]), float(r[1])) for r in rows]
    if not pts: return None
    return min(pts, key=lambda p: abs(p[0] - x))[1]
yt_ret_rows = []
for vid, rows in D["yt"].get("retention", {}).items():
    if not rows: continue
    t = _TT.get(vid, {}).get("title", vid)
    yt_ret_rows.append([f"<a href='https://youtu.be/{E(vid)}' target=_blank rel=noopener>{E(t[:70])}</a>"] + [f"{100 * _at(rows, x):.0f}%" for x in (0.25, 0.5, 0.75, 1.0)])
ig_acc = D["ig"].get("account", {}); fb_pg = D["fb"].get("page", {})
reach_daily = next((s["values"] for s in D["ig"].get("daily", []) if s["name"] == "reach"), [])
wk_reach = sum(v["value"] for v in reach_daily[-7:]); prev_reach = sum(v["value"] for v in reach_daily[-14:-7])
fbd = {s["name"]: s["values"] for s in D["fb"].get("daily", [])}
fb_views7 = sum(v["value"] for v in fbd.get("page_media_view", [])[-7:] if isinstance(v["value"], int))
shorts = sorted([v for v in yt if v["type"] == "Short"], key=lambda v: -(v["views"] or 0))
surahs = sorted([v for v in yt if v["type"] == "Surah video"], key=lambda v: -(v["views"] or 0))

top_ig = sorted([p for p in mat_ig if p["reach"] is not None], key=lambda p: -(p["reach"] or 0))
by_sends = sorted([p for p in mat_ig if p['sends100'] is not None and (p['reach'] or 0) >= 50], key=lambda p: (-p['sends100'], -(p['reach'] or 0)))
by_ss = sorted([p for p in mat_ig if p["ss"] is not None], key=lambda p: -p["ss"])
IGH = ["Post", "Type", "Posted", "Reached", "Likes", "Sends", "Saves"]
def igrow(p): return [lk(p), E(p["type"]), when_s(p), fmt(p["reach"]), fmt(p["likes"]), fmt(p["shares"]), fmt(p["saves"])]

kpis = [("Instagram followers", fmt(ig_acc.get("followers_count"))), ("Instagram accounts reached, last 7 days", f"{wk_reach:,}" + (f" <small>({'+' if wk_reach >= prev_reach else ''}{wk_reach - prev_reach:,} vs week before)</small>" if prev_reach else "")),
        ("Facebook Page followers", fmt(fb_pg.get("followers_count"))), ("Facebook views, last 7 days", f"{fb_views7:,}"),
        ("YouTube Shorts views (all)", f"{sum(v['views'] or 0 for v in shorts):,}"), ("YouTube surah video views (all)", f"{sum(v['views'] or 0 for v in surahs):,}")]

notes = open(a.notes, encoding="utf-8").read() if a.notes else ""
missing = {k: v for k, v in D.get("missing", {}).items() if not k.startswith("fb_post_insights_") and not (k in ("yt_api", "yt_public_videos", "yt_public_shorts") and D["yt"].get("analytics"))}
if not D["yt"].get("videos") and not D["yt"].get("analytics"): missing["YouTube likes, comments and watch time (YouTube sign-in or daily allowance)"] = 1
if D.get("key", {}).get("data_access_expires_at"):
    exp = datetime.fromtimestamp(D["key"]["data_access_expires_at"], BH)
    if exp - NOW < timedelta(days=21): missing[f"Facebook/Instagram key data access ends {exp:%d %b %Y}: renew the key before then"] = 1
miss_txt = "".join(f"<li>{E(k)}</li>" for k in missing) or "<li>Nothing missing.</li>"

page = f"""<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Ma'een weekly performance report</title><style>
:root{{--bg:#f7f3ea;--ink:#16302b;--mute:#5d6b66;--line:#e2dccd;--gold:#b8892f;--teal:#1f5c55;--card:#fffdf8}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0f1c1a;--ink:#ece6d8;--mute:#9fb0aa;--line:#26403b;--card:#142624;--teal:#6fb3a8;--gold:#d8ae5c}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:1000px;margin:0 auto;padding:28px 18px 60px}}h1{{font-size:26px;margin:0 0 4px}}h2{{font-size:19px;margin:34px 0 10px;color:var(--teal);border-bottom:1px solid var(--line);padding-bottom:6px}}
h3{{font-size:15px;margin:20px 0 8px}}.sub{{color:var(--mute);margin:0 0 18px}}a{{color:var(--teal)}}small{{color:var(--mute);font-weight:400}}
.k{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}}.k div{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}}
.k b{{display:block;font-size:22px;font-variant-numeric:tabular-nums}}.k b small{{display:block;font-size:12.5px;font-weight:500}}.k span{{font-size:12.5px;color:var(--mute)}}
.tw{{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:var(--card)}}table{{border-collapse:collapse;width:100%;font-size:13.5px}}
th,td{{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}}th{{font-weight:600;color:var(--mute);font-size:12.5px;white-space:nowrap}}
td:nth-child(n+3){{font-variant-numeric:tabular-nums;white-space:nowrap}}tr:last-child td{{border-bottom:0}}
.notes{{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--gold);border-radius:10px;padding:6px 18px}}.foot{{color:var(--mute);font-size:12.5px;margin-top:30px}}
</style></head><body><main>
<h1>Ma'een weekly performance report</h1>
<p class=sub>Week to {NOW.strftime('%A %d %B %Y, %H:%M')} Bahrain time · covers posts from {START.strftime('%d %b')} · posts under {a.mature_hours} hours old are left out (their numbers are still growing).</p>
<div class=k>{''.join(f'<div><b>{v}</b><span>{E(k)}</span></div>' for k, v in kpis)}</div>
{('<h2>Findings and what to do</h2><div class=notes>' + notes + '</div>') if notes else ''}
<h2>Our three principles, by post type</h2>
<p class=sub>Resonance = did it move people (reach, watch time, YouTube viewers who stayed). Consistency = did it bring people back (follows and profile visits per 1,000 reached; YouTube subscribers per 1,000 views). Utility = was it worth keeping or passing on (sends + saves per 100 reached; on Threads, shares + reposts + quotes per 100 views).</p>
{table(["Post type", "Posts", "Reached / views", "Watch (s)", "YouTube: stayed vs swiped", "YouTube: avg % viewed", "Follows per 1k reached", "Profile visits per 1k", "Sends per 100 reached", "Sends+saves per 100"], [[E(g['name']), g['n'], fmt(g['reach']), fmt(g.get('watch'), 1), (f"{g['yt_stayed']}%" if g.get('yt_stayed') is not None else "–"), fmt(g.get('yt_pct'), 1), fmt(g['follows_1k'], 1) + (" <small>(est.)</small>" if g.get('follows_est') else ""), fmt(g['pv_1k'], 1), fmt(g.get('sends100'), 1), fmt(g['util'], 1)] for g in score])}
<p class=foot>Instagram does not give follows for single Reels. For Reels, "est." = that day's new account follows per account reach, applied to each Reel's reach: an estimate, not a count.</p>
<h3>Account, day by day (Instagram)</h3>{table(["Day", "New follows", "Unfollows", "Profile visits", "Accounts reached"], [[d, fmt(f), fmt(u), fmt(pv), fmt(r)] for d, f, u, pv, r in acct_days[-14:]])}
<h3>Stories and Telegram</h3><p>Instagram Stories saved this week: {len(st)} ({sum(1 for x in st if x.get('insights', {}).get('reach') is not None)} with numbers; Instagram hides numbers for Stories with few viewers). Threads: {fmt((TH.get('account') or {}).get('followers_count'))} followers, {len(TH.get('posts', []))} posts. Telegram: {E(str(tg.get('subscribers_text') or '–'))} subscribers, {len(tg_views)} posts, average {fmt(avg(tg_views))} views per post.</p>
<h2>Instagram</h2>
<h3>Top 5 by people reached</h3>{table(IGH, [igrow(p) for p in top_ig[:5]])}
<h3>Bottom 5 by people reached</h3>{table(IGH, [igrow(p) for p in top_ig[-5:][::-1]])}
<h3>Top 5 by sends per 100 reached</h3>{table(IGH + ["Sends per 100"], [igrow(p) + [fmt(p['sends100'], 1)] for p in by_sends[:5]])}
<h3>Bottom 5 by sends per 100 reached</h3>{table(IGH + ["Sends per 100"], [igrow(p) + [fmt(p['sends100'], 1)] for p in by_sends[-5:][::-1]])}
<p class=foot>Only posts reached by 50+ accounts are ranked here, so one send on a tiny post does not top the list.</p>
<h3>Most sent and saved (per 100 people reached)</h3>{table(IGH + ["Per 100"], [igrow(p) + [fmt(p['ss'], 1)] for p in by_ss[:5]])}
<h3>Average by post type</h3>{table(["Type", "Posts", "Reached", "Likes", "Sends", "Saves", "Sends+saves per 100", "Reel watch (s)"], [[E(g['name']), g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['shares'], 1), fmt(g['saves'], 1), fmt(g['ss'], 1), fmt(g['watch'], 1)] for g in ig_types])}
<h3>Reels by look (background)</h3>{table(["Look family", "Reels", "Reached", "Likes", "Sends", "Saves", "Sends+saves per 100", "Watch (s)"], [[E(g['name']), g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['shares'], 1), fmt(g['saves'], 1), fmt(g['ss'], 1), fmt(g['watch'], 1)] for g in ig_family])}
<h3>Reels by exact background</h3>{table(["Background", "Reels", "Reached", "Likes", "Sends", "Saves", "Watch (s)"], [[E(g['name']), g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['shares'], 1), fmt(g['saves'], 1), fmt(g['watch'], 1)] for g in ig_look])}
<h3>By topic</h3>{table(["Topic", "Posts", "Reached", "Likes", "Sends", "Saves", "Sends+saves per 100"], [[E(g['name']), g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['shares'], 1), fmt(g['saves'], 1), fmt(g['ss'], 1)] for g in ig_topic])}
<h3>Reels by sound</h3>{table(["Sound", "Reels", "Reached", "Likes", "Watch (s)"], [[E(g['name']), g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['watch'], 1)] for g in ig_sound])}
<h3>By time after prayer (Bahrain prayer times)</h3>{table(["When", "Posts", "Reached", "Likes", "Sends", "Saves", "Sends+saves per 100", "Reel watch (s)"], [[E(g['name']), g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['shares'], 1), fmt(g['saves'], 1), fmt(g['ss'], 1), fmt(g['watch'], 1)] for g in ig_prayer])}
<h3>By kind of day (Hijri calendar, Friday, fasting days)</h3>{table(["Day", "Posts", "Reached", "Likes", "Sends", "Saves", "Sends+saves per 100"], [[E(g['name']), g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['shares'], 1), fmt(g['saves'], 1), fmt(g['ss'], 1)] for g in ig_days])}
<h3>All weeks so far: Reels by slot ({len(hist_reels)} Reels, about {hist_weeks:.1f} weeks)</h3>{table(["Slot", "Reels", "Reached", "Likes", "Sends+saves per 100", "Watch (s)"], [[g['name'], g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['ss'], 1), fmt(g['watch'], 1)] for g in sorted(h_slot, key=lambda g: g['name'])])}
<h3>All weeks so far: Reels by time after prayer</h3>{table(["When", "Reels", "Reached", "Likes", "Sends+saves per 100", "Watch (s)"], [[E(g['name']), g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['ss'], 1), fmt(g['watch'], 1)] for g in h_prayer])}
<p class=foot>Slot changes wait until there are at least 4 weeks and 8+ Reels per slot; then the report will recommend a new spread.</p>
<h3>Average by time slot (Bahrain)</h3>{table(["Slot", "Posts", "Reached", "Likes", "Sends", "Saves", "Sends+saves per 100", "Reel watch (s)"], [[g['name'], g['n'], fmt(g['reach']), fmt(g['likes'], 1), fmt(g['shares'], 1), fmt(g['saves'], 1), fmt(g['ss'], 1), fmt(g['watch'], 1)] for g in sorted(ig_slots, key=lambda g: g['name'])])}
<h2>Facebook Page</h2>
<h3>Reels vs picture posts</h3>{table(["Format", "Posts", "Views / plays", "Likes", "Reel watch (s)"], [["Reels" if g['name'] == 'reel' else "Picture posts", g['n'], fmt(g['reach'], 1), fmt(g['likes'], 1), fmt(g['watch'], 1)] for g in fb_fmt])}
<h3>Top 5</h3>{table(["Post", "Type", "Posted", "Views / plays", "Likes", "Comments"], [[lk(p), E(p['type']), when_s(p), fmt(p['reach']), fmt(p['likes']), fmt(p['comments'])] for p in sorted(mat_fb, key=lambda p: -(p['reach'] or 0))[:5]])}
<h3>Average by post type</h3>{table(["Type", "Posts", "Views / plays", "Likes", "Comments", "Reel watch (s)"], [[E(g['name']), g['n'], fmt(g['reach'], 1), fmt(g['likes'], 1), fmt(g['comments'], 1), fmt(g['watch'], 1)] for g in fb_types])}
<h2>YouTube</h2>
<h3>Shorts (all public, by views)</h3>{table(["Short", "Views", "Likes", "Comments"], [[lk(v), fmt(v['views']), fmt(v.get('likes')), fmt(v.get('comments'))] for v in shorts])}
<h3>Where YouTube viewers came from (last 28 days)</h3>{table(["Source", "Views", "Watch minutes", "Share of views"], yt_traffic_rows)}
<h3>How long people keep watching (10 most viewed)</h3>{table(["Video", "Still watching at 25%", "at 50%", "at 75%", "at the end"], yt_ret_rows)}<p class=foot>Over 100% means people replayed that part (common on Shorts).</p>
<h3>Surah videos (by views)</h3>{table(["Video", "Views", "Likes", "Watch minutes (90 days)", "Avg % watched"], [[lk(v), fmt(v['views']), fmt(v.get('likes')), fmt(v.get('minutes')), fmt(v.get('pct'), 1)] for v in surahs])}
<p class=foot>Not available yet: <ul>{miss_txt}</ul>"Reached" = accounts that saw the post. "Sends" = shares by direct message or to stories. Made automatically from the official Instagram, Facebook and YouTube data.</p>
</main></body></html>"""
open(a.out, "w", encoding="utf-8").write(page)

if a.summary:
    json.dump(dict(made=D["made"], ig_followers=ig_acc.get("followers_count"), fb_followers=fb_pg.get("followers_count"), ig_reach_7d=wk_reach, ig_reach_prev_7d=prev_reach,
                   fb_views_7d=fb_views7, shorts_views=sum(v['views'] or 0 for v in shorts), surah_views=sum(v['views'] or 0 for v in surahs),
                   ig_prayer=ig_prayer, ig_days=ig_days, history_weeks=round(hist_weeks, 1), history_reels=len(hist_reels), history_slot=h_slot, history_prayer=h_prayer,
                   ig_types=ig_types, scorecard=score, account_days=acct_days, tg_subs=tg.get('subscribers_text'), threads_followers=(TH.get('account') or {}).get('followers_count'), tg_avg_views=avg(tg_views), ig_slots=ig_slots, ig_look_family=ig_family, ig_look=ig_look, ig_topic=ig_topic, ig_sound=ig_sound,
                   ig_reels_ranked=[dict(title=p['title'], type=p['type'], sends100=p['sends100'], follows_est=p['follows_est'], recipient=p['recipient'], prayer=p['prayer'], hijri=p['hijri'], look=p['look'], family=p['family'], sound=p['sound'], topic=p['topic'], when=when_s(p), reach=p['reach'], views=p['views'], likes=p['likes'], comments=p['comments'], shares=p['shares'], saves=p['saves'], watch=p['watch']) for p in sorted(reels, key=lambda p: -(p['reach'] or 0))], fb_types=fb_types, fb_formats=fb_fmt,
                   ig_top_sends=[dict(title=p['title'], type=p['type'], when=when_s(p), reach=p['reach'], sends=p['shares'], sends100=p['sends100'], recipient=p['recipient']) for p in by_sends[:5]], ig_bottom_sends=[dict(title=p['title'], type=p['type'], when=when_s(p), reach=p['reach'], sends=p['shares'], sends100=p['sends100'], recipient=p['recipient']) for p in by_sends[-5:]], ig_top=[dict(title=p['title'], type=p['type'], when=when_s(p), reach=p['reach'], likes=p['likes'], shares=p['shares'], saves=p['saves']) for p in top_ig[:5]],
                   ig_bottom=[dict(title=p['title'], type=p['type'], when=when_s(p), reach=p['reach']) for p in top_ig[-5:]],
                   shorts=[dict(title=v['title'], views=v['views']) for v in shorts], yt_traffic=D["yt"].get("traffic", []), yt_retention_rows=[[re.sub("<[^>]+>", "", r[0])] + r[1:] for r in yt_ret_rows], surahs=[dict(title=v['title'], views=v['views']) for v in surahs], missing=list(missing)),
              open(a.summary, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("ok", a.out)

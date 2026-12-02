#!/usr/bin/env python3
"""Ma'een publisher: posts due items from schedule.json to Instagram, Facebook Page and Threads.

Run every few minutes (GitHub Actions or any timer). Each run posts what is due and records it.
  python3 publish.py schedule.json            # real run
  python3 publish.py schedule.json --dry-run  # checks only, posts nothing
  python3 publish.py schedule.json --status   # account ids + Instagram quota

Settings come from environment variables (stored as secrets, never in files):
  META_PAGE_TOKEN   Page access token (Facebook Login) for the Ma'een Page
  FB_PAGE_ID        Ma'een Facebook Page id
  IG_USER_ID        Instagram professional account id linked to the Page
  THREADS_TOKEN     Threads user token (threads_basic, threads_content_publish)
  THREADS_USER_ID   Threads user id
  MEDIA_BASE_URL    public base address where the month folders are served
  GRAPH_VERSION     optional, default v24.0
"""
import json, os, re, sys, time, urllib.parse
from datetime import datetime, timedelta, timezone
import requests

V = os.environ.get("GRAPH_VERSION", "v24.0")
G = f"https://graph.facebook.com/{V}"
T = "https://graph.threads.net/v1.0"
WINDOW = timedelta(minutes=90)        # an item missed by more than this is skipped and reported
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state", "posted.json")
LOG = os.path.join(HERE, "state", "log.jsonl")
DRY = "--dry-run" in sys.argv

def env(k):
    v = os.environ.get(k)
    if not v and not DRY: raise SystemExit(f"missing setting {k}")
    return v or f"<{k}>"

def log(**kw):
    kw["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(json.dumps(kw, ensure_ascii=False))
    if not DRY:
        with open(LOG, "a", encoding="utf-8") as f: f.write(json.dumps(kw, ensure_ascii=False) + "\n")

def load_state():
    try: return json.load(open(STATE, encoding="utf-8"))
    except FileNotFoundError: return {"done": {}, "keys": {}}

def save_state(s):
    if DRY: return
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(s, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def url(path):
    base = os.environ.get("MEDIA_BASE_URL") or "https://maeenrecitations.github.io/maeen-publisher/media"
    return base.rstrip("/") + "/" + urllib.parse.quote(path)

def call(method, u, **params):
    for attempt in range(3):
        r = requests.request(method, u, data=params if method == "POST" else None,
                             params=params if method == "GET" else None, timeout=120)
        if r.status_code < 500: break
        time.sleep(10 * (attempt + 1))
    j = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in j:
        raise RuntimeError(f"{u.split('?')[0]} -> {r.status_code} {j.get('error', j)}")
    return j

# ---------- safety checks (extra feature 5) ----------
def checks(it, state, month_root):
    errs = []
    cap = it["caption"]
    n = len(re.findall(r"(?<!\S)#\S+", cap))
    if n != 5: errs.append(f"caption has {n} hashtags, needs exactly 5")
    if not re.search(r"📖|📜|﴾ ·|رواه|Sahih|Sunan|Jami", cap): errs.append("no source line in caption")
    k = it["content_key"]
    if k in state["keys"] and state["keys"][k] != it["id"]:
        errs.append(f"never-repeat: same text already posted as {state['keys'][k]}")
    for f in it["files"]:
        if month_root and not os.path.isfile(os.path.join(month_root, f)): errs.append(f"file missing: {f}")
    if len(it.get("threads_text", "")) > 500: errs.append("Threads text over 500 characters")
    return errs

# ---------- Instagram ----------
def ig_wait(cid, tok, kind):
    for _ in range(60):
        s = call("GET", f"{G}/{cid}", fields="status_code,status", access_token=tok)
        if s.get("status_code") == "FINISHED": return
        if s.get("status_code") in ("ERROR", "EXPIRED"): raise RuntimeError(f"Instagram {kind} processing: {s}")
        time.sleep(10)
    raise RuntimeError("Instagram processing timed out")

def ig_quota(tok, ig):
    q = call("GET", f"{G}/{ig}/content_publishing_limit", fields="quota_usage,config", access_token=tok)
    d = (q.get("data") or [{}])[0]
    return d.get("quota_usage", 0), (d.get("config") or {}).get("quota_total", 50)

def ig_post(it, tok, ig, story=False):
    cap = it["caption"]
    if story:
        cid = call("POST", f"{G}/{ig}/media", media_type="STORIES", video_url=url(it["files"][0]), access_token=tok)["id"]
        ig_wait(cid, tok, "story")
    elif it["kind"] == "reel":
        cid = call("POST", f"{G}/{ig}/media", media_type="REELS", video_url=url(it["files"][0]),
                   caption=cap, share_to_feed="true", access_token=tok)["id"]
        ig_wait(cid, tok, "reel")
    elif it["kind"] == "image":
        cid = call("POST", f"{G}/{ig}/media", image_url=url(it["files"][0]), caption=cap, access_token=tok)["id"]
        ig_wait(cid, tok, "image")
    else:
        kids = [call("POST", f"{G}/{ig}/media", image_url=url(f), is_carousel_item="true", access_token=tok)["id"]
                for f in it["files"]]
        for k in kids: ig_wait(k, tok, "carousel item")
        cid = call("POST", f"{G}/{ig}/media", media_type="CAROUSEL", children=",".join(kids),
                   caption=cap, access_token=tok)["id"]
        ig_wait(cid, tok, "carousel")
    return call("POST", f"{G}/{ig}/media_publish", creation_id=cid, access_token=tok)["id"]

# ---------- Facebook Page ----------
def fb_post(it, tok, page):
    msg = it["caption_fb"]
    if it["kind"] == "reel":
        st = call("POST", f"{G}/{page}/video_reels", upload_phase="start", access_token=tok)
        vid = st["video_id"]
        r = requests.post(st.get("upload_url", f"https://rupload.facebook.com/video-upload/{V}/{vid}"),
                          headers={"Authorization": f"OAuth {tok}", "file_url": url(it["files"][0])}, timeout=300)
        if r.status_code >= 400: raise RuntimeError(f"Facebook reel upload {r.status_code} {r.text[:300]}")
        call("POST", f"{G}/{page}/video_reels", upload_phase="finish", video_id=vid,
             video_state="PUBLISHED", description=msg, access_token=tok)
        return vid
    if it["kind"] == "image":
        return call("POST", f"{G}/{page}/photos", url=url(it["files"][0]), message=msg, access_token=tok)["id"]
    ids = [call("POST", f"{G}/{page}/photos", url=url(f), published="false", access_token=tok)["id"]
           for f in it["files"]]
    p = {f"attached_media[{i}]": json.dumps({"media_fbid": x}) for i, x in enumerate(ids)}
    return call("POST", f"{G}/{page}/feed", message=msg, access_token=tok, **p)["id"]

# ---------- Threads ----------
def th_post(it, tok, uid):
    c = call("POST", f"{T}/{uid}/threads", media_type="IMAGE", image_url=url(it["threads_file"]),
             text=it["threads_text"], topic_tag=it.get("threads_topic", "Islam"), access_token=tok)["id"]
    time.sleep(30)  # Meta recommends waiting before publishing a Threads container
    return call("POST", f"{T}/{uid}/threads_publish", creation_id=c, access_token=tok)["id"]

def main():
    sched = json.load(open(sys.argv[1], encoding="utf-8"))
    month_root = os.environ.get("MONTH_ROOT")  # local copy of the media, for file checks
    if not DRY and not os.environ.get("META_PAGE_TOKEN"):
        print("Posting is off: no META_PAGE_TOKEN secret yet."); return
    tok, page, ig = env("META_PAGE_TOKEN"), env("FB_PAGE_ID"), env("IG_USER_ID")
    if "--status" in sys.argv:
        print("Instagram quota used/total:", ig_quota(tok, ig)); return
    state = load_state()
    now = datetime.now(timezone.utc)
    if "--now" in sys.argv: now = datetime.fromisoformat(sys.argv[sys.argv.index("--now") + 1])
    problems = 0
    for it in sched["items"]:
        when = datetime.fromisoformat(it["when"])
        jobs = [(p, when) for p in it["platforms"]]
        if it.get("story_after_minutes"): jobs.append(("instagram-story", when + timedelta(minutes=it["story_after_minutes"])))
        for plat, at in jobs:
            key = f"{it['id']}:{plat}"
            if key in state["done"] or now < at: continue
            if now > at + WINDOW:
                state["done"][key] = "missed"; log(item=it["id"], platform=plat, result="missed"); problems += 1; continue
            errs = checks(it, state, month_root)
            if errs:
                state["done"][key] = "held"; log(item=it["id"], platform=plat, result="held", why=errs); problems += 1; continue
            if DRY:
                log(item=it["id"], platform=plat, result="would post", files=it["files"]); continue
            try:
                if plat == "instagram":
                    used, total = ig_quota(tok, ig)
                    if used >= total - 2: raise RuntimeError(f"Instagram daily limit nearly reached ({used}/{total})")
                    pid = ig_post(it, tok, ig)
                elif plat == "instagram-story": pid = ig_post(it, tok, ig, story=True)
                elif plat == "facebook": pid = fb_post(it, tok, page)
                elif plat == "threads": pid = th_post(it, env("THREADS_TOKEN"), env("THREADS_USER_ID"))
                state["done"][key] = pid
                if plat == "instagram": state["keys"][it["content_key"]] = it["id"]
                log(item=it["id"], platform=plat, result="posted", post_id=pid)
            except Exception as e:  # leave it undone so the next run retries inside the window
                log(item=it["id"], platform=plat, result="error", why=str(e)[:500]); problems += 1
            save_state(state)
    save_state(state)
    if problems: sys.exit(1)   # a failed run makes GitHub email the account owner (health alert)

if __name__ == "__main__":
    main()

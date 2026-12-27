#!/usr/bin/env python3
"""Ma'een publisher: posts due items from schedule.json to Instagram, Facebook Page, Threads,
the Telegram channel and Pinterest (the last two live in channels.py).

Run every few minutes (GitHub Actions or any timer). Each run posts what is due and records it.
  python3 publish.py schedule.json            # real run
  python3 publish.py schedule.json --dry-run  # checks only, posts nothing
  python3 publish.py schedule.json --status   # account ids + Instagram quota

Settings come from environment variables (stored as secrets, never in files):
  META_PAGE_TOKEN   Page access token (Facebook Login) for the Ma'een Page
  THREADS_TOKEN     Threads long-lived token of the Ma'een Threads profile
  FB_PAGE_ID, IG_USER_ID, THREADS_USER_ID   optional: found from the tokens if not set
  MEDIA_BASE_URL    optional, default the GitHub Pages address
  GRAPH_VERSION     optional, default v26.0
Safety: every run checks the accounts are the Ma'een ones (EXPECT_USERNAME) before posting.
"""
import json, os, re, sys, time, urllib.parse
from datetime import datetime, timedelta, timezone
import requests
import channels

V = os.environ.get("GRAPH_VERSION", "v26.0")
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

ALERT_RESULTS = ("error", "held", "missed", "held-by-gate")
ALERTS = []   # this run's problems, sent to the person's private Telegram chat at the end

def log(**kw):
    kw["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(json.dumps(kw, ensure_ascii=False))
    if kw.get("result") in ALERT_RESULTS: ALERTS.append(kw)
    if not DRY:
        with open(LOG, "a", encoding="utf-8") as f: f.write(json.dumps(kw, ensure_ascii=False) + "\n")

def send_alerts(state):
    """Message the person privately on Telegram about new problems (each one once).
    Needs TELEGRAM_BOT_TOKEN + TELEGRAM_ALERT_CHAT (the person's own chat id with the bot,
    saved by the workflow's "alertsetup" mode). Never stops posting if it fails."""
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_ALERT_CHAT")
    if DRY or not tok or not chat or not ALERTS: return
    sent = state.setdefault("alerted", {})
    now = datetime.now(timezone.utc)
    for k in [k for k, v in sent.items() if now - datetime.fromisoformat(v) > timedelta(days=14)]: del sent[k]
    day = now.strftime("%Y-%m-%d")
    lines = []
    for a in ALERTS:
        key = f"{a.get('item')}:{a.get('platform', '')}:{a['result']}"
        if a.get("item") in ("setup", "youtube"): key += ":" + day   # repeating checks: once a day
        if key in sent: continue
        sent[key] = now.isoformat()
        why = a.get("why") or ""
        if isinstance(why, list): why = "; ".join(map(str, why))
        what = {"error": "failed (will retry)", "held": "held by pre-post check", "missed": "MISSED its slot",
                "held-by-gate": "held by the quality gate"}[a["result"]]
        lines.append(f"• {a.get('item')} {a.get('platform', '')}: {what}" + (f"\n  {str(why)[:200]}" if why else ""))
    if not lines: return
    text = "Ma'een poster alert\n" + "\n".join(lines[:15]) + (f"\n…and {len(lines) - 15} more" if len(lines) > 15 else "")
    try: channels.tg_call(tok, "sendMessage", {"chat_id": chat, "text": text[:4000], "disable_web_page_preview": "true"})
    except Exception as e: print(f"alert not sent: {str(e)[:200]}")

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
                             params=params if method in ("GET", "DELETE") else None, timeout=120)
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
    if not it.get("own_text") and not re.search(r"📖|📜|﴾ ·|رواه|Sahih|Sunan|Jami|Bukhari|Muslim|Tirmidhi|Abu Dawud|Nasa.i|Ibn Majah|Ahmad|البخاري|مسلم|الترمذي|\(\w[\w' -]+ \d{1,3}:\d{1,3}(?:-\d{1,3})?\)", cap): errs.append("no source line in caption")
    k = it["content_key"]
    if k in state["keys"] and state["keys"][k] != it["id"]:
        errs.append(f"never-repeat: same text already posted as {state['keys'][k]}")
    for f in it["files"]:
        if month_root and not os.path.isfile(os.path.join(month_root, f)): errs.append(f"file missing: {f}")
    if "threads" in it.get("platforms", []):
        if not it.get("threads_text"): errs.append("no threads_text (run add_channels.py --only threads, then gate)")
        for t in [it.get("threads_text", "")] + it.get("threads_more", []):
            if len(t.encode("utf-16-le")) // 2 > 500: errs.append("Threads text over 500 characters")
    return errs

# ---------- Instagram ----------
def ig_wait(cid, tok, kind):
    for _ in range(24):  # about 6 minutes
        s = call("GET", f"{G}/{cid}", fields="status_code,status", access_token=tok)
        if s.get("status_code") in ("FINISHED", "PUBLISHED"): return
        if s.get("status_code") in ("ERROR", "EXPIRED"): raise RuntimeError(f"Instagram {kind} processing: {s}")
        time.sleep(15)
    raise RuntimeError("Instagram processing timed out")

def ig_quota(tok, ig):
    q = call("GET", f"{G}/{ig}/content_publishing_limit", fields="quota_usage,config", access_token=tok)
    d = (q.get("data") or [{}])[0]
    return d.get("quota_usage", 0), (d.get("config") or {}).get("quota_total", 50)

def ig_post(it, tok, ig, story=False):
    cap = it["caption"]
    if story:
        files = [it["story_file"]] if it.get("story_file") else it["files"]   # own copy when the Reel is over 60 s
        if it["kind"] == "carousel" and len(files) > 1:
            files = files[:-1]          # every slide in order, but not the end card (last slide)
        else:
            files = files[:1]
        done = []
        for f in files:
            media = {"video_url": url(f)} if f.endswith(".mp4") else {"image_url": url(f)}
            try:
                cid = call("POST", f"{G}/{ig}/media", media_type="STORIES", access_token=tok, **media)["id"]
                ig_wait(cid, tok, "story")
                done.append(call("POST", f"{G}/{ig}/media_publish", creation_id=cid, access_token=tok)["id"])
            except Exception as e:
                if not done: raise      # nothing posted yet: safe to retry the whole story later
                done.append(f"stopped at {f}: {str(e)[:200]}")   # don't retry, or earlier slides would repeat
                break
        return ",".join(done)
    elif it["kind"] == "reel":
        cover = {"thumb_offset": it["cover_ms"]} if it.get("cover_ms") else {}   # cover frame, in milliseconds
        mk = lambda **a: call("POST", f"{G}/{ig}/media", media_type="REELS", video_url=url(it["files"][0]),
                              caption=cap, share_to_feed="true", access_token=tok, **cover, **a)["id"]
        if it.get("ai_label"):   # Meta "AI info" label (ruling 11 Dec 8:55 PM); the caption also says it is made with AI
            try: cid = mk(is_ai_generated="true")
            except Exception as e:
                log(item=it["id"], platform="instagram", result="ai-label-refused", why=str(e)[:300])
                cid = mk()
        else: cid = mk()
        ig_wait(cid, tok, "reel")
    elif it["kind"] == "image":
        cid = with_alt(lambda **a: call("POST", f"{G}/{ig}/media", image_url=url(it["files"][0]), caption=cap, access_token=tok, **a)["id"],
                       alt_for(it, 0))
        ig_wait(cid, tok, "image")
    else:
        kids = [with_alt(lambda f=f, **a: call("POST", f"{G}/{ig}/media", image_url=url(f), is_carousel_item="true", access_token=tok, **a)["id"],
                         alt_for(it, i))
                for i, f in enumerate(it["files"])]
        for k in kids: ig_wait(k, tok, "carousel item")
        cid = call("POST", f"{G}/{ig}/media", media_type="CAROUSEL", children=",".join(kids),
                   caption=cap, access_token=tok)["id"]
        ig_wait(cid, tok, "carousel")
    pid = call("POST", f"{G}/{ig}/media_publish", creation_id=cid, access_token=tok)["id"]
    first_comment(it, tok, pid)
    return pid

# ---------- alt text + first comment (Instagram feed posts) ----------
def alt_for(it, i):
    """Alt text for slide i: item "alts" list (one per file) wins, else "alt" for every slide but the end card."""
    alts = it.get("alts")
    if alts: return alts[i] if i < len(alts) else ""
    if not it.get("alt"): return ""
    if it["kind"] == "carousel" and i == len(it["files"]) - 1 and len(it["files"]) > 1:
        return it.get("alt_end", "Ma'een end card in Ma'een colours: Follow, Like, Share, Save.")
    return it["alt"]

def with_alt(make, alt):
    """Create a container with alt_text; if Instagram refuses the field, create it again without (never lose a post)."""
    if not alt: return make()
    try: return make(alt_text=alt[:1000])
    except Exception as e:
        log(item="alt-text", result="refused, posted without", why=str(e)[:300])
        return make()

def first_comment(it, tok, pid):
    """Post the item's first comment under the new post. Never fails the post itself."""
    msg = it.get("first_comment")
    if not msg or DRY: return
    try:
        cid = call("POST", f"{G}/{pid}/comments", message=msg, access_token=tok)["id"]
        log(item=it["id"], platform="instagram", result="first-comment", comment_id=cid)
    except Exception as e:
        log(item=it["id"], platform="instagram", result="first-comment-error", why=str(e)[:300])

# ---------- Facebook Page ----------
def fb_post(it, tok, page, hidden=False):
    msg = it["caption_fb"]
    if hidden:   # test only: an unpublished photo proves the key works without a public post
        return call("POST", f"{G}/{page}/photos", url=url(it["files"][0]), message=msg,
                    published="false", access_token=tok)["id"]
    if it["kind"] == "reel":
        st = call("POST", f"{G}/{page}/video_reels", upload_phase="start", access_token=tok)
        vid = st["video_id"]
        r = requests.post(st.get("upload_url", f"https://rupload.facebook.com/video-upload/{V}/{vid}"),
                          headers={"Authorization": f"OAuth {tok}", "file_url": url(it["files"][0])}, timeout=300)
        if r.status_code >= 400: raise RuntimeError(f"Facebook reel upload {r.status_code} {r.text[:300]}")
        call("POST", f"{G}/{page}/video_reels", upload_phase="finish", video_id=vid,
             video_state="PUBLISHED", description=msg, access_token=tok)
        if it.get("cover_file"):   # cover picture; the Reel is already out, so a refusal is only logged
            try:
                r = requests.post(f"{G}/{vid}/thumbnails", data={"is_preferred": "true", "access_token": tok},
                                  files={"source": ("cover.jpg", requests.get(url(it["cover_file"]), timeout=60).content, "image/jpeg")}, timeout=120)
                log(item=it["id"], platform="facebook", result="cover", why=r.text[:200])
            except Exception as e: log(item=it["id"], platform="facebook", result="cover-refused", why=str(e)[:200])
        return vid
    if it["kind"] == "image":
        return call("POST", f"{G}/{page}/photos", url=url(it["files"][0]), message=msg, access_token=tok)["id"]
    ids = [call("POST", f"{G}/{page}/photos", url=url(f), published="false", access_token=tok)["id"]
           for f in it["files"]]
    p = {f"attached_media[{i}]": json.dumps({"media_fbid": x}) for i, x in enumerate(ids)}
    return call("POST", f"{G}/{page}/feed", message=msg, access_token=tok, **p)["id"]

def fb_story(it, tok, page):
    """Video or picture Story on the Facebook Page (his ask 26 Dec 8:31 PM: film announcements also as Stories)."""
    f = it.get("story_file") or it["files"][0]
    if not f.endswith(".mp4"):   # still image: an unpublished photo, then the Story made from it
        ph = call("POST", f"{G}/{page}/photos", url=url(f), published="false", access_token=tok)["id"]
        return str(call("POST", f"{G}/{page}/photo_stories", photo_id=ph, access_token=tok).get("post_id", ph))
    st = call("POST", f"{G}/{page}/video_stories", upload_phase="start", access_token=tok)
    vid = st["video_id"]
    r = requests.post(st.get("upload_url", f"https://rupload.facebook.com/video-upload/{V}/{vid}"),
                      headers={"Authorization": f"OAuth {tok}", "file_url": url(it.get("story_file") or it["files"][0])}, timeout=300)
    if r.status_code >= 400: raise RuntimeError(f"Facebook story upload {r.status_code} {r.text[:300]}")
    return str(call("POST", f"{G}/{page}/video_stories", upload_phase="finish", video_id=vid, access_token=tok).get("post_id", vid))

# ---------- Threads ----------
def th_wait(cid, tok, limit=600):
    """Wait until Threads has processed a container (videos can take a few minutes)."""
    t0 = time.time()
    while True:
        s = call("GET", f"{T}/{cid}", fields="status,error_message", access_token=tok)
        if s.get("status") in ("FINISHED", "PUBLISHED"): return
        if s.get("status") in ("ERROR", "EXPIRED"): raise RuntimeError(f"Threads processing: {s}")
        if time.time() - t0 > limit: raise RuntimeError(f"Threads processing too slow: {s}")
        time.sleep(10)

def th_publish(cid, tok, uid):
    """Publish a FINISHED container. Threads sometimes answers code 24 / subcode 4279009 ("media not
    found") for a few seconds after FINISHED (seen 11 Dec on 3 carousels); nothing is live then, so
    wait and try again."""
    time.sleep(5)
    for attempt in range(4):
        try:
            return call("POST", f"{T}/{uid}/threads_publish", creation_id=cid, access_token=tok)["id"]
        except RuntimeError as e:
            if "4279009" not in str(e) or attempt == 3: raise
            time.sleep(15 * (attempt + 1))

def th_media(f, tok, carousel=False):
    p = {"access_token": tok}
    if f.lower().endswith((".mp4", ".mov")): p.update(media_type="VIDEO", video_url=url(f))
    else: p.update(media_type="IMAGE", image_url=url(f))
    if carousel: p["is_carousel_item"] = "true"
    return p

def th_post(it, tok, uid):
    """Reel -> video, carousel -> carousel (2-20 slides), image -> image. Text that did not fit in
    500 characters (threads_more) follows as replies under the post, in order."""
    files = it.get("files") or [it["threads_file"]]
    extra = {"text": it["threads_text"], "topic_tag": it.get("threads_topic", "Islam")}
    def mk(**a):   # parent container; ai_label -> Threads "AI info" label (is_made_with_ai, parent only); refused -> post without + log
        if it.get("ai_label"):
            try: return call("POST", f"{T}/{uid}/threads", is_made_with_ai="true", **a)["id"]
            except Exception as e: log(item=it["id"], platform="threads", result="ai-label-refused", why=str(e)[:300])
        return call("POST", f"{T}/{uid}/threads", **a)["id"]
    if it.get("kind") == "carousel" and len(files) >= 2:
        kids = []
        for f in files[:20]:
            k = call("POST", f"{T}/{uid}/threads", **th_media(f, tok, carousel=True))["id"]
            th_wait(k, tok); kids.append(k)
        c = mk(media_type="CAROUSEL", children=",".join(kids), access_token=tok, **extra)
    else:
        c = mk(**th_media(files[0], tok), **extra)
    th_wait(c, tok)
    pid = parent = th_publish(c, tok, uid)
    for i, t in enumerate(it.get("threads_more", [])):   # the post is live: never retry it, only the replies
        for attempt in range(3):
            try:
                r = call("POST", f"{T}/{uid}/threads", media_type="TEXT", text=t, reply_to_id=parent, access_token=tok)["id"]
                th_wait(r, tok, 120)
                parent = th_publish(r, tok, uid)
                break
            except Exception as e:
                if attempt == 2: log(item=it["id"], platform="threads-reply", result="error", part=i + 2, why=str(e)[:300])
                time.sleep(20)
    return pid

EXPECT = os.environ.get("EXPECT_USERNAME", "maeenrecitations").lower()

def pin_boards_def():
    try: return json.load(open(os.path.join(HERE, "pinterest_boards.json"), encoding="utf-8"))
    except FileNotFoundError: return {}

SECRET = {"telegram": "TELEGRAM_BOT_TOKEN", "pinterest": "PINTEREST_ACCESS_TOKEN"}

class Channels(dict):
    """Telegram + Pinterest. Each is off until its secret exists, and is checked to be Ma'een's
    only when something is due (saves Pinterest's daily call limit). A failed check never stops
    Instagram/Facebook: that platform just waits and the run reports the error."""
    def ready(self, plat):
        if plat in self: return self[plat] is not None
        self[plat] = None
        try:
            if DRY: self[plat] = f"<{plat}>"; self["tg_chat"] = "<chat>"; return True
            t = os.environ[SECRET[plat]]
            if plat == "telegram":
                self["tg_chat"], bot = channels.tg_account(t, os.environ.get("EXPECT_TELEGRAM", "MaeenRecitations"))
                self["tg_name"] = f"@{bot} posts to {channels.tg_chat()}: OK"
            else:
                a = channels.pin_account(t, os.environ.get("EXPECT_PINTEREST", "maeenrecitations"))
                self["pin_name"] = f"{a['username']} ({a.get('account_type')}): OK"
            self[plat] = t
        except (Exception, SystemExit) as e:
            log(item="setup", platform=plat, result="error", why=str(e)[:400])
        return self[plat] is not None

def accounts(tok):
    """Find and check the Ma'een Page, Instagram and Threads ids. Stops if any is not Ma'een."""
    page = os.environ.get("FB_PAGE_ID") or call("GET", f"{G}/me", fields="id", access_token=tok)["id"]
    p = call("GET", f"{G}/{page}", fields="name,username,instagram_business_account{id,username}", access_token=tok)
    if (p.get("username") or "").lower() != EXPECT:
        raise SystemExit(f"STOP: Page token belongs to '{p.get('username') or p.get('name')}', not {EXPECT}")
    iga = p.get("instagram_business_account") or {}
    ig = os.environ.get("IG_USER_ID") or iga.get("id")
    if (iga.get("username") or "").lower() != EXPECT:
        raise SystemExit(f"STOP: linked Instagram is '{iga.get('username')}', not {EXPECT}")
    th = None
    if os.environ.get("THREADS_TOKEN"):
        me = call("GET", f"{T}/me", fields="id,username", access_token=os.environ["THREADS_TOKEN"])
        if (me.get("username") or "").lower() != EXPECT:
            raise SystemExit(f"STOP: Threads token belongs to '{me.get('username')}', not {EXPECT}")
        th = os.environ.get("THREADS_USER_ID") or me["id"]
    return page, ig, th

def test_post(tok, page, ig, th, ch=None):
    """Welcome test: Instagram Story, a hidden (unpublished) Facebook photo, Threads image."""
    t = json.load(open(os.path.join(HERE, os.environ.get("TEST_FILE") or "test/welcome.json"), encoding="utf-8"))
    name = os.path.splitext(os.path.basename(t["file"]))[0] if os.environ.get("TEST_FILE") else "welcome"
    it = {"id": name, "kind": "reel" if t["file"].endswith(".mp4") else "image", "files": [t["file"]], "caption": t["caption"],
          "caption_fb": t["caption"], "threads_file": t["file"], "threads_text": t["threads_text"],
          "threads_topic": "Quran"}
    default = ["instagram-story", "facebook"] + (["threads"] if th else [])
    for plat in sys.argv[sys.argv.index("--test") + 1:] or default:
        try:
            if plat == "instagram-story": pid = ig_post(it, tok, ig, story=True)
            elif plat == "instagram-container":  # quiet: container only, never published
                pid = call("POST", f"{G}/{ig}/media", media_type="STORIES", image_url=url(t["file"]), access_token=tok)["id"]
            elif plat == "facebook": pid = fb_post(it, tok, page, hidden=True)  # welcome is already on the Page
            elif plat == "ig-check":   # quiet: process Reel containers for each file in CHECK_FILES, never publish
                res = []
                for f in [f.strip() for f in (os.environ.get("CHECK_FILES") or "").split("|") if f.strip()]:
                    try:
                        if f.lower().endswith((".jpg", ".jpeg", ".png")):
                            cid = call("POST", f"{G}/{ig}/media", image_url=url(f), is_carousel_item="true", access_token=tok)["id"]
                        else:
                            cid = call("POST", f"{G}/{ig}/media", media_type="REELS", video_url=url(f), access_token=tok)["id"]
                        ig_wait(cid, tok, "check"); res.append(f"{f}: OK")
                    except Exception as e: res.append(f"{f}: {e}")
                pid = " | ".join(res)
            elif plat == "trial-check":   # quiet: does Instagram read trial_params? (wrong value must be refused; nothing is published)
                res = []
                try:
                    call("POST", f"{G}/{ig}/media", media_type="REELS", video_url=url("dec-reels/reel-duaa-160.mp4"),
                         trial_params=json.dumps({"graduation_strategy": "WRONG_VALUE"}), access_token=tok)
                    res.append("wrong value ACCEPTED")
                except Exception as e: res.append(f"wrong value refused: {str(e)[:250]}")
                for mid in (os.environ.get("CHECK_FILES") or "").split("|"):
                    for fl in ("is_shared_to_feed,media_product_type,permalink", "trial_params", "trial_reel_status"):
                        try: res.append(f"{mid}: {call('GET', f'{G}/{mid}', fields=fl, access_token=tok)}")
                        except Exception as e: res.append(f"{mid} {fl}: {str(e)[-200:]}")
                pid = " | ".join(res)
            elif plat == "instagram-reel": pid = ig_post(it, tok, ig)        # public test Reel
            elif plat == "facebook-reel": pid = fb_post(it, tok, page)       # public test Reel
            elif plat == "threads": pid = th_post(it, os.environ["THREADS_TOKEN"], th)
            elif plat == "th-check":   # quiet: process Threads containers for each file in CHECK_FILES, never publish
                res, ttok = [], os.environ["THREADS_TOKEN"]
                for f in [f.strip() for f in (os.environ.get("CHECK_FILES") or "").split("|") if f.strip()]:
                    try:
                        cid = call("POST", f"{T}/{th}/threads", **th_media(f, ttok, carousel=True))["id"]
                        th_wait(cid, ttok); res.append(f"{f}: OK")
                    except Exception as e: res.append(f"{f}: {e}")
                pid = " | ".join(res)
            elif plat == "telegram":   # the channel's first post: the welcome photo
                import add_channels
                if not ch.ready("telegram"): raise RuntimeError("Telegram is not set up (see the setup error above)")
                pid = channels.tg_post({**it, **add_channels.telegram_fields(it)}, ch["telegram"], ch["tg_chat"])
            else: continue
            log(item=it["id"], platform=plat, result="posted" if plat not in ("instagram-container", "th-check", "trial-check") else "container-only", post_id=pid)
        except Exception as e:
            log(item=it["id"], platform=plat, result="error", why=str(e)[:500])

def main():
    sched = json.load(open(sys.argv[1], encoding="utf-8"))
    month_root = os.environ.get("MONTH_ROOT")  # local copy of the media, for file checks
    if not DRY and not os.environ.get("META_PAGE_TOKEN"):
        print("Posting is off: no META_PAGE_TOKEN secret yet."); return
    tok = env("META_PAGE_TOKEN")
    if DRY and not os.environ.get("META_PAGE_TOKEN"):
        page, ig, th = "<page>", "<ig>", "<threads>"
    else:
        page, ig, th = accounts(tok)
    ch = Channels()
    if "--status" in sys.argv:
        for plat in SECRET:
            if os.environ.get(SECRET[plat]): ch.ready(plat)
        print("Accounts OK:", EXPECT, "| Instagram quota used/total:", ig_quota(tok, ig),
              "| Telegram:", ch.get("tg_name", "off"), "| Pinterest:", ch.get("pin_name", "off")); return
    if "--delete" in sys.argv:   # delete our own test posts by id (e.g. a test Reel to replace)
        for pid in os.environ.get("DELETE_IDS", "").split():
            # plain id = Instagram or Facebook; th:<id> = Threads; tg:<message id> = the Telegram channel; ig:<id> prints its link first
            try:
                kind, _, raw = pid.rpartition(":")
                if kind == "th":
                    ttok = os.environ["THREADS_TOKEN"]
                    try: log(item="delete", post_id=pid, result="link", why=str(call("GET", f"{T}/{raw}", fields="permalink", access_token=ttok)))
                    except Exception as e: log(item="delete", post_id=pid, result="link", why=str(e)[:200])
                    call("DELETE", f"{T}/{raw}", access_token=ttok)
                elif kind == "tg": channels.tg_call(os.environ["TELEGRAM_BOT_TOKEN"], "deleteMessage", {"chat_id": os.environ["TELEGRAM_CHAT_ID"], "message_id": raw})
                else:
                    if kind == "ig": log(item="delete", post_id=pid, result="link", why=str(call("GET", f"{G}/{raw}", fields="permalink", access_token=tok)))
                    call("DELETE", f"{G}/{raw}", access_token=tok)
                log(item="delete", post_id=pid, result="deleted")
            except Exception as e: log(item="delete", post_id=pid, result="error", why=str(e)[:400])
        if "--test" not in sys.argv: return
    if "--test" in sys.argv:
        test_post(tok, page, ig, th, ch); return
    state = load_state()
    now = datetime.now(timezone.utc)
    if "--prune" in sys.argv:   # weekly: delete media no future item needs (copies stay in the content bank)
        keep = set()
        for it in sched["items"]:
            last = datetime.fromisoformat(it["when"]) + timedelta(minutes=it.get("story_after_minutes") or 0)
            if now < last + timedelta(days=1): keep.update(it["files"] + [it["story_file"]] * bool(it.get("story_file")))
        gone = 0
        for root, _, files in os.walk("media"):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), "media")
                if rel.startswith("test/") or rel in keep: continue
                os.remove(os.path.join(root, f)); gone += 1
        print(f"pruned {gone} media files"); return
    if "--now" in sys.argv: now = datetime.fromisoformat(sys.argv[sys.argv.index("--now") + 1])
    problems = 0
    lost = 0   # items that will never go out (missed their window, or held by a check)
    for it in sched["items"]:
        if it.get("gate") == "hold":   # quality gate: failed review, wait for a fixed version
            if not it.get("hold_quiet") and not state.setdefault("held", {}).get(it["id"]):   # hold_quiet: waits by plan, no alert
                state["held"][it["id"]] = datetime.now(timezone.utc).isoformat(); log(item=it["id"], result="held-by-gate")
            continue
        when = datetime.fromisoformat(it["when"])
        jobs = [(p, when) for p in it["platforms"]]
        if it.get("story_after_minutes") is not None: jobs.append(("instagram-story", when + timedelta(minutes=it["story_after_minutes"])))
        if it.get("fb_story_after_minutes") is not None: jobs.append(("facebook-story", when + timedelta(minutes=it["fb_story_after_minutes"])))
        for plat, at in jobs:
            key = f"{it['id']}:{plat}"
            if key in state["done"] or now < at: continue
            last = state.setdefault("tried", {}).get(key)   # after an error, wait 5 minutes before retrying
            if last and (now - datetime.fromisoformat(last)).total_seconds() < 300: continue
            if plat == "threads" and not th:   # Threads is off until its token is added
                state["done"][key] = "threads-off"; continue
            if plat in SECRET and not os.environ.get(SECRET[plat]) and not DRY:   # not set up yet
                state["done"][key] = f"{plat}-off"; continue
            if now > at + WINDOW:
                state["done"][key] = "missed"; log(item=it["id"], platform=plat, result="missed"); problems += 1; lost += 1; continue
            if plat == "instagram-story" and it.get("prayer_story"):   # never a Story before its post is really on Instagram (25 Dec)
                src = it["id"].rsplit("-", 2)[0]; own = next((i for i in sched["items"] if i["id"] == src), None)
                if own and "instagram" in own["platforms"] and not str(state["done"].get(f"{src}:instagram", "")).isdigit():
                    print(f"{it['id']}: waits for its post"); continue
            if plat == "facebook-story" and not str(state["done"].get(f"{it['id']}:facebook", ""))[:1].isdigit(): continue   # after its post
            if plat in SECRET:
                if not ch.ready(plat): problems += 1; continue   # check failed: retry next run
                errs = [e for e in checks(it, state, month_root) if e.startswith(("file missing", "never-repeat"))]
                errs += channels.check_fields(it, plat)
            else:
                errs = checks(it, state, month_root)
            if errs:
                state["done"][key] = "held"; log(item=it["id"], platform=plat, result="held", why=errs); problems += 1; lost += 1; continue
            if DRY:
                log(item=it["id"], platform=plat, result="would post", files=it["files"]); continue
            try:
                if plat == "instagram":
                    used, total = ig_quota(tok, ig)
                    if used >= total - 2: raise RuntimeError(f"Instagram daily limit nearly reached ({used}/{total})")
                    pid = ig_post(it, tok, ig)
                elif plat == "instagram-story": pid = ig_post(it, tok, ig, story=True)
                elif plat == "facebook-story": pid = fb_story(it, tok, page)
                elif plat == "facebook": pid = fb_post(it, tok, page)
                elif plat == "threads":
                    pid = th_post(it, os.environ["THREADS_TOKEN"], th)
                elif plat == "telegram":
                    pid = channels.tg_post(it, ch["telegram"], ch["tg_chat"])
                elif plat == "pinterest":
                    link = it.get("pin_link")
                    ig_id = state["done"].get(f"{it['id']}:instagram")
                    if not link and ig_id and ig_id.isdigit(): link = channels.ig_permalink(G, tok, ig_id)
                    pid = channels.pin_post(it, ch["pinterest"], state, url, link or channels.IG_PROFILE, pin_boards_def())
                state["done"][key] = pid
                if plat == "instagram": state["keys"][it["content_key"]] = it["id"]
                log(item=it["id"], platform=plat, result="posted", post_id=pid)
            except Exception as e:  # leave it undone so the next run retries inside the window
                state.setdefault("tried", {})[key] = now.isoformat()
                log(item=it["id"], platform=plat, result="error", why=str(e)[:500]); problems += 1
            save_state(state)
    try:   # Instagram Trial Reels: extra posts, off switch in trials.json; can never stop or mark a normal post
        import trials
        trials.run(sched["items"], state, now, sys.modules[__name__], tok, ig, month_root)
        save_state(state)
    except Exception as e: print(f"trials skipped: {str(e)[:300]}")
    if os.environ.get("TELEGRAM_BOT_TOKEN") and not DRY and ch.ready("telegram"):
        try:   # new public YouTube surahs + verse Shorts -> Telegram link posts
            import yt_telegram
            yt_telegram.run(ch["telegram"], ch["tg_chat"], state, log)
        except Exception as e:   # at most one log line an hour (e.g. the feed is down)
            last = state.get("yt_error_at")
            if not last or (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds() > 3600:
                state["yt_error_at"] = datetime.now(timezone.utc).isoformat()
                log(item="youtube", platform="telegram", result="error", why=str(e)[:300])
    send_alerts(state)
    save_state(state)
    if lost: sys.exit(1)   # red only when a post never went out (retried errors stay green; Telegram alerts still report them)

if __name__ == "__main__":
    main()

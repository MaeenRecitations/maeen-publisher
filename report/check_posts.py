#!/usr/bin/env python3
"""Read-only checks of what is really online. Changes, posts and deletes nothing.
  check_posts.py films            which posts naming the two films are still up (Instagram, Facebook, Threads, Telegram)
  check_posts.py music BEFORE     report/tonecheck.py over the sound of every Instagram video posted before BEFORE (ISO date)"""
import os, re, sys, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
V = "https://graph.facebook.com/v26.0"; T = "https://graph.threads.net/v1.0"
TOK, TH = os.environ["META_PAGE_TOKEN"], os.environ.get("THREADS_TOKEN")
KEYS = ("Manufactured Self", "الذات المصن", "To Hold On", "تتمسّك", "Salamander", "8_xjiYGBuJ8", "QbVjBYwBW6c")
hit = lambda t: any(k in (t or "") for k in KEYS)
def get(u, tok, **p):
    r = requests.get(u, params={**p, "access_token": tok}, timeout=60); j = r.json()
    if r.status_code >= 400 or "error" in j: raise RuntimeError(str(j.get("error", {}).get("message", j))[:140])
    return j
def pages(u, tok, **p):
    out, j = [], get(u, tok, limit=100, **p)
    while True:
        out += j.get("data", []); n = j.get("paging", {}).get("next")
        if not n: return out
        r = requests.get(n, timeout=60); j = r.json()
        if "error" in j: raise RuntimeError(str(j["error"].get("message"))[:140])
me = get(f"{V}/me", TOK, fields="id,instagram_business_account"); PAGE, IG = me["id"], me["instagram_business_account"]["id"]
def grid():   # every feed post, with "shared to the profile grid", and the Stories that are up
    for x in pages(f"{V}/{IG}/media", TOK, fields="id,timestamp,media_product_type,is_shared_to_feed,permalink"): print("GRID", x["id"], x["timestamp"], x.get("media_product_type"), x.get("is_shared_to_feed"), x.get("permalink"))
    for x in pages(f"{V}/{IG}/stories", TOK, fields="id,timestamp"): print("STORY", x["id"], x["timestamp"])
    for x in pages(f"{V}/{PAGE}/published_posts", TOK, fields="id,created_time,is_published,is_hidden,permalink_url"): print("FB", x["id"], x["created_time"], x.get("is_published"), x.get("is_hidden"), x.get("permalink_url"))
    for x in get(f"{T}/me/threads", TH, fields="id,timestamp,permalink", limit=25).get("data", []): print("THREADS", x["id"], x["timestamp"], x.get("permalink"))
def films():
    def show(app, rows, text):
        up = [x for x in rows if hit(text(x))]
        print(f"FILMS {app}: read {len(rows)} posts, {len(up)} name a film")
        for x in up: print("   UP", app, x["id"], x.get("timestamp") or x.get("created_time"), x.get("permalink") or x.get("permalink_url"), text(x)[:50].replace("\n", " "))
    def attempt(app, f, text):
        try: show(app, f(), text)
        except Exception as e: print(f"FILMS {app}: could not read: {e}")
    attempt("instagram", lambda: pages(f"{V}/{IG}/media", TOK, fields="id,caption,timestamp,permalink"), lambda x: x.get("caption") or "")
    attempt("instagram-stories", lambda: pages(f"{V}/{IG}/stories", TOK, fields="id,caption,timestamp,permalink"), lambda x: x.get("caption") or "")
    attempt("facebook-posts", lambda: pages(f"{V}/{PAGE}/published_posts", TOK, fields="id,message,created_time,permalink_url"), lambda x: x.get("message") or "")
    attempt("facebook-reels", lambda: pages(f"{V}/{PAGE}/video_reels", TOK, fields="id,description,created_time,permalink_url"), lambda x: x.get("description") or "")
    attempt("facebook-videos", lambda: pages(f"{V}/{PAGE}/videos", TOK, fields="id,description,created_time,permalink_url"), lambda x: x.get("description") or "")
    attempt("threads", lambda: pages(f"{T}/me/threads", TH, fields="id,text,timestamp,permalink"), lambda x: x.get("text") or "")
    attempt("threads-replies", lambda: pages(f"{T}/me/replies", TH, fields="id,text,timestamp,permalink"), lambda x: x.get("text") or "")
    for app, u, tok, ids in (("instagram", V, TOK, ("18356364598266716", "18504831853105508", "17925482211527273")),
                             ("facebook", V, TOK, ("2506731773398749", "1939608097397304", "1685562286696311")),
                             ("threads", T, TH, ("18120590390013516", "18135738217690991", "18144874051623599"))):
        for i in ids:
            try: get(f"{u}/{i}", tok, fields="id"); print("BY ID", app, i, "STILL ANSWERS")
            except Exception as e: print("BY ID", app, i, "gone or unreadable:", e)
    for n in (276, 289, 487, 485):   # 485 = a post known to be up, as the comparison
        h = requests.get(f"https://t.me/MaeenRecitations/{n}?embed=1&mode=tme", timeout=30).text
        print("TELEGRAM", n, "UP" if "tgme_widget_message_text" in h or "tgme_widget_message_video" in h else "GONE" if "not found" in h.lower() else "unclear")
def music(before):
    import tonecheck as tc
    from concurrent.futures import ThreadPoolExecutor
    fb = [{"timestamp": x["created_time"], "permalink": "https://www.facebook.com" + x["permalink_url"], "media_url": x.get("source"), "caption": x.get("description"), "media_type": "VIDEO"}
          for x in pages(f"{V}/{PAGE}/videos", TOK, fields="id,description,created_time,permalink_url,source")] if FB else None
    rows = [x for x in (fb if FB else pages(f"{V}/{IG}/media", TOK, fields="id,caption,timestamp,permalink,media_type,media_url")) if x["media_type"] == "VIDEO" and x["timestamp"] < before]
    print("MUSIC videos:", len(rows), "without a file link:", [x["permalink"] for x in rows if not x.get("media_url")])
    def one(x):
        if not x.get("media_url"): return x, None
        return x, tc.an(x["media_url"])[1]
    with ThreadPoolExecutor(4) as ex:
        for x, r in ex.map(one, sorted(rows, key=lambda x: x["timestamp"])):
            cap = re.sub(r"\s+", " ", x.get("caption") or "")[:60]
            if r is None or r == "silent": print("MUSIC | NO SOUND" if r else "MUSIC | NO AUDIO", x["timestamp"][:16], x["permalink"], cap, sep=" | ", flush=True); continue
            tag = "TONES" if r[0] >= 2 and r[2] >= .15 else ("LOOK" if r[0] else "none")
            print("MUSIC", tag, r[0], r[2], r[3], " ".join(r[1]), x["timestamp"][:16], x["permalink"], cap, sep=" | ", flush=True)
FB = sys.argv[1] == "music-facebook"
grid() if sys.argv[1] == "grid" else films() if sys.argv[1] == "films" else music(sys.argv[2])

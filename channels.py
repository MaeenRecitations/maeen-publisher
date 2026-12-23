"""Telegram channel + Pinterest posting for the Ma'een publisher (used by publish.py).

Both platforms post ONLY text that is stored in the schedule item, so the quality gate sees
exactly what goes out. add_channels.py writes those fields; nothing is invented at post time.

Item fields used
  Telegram : caption_tg (<= 1024, required), caption_tg_more (optional follow-up text, <= 4096,
             used when the full text does not fit a caption: religious text is never cut),
             youtube_url (kind "youtube": link post with a large preview, e.g. full surah videos)
  Pinterest: pin_board, pin_title (<= 100), pin_description (<= 800), pin_alt (<= 500),
             pin_link (optional; default = the item's Instagram post, else the IG profile)

Settings (GitHub secrets / env)
  TELEGRAM_BOT_TOKEN     secret, from @BotFather
  TELEGRAM_CHAT_ID       the channel, default @MaeenRecitations
  PINTEREST_ACCESS_TOKEN secret, 30-day token, renewed weekly by refresh-pinterest-token.yml
  PINTEREST_API          default https://api.pinterest.com/v5 (sandbox: https://api-sandbox.pinterest.com/v5)
  EXPECT_PINTEREST       Pinterest username the token must belong to, default maeenrecitations
"""
import json, mimetypes, os, re, time
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
MEDIA = os.path.abspath(os.environ.get("MONTH_ROOT") or os.path.join(HERE, "media"))   # the poster clones maeen-media to MONTH_ROOT
IG_PROFILE = "https://www.instagram.com/maeenrecitations/"

TG_CAP, TG_TEXT = 1024, 4096
PIN_TITLE, PIN_DESC, PIN_ALT = 100, 800, 500


def tg_len(s):
    """Telegram counts UTF-16 code units (an emoji can count 2)."""
    return len((s or "").encode("utf-16-le")) // 2


# ---------------------------------------------------------------- checks
def check_fields(it, plat):
    """Problems that stop a post (same idea as publish.checks)."""
    errs = []
    if plat == "telegram":
        if it.get("tg_hold"): errs.append(it["tg_hold"])   # its lighter copy failed the check (tools/tgcopy.py)
        if not it.get("caption_tg") and it["kind"] != "youtube":
            errs.append("no caption_tg (run add_channels.py, then gate)")
        if tg_len(it.get("caption_tg")) > (TG_TEXT if it["kind"] == "youtube" else TG_CAP):
            errs.append(f"caption_tg too long ({tg_len(it.get('caption_tg'))})")
        if tg_len(it.get("caption_tg_more")) > TG_TEXT:
            errs.append("caption_tg_more over 4096")
        if it["kind"] == "youtube" and not it.get("youtube_url"):
            errs.append("youtube item without youtube_url")
    if plat == "pinterest":
        for k, n in (("pin_title", PIN_TITLE), ("pin_description", PIN_DESC), ("pin_alt", PIN_ALT)):
            if not it.get(k): errs.append(f"no {k} (run add_channels.py, then gate)")
            elif len(it[k]) > n: errs.append(f"{k} over {n} characters")
        if not it.get("pin_board"): errs.append("no pin_board")
        if it["kind"] == "carousel" and not 2 <= len(it["files"]) <= 5:
            errs.append(f"carousel has {len(it['files'])} slides; Pinterest takes 2-5")
    return errs


# ---------------------------------------------------------------- Telegram
TG = "https://api.telegram.org/bot{tok}/{m}"


def tg_call(tok, method, data=None, files=None):
    for attempt in range(4):
        try:
            r = requests.post(TG.format(tok=tok, m=method), data=data, files=files, timeout=300)
        except requests.exceptions.ConnectionError:   # Telegram sometimes resets the connection
            if attempt == 3: raise RuntimeError(f"Telegram {method}: connection reset 4 times")
            for f in (files or {}).values():
                if hasattr(f[1], "seek"): f[1].seek(0)
            time.sleep(5 * (attempt + 1)); continue
        j = r.json() if r.content else {}
        if r.status_code == 429:   # flood control: Telegram says how long to wait
            time.sleep(int((j.get("parameters") or {}).get("retry_after", 30)) + 1); continue
        if r.status_code >= 500: time.sleep(10 * (attempt + 1)); continue
        break
    if not j.get("ok"):
        # never print the URL: it contains the bot token
        raise RuntimeError(f"Telegram {method} -> {r.status_code} {j.get('description', j)}")
    return j["result"]


def tg_chat():
    return os.environ.get("TELEGRAM_CHAT_ID") or "@MaeenRecitations"


def tg_account(tok, expect):
    """Stop unless the bot can post in the Ma'een channel."""
    me = tg_call(tok, "getMe")
    chat = tg_call(tok, "getChat", {"chat_id": tg_chat()})
    if chat.get("type") != "channel":
        raise SystemExit(f"STOP: Telegram chat {tg_chat()} is a {chat.get('type')}, not a channel")
    if (chat.get("username") or "").lower() != expect.lower():
        raise SystemExit(f"STOP: Telegram channel is @{chat.get('username')}, not @{expect}")
    m = tg_call(tok, "getChatMember", {"chat_id": chat["id"], "user_id": me["id"]})
    if m.get("status") != "administrator" or not m.get("can_post_messages"):
        raise SystemExit("STOP: the bot is not an admin with 'Post messages' in the channel")
    return chat["id"], me["username"]


def _open(f):
    p = os.path.join(MEDIA, f)
    return open(p, "rb"), mimetypes.guess_type(p)[0] or "application/octet-stream"


def tg_post(it, tok, chat):
    """Posts the item; returns the message id(s). Files are uploaded from the repo (up to 50 MB)."""
    cap = it.get("caption_tg", "")
    base = {"chat_id": chat, **({"disable_notification": "true"} if it.get("tg_silent") else {})}
    kind = it["kind"]
    if kind == "youtube":
        lp = {"url": it["youtube_url"], "prefer_large_media": True, "show_above_text": True}
        r = tg_call(tok, "sendMessage", {**base, "text": cap or it["youtube_url"],
                                          "link_preview_options": json.dumps(lp)})
        ids = [r["message_id"]]
    elif kind == "reel":
        lite = "tg/" + it["files"][0]   # lighter copy for Reels over Telegram's 50 MB (tools/tgcopy.py)
        fh, mt = _open(lite if os.path.isfile(os.path.join(MEDIA, lite)) else it["files"][0])
        with fh:
            r = tg_call(tok, "sendVideo", {**base, "caption": cap, "supports_streaming": "true",
                                           "width": str(it.get("w", 1080)), "height": str(it.get("h", 1920))},
                        files={"video": (os.path.basename(it["files"][0]), fh, mt)})
        ids = [r["message_id"]]
    elif kind == "image" or len(it["files"]) == 1:
        fh, mt = _open(it["files"][0])
        with fh:
            r = tg_call(tok, "sendPhoto", {**base, "caption": cap},
                        files={"photo": (os.path.basename(it["files"][0]), fh, mt)})
        ids = [r["message_id"]]
    else:   # carousel -> album; the caption sits on the first slide; 10 per album
        ids = []
        for start in range(0, len(it["files"]), 10):
            chunk = it["files"][start:start + 10]
            if len(chunk) == 1: chunk = it["files"][start - 1:start + 1]   # never a 1-photo album
            media, files, handles = [], {}, []
            for i, f in enumerate(chunk):
                fh, mt = _open(f); handles.append(fh)
                name = f"p{i}"
                files[name] = (os.path.basename(f), fh, mt)
                m = {"type": "photo", "media": f"attach://{name}"}
                if start == 0 and i == 0 and cap: m["caption"] = cap
                media.append(m)
            try:
                r = tg_call(tok, "sendMediaGroup", {**base, "media": json.dumps(media, ensure_ascii=False)}, files)
            finally:
                for h in handles: h.close()
            ids += [m["message_id"] for m in r]
    if it.get("caption_tg_more"):   # the rest of a long text, as a reply under the post
        r = tg_call(tok, "sendMessage", {**base, "text": it["caption_tg_more"],
                                          "reply_parameters": json.dumps({"message_id": ids[0]}),
                                          "link_preview_options": json.dumps({"is_disabled": True})})
        ids.append(r["message_id"])
    return ",".join(map(str, ids))


# ---------------------------------------------------------------- Pinterest
def pin_api():
    return (os.environ.get("PINTEREST_API") or "https://api.pinterest.com/v5").rstrip("/")


def pin_call(tok, method, path, **kw):
    for attempt in range(3):
        r = requests.request(method, pin_api() + path, headers={"Authorization": f"Bearer {tok}"},
                             timeout=120, **kw)
        if r.status_code == 429: time.sleep(60); continue
        if r.status_code >= 500: time.sleep(10 * (attempt + 1)); continue
        break
    j = r.json() if r.content else {}
    if r.status_code >= 400:
        raise RuntimeError(f"Pinterest {method} {path} -> {r.status_code} {j.get('message', j)}")
    return j


def pin_account(tok, expect):
    a = pin_call(tok, "GET", "/user_account")
    if (a.get("username") or "").lower() != expect.lower():
        raise SystemExit(f"STOP: Pinterest token belongs to '{a.get('username')}', not {expect}")
    if a.get("account_type") != "BUSINESS":
        raise SystemExit("STOP: the Pinterest account is not a Business account")
    return a


def pin_boards(tok, state):
    """Board name -> id, cached in state; boards are found or made on first use."""
    cache = state.setdefault("pin_boards", {})
    if cache: return cache
    bookmark = None
    while True:
        q = {"page_size": 250, **({"bookmark": bookmark} if bookmark else {})}
        j = pin_call(tok, "GET", "/boards", params=q)
        for b in j.get("items", []): cache[b["name"]] = b["id"]
        bookmark = j.get("bookmark")
        if not bookmark: break
    return cache


def pin_board_id(tok, state, name, boards_def):
    cache = pin_boards(tok, state)
    if name not in cache:
        desc = (boards_def.get(name) or {}).get("description", "")
        b = pin_call(tok, "POST", "/boards", json={"name": name, "description": desc[:500], "privacy": "PUBLIC"})
        cache[name] = b["id"]
    return cache[name]


def pin_video(tok, path):
    reg = pin_call(tok, "POST", "/media", json={"media_type": "video"})
    with open(os.path.join(MEDIA, path), "rb") as fh:
        up = requests.post(reg["upload_url"], data=reg["upload_parameters"],
                           files={"file": (os.path.basename(path), fh, "video/mp4")}, timeout=600)
    if up.status_code >= 300: raise RuntimeError(f"Pinterest video upload {up.status_code} {up.text[:200]}")
    for _ in range(60):   # up to ~10 minutes
        s = pin_call(tok, "GET", f"/media/{reg['media_id']}")
        if s.get("status") == "succeeded": return reg["media_id"]
        if s.get("status") == "failed": raise RuntimeError(f"Pinterest video processing failed: {s}")
        time.sleep(10)
    raise RuntimeError("Pinterest video processing timed out")


def pin_post(it, tok, state, url, link, boards_def):
    if it["kind"] == "reel":
        src = {"source_type": "video_id", "media_id": pin_video(tok, it["files"][0])}
        if it.get("pin_cover"): src["cover_image_url"] = url(it["pin_cover"])
        else: src["cover_image_key_frame_time"] = it.get("pin_cover_time", 3)
    elif it["kind"] == "carousel":
        src = {"source_type": "multiple_image_urls",
               "items": [{"url": url(f), "title": it["pin_title"][:100], "description": "",
                          "link": link} for f in it["files"]]}
    else:   # image, or a youtube item with a thumbnail in files[0]
        src = {"source_type": "image_url", "url": url(it["files"][0])}
    body = {"board_id": pin_board_id(tok, state, it["pin_board"], boards_def), "media_source": src,
            "title": it["pin_title"], "description": it["pin_description"], "alt_text": it["pin_alt"],
            "link": link}
    return pin_call(tok, "POST", "/pins", json=body)["id"]


def ig_permalink(G, meta_tok, media_id):
    """Instagram post link for the 'link' of a Pin (falls back to the profile)."""
    try:
        r = requests.get(f"{G}/{media_id}", params={"fields": "permalink", "access_token": meta_tok}, timeout=60)
        return r.json().get("permalink") or IG_PROFILE
    except Exception:
        return IG_PROFILE

"""Instagram Trial Reels (his words 23 Dec 2026: 5 Reels a day also go out early as trials, normal schedule unchanged;
24 Dec: "The reels of 2 weeks ahead will post as trail reels", until 7 Feb, decided again at the 2-3 Jan study).

A trial is an extra Instagram Reel that only non-followers see. It goes out days_ahead days before the normal
Reel, at the same clock time + minutes_after_slot; so the schedule must be loaded more than days_ahead days ahead. Settings: trials.json ("on": false stops trials at once; the poster re-reads it every minute).
Picked per day: A Moment with an Ayah (his words 23 Dec), the duaa Reels at 9 AM, 4 PM and 8:30 PM (best mean reach
13-21 Dec) and the 6:30 PM for-you Reel. The 10:30 PM for-you Reel fills a free place; otherwise it has no trial, as the comparison.
Kept apart from normal posting: records only in state["trials"], never in state["done"] or state["keys"]; one trial per run,
after the normal items; any error is caught here. MANUAL graduation = Instagram never shows it to followers by itself.
Compare for the January study: state["trials"][id].media_id (trial) against state["done"]["<id>:instagram"] (normal)."""
import json, os
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
LATE = timedelta(hours=6)       # a trial later than this is dropped
HAND = "December (hand-scheduled on Instagram)"   # the normal Instagram post is scheduled in the app, so it is not in platforms

def kind_of(it):
    if it.get("kind") != "reel" or it.get("gate") == "hold" or it.get("ai_label") or it.get("trial_at") or it["id"].endswith("-fb"): return None
    if "instagram" not in it.get("platforms", []) and it.get("slot") != HAND: return None
    if it["id"].startswith("moment-ayah-"): return 0
    if it["when"][11:16] in ("09:00", "09:01", "16:00", "16:01", "20:30"): return 1
    if it.get("slot", "").startswith("For you"): return 3 if it["when"][11:16] == "22:30" else 2
    return None

def plan(items, cfg):
    """[(time, item)] of every trial in the configured days."""
    days, out = {}, []
    for it in items:
        k = kind_of(it)
        if k is None or it["id"] in cfg.get("skip", []): continue
        t = datetime.fromisoformat(it["when"]) - timedelta(days=cfg["days_ahead"])
        if cfg["first_day"] <= t.date().isoformat() <= cfg["last_day"]: days.setdefault(t.date(), []).append((k, t, it))
    for d in days.values():
        d.sort(key=lambda x: (x[0], x[1]))
        out += [(t + timedelta(minutes=cfg["minutes_after_slot"]), it) for _, t, it in d[:cfg["per_day"]]]
    # one-off: an item with its own "trial_at" time (Abdullatif, 2 Jan 2027: the English ad as a trial first, everywhere a week later)
    out += [(datetime.fromisoformat(it["trial_at"]), it) for it in items if it.get("trial_at") and it.get("kind") == "reel" and it.get("gate") != "hold"]
    return sorted(out, key=lambda x: x[0])

def run(items, state, now, P, tok, ig, month_root):
    """P = the publish module (call, checks, ig_wait, ig_quota, url, log, G, DRY)."""
    cfg = json.load(open(os.path.join(HERE, "trials.json"), encoding="utf-8"))
    if not cfg.get("on"): return
    done = state.setdefault("trials", {})
    for it in items:   # a trial can take some minutes: never start one just before a normal post
        if it.get("platforms") and timedelta(0) <= datetime.fromisoformat(it["when"]) - now < timedelta(minutes=8): return
    for at, it in plan(items, cfg):
        r = done.get(it["id"], {})
        if now < at or r.get("result"): continue
        if now > at + LATE or now >= datetime.fromisoformat(it["when"]):
            done[it["id"]] = {**r, "result": "late"}; P.log(item=it["id"], platform="instagram-trial", result="trial-late"); continue
        if r.get("tried") and (now - datetime.fromisoformat(r["tried"])).total_seconds() < 900: continue
        errs = P.checks(it, state, month_root)
        if errs:
            done[it["id"]] = {"result": "held", "why": errs}; P.log(item=it["id"], platform="instagram-trial", result="trial-held", why=errs); continue
        if P.DRY: P.log(item=it["id"], platform="instagram-trial", result="would post trial", files=it["files"]); return
        r = dict(r, tried=now.isoformat(), n=r.get("n", 0) + 1, normal_when=it["when"], slot=it["slot"], file=it["files"][0]); done[it["id"]] = r
        publishing = False
        try:
            used, total = P.ig_quota(tok, ig)
            if used >= total - 25: raise RuntimeError(f"daily limit kept free for normal posts ({used}/{total})")
            cid = P.call("POST", f"{P.G}/{ig}/media", media_type="REELS", video_url=P.url(it["files"][0]), caption=it["caption"],
                         trial_params=json.dumps({"graduation_strategy": "MANUAL"}), access_token=tok,
                         **({"is_ai_generated": "true"} if it.get("ai_label") else {}), **({"thumb_offset": it["cover_ms"]} if it.get("cover_ms") else {}))["id"]
            P.ig_wait(cid, tok, "trial reel")
            publishing = True
            r["media_id"] = P.call("POST", f"{P.G}/{ig}/media_publish", creation_id=cid, access_token=tok)["id"]
            r.update(result="posted", at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            P.log(item=it["id"], platform="instagram-trial", result="trial-posted", post_id=r["media_id"])
        except Exception as e:
            r["why"] = str(e)[:400]
            if publishing or r["n"] >= 2: r["result"] = "failed"   # it may be out already, or it failed twice: do not repeat
            P.log(item=it["id"], platform="instagram-trial", result="trial-error", why=r["why"])
        return

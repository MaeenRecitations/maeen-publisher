# Ma'een publisher

Posts Ma'een's daily content to Instagram (@maeenrecitations) and the Facebook Page "Maeen Recitations" through Meta's official API. Threads will be added later.

## Where things stand (3 Dec 2026)

- Meta app: **Ma'een Poster** (id 1683780863735140). It's live and has only the Instagram and Page use cases. Never add ads or oEmbed use cases, because they block publishing. The old app "Ma'een Publisher" is archived.
- Key: the GitHub secret `META_PAGE_TOKEN` holds a never-expiring Page token made with Ma'een Poster. Changing the Facebook password can cancel it. If that happens, make a new one (Graph API Explorer > extend token > `me/accounts`) and overwrite the secret.
- Checks done 3 Dec: the status check passed, the welcome Story was posted, and the quiet test passed.
- Instagram's auto-share to Facebook is off (3 Dec). Business Suite won't delete the hand-scheduled Instagram posts, so until 29 Dec they keep their slots, and the publisher posts their Facebook copy and story (media/fb-dec, ids dec-*/fbdec-*). Month 2 fills the other slots.
- Every Friday: salawat carousel 11 AM + Reel 1:30 PM (media/friday).
- Automatic posting (month 2, 180 items, 6 a day: 4 Reels + 2 carousels) starts **Sat 5 Dec at 9 AM Bahrain time** and runs to Sun 3 Jan. Every post ends with the fixed Ruqaa end card.
- Month 3 starts Mon 4 Jan with the 75 rebuilt December posts (/mnt/project-files/instagram/month-3-start/), and the rest is due by mid-January.
- Reels use the v2 sound library and the end card (made with mkreel5). Sound 07 "layl night" was removed and must never be used.
- Threads is paused. It will be added about a week after posting works and needs `THREADS_TOKEN`, `THREADS_APP_SECRET` and `GH_PAT`. Until then, `publish.py` skips Threads quietly.
- Next: month 3 (Ramadan), ready before 28 Jan.

## Files

- `schedule.json`: every post with its time (Bahrain time), files and captions. Built from a month folder by `build_schedule.py`.
- `publish.py`: runs every minute inside a long-running `.github/workflows/publish.yml` job. Each run stays up about 5 h 40 min and then starts the next one, because GitHub's own timer can be hours late (a 30-minute timer is only a backup). It posts what is due, checks each post first and records the results in `state/`.
- `media/`: the images and Reels, served to Meta through GitHub Pages at https://maeenrecitations.github.io/maeen-publisher/media
- `test/welcome.json`: the welcome post used by the test modes.

## Manual run modes (Actions > Ma'een publisher > Run workflow)

- `normal`: post whatever is due.
- `status`: check the accounts and the Instagram daily quota.
- `test`: post the welcome Story on Instagram and a hidden photo on Facebook.
- `quiettest`: make the same permission calls with nothing public.
- `igcheck`: have Instagram process the Reels listed in `files` (paths separated by |) without publishing them.

Error 2207076 from Instagram usually means it couldn't fetch the file yet, for example because GitHub Pages hadn't finished deploying. Wait for the deploy, then retry.

Weekly prune (Sundays): `python3 publish.py schedule.json --prune` removes media files that no future item uses and whose posts are finished, to keep the GitHub Pages site under 1 GB. Copies stay in the content bank (/mnt/project-files/instagram/).

Only `META_PAGE_TOKEN` is needed now. The Page and Instagram ids are looked up automatically.

## Telegram channel and Pinterest (added 9 Dec 2026, off until their keys are saved)

Code: `channels.py` (posting), `add_channels.py` (writes the Telegram caption and the Pinterest title,
description, alt text and board into each schedule item, so the quality gate reviews the exact words),
`add_youtube_post.py` (full-surah YouTube link posts), `pinterest_boards.json` (10 boards),
`pinterest_token.py` + `.github/workflows/pinterest.yml` + `pinterest-connect.html` (Pinterest keys).

- Each platform is OFF until its secret exists: items due before that are marked `telegram-off` /
  `pinterest-off` and never back-filled. A failed Telegram or Pinterest check never stops Instagram/Facebook.
- Telegram: secret `TELEGRAM_BOT_TOKEN`; channel `@MaeenRecitations` (set in publish.yml). Every run checks
  that the chat is that channel and the bot is an admin allowed to post. Reels go as streamable videos,
  carousels as albums (up to 10 per album), images as photos, all uploaded from the repo (bot limit 50 MB).
  Captions max 1024; text is never cut: whole paragraphs that don't fit go in `caption_tg_more`, a reply
  under the post. Posts between midnight and 7 AM Bahrain are silent (`tg_silent`).
  Test: Actions > Ma'een publisher > Run workflow > `tgtest` posts the welcome photo as the channel's first post.
- Pinterest: secrets `PINTEREST_APP_ID`, `PINTEREST_APP_SECRET`, `GH_PAT`; then the connect page
  https://maeenrecitations.github.io/maeen-publisher/pinterest-connect.html gives a one-time code, and
  Actions > Connect Pinterest > `connect` saves `PINTEREST_ACCESS_TOKEN` + `PINTEREST_REFRESH_TOKEN`.
  The key is renewed every Monday. Reels go as video Pins, carousels (2-5 slides) as carousel Pins,
  each linking to its Instagram post. Trial access only makes private sandbox Pins: posting needs
  Standard access (`sandboxtest` mode makes the demo board + Pin for the review video).
- To switch a range on: `python3 add_channels.py schedule.json --from YYYY-MM-DD --write`, gate the
  new fields (`--report gate.md`), then commit.

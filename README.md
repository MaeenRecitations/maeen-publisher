# Ma'een publisher

Posts Ma'een's daily content to Instagram (@maeenrecitations) and the Facebook Page "Maeen Recitations" through Meta's official API. Threads will be added later.

## Where things stand (3 Dec 2026)

- Meta app: **Ma'een Poster** (id 1683780863735140). It's live and has only the Instagram and Page use cases. Never add ads or oEmbed use cases, because they block publishing. The old app "Ma'een Publisher" is archived.
- Key: the GitHub secret `META_PAGE_TOKEN` holds a never-expiring Page token made with Ma'een Poster. Changing the Facebook password can cancel it. If that happens, make a new one (Graph API Explorer > extend token > `me/accounts`) and overwrite the secret.
- Checks done 3 Dec: the status check passed, the welcome Story was posted, and the quiet test passed.
- December (month 1) is scheduled by hand in Meta through 29 Dec. Instagram auto-shares to Facebook until 29 Dec, and that is switched off on 29 Dec (reminder set).
- Automatic posting (month 2, 180 items, 6 a day) starts **30 Dec at 9 AM Bahrain time** and runs to 28 Jan.
- Reels use the v2 sound library and the end card (made with mkreel5). Sound 07 "layl night" was removed and must never be used.
- Threads is paused. It will be added about a week after posting works and needs `THREADS_TOKEN`, `THREADS_APP_SECRET` and `GH_PAT`. Until then, `publish.py` skips Threads quietly.
- Next: month 3 (Ramadan), ready before 28 Jan.

## Files

- `schedule.json`: every post with its time (Bahrain time), files and captions. Built from a month folder by `build_schedule.py`.
- `publish.py`: runs every 10 minutes from `.github/workflows/publish.yml`. It posts what is due, checks each post first and records the results in `state/`.
- `media/`: the images and Reels, served to Meta through GitHub Pages at https://maeenrecitations.github.io/maeen-publisher/media
- `test/welcome.json`: the welcome post used by the test modes.

## Manual run modes (Actions > Ma'een publisher > Run workflow)

- `normal`: post whatever is due.
- `status`: check the accounts and the Instagram daily quota.
- `test`: post the welcome Story on Instagram and a hidden photo on Facebook.
- `quiettest`: make the same permission calls with nothing public.

Only `META_PAGE_TOKEN` is needed now. The Page and Instagram ids are looked up automatically.

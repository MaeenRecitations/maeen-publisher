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

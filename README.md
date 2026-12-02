# Ma'een publisher

Posts Ma'een's daily content to Instagram, the Facebook Page and Threads through Meta's official API.

- `schedule.json`: every post with its time (Bahrain time), files and captions. Built by `build_schedule.py` from a month folder.
- `publish.py`: runs every 10 minutes from `.github/workflows/publish.yml`, posts what is due, checks each post first, and records results in `state/`.
- `media/`: the images and Reels, served to Meta through GitHub Pages.

Secrets (Settings > Secrets and variables > Actions): META_PAGE_TOKEN, FB_PAGE_ID, IG_USER_ID, THREADS_TOKEN, THREADS_USER_ID.
Media address: https://maeenrecitations.github.io/maeen-publisher/media (built in; a MEDIA_BASE_URL variable can override it).

Posting stays off until those secrets exist; a run without them stops before posting anything.

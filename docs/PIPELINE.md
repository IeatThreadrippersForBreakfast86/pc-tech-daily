# Pipeline details

This page explains how the daily automation works, how duplicate uploads and repeated topics are prevented, how photos are chosen, and what to do when something fails.

## Schedule and time zone

The workflow runs on two cron lines:

```yaml
- cron: "0 8 * * *"   # 4:00 AM EDT (daylight saving time, March to November)
- cron: "0 9 * * *"   # 4:00 AM EST (standard time, November to March)
```

`run.py` checks the real Eastern time with the `America/New_York` zone:

- A run that starts **before 4:00 AM ET** stops at once (`The daily upload opens at 04:00`).
  So in winter the 08:00 UTC run (3:00 AM EST) does nothing, and the 09:00 UTC run uploads at 4:00 AM EST.
- In summer the 08:00 UTC run is 4:00 AM EDT and uploads; the 09:00 UTC run sees that the video is already uploaded and stops.
- GitHub can start scheduled jobs a few minutes late. The script accepts any start time at or after 4:00 AM ET.

## Duplicate protection

Three guards stop a second upload on the same day:

1. `state/state.json` -> `uploads["YYYY-MM-DD"]`: if today (Eastern date) already has a video ID, the run exits.
2. The workflow has `concurrency: daily-video`, so two runs never overlap.
3. Before uploading, the script searches the channel for a video with the exact same title. If one exists (for example because a state push failed), it records that video ID and does not upload again.

Topics never repeat: `state/state.json` keeps `topics_used`, and `run.py` picks the first topic file (by number) whose slug is not in that list. If every topic is used, the job fails with a clear message until you add new topic files.

Example `state/state.json`:

```json
{
  "topics_used": ["what-a-cpu-cache-does"],
  "uploads": {
    "2026-12-18": {
      "slug": "what-a-cpu-cache-does",
      "title": "What Does a CPU Cache Actually Do? | PC Tech Daily",
      "video_id": "AbCdEfGhIjK",
      "url": "https://www.youtube.com/watch?v=AbCdEfGhIjK",
      "privacy": "public",
      "thumbnail_set": true,
      "recorded_at": "2026-12-18T09:04:12Z",
      "duration_seconds": 252.4,
      "record_dir": "videos/2026-12-18-what-a-cpu-cache-does"
    }
  }
}
```

After each upload the workflow commits `state/state.json` and `videos/<date>-<slug>/` (description, credits, script, metadata) back to the repo. The video and thumbnail are attached to the workflow run as the artifact `daily-video-<run id>` (kept 30 days) and are of course on YouTube.

`videos/` is the permanent record in the repo: per video, `description.txt`, `credits.md` (attribution and source list), `script.md`, and `metadata.json`.

## What runs in the workflow

1. `actions/checkout` (full history so the state commit can be pushed)
2. Python 3.12 + `ffmpeg` + DejaVu fonts + `pip install -r requirements.txt`
3. `python run.py --publish` (credentials from the three secrets)
4. Upload artifact `output/**/{video.mp4,thumbnail.jpg,description.txt,credits.md,script.md,metadata.json}`
5. Commit `state/` and `videos/` back to `main`

Manual runs (`workflow_dispatch`) can set `dry_run`, `topic`, `ignore_time_gate` and `privacy`.

## Photos, licensing and credits

- All photos come from **Wikimedia Commons** through its public API (`pipeline/images.py`).
- Every picture is a real photograph or a real desktop screenshot. The pipeline never generates images, and it rejects files whose titles look like logos, drawings, diagrams, charts, maps or icons.
- Only free licenses are accepted: CC0, public domain, CC BY and CC BY-SA (and similar attribution licenses). Non-free and fair-use files are rejected.
- Each section has 2 to 3 search queries in its topic file. The script takes the best matching photo (by title/description match, landscape shape and size), checks that it really opens as an image, and skips photos already used in the video.
- If a query finds nothing usable, the next query is tried, then a generic fallback ("computer hardware", "motherboard").
- Every photo's **author, license and Commons page** are stored in `credits.md`, printed in the YouTube description, and shown as a small on-screen credit line on the photo itself.
- The thumbnail is built from one more real photo plus short title text. It is listed in the video's `metadata.json` and the workflow log.

No background music is used.

## Topics

See [TOPICS.md](TOPICS.md) for the list of 31 ready scripts and the rules for adding new ones.

## YouTube API notes

- **Quota:** the default YouTube Data API quota is 10,000 units per day. One upload costs 1,600 units, one thumbnail set 50, one channel search 100. One daily video uses under 2,000 units, so the default is enough.
- **Public uploads:** Google's current policy (since November 2026) lets unverified API projects upload `public` videos within the default quota. No compliance audit is needed for this use. Reference: <https://developers.google.com/youtube/v3/revision_history>.
- **Custom thumbnails** need a phone-verified channel (<https://www.youtube.com/verify>). If the channel is not verified, the upload still succeeds and the workflow logs `WARNING: custom thumbnail was not set`.
- **Privacy:** set by the manual run input `privacy`, the `YT_PRIVACY` repository variable, or `public` by default. The upload sets `categoryId` 28, `selfDeclaredMadeForKids: false`, tags, and the English language.
- **Re-uploading a day you already uploaded:** delete the date entry from `state/state.json` only after you delete the old video from YouTube Studio. Otherwise the title check finds the old video and skips the upload on purpose.

## Repository layout

```
run.py                    One-command entry point (build, publish, auth, list)
run_local.sh              Local wrapper (venv + deps + run.py), macOS/Linux
run_local.cmd             Local wrapper, Windows
requirements.txt          Python packages
pipeline/
  config.py               Paths, video size, voice, time zone, channel text
  topics.py               Load and validate topics, pick the next unused one
  images.py               Wikimedia Commons search, download, license check, credits
  tts.py                  edge-tts narration with retries and fallback voices
  graphics.py             Title/outro cards, caption overlays, thumbnail (Pillow)
  render.py               ffmpeg render: Ken Burns photo segments, audio, concat, mux
  metadata.py             Title, description, chapters, credits, tags
  upload.py               YouTube Data API upload, thumbnail, duplicate title check
  auth_helper.py          Desktop OAuth helper that prints a refresh token
  state.py                Read and write state/state.json
  build.py                Builds one video from one topic
topics/NNN-slug.json      31 ready daily scripts
state/state.json          topics_used + uploads (video IDs)
videos/YYYY-MM-DD-slug/   Per-video records: description, credits, script, metadata
docs/                     This file and TOPICS.md
.github/workflows/daily-video.yml   Daily schedule + manual run
output/                   Local build output (not committed)
```

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `Missing YouTube credentials: YT_CLIENT_ID, ...` | Add the three secrets (README step 4) or export them locally. |
| `invalid_grant` in the upload step | Refresh token expired (app was in Testing) or was revoked. Set OAuth publishing status to **In production**, run README step 3 again, update the secret. |
| `All topics in topics/ are already used` | Add new topic files (see [TOPICS.md](TOPICS.md)). |
| `WARNING: custom thumbnail was not set` | Verify the channel phone number at <https://www.youtube.com/verify>. |
| `text-to-speech failed after retries` | Network problem reaching the edge-tts service. Re-run the job. |
| Photo is generic ("computer hardware") | The section's queries found nothing usable. Test and replace them with shorter, more specific Commons phrases (see [TOPICS.md](TOPICS.md)). |
| Scheduled run did nothing at 8:00 UTC | Normal in winter: 08:00 UTC is 3:00 AM EST, before the 4:00 AM gate. The 09:00 UTC run does the upload. |
| Workflow cannot push state | The repo may have branch protection. Add `STATE_PUSH_TOKEN` (README step 4). Until then, the title check on YouTube still prevents a duplicate upload. |

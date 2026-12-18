# PC Tech Daily

A fully automated YouTube pipeline for a PC hardware and Linux channel.
Every day at **4:00 AM America/New_York** it makes one 3 to 5 minute video and uploads it to YouTube:

1. Picks the next unused topic script from `topics/`.
2. Finds one **real photo** per section on Wikimedia Commons (no AI images) and records the author and license.
3. Reads the script with a free neural text-to-speech voice (`edge-tts`).
4. Renders a 1280x720 MP4 with ffmpeg: title card, photos with slow Ken Burns zoom, heading and caption overlay, on-screen photo credit, outro card.
5. Builds a 1280x720 thumbnail from a real photo plus short title text.
6. Writes the YouTube title, description (chapters, photo credits, sources) and tags (category 28, Science & Technology).
7. Uploads the video and thumbnail with the YouTube Data API v3 (OAuth2 refresh token), then records the video ID and marks the topic as used in `state/state.json`.

All of it runs in GitHub Actions ([`.github/workflows/daily-video.yml`](.github/workflows/daily-video.yml)).
The same code runs locally with one command.

More docs:

- [docs/PIPELINE.md](docs/PIPELINE.md): schedule, duplicate protection, photo rules, YouTube API notes, repo layout, troubleshooting.
- [docs/TOPICS.md](docs/TOPICS.md): the 31 ready topics and how to add more.

---

## 1. Run it locally (one command)

You need Python 3.10 or newer (3.12 recommended) and internet access.
ffmpeg is installed automatically through the `imageio-ffmpeg` Python package, so you do not need to install it yourself.

- **Windows:** double-click `run_local.cmd` (or run `run_local.cmd` in a terminal).
- **macOS / Linux:**

  ```bash
  ./run_local.sh
  ```

The first run creates a `.venv` folder and installs the packages. Later runs are fast.
The command builds the **next unused topic** and does **not** upload anything.

Output folder: `output/<date>-<slug>/`

| File | What it is |
| --- | --- |
| `video.mp4` | The finished 1280x720 video (title card, photos, captions, voiceover, outro) |
| `thumbnail.jpg` | 1280x720 thumbnail |
| `description.txt` | YouTube description: chapters, photo credits, sources, tags |
| `credits.md` | Source list for every photo (title, author, license, Commons link) |
| `script.md` | Full narration script |
| `metadata.json` | Title, tags, timeline and photo data |

Other local commands (use `run_local.cmd` on Windows, `./run_local.sh` elsewhere):

```bash
./run_local.sh --topic 4          # build a specific topic (number or slug)
./run_local.sh --list-topics      # show all topics, which are used, and upload history
./run_local.sh --skip-upload      # same as the plain command: build only
./run_local.sh --publish          # build and upload to YouTube (needs the YT_* variables)
```

Uploading from your own computer needs the three YouTube variables in your environment (or in a `.env` file next to `run.py`):

```
YT_CLIENT_ID=...
YT_CLIENT_SECRET=...
YT_REFRESH_TOKEN=...
```

---

## 2. What Matthew must do once (connect the channel)

Do these steps in order. Steps 1 and 2 happen in a web browser; step 3 runs on your computer.

### Step 1: Create the YouTube channel

The YouTube API cannot create a channel. You must do it by hand.

1. Open <https://studio.youtube.com> and sign in with **mk8702mail@gmail.com**.
2. If you do not have a channel yet: click your avatar (top right) and choose **Create a channel** (or **Switch account**, then **Create a channel**).
3. Enter the channel name (for example `PC Tech Daily`), accept the terms, and click **Create**.
4. Optional: in **Customization**, add a profile picture and banner.
5. Recommended: verify your phone number at <https://www.youtube.com/verify>. YouTube only lets verified channels set a custom thumbnail through the API. Without it, uploads still work; the workflow prints a warning and the video goes up without the custom thumbnail.

### Step 2: Google Cloud project and YouTube Data API v3

1. Go to <https://console.cloud.google.com/> and click the project menu at the top, then **New Project**.
2. Name it `pc-tech-daily` and click **Create**. Make sure the new project is selected.
3. Go to **APIs & Services -> Library**, search for **YouTube Data API v3**, open it, and click **Enable**.
4. Go to **APIs & Services -> OAuth consent screen** (newer consoles call it **Google Auth Platform -> Branding / Audience / Data access**):
   - User type: **External**, then **Create**.
   - App name: `PC Tech Daily uploader`. User support email and developer contact email: `mk8702mail@gmail.com`. Save.
   - **Scopes:** add `https://www.googleapis.com/auth/youtube.upload` and `https://www.googleapis.com/auth/youtube.readonly`. Save.
   - **Test users:** add `mk8702mail@gmail.com` (not required after the next bullet, but harmless).
   - **Publishing status:** set it to **In production** (button **Publish app**).
     This matters: while the app is in **Testing**, Google makes every refresh token expire after 7 days. In production the token keeps working. Your app stays "unverified", which is fine for your own account. You will see an "unverified app" warning during sign-in (see step 3).
5. Go to **APIs & Services -> Credentials -> Create credentials -> OAuth client ID**.
   - Application type: **Desktop app**.
   - Name: `pc-tech-daily-desktop`. Click **Create**.
   - Copy the **Client ID** and the **Client secret**. (You can also download the JSON, but never commit it to GitHub.)

### Step 3: Get the refresh token (on your computer)

1. Download or clone this repo to your computer and make sure Python 3.10+ is installed.
2. Run one of these (the first run also installs the packages):

   Windows:

   ```bat
   run_local.cmd --auth --client-id "PASTE_CLIENT_ID" --client-secret "PASTE_CLIENT_SECRET"
   ```

   macOS / Linux:

   ```bash
   ./run_local.sh --auth --client-id "PASTE_CLIENT_ID" --client-secret "PASTE_CLIENT_SECRET"
   ```

3. A browser window opens. Sign in with **mk8702mail@gmail.com** (the account that owns the channel).
4. Google shows "Google hasn't verified this app". Click **Advanced -> Go to PC Tech Daily uploader (unsafe)**. This is normal for your own unverified app.
5. Tick both permission boxes and click **Continue**.
6. The terminal prints:

   ```
   YT_CLIENT_ID     = ...
   YT_CLIENT_SECRET = (the client secret you passed in)
   YT_REFRESH_TOKEN = 1//...
   ```

   Copy the refresh token. Treat all three values as passwords.

### Step 4: Add the values to GitHub Actions secrets

1. Open <https://github.com/IeatThreadrippersForBreakfast86/pc-tech-daily>.
2. Go to **Settings -> Secrets and variables -> Actions -> New repository secret** and add:

   | Secret name | Value |
   | --- | --- |
   | `YT_CLIENT_ID` | Client ID from step 2 |
   | `YT_CLIENT_SECRET` | Client secret from step 2 |
   | `YT_REFRESH_TOKEN` | Refresh token from step 3 |

3. Optional: on the **Variables** tab (same page), add a repository variable `YT_PRIVACY` with value `public` (default), `unlisted` or `private`.
   Use `unlisted` while you test.

**Pushing the state file back to the repo:** the workflow already does this with GitHub's automatic `GITHUB_TOKEN` (the workflow asks for `contents: write`). **You do not need to add another GitHub token secret.**
Only if you protect the `main` branch with rules that block GitHub Actions: create a fine-grained personal access token (repo `pc-tech-daily`, permission **Contents: Read and write**), save it as the secret `STATE_PUSH_TOKEN`, and add this line under `with:` in the "Check out repository" step of the workflow:

```yaml
token: ${{ secrets.STATE_PUSH_TOKEN }}
```

The built-in token works for a normal repo without branch protection.

### Step 5: Test, then it runs by itself

1. Open the repo's **Actions** tab. If GitHub asks, click **I understand my workflows, go ahead and enable them**.
2. Click **Daily video -> Run workflow**:
   - `dry_run: true` -> builds the next video, uploads nothing, changes no state. Download the `daily-video-...` artifact to check the video.
3. Run **Daily video -> Run workflow** again for a real test:
   - `dry_run: false`, `ignore_time_gate: true`, `privacy: unlisted`.
   - Wait for the green check. Open YouTube Studio -> Content -> your video. Check the title, description, chapters, photo credits, and thumbnail.
4. When you are happy, set `YT_PRIVACY` to `public` (or leave it unset, the default is public). The daily schedule is already active.
5. That is all. Every day at 4:00 AM Eastern a new video is uploaded.

**If your refresh token stops working after about a week** with `invalid_grant`: the OAuth app was still in **Testing** when you made the token. Set publishing status to **In production** (step 2.4) and run step 3 again to get a new token. Then update the `YT_REFRESH_TOKEN` secret.

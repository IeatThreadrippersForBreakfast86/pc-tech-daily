"""Upload a video to YouTube with the YouTube Data API v3 (OAuth2 refresh token)."""
import os
from pathlib import Path

from .config import CATEGORY_ID

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

REQUIRED_ENV = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")


class UploadError(Exception):
    pass


def creds_from_env(log=print):
    missing = [k for k in REQUIRED_ENV if not (os.environ.get(k) or "").strip()]
    if missing:
        raise UploadError(
            "Missing YouTube credentials: "
            + ", ".join(missing)
            + ". Add them as GitHub Actions secrets (or local environment variables). "
            "See the README section 'Connect the YouTube channel'."
        )
    from google.oauth2.credentials import Credentials

    return Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"].strip(),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"].strip(),
        client_secret=os.environ["YT_CLIENT_SECRET"].strip(),
        scopes=SCOPES,
    )


def get_youtube(log=print):
    from googleapiclient.discovery import build

    return build("youtube", "v3", credentials=creds_from_env(log=log), cache_discovery=False)


def find_existing_upload(yt, title):
    """Safety net: look on the channel for a video with this exact title already."""
    try:
        resp = (
            yt.search()
            .list(part="snippet", forMine=True, type="video", q=title[:90], maxResults=10)
            .execute()
        )
    except Exception as e:  # e.g. quota or permission problem: skip the safety check
        print(f"WARNING: could not check the channel for an existing upload: {e}")
        return None
    wanted = title.strip().lower()
    for item in resp.get("items", []):
        if (item.get("snippet", {}).get("title") or "").strip().lower() == wanted:
            return item.get("id", {}).get("videoId")
    return None


def upload_video(yt, video_path, thumbnail_path, meta, privacy="public", log=print):
    """Upload the video and set the thumbnail. Returns a result dict with the video ID."""
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    video_path = Path(video_path)
    thumbnail_path = Path(thumbnail_path)
    if not video_path.exists():
        raise UploadError(f"video file not found: {video_path}")

    body = {
        "snippet": {
            "title": meta["title"][:100],
            "description": meta["description"][:5000],
            "tags": meta["tags"][:30],
            "categoryId": str(meta.get("category_id") or CATEGORY_ID),
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        try:
            status, response = request.next_chunk()
        except HttpError as e:
            raise UploadError(f"YouTube upload failed: {e}") from e
        if status:
            log(f"  upload progress: {int(status.progress() * 100)}%")

    video_id = response["id"]
    log(f"  uploaded video id: {video_id}")

    thumbnail_set = False
    thumbnail_error = None
    if thumbnail_path.exists():
        try:
            yt.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg"),
            ).execute()
            thumbnail_set = True
            log("  thumbnail set")
        except Exception as e:
            # Common cause: the channel is not phone-verified for custom thumbnails.
            thumbnail_error = str(e)
            log(f"WARNING: custom thumbnail was not set: {e}")

    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "privacy": privacy,
        "thumbnail_set": thumbnail_set,
        "thumbnail_error": thumbnail_error,
    }

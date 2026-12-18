#!/usr/bin/env python3
"""PC Tech Daily: build and publish one daily PC hardware / Linux video.

  python run.py                    Build the next unused topic locally (no upload)
  python run.py --publish          Daily job: build, upload to YouTube, update state
  python run.py --topic 3          Build a specific topic locally
  python run.py --list-topics      Show all topics and which ones are used
  python run.py --auth --client-id ID --client-secret SECRET
                                   Desktop helper: get a YouTube refresh token
"""
import argparse
import datetime
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from pipeline.config import OUTPUT_DIR, PUBLISH_HOUR, STATE_FILE, TZ, VIDEOS_DIR
from pipeline.state import load_state, save_state
from pipeline.topics import TopicError, find_topic, load_topics, pick_next_topic, validate_topic


def et_now():
    return datetime.datetime.now(ZoneInfo(TZ))


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_records(build, dest_dir):
    """Save the per-video text records (description, credits, script, metadata) in the repo."""
    dest_dir = Path(dest_dir)
    write_text(dest_dir / "description.txt", build["meta"]["description"] + "\n")
    write_text(dest_dir / "credits.md", build["credits_md"])
    write_text(dest_dir / "script.md", build["script_md"])
    write_text(dest_dir / "metadata.json", json.dumps(build["meta"], indent=2, ensure_ascii=False) + "\n")


def print_topics(topics, state):
    used = set(state.get("topics_used", []))
    print(f"{'#':<4} {'status':<6} {'slug':<42} title")
    for t in topics:
        num = Path(t["_file"]).stem.split("-", 1)[0]
        status = "used" if t["slug"] in used else "new"
        print(f"{num:<4} {status:<6} {t['slug']:<42} {t.get('title', '')}")
    uploads = state.get("uploads", {})
    print(f"\n{len(used)} of {len(topics)} topics used; {len(uploads)} day(s) uploaded.")
    for day in sorted(uploads):
        u = uploads[day]
        print(f"  {day}  {u.get('url', '')}  {u.get('title', '')}")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="PC Tech Daily: build and publish daily PC hardware & Linux videos",
        epilog=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--publish", action="store_true", help="Upload to YouTube and update state (daily job mode)")
    ap.add_argument("--topic", help="Topic slug or number to build (default: next unused topic)")
    ap.add_argument("--date", help="Date as YYYY-MM-DD in America/New_York (default: today)")
    ap.add_argument("--out", help="Output folder (default: output/<date>-<slug>)")
    ap.add_argument("--skip-upload", action="store_true", help="Never upload, even with --publish")
    ap.add_argument("--ignore-time-gate", action="store_true", help="With --publish: upload even before 4:00 AM Eastern")
    ap.add_argument("--privacy", default=os.environ.get("YT_PRIVACY") or "public",
                    choices=["public", "unlisted", "private"], help="YouTube privacy status (default: public)")
    ap.add_argument("--list-topics", action="store_true", help="List topics and upload history, then exit")
    ap.add_argument("--auth", action="store_true", help="Run the YouTube OAuth helper to get a refresh token")
    ap.add_argument("--client-id", default=os.environ.get("YT_CLIENT_ID", ""))
    ap.add_argument("--client-secret", default=os.environ.get("YT_CLIENT_SECRET", ""))
    args = ap.parse_args(argv)

    if args.auth:
        from pipeline import auth_helper

        auth_argv = []
        if args.client_id:
            auth_argv += ["--client-id", args.client_id]
        if args.client_secret:
            auth_argv += ["--client-secret", args.client_secret]
        return auth_helper.main(auth_argv)

    state = load_state()
    topics = load_topics()

    if args.list_topics:
        print_topics(topics, state)
        return 0

    now = et_now()
    date_str = args.date or now.strftime("%Y-%m-%d")
    try:
        datetime.date.fromisoformat(date_str)
    except ValueError:
        print("--date must be YYYY-MM-DD", file=sys.stderr)
        return 2

    publishing = args.publish and not args.skip_upload

    # --- Duplicate guards for the daily job ---
    if args.publish:
        if not args.date and now.time() < datetime.time(PUBLISH_HOUR, 0) and not args.ignore_time_gate:
            print(
                f"It is {now.strftime('%H:%M')} in {TZ}. The daily upload opens at "
                f"{PUBLISH_HOUR:02d}:00, so this run stops here."
            )
            return 0
        done = state["uploads"].get(date_str)
        if done and done.get("video_id"):
            print(f"Already uploaded for {date_str}: {done.get('url')} - skipping, no duplicate upload.")
            return 0

    # --- Pick the topic ---
    try:
        if args.topic:
            topic = find_topic(topics, args.topic)
        else:
            topic = pick_next_topic(state, topics)
            if topic is None:
                print(
                    "All topics in topics/ are already used. Add new topic files (see README) and run again.",
                    file=sys.stderr,
                )
                return 1
        validate_topic(topic)
    except TopicError as e:
        print(f"Topic error: {e}", file=sys.stderr)
        return 1

    # --- Check YouTube credentials before the long render ---
    yt = None
    if publishing:
        try:
            from pipeline import upload as upload_mod

            yt = upload_mod.get_youtube()
        except Exception as e:
            print(f"Cannot start the YouTube upload: {e}", file=sys.stderr)
            return 1

    out_dir = Path(args.out) if args.out else OUTPUT_DIR / f"{date_str}-{topic['slug']}"
    from pipeline.build import build_video

    try:
        build = build_video(topic, out_dir)
    except Exception as e:
        print(f"Build failed: {e}", file=sys.stderr)
        raise

    meta = build["meta"]
    print(f"\nVideo:     {build['video']}")
    print(f"Thumbnail: {build['thumbnail']}")
    print(f"Duration:  {meta['duration_seconds']:.1f}s")
    print(f"Title:     {meta['title']}")

    if not publishing:
        print("Dry run: nothing was uploaded and state/ was not changed.")
        return 0

    # --- Upload (with one more duplicate check against the channel itself) ---
    from pipeline import upload as upload_mod

    record_dir = VIDEOS_DIR / f"{date_str}-{topic['slug']}"
    existing = upload_mod.find_existing_upload(yt, meta["title"])
    if existing:
        print(f"Found an existing upload with this title on the channel ({existing}). Recording it, not uploading again.")
        result = {
            "video_id": existing,
            "url": f"https://www.youtube.com/watch?v={existing}",
            "privacy": "existing",
            "thumbnail_set": None,
            "thumbnail_error": None,
        }
    else:
        result = upload_mod.upload_video(
            yt, build["video"], build["thumbnail"], meta, privacy=args.privacy
        )
        print(f"Uploaded: {result['url']}")

    if topic["slug"] not in state["topics_used"]:
        state["topics_used"].append(topic["slug"])
    state["uploads"][date_str] = {
        "slug": topic["slug"],
        "title": meta["title"],
        "video_id": result["video_id"],
        "url": result["url"],
        "privacy": result.get("privacy"),
        "thumbnail_set": result.get("thumbnail_set"),
        "recorded_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_seconds": meta["duration_seconds"],
        "record_dir": f"videos/{date_str}-{topic['slug']}",
    }
    save_state(state)
    write_records(build, record_dir)
    print(f"State updated: {STATE_FILE}")
    print(f"Records saved: {record_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

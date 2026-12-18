"""Build one complete video from a topic: photos, voiceover, captions, thumbnail, metadata."""
import json
import shutil
from pathlib import Path

from PIL import Image

from . import graphics, images, metadata, render, tts
from .config import INTRO_SECONDS, OUTRO_NARRATION
from .topics import validate_topic


def _write(path, text):
    Path(path).write_text(text, encoding="utf-8")


def _script_md(topic):
    lines = [
        f"# {topic['title']}",
        "",
        f"*{(topic.get('summary') or '').strip()}*",
        "",
        "## Intro (title card, no narration)",
        "",
    ]
    for i, s in enumerate(topic["sections"], 1):
        lines += [
            f"## {i}. {s['heading']}",
            "",
            s["narration"].strip(),
            "",
            f"*Caption: {s.get('caption', '')}*",
            "",
        ]
    lines += ["## Outro (spoken)", "", OUTRO_NARRATION, "", "## Sources", ""]
    for src in topic.get("sources") or []:
        if isinstance(src, dict):
            lines.append(f"- {src.get('label', 'Source')}: {src.get('url', '')}")
        else:
            lines.append(f"- {src}")
    lines.append("")
    return "\n".join(lines)


def _credits_md(topic, credits):
    lines = [
        f"# Photo credits: {topic['title']}",
        "",
        "Every photo is a real photo or a real desktop screenshot from Wikimedia Commons.",
        "No AI-generated or synthetic images are used.",
        "",
    ]
    for i, c in enumerate(credits, 1):
        lines += [
            f"{i}. **{c['title'].replace('File:', '', 1)}**",
            f"   - Author: {c['author']}",
            f"   - License: {c['license']} — {c['license_url']}",
            f"   - Source: {c['page_url']}",
            f"   - Found with search: {c['query']}",
            "",
        ]
    return "\n".join(lines)


def build_video(topic, out_dir, log=print):
    """Render the full video and thumbnail into out_dir. Returns a result dict."""
    validate_topic(topic)
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    work = out_dir / "work"
    work.mkdir(parents=True, exist_ok=True)

    sections = topic["sections"]
    total_sections = len(sections)
    used_titles = set()
    credits = []
    timeline = []
    seg_paths, wav_paths = [], []
    t = 0.0

    # --- Intro title card (silent) ---
    log("Intro title card")
    intro_png = work / "card_intro.png"
    graphics.make_title_card(topic["title"]).save(intro_png)
    seg = work / "seg_000_intro.mp4"
    render.render_card_segment(intro_png, INTRO_SECONDS, seg, fade=True)
    wav = work / "aud_000_intro.wav"
    render.make_silence_wav(wav, INTRO_SECONDS)
    seg_paths.append(seg)
    wav_paths.append(wav)
    timeline.append({"kind": "intro", "label": "Intro", "start": t, "end": t + INTRO_SECONDS})
    t += INTRO_SECONDS

    # --- Sections: one real photo + one narration block each ---
    for i, sec in enumerate(sections, 1):
        log(f"[{i}/{total_sections}] {sec['heading']}")
        photo = work / f"photo_{i:02d}.jpg"
        credit = images.pick_image(sec["image_queries"], photo, used_titles, log=log)
        credits.append(credit)

        mp3 = work / f"narr_{i:02d}.mp3"
        tts.synthesize(sec["narration"], mp3, log=log)
        wav = work / f"aud_{i:02d}.wav"
        dur = render.make_narration_wav(mp3, wav)

        overlay_png = work / f"overlay_{i:02d}.png"
        caption = sec.get("caption") or sec["heading"]
        graphics.make_caption_overlay(
            sec["heading"], caption, images.short_credit(credit), i, total_sections
        ).save(overlay_png)

        prepared = work / f"photo_{i:02d}_169.jpg"
        render.prepare_photo(photo, prepared)
        seg = work / f"seg_{i:02d}.mp4"
        zoom = (1.0, 1.085) if i % 2 == 1 else (1.085, 1.0)  # alternate zoom in / zoom out
        render.render_photo_segment(prepared, overlay_png, dur, seg, zoom=zoom)
        log(f"  segment: {dur:.1f}s")

        seg_paths.append(seg)
        wav_paths.append(wav)
        timeline.append({"kind": "section", "label": sec["heading"], "start": t, "end": t + dur})
        t += dur

    # --- Outro card with spoken closing ---
    log("Outro")
    outro_mp3 = work / "narr_outro.mp3"
    tts.synthesize(OUTRO_NARRATION, outro_mp3, log=log)
    wav = work / "aud_outro.wav"
    dur = render.make_narration_wav(outro_mp3, wav)
    outro_png = work / "card_outro.png"
    graphics.make_outro_card().save(outro_png)
    seg = work / "seg_999_outro.mp4"
    render.render_card_segment(outro_png, dur, seg, fade=True)
    seg_paths.append(seg)
    wav_paths.append(wav)
    timeline.append({"kind": "outro", "label": "Outro", "start": t, "end": t + dur})
    t += dur

    # --- Thumbnail: a real photo + short title text ---
    log("Thumbnail")
    thumb_queries = (
        ([topic["thumbnail_query"]] if topic.get("thumbnail_query") else []) + list(sections[0]["image_queries"])
    )
    thumb_src = work / "thumb_src.jpg"
    try:
        images.pick_image(thumb_queries, thumb_src, used_titles, log=log)
    except Exception:
        images.pick_image(thumb_queries, thumb_src, set(), log=log)
    thumb_lines = graphics._parse_thumbnail_lines(topic.get("thumbnail_text"), topic["title"])
    thumbnail = graphics.make_thumbnail(Image.open(thumb_src), thumb_lines)
    thumbnail_path = out_dir / "thumbnail.jpg"
    thumbnail.save(thumbnail_path, "JPEG", quality=90)

    # --- Join segments and narration ---
    log("Joining segments and audio")
    video_all = work / "video_all.mp4"
    render.concat_copy(seg_paths, work / "video_list.txt", video_all)
    video_path = out_dir / "video.mp4"
    render.mux(video_path, video_all, wav_paths, work / "audio_list.txt")

    duration = render.media_duration(video_path)
    meta = metadata.build_metadata(topic, timeline, credits, duration)
    meta["slug"] = topic["slug"]
    meta["video_file"] = video_path.name
    meta["thumbnail_file"] = thumbnail_path.name
    meta["timeline"] = [dict(item, start=round(item["start"], 2), end=round(item["end"], 2)) for item in timeline]
    meta["photos"] = credits

    _write(out_dir / "description.txt", meta["description"] + "\n")
    _write(out_dir / "credits.md", _credits_md(topic, credits))
    _write(out_dir / "script.md", _script_md(topic))
    _write(out_dir / "metadata.json", json.dumps(meta, indent=2, ensure_ascii=False) + "\n")

    if not (170 <= duration <= 330):
        log(f"NOTE: video is {duration:.0f}s, outside the 3-5 minute target. Adjust the topic script length.")

    return {
        "out_dir": out_dir,
        "video": video_path,
        "thumbnail": thumbnail_path,
        "meta": meta,
        "credits": credits,
        "duration": duration,
        "script_md": _script_md(topic),
        "credits_md": _credits_md(topic, credits),
    }

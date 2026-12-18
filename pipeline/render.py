"""ffmpeg helpers: photo segments with Ken Burns zoom, cards, audio, concat, mux."""
import os
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from .config import VIDEO_W, VIDEO_H, FPS

_FFMPEG = None
_FFPROBE = None


def ffmpeg_exe():
    """System ffmpeg if present, else the binary bundled with imageio-ffmpeg."""
    global _FFMPEG
    if _FFMPEG:
        return _FFMPEG
    env = os.environ.get("FFMPEG_BINARY")
    cand = env if env else shutil.which("ffmpeg")
    if not cand:
        try:
            import imageio_ffmpeg

            cand = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception as e:
            raise RuntimeError(
                "ffmpeg was not found. Install ffmpeg, or run: pip install imageio-ffmpeg"
            ) from e
    _FFMPEG = cand
    return cand


def run_ffmpeg(args, timeout=1200):
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y"] + [str(a) for a in args]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(
            "ffmpeg failed (exit %s): %s\n%s" % (res.returncode, " ".join(cmd[:8]), res.stderr[-1500:])
        )
    return res.stderr


def media_duration(path):
    """Duration in seconds, parsed from ffmpeg output (no ffprobe needed)."""
    cmd = [ffmpeg_exe(), "-hide_banner", "-i", str(path), "-f", "null", "-"]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=600)
    times = re.findall(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not times:
        raise RuntimeError(f"could not read duration of {path}: {res.stderr[-400:]}")
    h, m, s = times[-1]
    return int(h) * 3600 + int(m) * 60 + float(s)


def prepare_photo(src, dst):
    """Center-crop a photo to 16:9 and save it as a high-quality JPEG."""
    im = Image.open(src).convert("RGB")
    w, h = im.size
    target = VIDEO_W / VIDEO_H
    if w / h > target:
        nw = int(round(h * target))
        left = (w - nw) // 2
        im = im.crop((left, 0, left + nw, h))
    else:
        nh = int(round(w / target))
        top = (h - nh) // 2
        im = im.crop((0, top, w, top + nh))
    im.save(dst, "JPEG", quality=93)
    return im.size


def render_photo_segment(photo_jpg, overlay_png, dur, out_mp4, zoom=(1.0, 1.085)):
    """One section: real photo with slow Ken Burns zoom + caption overlay. No audio."""
    d = max(float(dur), 0.5)
    z0, z1 = zoom
    zexpr = f"{z0:.4f}+({z1 - z0:.4f})*min(t/{d:.3f},1)"
    graph = (
        "[0:v]scale=2560:1440:force_original_aspect_ratio=increase,crop=2560:1440,"
        f"crop=w='trunc(iw/({zexpr})/2)*2':h='trunc(ih/({zexpr})/2)*2':"
        "x='(iw-ow)/2':y='(ih-oh)/2',"
        f"scale={VIDEO_W}:{VIDEO_H}:flags=bicubic,fps={FPS},setsar=1,format=yuv420p[bg];"
        "[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
    )
    args = [
        "-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", photo_jpg,
        "-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", overlay_png,
        "-filter_complex", graph, "-map", "[v]", "-an", "-r", str(FPS), "-t", f"{d:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        out_mp4,
    ]
    run_ffmpeg(args)


def render_card_segment(card_png, dur, out_mp4, fade=True):
    """Static title/outro card segment with a short fade in and fade out."""
    d = max(float(dur), 0.5)
    vf = f"fps={FPS},format=yuv420p"
    if fade:
        fo = max(0.0, d - 0.5)
        vf = f"fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.45,fade=t=out:st={fo:.3f}:d=0.45"
    args = [
        "-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", card_png,
        "-vf", vf, "-an", "-r", str(FPS), "-t", f"{d:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        out_mp4,
    ]
    run_ffmpeg(args)


def make_narration_wav(mp3_path, wav_path, lead_ms=350, tail_s=0.65):
    """Convert narration to 48 kHz stereo WAV with a little silence before and after.

    Returns the WAV duration in seconds.
    """
    run_ffmpeg([
        "-i", mp3_path,
        "-af", f"adelay={int(lead_ms)}:all=1,apad=pad_dur={tail_s},aresample=48000",
        "-ac", "2", "-c:a", "pcm_s16le", wav_path,
    ])
    return media_duration(wav_path)


def make_silence_wav(wav_path, dur):
    run_ffmpeg([
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-t", f"{float(dur):.3f}", "-c:a", "pcm_s16le", wav_path,
    ])


def _write_concat_list(paths, list_path):
    lines = []
    for p in paths:
        p = str(Path(p).resolve()).replace("'", "'\\''")
        lines.append(f"file '{p}'\n")
    Path(list_path).write_text("".join(lines), encoding="utf-8")


def concat_copy(segment_paths, list_path, out_path):
    """Join video segments with the concat demuxer, without re-encoding."""
    _write_concat_list(segment_paths, list_path)
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", list_path, "-c", "copy", out_path])


def mux(out_path, video_path, wav_paths, list_path):
    """Join narration WAV files, encode to AAC, and combine with the video."""
    _write_concat_list(wav_paths, list_path)
    run_ffmpeg([
        "-i", video_path,
        "-f", "concat", "-safe", "0", "-i", list_path,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", "-shortest", out_path,
    ])

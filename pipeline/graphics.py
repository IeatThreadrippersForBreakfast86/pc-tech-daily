"""All still graphics, drawn with Pillow: title cards, caption overlays, thumbnail."""
import os
from functools import lru_cache
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from .config import ASSETS_DIR

W, H = 1280, 720
BG_TOP = (16, 23, 40)
BG_BOTTOM = (8, 12, 22)
ACCENT = (255, 176, 32)
TEXT = (246, 248, 252)
MUTED = (172, 182, 198)
DIM = (122, 134, 154)

_FONT_FILES = {"bold": "DejaVuSans-Bold.ttf", "regular": "DejaVuSans.ttf"}


def _candidate_paths(kind):
    name = _FONT_FILES[kind]
    env = os.environ.get("FONT_BOLD" if kind == "bold" else "FONT_REGULAR")
    win = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    out = []
    if env:
        out.append(Path(env))
    out.append(ASSETS_DIR / "fonts" / name)
    if kind == "bold":
        out += [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
            win / "arialbd.ttf",
            win / "segoeuib.ttf",
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
            Path("/Library/Fonts/Arial Bold.ttf"),
            Path("/System/Library/Fonts/Helvetica.ttc"),
        ]
    else:
        out += [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
            Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
            win / "arial.ttf",
            win / "segoeui.ttf",
            Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
            Path("/Library/Fonts/Arial.ttf"),
            Path("/System/Library/Fonts/Helvetica.ttc"),
        ]
    return out


@lru_cache(maxsize=None)
def font_path(kind="regular"):
    """Find a usable TrueType font. Downloads DejaVu Sans as a last resort."""
    for p in _candidate_paths(kind):
        if p.exists():
            return str(p)
    try:  # matplotlib ships DejaVu fonts when it is installed
        import matplotlib

        p = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / _FONT_FILES[kind]
        if p.exists():
            return str(p)
    except Exception:
        pass
    dest = ASSETS_DIR / "fonts" / _FONT_FILES[kind]
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = (
        "https://raw.githubusercontent.com/matplotlib/matplotlib/main/lib/matplotlib/"
        "mpl-data/fonts/ttf/" + _FONT_FILES[kind]
    )
    r = requests.get(url, timeout=60, headers={"User-Agent": "pc-tech-daily"})
    r.raise_for_status()
    dest.write_bytes(r.content)
    return str(dest)


@lru_cache(maxsize=None)
def font(kind, size):
    return ImageFont.truetype(font_path(kind), int(size))


def _wrap(text, fnt, max_w):
    words = (text or "").split()
    if not words:
        return []
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if not cur or fnt.getlength(trial) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _vertical_gradient(size, top, bottom):
    w, h = size
    strip = Image.new("RGB", (1, h))
    px = strip.load()
    for y in range(h):
        t = y / max(1, h - 1)
        px[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return strip.resize((w, h))


def _cover_crop(im, w, h):
    im = im.convert("RGB")
    iw, ih = im.size
    target = w / h
    if iw / ih > target:
        nw = int(round(ih * target))
        left = (iw - nw) // 2
        im = im.crop((left, 0, left + nw, ih))
    else:
        nh = int(round(iw / target))
        top = (ih - nh) // 2
        im = im.crop((0, top, iw, top + nh))
    return im.resize((w, h), Image.LANCZOS)


def _base_background():
    img = _vertical_gradient((W, H), BG_TOP, BG_BOTTOM)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 64):
        d.line([(x, 0), (x, H)], fill=(22, 31, 52), width=1)
    for y in range(0, H, 64):
        d.line([(0, y), (W, y)], fill=(22, 31, 52), width=1)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([880, 70, 1500, 690], fill=(255, 176, 32, 30))
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    return Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")


def make_title_card(
    title,
    subtitle="New PC hardware & Linux video every day at 4:00 AM ET",
    label="PC TECH DAILY",
    footer="Real photos from Wikimedia Commons · No AI-generated images",
):
    """Opening title card (1280x720 RGB)."""
    img = _base_background()
    d = ImageDraw.Draw(img)
    x = 96
    d.text((x, 118), label, font=font("bold", 24), fill=ACCENT)
    d.rectangle([x, 158, x + 72, 166], fill=ACCENT)

    max_w = W - 2 * x - 40
    size = 80
    while size > 44:
        tf = font("bold", size)
        lines = _wrap(title, tf, max_w)
        lh = int(size * 1.14)
        if len(lines) <= 3 and lh * len(lines) <= 300:
            break
        size -= 4
    tf = font("bold", size)
    lines = _wrap(title, tf, max_w)[:3]
    lh = int(size * 1.14)
    y = 196
    for line in lines:
        d.text((x, y), line, font=tf, fill=TEXT)
        y += lh

    sf = font("regular", 30)
    y += 18
    for line in _wrap(subtitle, sf, max_w):
        d.text((x, y), line, font=sf, fill=MUTED)
        y += 42

    ff = font("regular", 22)
    d.text((x, H - 86), footer, font=ff, fill=DIM)
    return img


def make_outro_card(
    headline="Thanks for watching",
    subtitle="New PC hardware or Linux video every day at 4:00 AM ET",
    label="PC TECH DAILY",
    footer="Photo credits and sources are in the description.",
):
    """Closing card (1280x720 RGB)."""
    img = _base_background()
    d = ImageDraw.Draw(img)
    x = 96
    d.text((x, 150), label, font=font("bold", 24), fill=ACCENT)
    d.rectangle([x, 190, x + 72, 198], fill=ACCENT)
    hf = font("bold", 72)
    d.text((x, 228), headline, font=hf, fill=TEXT)
    sf = font("regular", 30)
    y = 340
    for line in _wrap(subtitle, sf, W - 2 * x - 40):
        d.text((x, y), line, font=sf, fill=MUTED)
        y += 42
    d.text((x, H - 86), footer, font=font("regular", 22), fill=DIM)
    return img


def make_caption_overlay(heading, caption, credit, index, total):
    """Transparent 1280x720 overlay with heading, caption, on-screen photo credit."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    grad_h = 222
    grad = Image.new("RGBA", (1, grad_h))
    for y in range(grad_h):
        a = int(242 * ((y / (grad_h - 1)) ** 0.72))
        grad.putpixel((0, y), (8, 11, 19, a))
    ov.alpha_composite(grad.resize((W, grad_h)), (0, H - grad_h))

    d = ImageDraw.Draw(ov)
    x0, top = 54, H - 222

    # accent bar
    d.rounded_rectangle([x0, top + 26, x0 + 6, H - 66], radius=3, fill=ACCENT)

    # heading, fitted to one line
    hx = x0 + 24
    max_h_w = W - hx - 54 - 120
    hs = 29
    while hs > 19:
        hf = font("bold", hs)
        if hf.getlength(heading.upper()) <= max_h_w:
            break
        hs -= 2
    hf = font("bold", hs)
    d.text((hx, top + 22), heading.upper(), font=hf, fill=ACCENT)

    # caption, up to two lines
    cs = 27
    lines = []
    while cs >= 18:
        cf = font("regular", cs)
        lines = _wrap(caption, cf, W - hx - 54)
        if len(lines) <= 2:
            break
        cs -= 2
    cf = font("regular", cs)
    lines = _wrap(caption, cf, W - hx - 54)
    if len(lines) > 2:
        lines = lines[:2]
        tail = lines[1]
        while len(tail) > 12 and cf.getlength(tail + "…") > W - hx - 54:
            tail = tail[:-1]
        lines[1] = tail.rstrip(" ,.;:") + "…"
    y = top + 22 + hs + 16
    lh = int(cs * 1.34)
    for line in lines:
        d.text((hx, y), line, font=cf, fill=TEXT)
        y += lh

    # on-screen photo credit
    d.text(
        (W - 54, H - 32),
        credit,
        font=font("regular", 15),
        fill=(206, 213, 225, 235),
        anchor="ra",
    )

    # channel badge, top left
    bf = font("bold", 17)
    label = "PC TECH DAILY"
    tw = bf.getlength(label)
    d.rounded_rectangle([40, 32, 40 + tw + 32, 72], radius=8, fill=(10, 14, 24, 155))
    d.text((40 + 16, 42), label, font=bf, fill=(255, 255, 255, 236))

    # section counter, top right
    ctext = f"{index:02d} / {total:02d}"
    cwf = font("bold", 19)
    tw2 = cwf.getlength(ctext)
    d.rounded_rectangle([W - 40 - tw2 - 30, 32, W - 40, 72], radius=8, fill=(10, 14, 24, 155))
    d.text((W - 40 - 15, 42), ctext, font=cwf, fill=(255, 255, 255, 236), anchor="ra")
    return ov


def _parse_thumbnail_lines(text, fallback_title):
    raw = (text or "").replace("\\n", "\n").replace("|", "\n")
    lines = [" ".join(l.split()) for l in raw.split("\n") if l.strip()]
    if not lines:
        words = fallback_title.split()
        mid = (len(words) + 1) // 2
        lines = [" ".join(words[:mid]), " ".join(words[mid:])] if len(words) > 2 else [fallback_title]
    return lines[:3]


def make_thumbnail(photo, lines, label="PC TECH DAILY"):
    """YouTube thumbnail, 1280x720: real photo + short bold title text."""
    base = _cover_crop(photo.convert("RGB"), W, H)
    base = ImageEnhance.Color(base).enhance(1.12)
    base = ImageEnhance.Contrast(base).enhance(1.07).convert("RGBA")
    base.alpha_composite(Image.new("RGBA", (W, H), (6, 9, 16, 40)))

    grad = Image.new("RGBA", (W, 1))
    for x in range(W):
        t = x / (W * 0.74)
        a = int(240 * max(0.0, 1.0 - t) ** 1.2) if t < 1 else 0
        grad.putpixel((x, 0), (7, 11, 20, a))
    base.alpha_composite(grad.resize((W, H)))
    img = base.convert("RGB")
    d = ImageDraw.Draw(img)

    x = 62
    max_w, max_h = 650, 430
    size = 126
    while size > 52:
        f = font("bold", size)
        lh = int(size * 1.02)
        if max(f.getlength(l) for l in lines) <= max_w and lh * len(lines) <= max_h:
            break
        size -= 4
    f = font("bold", size)
    lh = int(size * 1.02)
    block_h = lh * len(lines)
    y = (H - block_h) // 2 - 10

    d.rounded_rectangle([x, y - 36, x + 96, y - 24], radius=4, fill=ACCENT)
    for line in lines:
        d.text((x + 4, y + 5), line, font=f, fill=(0, 0, 0))
        d.text((x, y), line, font=f, fill=(255, 255, 255))
        y += lh

    lf = font("bold", 24)
    tw = lf.getlength(label)
    d.rounded_rectangle([x, H - 86, x + tw + 36, H - 38], radius=8, fill=ACCENT)
    d.text((x + 18, H - 76), label, font=lf, fill=(14, 16, 22))
    return img

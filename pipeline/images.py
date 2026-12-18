"""Find and download real, freely licensed photos from Wikimedia Commons.

No generated or synthetic images are used here: every picture is a real photo
(or a real desktop screenshot) hosted on Wikimedia Commons. The license and
author are recorded for the video description and the credits file.
"""
import html
import re
import time
import urllib.parse
from pathlib import Path

import requests
from PIL import Image

from .config import USER_AGENT

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
GOOD_MIME = {"image/jpeg", "image/png"}

# Licenses that are free to reuse with attribution (or without, for CC0/PD).
LICENSE_ALLOW = ("cc0", "public domain", "pd-", "pd ", "cc by", "cc-by", "attribution")

# Titles that are usually not photographs.
TITLE_BLOCKLIST = re.compile(
    r"(\blogo\b|\bicon\b|\bdrawing\b|\bdiagram\b|\bchart\b|\bgraph\b|\bmap\b|\bflag\b|"
    r"coat of arms|\bseal\b|\bposter\b|clipart|\bsprite\b|\bbanner\b|\bsymbol\b|\bsketch\b|"
    r"cartoon|placeholder)",
    re.I,
)

MIN_W, MIN_H = 1000, 600
THUMB_WIDTH = 1920


class ImageError(Exception):
    pass


def _strip_html(value):
    text = re.sub(r"<[^>]+>", " ", value or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _license_ok(short_name):
    s = (short_name or "").strip().lower()
    if not s or "non-free" in s or "fair use" in s:
        return False
    return any(key in s for key in LICENSE_ALLOW)


def _meta(info, key):
    return (info.get("extmetadata") or {}).get(key, {}).get("value", "") or ""


def search_commons(query, limit=12, timeout=30):
    """Return candidate photos from a Commons search, best-effort sorted by API relevance."""
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": str(limit),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": str(THUMB_WIDTH),
        "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|Credit|ImageDescription|UsageTerms",
    }
    payload = None
    for attempt in range(3):
        try:
            r = requests.get(COMMONS_API, params=params, headers={"User-Agent": USER_AGENT}, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2.0 * (attempt + 1))
                continue
            r.raise_for_status()
            payload = r.json()
            if "error" not in payload:
                break
        except Exception:
            pass
        time.sleep(1.5 * (attempt + 1))
    if not payload or "error" in payload:
        return []

    pages = (payload.get("query") or {}).get("pages") or []
    if isinstance(pages, dict):  # older API responses
        pages = list(pages.values())

    out = []
    for page in pages:
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        title = page.get("title", "")
        license_short = _strip_html(_meta(info, "LicenseShortName"))
        out.append(
            {
                "title": title,
                "page_url": "https://commons.wikimedia.org/wiki/"
                + urllib.parse.quote(title.replace(" ", "_")),
                "image_url": info.get("thumburl") or info.get("url") or "",
                "width": int(info.get("width") or 0),
                "height": int(info.get("height") or 0),
                "mime": info.get("mime") or "",
                "author": _strip_html(_meta(info, "Artist")) or _strip_html(_meta(info, "Credit")),
                "license": license_short,
                "license_url": _strip_html(_meta(info, "LicenseUrl")),
                "description": _strip_html(_meta(info, "ImageDescription"))[:400],
            }
        )
    return out


def _score(candidate, query):
    words = [w.lower() for w in re.findall(r"[A-Za-z0-9]+", query) if len(w) > 2]
    title = candidate["title"].lower()
    desc = candidate["description"].lower()
    t_hits = sum(1 for w in words if w in title)
    d_hits = sum(1 for w in words if w in desc or w in title)
    score = 4.0 * (t_hits / max(1, len(words))) + 1.0 * (d_hits / max(1, len(words)))
    aspect = candidate["width"] / max(1, candidate["height"])
    if 1.25 <= aspect <= 2.4:
        score += 2.5
    elif aspect >= 1.05:
        score += 1.0
    else:
        score -= 1.5
    score += min(candidate["width"] / 1600.0, 1.0) + min(candidate["height"] / 900.0, 1.0)
    if candidate["mime"] == "image/jpeg":
        score += 0.3
    min_hits = max(1, (len(words) + 1) // 2)  # at least half of the query words must match
    return score, (t_hits + d_hits) >= min_hits


def _acceptable(candidate, used_titles):
    if candidate["title"] in used_titles:
        return False
    if candidate["mime"] not in GOOD_MIME:
        return False
    if candidate["width"] < MIN_W or candidate["height"] < MIN_H:
        return False
    if not candidate["image_url"]:
        return False
    if not _license_ok(candidate["license"]):
        return False
    if TITLE_BLOCKLIST.search(candidate["title"]):
        return False
    return True


def _download(url, dest, timeout=60):
    last = None
    for attempt in range(3):
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
            r.raise_for_status()
            im = Image.open(__import__("io").BytesIO(r.content))
            im.load()
            if im.mode in ("RGBA", "LA", "P"):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (12, 12, 14))
                bg.paste(rgba, mask=rgba.split()[-1])
                im = bg
            else:
                im = im.convert("RGB")
            im.save(dest, "JPEG", quality=94)
            return im.size
        except Exception as e:  # network hiccup or bad file: try again / next candidate
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise ImageError(f"download failed: {url} ({last})")


def pick_image(queries, dest_path, used_titles=None, log=print):
    """Search Commons with each query in turn and save the best real photo to dest_path.

    Returns a credit dict. Raises ImageError when nothing usable is found.
    """
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    used_titles = used_titles if used_titles is not None else set()

    query_list = [q for q in (queries or []) if q and q.strip()]
    query_list += ["computer hardware", "motherboard"]

    for query in query_list:
        candidates = [c for c in search_commons(query) if _acceptable(c, used_titles)]
        ranked = sorted(
            ((_score(c, query), c) for c in candidates), key=lambda x: (x[0][1], x[0][0]), reverse=True
        )
        ranked = [(sc, c) for sc, c in ranked if sc[1]]  # only photos that match the query words
        tried = 0
        for (score, relevant), c in ranked:
            if tried >= 3:
                break
            tried += 1
            try:
                _download(c["image_url"], dest_path)
            except ImageError as e:
                log(f"  image download failed, trying next: {e}")
                continue
            used_titles.add(c["title"])
            credit = {
                "title": c["title"],
                "author": c["author"] or "Unknown author (Wikimedia Commons)",
                "license": c["license"],
                "license_url": c["license_url"],
                "page_url": c["page_url"],
                "query": query,
            }
            log(f"  photo: {c['title']} ({c['license']}) [query: {query}]")
            return credit
        time.sleep(0.3)

    raise ImageError(f"no usable Commons photo for queries: {queries}")


def short_credit(credit, max_author=34):
    """One-line on-screen credit."""
    author = credit.get("author") or "Wikimedia Commons"
    if len(author) > max_author:
        author = author[: max_author - 1].rstrip() + "…"
    return f"Photo: {author} / {credit.get('license', 'free license')} / Wikimedia Commons"


def credit_line(credit):
    """Credit line for the description and credits file."""
    return (
        f"\"{credit['title'].replace('File:', '', 1)}\" — {credit['author']} — "
        f"{credit['license']} — {credit['page_url']}"
    )

"""Build YouTube title, description (with chapters + photo credits + sources) and tags."""
from .config import CATEGORY_ID, CHANNEL_NAME
from .images import credit_line

BASE_TAGS = [
    "pc hardware",
    "linux",
    "computer hardware",
    "pc tech daily",
    "technology",
    "how it works",
]


def fmt_ts(seconds):
    s = int(round(seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


def build_metadata(topic, timeline, credits, duration):
    title = (topic.get("title") or "").strip()
    if len(title) <= 80:
        title = f"{title} | {CHANNEL_NAME}"
    title = title[:100]

    chapters = []
    for item in timeline:
        if item["kind"] == "outro":
            continue
        label = "Intro" if item["kind"] == "intro" else item["label"]
        chapters.append(f"{fmt_ts(item['start'])} {label}")

    lines = []
    summary = (topic.get("summary") or "").strip()
    if summary:
        lines += [summary, ""]
    lines.append("In this video:")
    for sec in topic.get("sections", []):
        lines.append(f"• {sec['heading']}")
    lines += ["", "CHAPTERS"]
    lines += chapters
    lines += ["", "PHOTOS (real photos and screenshots from Wikimedia Commons, no AI-generated images)"]
    for c in credits:
        lines.append("• " + credit_line(c))
    lines.append(
        "All photos are reused under their free licenses (CC BY, CC BY-SA, CC0 or public domain) "
        "with credit to the authors listed above."
    )

    sources = topic.get("sources") or []
    if sources:
        lines += ["", "SOURCES & FURTHER READING"]
        for s in sources:
            if isinstance(s, dict):
                label = (s.get("label") or "Source").strip()
                url = (s.get("url") or "").strip()
                lines.append(f"• {label} — {url}" if url else f"• {label}")
            else:
                lines.append(f"• {s}")

    tags = []
    seen = set()
    for t in list(topic.get("tags") or []) + BASE_TAGS:
        t = str(t).strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            tags.append(t)

    hashtags = [h for h in (topic.get("hashtags") or []) if h]
    if not hashtags:
        hashtags = ["#PCHardware", "#Linux", "#Tech"]

    lines += ["", "TOPICS: " + ", ".join(tags), "", " ".join(hashtags)]
    description = "\n".join(lines).strip()[:4900]

    # YouTube allows 500 characters of tags in total.
    kept, total = [], 0
    for t in tags:
        if total + len(t) + 1 > 470:
            break
        kept.append(t)
        total += len(t) + 1

    return {
        "title": title,
        "description": description,
        "tags": kept,
        "category_id": CATEGORY_ID,
        "category": "Science & Technology (28)",
        "duration_seconds": round(float(duration), 2),
        "chapters": chapters,
        "hashtags": hashtags,
    }

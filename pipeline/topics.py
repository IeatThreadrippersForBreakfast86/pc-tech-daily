"""Load topic scripts from topics/*.json and pick the next unused one."""
import json
import re
from pathlib import Path

from .config import TOPICS_DIR, MIN_SCRIPT_WORDS, MAX_SCRIPT_WORDS


class TopicError(Exception):
    pass


def load_topics(topics_dir=TOPICS_DIR):
    topics = []
    for f in sorted(Path(topics_dir).glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            raise TopicError(f"{f.name}: invalid JSON: {e}") from e
        data["_file"] = str(f)
        topics.append(data)
    return topics


def validate_topic(topic):
    errors = []
    slug = topic.get("slug")
    if not slug or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug or ""):
        errors.append("slug must be lowercase letters, digits and hyphens")
    if not topic.get("title"):
        errors.append("missing title")
    sections = topic.get("sections") or []
    if len(sections) < 4:
        errors.append("need at least 4 sections")
    words = 0
    for i, s in enumerate(sections, 1):
        if not s.get("heading"):
            errors.append(f"section {i}: missing heading")
        narration = (s.get("narration") or "").strip()
        if len(narration) < 120:
            errors.append(f"section {i}: narration is too short")
        words += len(narration.split())
        if not s.get("image_queries"):
            errors.append(f"section {i}: missing image_queries")
    if not (MIN_SCRIPT_WORDS <= words <= MAX_SCRIPT_WORDS):
        errors.append(f"narration is {words} words; expected {MIN_SCRIPT_WORDS}-{MAX_SCRIPT_WORDS}")
    if errors:
        raise TopicError(f"{topic.get('_file', slug)}: " + "; ".join(errors))
    return True


def find_topic(topics, ref):
    """Find a topic by slug, by number ("3" or "003"), or by exact file stem."""
    ref = str(ref).strip().lower()
    for t in topics:
        stem = Path(t["_file"]).stem.lower()
        if ref in (t["slug"].lower(), stem) or stem.split("-", 1)[0] == ref.zfill(3):
            return t
    raise TopicError(f"no topic matches '{ref}'. Use --list-topics to see the slugs.")


def pick_next_topic(state, topics=None):
    """Return the first topic (by number in the file name) that is not used yet."""
    topics = topics if topics is not None else load_topics()
    used = set(state.get("topics_used", []))
    for t in topics:
        if t["slug"] not in used:
            return t
    return None

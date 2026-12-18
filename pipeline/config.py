"""Shared settings and paths."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOPICS_DIR = ROOT / "topics"
STATE_FILE = ROOT / "state" / "state.json"
OUTPUT_DIR = ROOT / "output"
VIDEOS_DIR = ROOT / "videos"
ASSETS_DIR = ROOT / "assets"

CHANNEL_NAME = "PC Tech Daily"
CHANNEL_HANDLE_NOTE = "Every day at 4:00 AM Eastern"

TZ = "America/New_York"
PUBLISH_HOUR = 4  # 4:00 AM local time

VIDEO_W = 1280
VIDEO_H = 720
FPS = 30
CATEGORY_ID = "28"  # Science & Technology

# Text-to-speech (edge-tts). The voice is free and needs no API key.
TTS_VOICE = os.environ.get("TTS_VOICE", "en-US-AndrewNeural")
TTS_FALLBACK_VOICES = ["en-US-GuyNeural", "en-US-ChristopherNeural"]
TTS_RATE = os.environ.get("TTS_RATE", "+2%")

# Wikimedia Commons asks API clients to send a descriptive User-Agent.
USER_AGENT = (
    "PCTechDailyVideoBot/1.0 "
    "(https://github.com/IeatThreadrippersForBreakfast86/pc-tech-daily; mk8702mail@gmail.com)"
)

INTRO_SECONDS = 3.2
OUTRO_NARRATION = (
    "That's all for today. If you learned something, subscribe for a new PC hardware "
    "or Linux video every day at four A M Eastern. All photo credits and sources are "
    "in the description."
)

MAX_SCRIPT_WORDS = 700
MIN_SCRIPT_WORDS = 430

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ("GROQ_API_KEY", "GROQ_MODEL", "FISH_API_KEY", "FISH_VOICE_ID", "FISH_MODEL",
        "USER_TITLE", "SPEECH_LANG", "PORT")


def read_env(path):
    """Parse a simple KEY=value .env file. Real environment variables win."""
    vals = {}
    path = Path(path)
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            vals[key.strip()] = val.strip().strip('"').strip("'")
    for key in set(vals) | set(KEYS):
        if os.environ.get(key):
            vals[key] = os.environ[key]
    return vals


@dataclass
class Config:
    groq_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    fish_key: str = ""
    fish_voice: str = ""
    fish_model: str = "s1"
    user_title: str = "sir"
    speech_lang: str = "en-US"
    port: int = 8765


def load(path=None):
    v = read_env(path or ROOT / ".env")
    try:
        port = int(v.get("PORT") or 8765)
    except ValueError:
        port = 8765
    return Config(
        groq_key=v.get("GROQ_API_KEY", ""),
        groq_model=v.get("GROQ_MODEL") or "llama-3.3-70b-versatile",
        fish_key=v.get("FISH_API_KEY", ""),
        fish_voice=v.get("FISH_VOICE_ID", ""),
        fish_model=v.get("FISH_MODEL") or "s1",
        user_title=v.get("USER_TITLE") or "sir",
        speech_lang=v.get("SPEECH_LANG") or "en-US",
        port=port,
    )

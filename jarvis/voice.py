from . import net

FISH_URL = "https://api.fish.audio/v1/tts"


def speak(text, cfg, post=net.post):
    """Turn text into MP3 bytes with the Fish Audio voice in cfg.fish_voice."""
    return post(
        FISH_URL,
        {"Authorization": f"Bearer {cfg.fish_key}", "model": cfg.fish_model},
        {"text": text, "reference_id": cfg.fish_voice, "format": "mp3",
         "normalize": True, "latency": "balanced"},
        timeout=60,
        raw=True,
    )

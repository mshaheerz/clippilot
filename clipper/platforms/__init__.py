"""Where finished clips get posted. Every platform module has the same interface:

    upload(clip_file, meta, cfg) -> {"id": ..., "url": ...}
    status() -> (connected: bool, text)

`platforms:` in config.yaml switches each one on/off."""
import importlib

from ..common import log, progress

NAMES = ["youtube", "instagram", "facebook", "tiktok"]
LABELS = {"youtube": "YouTube Shorts", "instagram": "Instagram Reels",
          "facebook": "Facebook Page Reels", "tiktok": "TikTok"}
ACTORS = {"youtube": "YouTube API", "instagram": "Instagram API", "facebook": "Facebook API",
          "tiktok": "TikTok API"}


def get(name):
    return importlib.import_module(f".{name}", __name__)


def load_all():
    """Import every platform module now, at the start of a run. A run lasts long (downloads,
    Whisper, rendering); importing an uploader only at posting time could mix the old code
    already in memory with newer files on disk (that broke the 2026-12-08 uploads)."""
    from . import meta_connect  # noqa: F401
    return [get(n) for n in NAMES]


def settings(cfg, name):
    p = (cfg.get("platforms") or {}).get(name)
    if p is None:  # older config without a platforms block: YouTube only
        return {"enabled": name == "youtube"}
    return p if isinstance(p, dict) else {"enabled": bool(p)}


def enabled(cfg):
    return [n for n in NAMES if settings(cfg, n).get("enabled")]


def post_all(clip_file, meta, cfg, names=None, record=None):
    """Post one clip to every enabled platform. A failure on one never stops the others.
    record(platform, result_or_None, error_or_None) is called for each attempt."""
    results = {}
    for name in names if names is not None else enabled(cfg):
        progress(f"posting to {LABELS.get(name, name)}", meta.get("title", ""), actor=ACTORS.get(name, name))
        try:
            res = get(name).upload(clip_file, meta, cfg)
            results[name] = {"status": "ok", **res}
            log.info("[%s] posted: %s", name, res.get("url"))
            progress("posted", res.get("url") or "", 100, actor=ACTORS.get(name, name))
            if record:
                record(name, res, None)
        except Exception as e:  # noqa: BLE001 - keep going with the other platforms
            results[name] = {"status": "failed", "error": str(e)}
            log.error("[%s] post failed: %s", name, e)
            progress("FAILED", str(e)[:200], actor=ACTORS.get(name, name))
            if record:
                record(name, None, str(e))
    return results

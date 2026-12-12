"""Polite yt-dlp calls. YouTube answers "Sign in to confirm you're not a bot" (or HTTP 429) when
many requests come from one address in a short time; the block comes and goes. So: a pause between
requests, and for the downloads a clip needs, wait and try again. Bonus downloads (comments, 144p
copy) only use the pause: a run goes on without them."""
import re
import time

from .common import log, progress

PAUSE = {"sleep_interval_requests": 1}  # yt-dlp option: seconds between the requests of one call
GAP = 2.0                               # seconds between two yt-dlp calls
WAITS = (60, 180)                       # seconds to wait before try 2 and try 3
_last = {"t": 0.0}

_REFUSED = re.compile(r"not a bot|HTTP Error 429|Too Many Requests", re.I)
_TEMPORARY = re.compile(r"HTTP Error (403|5\d\d)|timed out|getaddrinfo|Connection (reset|aborted|refused)|"
                        r"Failed to resolve|Remote end closed|network is unreachable", re.I)


class Refused(Exception):
    """YouTube still refuses after the waits. Nothing is wrong with the video: try it another day."""


def is_refusal(e):
    return isinstance(e, Refused) or bool(_REFUSED.search(str(e)))


def is_temporary(e):
    """The download failed for a reason that has nothing to do with the video itself."""
    return is_refusal(e) or bool(_TEMPORARY.search(str(e)))


def pace():
    """Keep GAP seconds between two yt-dlp calls."""
    left = _last["t"] + GAP - time.monotonic()
    if 0 < left <= GAP:
        time.sleep(left)
    _last["t"] = time.monotonic()


def call(fn, waits=None):
    """Run fn() (one yt-dlp call); when YouTube refuses, wait and try again, then raise Refused.
    Every other error is passed on at once."""
    waits = WAITS if waits is None else waits
    for i in range(len(waits) + 1):
        pace()
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            if not is_refusal(e):
                raise
            if i == len(waits):
                raise Refused("YouTube refused the download (bot check), also after waiting") from None
            log.warning("YouTube asks for a bot check: waiting %d s, then try %d of %d", waits[i], i + 2,
                        len(waits) + 1)
            progress(f"YouTube refused: waiting {waits[i]} s before try {i + 2} of {len(waits) + 1}",
                     "too many requests in a short time", actor="yt-dlp")
            time.sleep(waits[i])

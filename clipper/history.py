"""Which source videos / channels were already used, from every record we have, so a video is
never clipped twice even if one record is lost (database reset, files moved):
  - clipper.db: sources, clips, uploads
  - data/used_videos.txt: append-only list, one "video_id<TAB>channel<TAB>iso time" per line
  - output/*.json and output file names (YYYY-MM-DD_N_<video_id>.mp4)"""
import datetime
import json
import re
from pathlib import Path

from .common import DATA, OUT, log

USED_FILE = DATA / "used_videos.txt"
_ID_IN_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}_\d+_([A-Za-z0-9_-]{11})$")


def remember(video_id, channel):
    """Append to the plain-text history (never rewritten, only appended)."""
    try:
        with open(USED_FILE, "a", encoding="utf-8") as f:
            f.write(f"{video_id}\t{(channel or '').replace(chr(9), ' ')}\t"
                    f"{datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}\n")
    except OSError as e:
        log.warning("could not write %s: %s", USED_FILE, e)


def _rows(con, sql):
    try:
        return con.execute(sql).fetchall()
    except Exception:  # noqa: BLE001 - older database without that table
        return []


def used_videos(con):
    ids = {r[0] for r in _rows(con, "select video_id from sources")}
    ids |= {r[0] for r in _rows(con, "select video_id from clips")}
    try:
        for ln in USED_FILE.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                ids.add(ln.split("\t")[0].strip())
    except OSError:
        pass
    for p in OUT.glob("*"):
        if p.suffix == ".json":
            try:
                vid = (json.loads(p.read_text(encoding="utf-8")).get("source") or {}).get("id")
                if vid:
                    ids.add(vid)
            except (OSError, ValueError):
                pass
        m = _ID_IN_NAME.match(p.stem)
        if m:
            ids.add(m.group(1))
    ids.discard(None)
    return ids


def clipped_videos(con):
    """Videos a clip was actually MADE from (database clips + output/ files). A link you paste
    is refused only for these: a video that was tried but gave no clip may be tried again."""
    ids = {r[0] for r in _rows(con, "select video_id from clips")}
    for p in OUT.glob("*"):
        if p.suffix == ".json":
            try:
                vid = (json.loads(p.read_text(encoding="utf-8")).get("source") or {}).get("id")
                if vid:
                    ids.add(vid)
            except (OSError, ValueError):
                pass
        m = _ID_IN_NAME.match(p.stem)
        if m:
            ids.add(m.group(1))
    ids.discard(None)
    return ids


def recent_channels(con, days):
    """Channels used in the last `days` days (lower-case names)."""
    if not days or days <= 0:
        return set()
    since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    out = set()

    def add(ch, when):
        try:
            t = datetime.datetime.fromisoformat(when)
            if t.tzinfo is None:
                t = t.replace(tzinfo=datetime.timezone.utc)
        except (TypeError, ValueError):
            return
        if ch and t >= since:
            out.add(ch.strip().lower())
    for ch, when in _rows(con, "select channel, used_at from sources"):
        add(ch, when)
    try:
        for ln in USED_FILE.read_text(encoding="utf-8").splitlines():
            parts = ln.split("\t")
            if len(parts) >= 3:
                add(parts[1], parts[2])
    except OSError:
        pass
    return out


def channel_clip_counts(con, days):
    """{channel (lower case): clips made from it in the last `days` days}, from the database and
    output/*.json (each clip counted once, by file name)."""
    if not days or days <= 0:
        return {}
    since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    seen, counts = set(), {}

    def add(fname, ch, when):
        if not ch or not fname or fname in seen:
            return
        try:
            t = datetime.datetime.fromisoformat(when)
            if t.tzinfo is None:
                t = t.replace(tzinfo=datetime.timezone.utc)
        except (TypeError, ValueError):
            return
        if t >= since:
            seen.add(fname)
            k = ch.strip().lower()
            counts[k] = counts.get(k, 0) + 1
    for f, ch, when in _rows(con, "select c.file, s.channel, c.created_at from clips c "
                                  "join sources s on s.video_id = c.video_id"):
        add(Path(f or "").name, ch, when)
    for p in OUT.glob("*.json"):
        m = re.match(r"^(\d{4}-\d{2}-\d{2})_", p.name)
        if not m:
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get("editor"):  # an edited copy (Editing page) of a clip already counted
            continue
        ch = (d.get("source") or {}).get("channel")
        add(p.with_suffix(".mp4").name, ch, m.group(1) + "T12:00:00")
    return counts

"""Cut history: every piece ever cut from a source video, so the same video can be clipped
again at a DIFFERENT moment instead of being refused.

Table `cuts` in data/clipper.db, indexed on the video, so a look-up is instant however long the
history grows:
  video_key  history id ("abc123XYZ_-" for YouTube, "kick:<id>", "twitch:<id>")
  video_id   the id used in file names (Kick/Twitch ids made file-safe)
  start, end seconds in the source video (NULL = used before, cuts unknown)
  file, title, hype (0-100 hype score), created_at
The first time it runs it fills itself from what is already there: the clips table, output/*.json
and data/used_videos.txt (those become "used, cuts unknown"). Nothing old is changed or removed."""
import json
import re
import sqlite3
from pathlib import Path

# clipper.common is imported inside the functions that need it: the web panel imports this module
# for read-only look-ups and must stay stdlib-only (no logging setup, no .env).

MARGIN = 5.0  # seconds around an old cut that a new clip may not touch either
_READY = set()  # ids of connections already checked (look-ups stay instant)


def ensure(con, force=False):
    """Create the table + indexes and, once, copy the history that already exists."""
    if id(con) in _READY and not force:
        return con
    from .common import log, now_iso
    con.execute("""create table if not exists cuts(
        id integer primary key autoincrement, video_key text not null, video_id text,
        start real, "end" real, file text, title text, hype real, created_at text)""")
    con.execute("create index if not exists cuts_key on cuts(video_key)")
    con.execute("create index if not exists cuts_vid on cuts(video_id)")
    con.execute("create unique index if not exists cuts_one on cuts(video_key, ifnull(start, -1), ifnull(\"end\", -1))")
    con.execute("create table if not exists meta(k text primary key, v text)")
    if not con.execute("select 1 from meta where k = 'cuts_migrated'").fetchone():
        n = _migrate(con)
        con.execute("insert or replace into meta values('cuts_migrated', ?)", (now_iso(),))
        log.info("cut history: copied %d earlier cut(s) / used videos into the cuts table", n)
    con.commit()
    _READY.add(id(con))
    return con


def _migrate(con):
    from .common import DATA, OUT
    n = 0
    keys = {}  # file-safe id -> history key, from output/*.json (Kick/Twitch)
    for p in sorted(OUT.glob("*.json")):
        try:
            meta = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        src, m = meta.get("source") or {}, meta.get("moment") or {}
        if not src.get("id") or meta.get("created") or src.get("platform") == "create":
            continue
        key = src.get("key") or src["id"]
        keys[src["id"]] = key
        if m.get("start") is not None and m.get("end") is not None:
            n += _insert(con, key, src["id"], m["start"], m["end"], str(p.with_suffix(".mp4")), meta.get("title"),
                         m.get("hype_score"), _date_of(p))
    try:
        rows = con.execute('select video_id, start, "end", file, title, created_at from clips').fetchall()
    except Exception:  # noqa: BLE001 - very old database without the table
        rows = []
    for vid, a, b, f, title, when in rows:
        if vid and a is not None and b is not None:
            n += _insert(con, keys.get(vid, vid), vid, a, b, f, title, None, when)
    try:
        lines = (DATA / "used_videos.txt").read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for ln in lines:
        parts = ln.split("\t")
        key = parts[0].strip()
        if key and not con.execute("select 1 from cuts where video_key = ? or video_id = ? limit 1",
                                   (key, key)).fetchone():
            n += _insert(con, key, _safe(key.split(":", 1)[-1]), None, None, None, None, None,
                         parts[2].strip() if len(parts) > 2 else None)
    return n


def _date_of(p):
    m = re.match(r"^(\d{4}-\d{2}-\d{2})_", Path(p).name)
    return m.group(1) + "T12:00:00" if m else None


def _safe(vid):
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(vid))[:40]


def _insert(con, key, vid, a, b, f, title, hype, when):
    from .common import now_iso
    cur = con.execute('insert or ignore into cuts(video_key, video_id, start, "end", file, title, hype, created_at)'
                      " values(?,?,?,?,?,?,?,?)",
                      (key, vid, None if a is None else round(float(a), 2), None if b is None else round(float(b), 2),
                       f, title, hype, when or now_iso()))
    return cur.rowcount


def add(con, v, moment, file=None, title=None):
    """Remember one cut made from source video v (the run's candidate dict)."""
    ensure(con, force=True)
    _insert(con, v.get("key") or v["id"], v["id"], moment["start"], moment["end"], file, title,
            moment.get("hype_score"), None)
    con.commit()


def for_video(con, *ids):
    """Known cuts of a video (any of its ids), oldest first: [{start, end, file, title, hype, created_at}].
    Videos only known as "used, cuts unknown" give []."""
    ensure(con)
    ids = [i for i in dict.fromkeys(ids) if i]
    if not ids:
        return []
    try:
        rows = _rows(con, ids)
    except sqlite3.OperationalError:  # a new database where the table isn't made yet
        ensure(con, force=True)
        rows = _rows(con, ids)
    seen, out = set(), []
    for a, b, f, t, hy, when in rows:
        if (a, b) in seen:
            continue
        seen.add((a, b))
        out.append({"start": a, "end": b, "file": f, "title": t, "hype": hy, "created_at": when})
    return out


def lookup(con, ids):
    """Read-only look-up for the web panel: like for_video but never creates or changes anything."""
    ids = [i for i in dict.fromkeys(ids) if i]
    try:
        rows = _rows(con, ids) if ids else []
    except sqlite3.OperationalError:  # no cut history yet
        return []
    seen, out = set(), []
    for a, b, f, t, hy, when in rows:
        if (a, b) not in seen:
            seen.add((a, b))
            out.append({"start": a, "end": b, "file": Path(f).name if f else None, "title": t, "hype": hy,
                        "created_at": when})
    return out


def _rows(con, ids):
    q = ",".join("?" * len(ids))
    return con.execute(f'select start, "end", file, title, hype, created_at from cuts where start is not null and '
                       f'(video_key in ({q}) or video_id in ({q})) order by start', ids + ids).fetchall()


def overlaps(a, b, cuts, margin=MARGIN):
    """True if a-b touches an earlier cut (with `margin` seconds around it)."""
    return any(a < c["end"] + margin and b > c["start"] - margin for c in cuts)


def drop_used(windows, cuts, margin=MARGIN):
    """Hype windows [(a, b, score)] that don't touch an earlier cut."""
    return [w for w in windows if not overlaps(w[0], w[1], cuts, margin)]


def ids_from_url(url):
    """Possible ids of a pasted link, for a look-up without opening it."""
    url = str(url or "").strip()
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})", url)
    if m:
        return [m.group(1)]
    tail = [p for p in re.split(r"[/?#&=]", url.split("://", 1)[-1]) if p][1:]
    out = []
    for p in reversed(tail):
        if len(p) >= 6 and re.search(r"\d", p):
            out += [p, _safe(p)]
            for plat in ("kick", "twitch"):
                out.append(f"{plat}:{p}")
            break
    return out


def describe(cuts, hms):
    """'3:10-3:55, 12:00-12:40' for the log and Claude."""
    return ", ".join(f"{hms(c['start'])}-{hms(c['end'])}" for c in cuts)

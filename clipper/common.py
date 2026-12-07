import json, os, sqlite3, datetime, logging
from pathlib import Path
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "output"
WORK = ROOT / "work"
for d in (DATA, OUT, WORK):
    d.mkdir(exist_ok=True)
load_dotenv(ROOT / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler(DATA / "clipper.log", encoding="utf-8")],
)
log = logging.getLogger("clipper")


LANG_NAMES = {"en": "English", "ml": "Malayalam"}


def load_config():
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # "languages" replaces the older english_only switch; empty list = any language
    if "languages" not in cfg:
        cfg["languages"] = ["en"] if cfg.get("english_only") else []
    cfg["languages"] = [str(l).lower() for l in cfg.get("languages") or []]
    return cfg


def db():
    con = sqlite3.connect(DATA / "clipper.db")
    con.execute("""create table if not exists sources(
        video_id text primary key, title text, channel text, url text, license text,
        views integer, used_at text)""")
    con.execute("""create table if not exists clips(
        id integer primary key autoincrement, video_id text, start real, "end" real,
        title text, description text, file text, youtube_id text, publish_at text,
        created_at text)""")
    con.execute("""create table if not exists uploads(
        id integer primary key autoincrement, clip_id integer, platform text, remote_id text,
        url text, status text, error text, created_at text)""")
    # older databases: copy YouTube ids that were stored on the clip row
    con.execute("""insert into uploads(clip_id, platform, remote_id, url, status, created_at)
        select id, 'youtube', youtube_id, 'https://youtube.com/shorts/' || youtube_id, 'ok', created_at
        from clips where youtube_id is not null and youtube_id != '' and id not in
        (select clip_id from uploads where platform = 'youtube')""")
    con.commit()
    return con


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

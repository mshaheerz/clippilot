"""Daily run: find -> transcribe -> AI picks moments -> render 9:16 -> upload."""
import argparse, datetime, json, shutil, sys
from .common import load_config, db, log, OUT, WORK, DATA, now_iso, progress, progress_reset
from . import discover, media, ai, platforms, runlock, history


def build_description(clip, v):
    tags = " ".join("#" + h.strip("#").replace(" ", "") for h in clip.get("hashtags", []))
    return (f"{clip.get('description', '')}\n\n"
            f"Original video: \"{v['title']}\" by {v['channel']}\n{v['url']}\n"
            f"Credit: {v['channel']} {v.get('channel_url') or ''}\n"
            f"License: {v['license'] or 'see original'}\n"
            f"Clip edited with captions and commentary.\n\n{tags} #shorts")


def run(args):
    cfg = load_config()
    con = db()
    target = args.count or cfg["clips_per_day"]
    used = history.used_videos(con)  # db + data/used_videos.txt + output/ files
    recent = history.recent_channels(con, cfg.get("channel_cooldown_days", 7))
    if args.video:
        used, recent = set(), set()
    vids = discover.find_candidates(cfg, used, recent) if not args.video else None
    if args.discover_only:
        discover.print_report()
        return 0 if vids else 1
    if args.video:
        import yt_dlp
        info = yt_dlp.YoutubeDL({"quiet": True}).extract_info(args.video, download=False)
        vids = [{"id": info["id"], "title": info["title"], "channel": info.get("channel"),
                 "channel_url": info.get("channel_url"), "url": info["webpage_url"],
                 "license": info.get("license") or "", "views": info.get("view_count") or 0,
                 "duration": info.get("duration") or 0}]
    if not vids:
        log.error("no suitable videos found today; try more search_topics in config.yaml")
        return 1

    made = []
    today = datetime.date.today().isoformat()
    for v in vids:
        if len(made) >= target:
            break
        log.info("working on: %s (%s)", v["title"], v["url"])
        progress("picked a video", f"{v['title']} by {v['channel']}")
        wd = WORK / v["id"]
        wd.mkdir(exist_ok=True)
        try:
            audio = media.download_audio(v["id"], wd)
            words, lang = media.transcribe(audio, cfg.get("whisper_model", "small"), cfg["languages"],
                                           {"ml": cfg.get("whisper_model_ml", "small")},
                                           int(cfg.get("ml_max_minutes", 15) * 60))
            if len(words) < 80:
                log.info("too little speech, skipping")
                raise StopIteration
            moments = ai.pick_moments(cfg, v, media.transcript_lines(words), max(2, target - len(made)), lang)
        except StopIteration:
            moments = []
        except media.WrongLanguage as e:
            log.info("skip (spoken language is %s, allowed: %s)", e, cfg["languages"])
            moments = []
        except Exception as e:
            log.exception("failed on %s: %s", v["id"], e)
            moments = []
        con.execute("insert or replace into sources values(?,?,?,?,?,?,?)",
                    (v["id"], v["title"], v["channel"], v["url"], v["license"], v["views"], now_iso()))
        con.commit()
        history.remember(v["id"], v["channel"])  # second, append-only record of used videos
        # one clip per source video keeps channel variety (and lowers reuse per creator)
        for m in moments[:1 if len(vids) > 1 else target]:
            if len(made) >= target:
                break
            n = len(made) + 1
            try:
                pad = 0.25
                raw = media.download_section(v["id"], max(0, m["start"] - pad), m["end"] + pad,
                                             wd / f"raw{n}.mp4", f"downloading clip {n} of {target}")
                ass = wd / f"subs{n}.ass"
                # Malayalam: the transcript is an English translation, so no spoken captions
                media.write_ass(words if lang != "ml" else [], m["start"] - pad, m["end"] + pad, m["hook"], ass,
                                f"Credit: {v['channel']} (YouTube)", lang)
                out = OUT / f"{today}_{n}_{v['id']}.mp4"
                media.render_vertical(raw, ass, out, f"rendering clip {n} of {target} (9:16 + captions)",
                                      m["end"] - m["start"] + 2 * pad)
            except Exception as e:
                log.exception("render failed: %s", e)
                continue
            desc = build_description(m, v)
            meta = {"file": str(out), "title": m["title"], "description": desc, "source": v, "moment": m}
            out.with_suffix(".json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
            made.append(meta)
            log.info("clip ready: %s  -> %s", m["title"], out)
        if not args.keep:
            shutil.rmtree(wd, ignore_errors=True)

    if not made:
        log.error("no clips produced")
        return 1

    for meta in made:
        cur = con.execute("insert into clips(video_id,start,\"end\",title,description,file,youtube_id,publish_at,"
                          "created_at) values(?,?,?,?,?,?,?,?,?)",
                          (meta["source"]["id"], meta["moment"]["start"], meta["moment"]["end"], meta["title"],
                           meta["description"], meta["file"], None, None, now_iso()))
        meta["clip_id"] = cur.lastrowid
    con.commit()

    names = platforms.enabled(cfg) if cfg.get("upload", True) and not args.no_upload else []
    if names:
        log.info("posting to: %s", ", ".join(names))
    else:
        log.info("posting is off (--no-upload, upload: false, or no platform enabled)")
    spacing = cfg.get("publish_spacing_hours", 6)
    for i, meta in enumerate(made):
        if not names:
            break
        meta["publish_at"] = None
        if i > 0 and cfg.get("privacy") == "public":  # YouTube: schedule later clips of the day
            t = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=spacing * i)
            meta["publish_at"] = t.strftime("%Y-%m-%dT%H:%M:%SZ")

        def record(name, res, err, meta=meta):
            con.execute("insert into uploads(clip_id,platform,remote_id,url,status,error,created_at)"
                        " values(?,?,?,?,?,?,?)",
                        (meta["clip_id"], name, res and res.get("id"), res and res.get("url"),
                         "ok" if res else "failed", err, now_iso()))
            if name == "youtube" and res:
                con.execute("update clips set youtube_id=?, publish_at=? where id=?",
                            (res["id"], meta["publish_at"], meta["clip_id"]))
            con.commit()

        meta["posted"] = platforms.post_all(meta["file"], meta, cfg, names, record)
        ok = [n for n, r in meta["posted"].items() if r["status"] == "ok"]
        log.info("clip %s: posted to %s; failed: %s", meta["title"], ", ".join(ok) or "none",
                 ", ".join(n for n in meta["posted"] if n not in ok) or "none")
    log.info("done: %d clip(s)", len(made))
    return 0


def main():
    p = argparse.ArgumentParser(description="ClipPilot: daily AI short-clip maker")
    p.add_argument("--no-upload", action="store_true", help="make clips but don't upload")
    p.add_argument("--count", type=int, help="override clips_per_day")
    p.add_argument("--video", help="use this YouTube URL instead of searching")
    p.add_argument("--keep", action="store_true", help="keep work files")
    p.add_argument("--discover-only", action="store_true",
                   help="only search + screen videos and list what would be picked (no download, no upload)")
    p.add_argument("--login", action="store_true", help="only connect your YouTube account")
    p.add_argument("--connect-meta", action="store_true",
                   help="connect Instagram + Facebook Page (paste a Graph API Explorer token)")
    p.add_argument("--connect-tiktok", action="store_true", help="connect TikTok (opens a browser login)")
    p.add_argument("--catch-up", metavar="HH:MM",
                   help="(used by the Linux/macOS @reboot job) run only if today's HH:MM run was missed")
    a = p.parse_args()
    if a.login or a.connect_meta or a.connect_tiktok:
        try:
            if a.login:
                msg = platforms.get("youtube").connect()
            elif a.connect_meta:
                from .platforms import meta_connect
                msg = meta_connect.connect_cli()
            else:
                msg = platforms.get("tiktok").connect()
        except Exception as e:  # noqa: BLE001
            log.error("connect failed: %s", e)
            print(f"Connect failed: {e}")
            return 1
        log.info(msg)
        print(msg)
        return 0
    if a.catch_up:
        now = datetime.datetime.now()
        h, m = map(int, a.catch_up.split(":"))
        last = _read_last_run().get("start", "")
        if now.time() < datetime.time(h, m) or last[:10] == now.date().isoformat():
            return 0  # not due yet, or already ran today
    busy = runlock.acquire(what="run")
    if busy:  # another run (schedule, panel or command line) is going: don't start a second one
        msg = (f"Another ClipPilot run is already going (started {busy.get('started')}, "
               f"process {busy.get('pid')}). Not starting a second one.")
        log.warning(msg)
        print(msg)
        return 3
    try:
        return _run_locked(a)
    finally:
        runlock.release()


def _run_locked(a):
    if a.discover_only:  # a look only: don't count as today's run (catch-up uses last_run.json)
        progress_reset()
        progress("discovery only: searching and screening videos", "nothing is downloaded or posted")
        code = run(a)
        progress("finished (discovery only)", "", 100, running=False)
        return code
    _write_last_run(start=datetime.datetime.now().isoformat(timespec="seconds"), running=True)
    progress_reset()
    progress("starting the daily run", "--no-upload: clips only" if a.no_upload else "")
    code = 1
    try:
        code = run(a)
    finally:
        crashed = sys.exc_info()[0] is not None
        progress("stopped with an error (see the Logs tab)" if crashed else "finished" if code == 0
                 else "finished: no clips made", "", 100, running=False)
        prev = _read_last_run()
        _write_last_run(start=prev.get("start"), running=False, code=code,
                        end=datetime.datetime.now().isoformat(timespec="seconds"))
    return code


LAST_RUN = DATA / "last_run.json"


def _read_last_run():
    try:
        return json.loads(LAST_RUN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_last_run(**kw):
    LAST_RUN.write_text(json.dumps(kw), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())

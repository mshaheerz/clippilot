"""Daily run: find -> transcribe -> AI picks moments -> render 9:16 -> upload."""
import argparse, datetime, json, re, shutil, sys
from .common import load_config, db, log, OUT, WORK, DATA, now_iso, progress, progress_reset
from . import discover, media, ai, platforms, runlock, history, signals, creators, blocklist, linkqueue, audiosig, tagging, cuts, reframe, thumbpick, ytfetch, story

# Load every module of the run now (uploaders included), not hours later when posting: a long
# run must use one consistent version of the code even if files are updated meanwhile.
platforms.load_all()


def build_description(clip, v):
    tags = tagging.description_tags({"moment": clip, "source": v})
    where = creators.LABEL.get(v.get("platform") or "youtube", "")
    short = "A shortened version of the story: watch the original for all of it.\n" if len(clip.get("parts") or ()) > 1 else ""
    return (f"{clip.get('description', '')}\n\n"
            f"Original {'stream/clip' if v.get('allowlisted') else 'video'}: \"{v['title']}\" by {v['channel']}"
            f"{' on ' + where if where and where != 'YouTube' else ''}\n{v['url']}\n"
            f"Credit: {v['channel']} {v.get('channel_url') or ''}\n"
            f"License: {v['license'] or 'see original'}\n"
            f"{short}Clip edited with captions and commentary.\n\n{tags}")


def run(args):
    con = db()
    try:
        return _run(args, con)
    finally:
        con.close()  # don't leave clipper.db open (Windows keeps open files locked)


class Skip(Exception):
    """A link that can't be clipped (blocked channel, already used, ...): the message says why."""


class Later(Skip):
    """The link is fine but can't be read right now (YouTube refused, no network): a queued link stays."""


def video_from_url(url, cfg, used=()):
    """A pasted / queued link -> the candidate dict the run works on. Raises Skip with the reason
    when the channel is blocked, or a clip was already made from it and `used` lists it (the run
    passes nothing here: a video clipped before is cut again at a DIFFERENT moment, see cuts.py)."""
    import yt_dlp
    try:
        y = yt_dlp.YoutubeDL({**ytfetch.PAUSE, "quiet": True, "no_warnings": True})
        info = ytfetch.call(lambda: y.extract_info(url, download=False))
    except Exception as e:  # noqa: BLE001
        raise (Later if ytfetch.is_temporary(e) else Skip)(f"couldn't read the link ({str(e).splitlines()[0][:160]})") from None
    if info.get("_type") == "playlist" or not info.get("id"):
        raise Skip("that link is a playlist or channel, not one video")
    hit = blocklist.match(info, cfg.get("blocked_channels"))
    if hit:
        raise Skip(f"its channel is on blocked_channels ({hit})")
    ek = (info.get("extractor_key") or "youtube").lower()
    platform = "youtube" if "youtube" in ek else ek.replace("vod", "").replace("clips", "")
    v = {"id": info["id"], "title": info.get("title") or info["id"], "channel": info.get("channel") or info.get("uploader"),
         "channel_url": info.get("channel_url") or info.get("uploader_url"), "url": info.get("webpage_url") or url,
         "license": info.get("license") or "", "views": info.get("view_count") or 0,
         "duration": info.get("duration") or 0, "heatmap": info.get("heatmap"),
         "was_live": bool(info.get("was_live")), "platform": platform, "found_by": "your link"}
    if platform != "youtube":
        v["key"] = creators.key(platform, v["id"])
        v["id"] = re.sub(r"[^A-Za-z0-9_-]", "_", str(v["id"]))[:40]
    if (v.get("key") or v["id"]) in used or v["id"] in used:
        raise Skip("a clip was already made from this video (see output/ and the clip history)")
    if info.get("is_live"):
        raise Skip("the stream is still live; try again when it has ended")
    return v


def _queued(cfg, used):
    """Links from the queue (web panel: Add to queue), in order, as (queue item, video or None, why)."""
    for item in linkqueue.load():
        try:
            v = video_from_url(item["url"], cfg, used)
            v["queue_id"] = item["id"]
            yield item, v, None
        except Later as e:
            log.info("queued link stays in the queue for the next run (%s): %s", e, item["url"])
            progress("queued link kept for the next run: " + str(e), item["url"])
        except Skip as e:
            yield item, None, str(e)


def _run(args, con):
    cfg = load_config()
    target = args.count or cfg["clips_per_day"]
    used = history.used_videos(con)  # db + data/used_videos.txt + output/ files: the search never retries these
    cuts.ensure(con)  # per-video cut history (pasted / queued links are cut again at a new moment)
    per_channel = history.channel_clip_counts(con, discover.channel_limit(cfg)[1])  # clips per channel lately
    trending = getattr(args, "trending", False) is True
    topic = getattr(args, "topic", None)
    topic = topic.strip() if isinstance(topic, str) and topic.strip() else None
    if args.video:
        try:
            one = video_from_url(args.video, cfg)
        except Skip as e:
            log.error("not clipping %s: %s", args.video, e)
            progress("skipped: " + str(e), args.video)
            return 1
        sources, single = iter([one]), True
    elif trending or topic:  # 🔥 Find trending / Find & clip: their own search, the queue is not touched
        target = args.count or 1
        if trending:
            vids = discover.find_trending(cfg, used, per_channel)
        else:
            vids = discover.find_topic(cfg, topic, used, per_channel, getattr(args, "include_non_cc", False) is True)
        if not vids:
            return 1
        sources, single = iter(vids), len(vids) == 1
    elif args.discover_only:
        for item, v, why in _queued(cfg, ()):  # a look only: the queue is not touched
            discover.REPORT.append({"title": (v or {}).get("title") or item["url"], "channel": (v or {}).get("channel") or "?",
                                    "verdict": "queued: clipped first" if v else f"queued, but skip: {why}"})
        report = list(discover.REPORT)
        vids = discover.find_candidates(cfg, used, per_channel)
        discover.REPORT[:0] = report
        discover.print_report()
        return 0 if vids or any(r["verdict"].startswith("queued: clipped") for r in report) else 1
    else:
        sources, single = None, False

    def from_queue_then_search():
        nonlocal single
        for item, v, why in _queued(cfg, ()):
            if len(made) >= target:
                return
            if not v:
                log.info("queued link skipped (%s): %s", why, item["url"])
                progress("queued link skipped: " + why, item["url"])
                linkqueue.remove(item_id=item["id"])
                continue
            progress("clipping a queued link first", f"{v['title']} by {v['channel']}")
            yield v
        if len(made) >= target:
            return
        vids = discover.find_candidates(cfg, used, per_channel)
        if not vids:
            log.error("no suitable videos found today; try more search_topics in config.yaml")
        single = len(vids) == 1
        yield from vids

    made, tried, refused = [], 0, 0
    if sources is None:
        sources = from_queue_then_search()
    max_tries = 1 if args.video else max(1, int(cfg.get("max_videos_per_run", 6)))
    today = datetime.date.today().isoformat()
    for v in sources:
        if len(made) >= target:
            break
        if refused >= 2:  # two videos in a row, each after the waits: more tries only make it worse
            log.error("YouTube keeps refusing downloads (bot check), stopping this run; try again in a few hours")
            progress("stopped: YouTube keeps refusing downloads", "try again in a few hours")
            break
        queued = bool(v.get("queue_id"))
        if tried >= max_tries and not queued:  # your queued links never count against the limit
            log.info("tried %d videos (max_videos_per_run), stopping with %d clip(s)", tried, len(made))
            progress(f"tried {tried} videos (the maximum per run)", f"{len(made)} of {target} clip(s) made")
            break
        if not queued:
            tried += 1
        key = v.get("key") or v["id"]
        log.info("working on: %s (%s)", v["title"], v["url"])
        progress("your queued link" if queued else f"picked video {tried} (max {max_tries})",
                 f"{v['title']} by {v['channel']}"
                 + (f", {len(made)} of {target} clips made so far" if made else ""))
        prev = cuts.for_video(con, key, v["id"])  # earlier cuts of this video: cut a different moment
        v["previous_cuts"] = prev
        if prev:
            log.info("already clipped %d time(s): %s; looking for a different moment", len(prev),
                     cuts.describe(prev, ai._hms))
            progress(f"already clipped {len(prev)} time(s): looking for a different moment",
                     "earlier cuts: " + cuts.describe(prev, ai._hms))
            if ((v.get("duration") or 0) <= cfg["clip_max_seconds"] + 5  # a short clip is used whole
                    or story.told(cfg, v, prev)):  # its whole story is already a Short
                _all_done(v, prev, queued)
                continue
        wd = WORK / re.sub(r"[^A-Za-z0-9_-]", "_", key)[:60]
        wd.mkdir(exist_ok=True)
        lang, used_sig = None, []
        found = -1  # moments Claude found (-1: never got that far)
        later = None  # a failure that is not the video's fault: it stays usable for another run
        try:
            words, lang, windows, used_sig, notes, hype = _listen(cfg, v, wd)
            moments = ai.pick_moments(cfg, v, media.transcript_lines(words),
                                      max(2, target - len(made)) + min(len(prev), 3), lang,
                                      windows, used_sig, notes, words, hype["strict"], avoid=prev,
                                      whole=hype.get("whole", True))
            found = len(moments)
            # the whole story is a new clip even when one moment of it was cut before
            moments = [m for m in moments if m.get("parts") or not cuts.overlaps(m["start"], m["end"], prev)]
            for m in moments:
                m["signals"] = used_sig or ["transcript only"]
                if m.get("parts"):
                    story.snap(m, wd / "audio.m4a", v.get("duration") or m["end"])
                    m["hype_score"], m["hype_parts"] = signals.moment_score(
                        story.splice(hype["parts"], m["parts"]), 0, m["seconds"], m.get("score"))
                else:
                    m["hype_score"], m["hype_parts"] = signals.moment_score(hype["parts"], m["start"], m["end"],
                                                                            m.get("score"))
                log.info("hype score %s for %s-%s (%s)", m["hype_score"], ai._hms(m["start"]), ai._hms(m["end"]),
                         ", ".join(f"{k} {val:g}" for k, val in m["hype_parts"].items()) or "no signals")
            moments.sort(key=lambda m: m.get("hype_score") or 0, reverse=True)
        except StopIteration:
            moments = []
        except media.WrongLanguage as e:
            log.info("skip (spoken language is %s, allowed: %s)", e, cfg["languages"])
            moments = []
        except Exception as e:
            if ytfetch.is_temporary(e):
                later = e
                log.error("failed on %s: %s", v["id"], e)
            else:
                log.exception("failed on %s: %s", v["id"], e)
            moments = []
        if prev and not moments and found >= 0:
            _all_done(v, prev, False, found)
        n_before = len(made)
        # one clip per source video keeps channel variety (and lowers reuse per creator)
        for m in moments[:target if (args.video or single) else 1]:
            if len(made) >= target:
                break
            n = len(made) + 1
            try:
                parts = m.get("parts")  # the whole story: several parts joined into one Short
                pad = 0 if parts else 0.25
                seconds = m["seconds"] if parts else m["end"] - m["start"] + 2 * pad
                if parts:
                    full = media.download_video(v["url"], wd, f"downloading the video for clip {n} of {target}")
                    raw = story.build(full, parts, wd / f"raw{n}.mp4")
                else:
                    raw = media.download_section(v["url"], max(0, m["start"] - pad), m["end"] + pad,
                                                 wd / f"raw{n}.mp4", f"downloading clip {n} of {target}")
                ass = wd / f"subs{n}.ass"
                # Malayalam: the transcript is an English translation, so no spoken captions
                cap_words, c0, c1 = (words if lang != "ml" else []), m["start"] - pad, m["end"] + pad
                if parts:
                    cap_words, c0, c1 = story.remap(cap_words, parts), 0.0, seconds
                if lang != "ml":
                    try:  # time the captions on the cut itself: the long transcript can drift ~1 s
                        cw = media.clip_words(raw, cfg.get("whisper_model", "base"), lang)
                        if cw:
                            cap_words, c0, c1 = cw, 0.0, seconds
                    except Exception as e:  # noqa: BLE001 - fall back to the long transcript
                        log.warning("caption re-timing failed, using the full transcript: %s", e)
                plan = reframe.plan_for(raw, cfg.get("reframe", "auto"))
                media.write_ass(cap_words, c0, c1, m["hook"], ass,
                                f"Credit: {v['channel']} ({creators.LABEL.get(v.get('platform') or 'youtube')})", lang,
                                media.caption_layout(plan))
                out = _free_name(today, n, v["id"])  # a 2nd cut of the same video on the same day
                media.render_vertical(raw, ass, out, f"rendering clip {n} of {target} (9:16 + captions)",
                                      seconds, cfg.get("reframe", "auto"), plan)
            except Exception as e:
                if ytfetch.is_temporary(e):
                    later = e
                    log.error("clip download failed: %s", e)
                    if ytfetch.is_refusal(e):
                        break
                else:
                    log.exception("render failed: %s", e)
                continue
            desc = build_description(m, v)
            src = {k: val for k, val in v.items() if k != "previous_cuts"}
            meta = {"file": str(out), "title": m["title"], "description": desc, "source": src, "moment": m}
            try:  # cover: the sharpest, most expressive frame near the clip's hype peak -> <clip>.jpg
                progress(f"picking the thumbnail of clip {n}")
                curve = (thumbpick.hype_curve(story.splice(hype.get("parts"), parts), 0, seconds) if parts else
                         thumbpick.hype_curve(hype.get("parts"), m["start"] - pad, m["end"] + pad))
                th = thumbpick.make_cover(out, curve)
                if th:
                    if curve:
                        th["hype"] = [round(x, 3) for x in curve]
                    meta["thumbnail"] = th
                    log.info("thumbnail at %.2f s (score %s, %s)", th["t"], th["score"], th["parts"])
            except Exception as e:  # noqa: BLE001 - a cover is a bonus, the clip is done
                log.warning("thumbnail pick failed: %s", e)
            out.with_suffix(".json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
            made.append(meta)
            log.info("clip ready: %s  -> %s  (virality %s, hook %s; signals: %s)", m["title"], out,
                     m.get("score"), m.get("hook_strength"), ", ".join(m.get("signals") or []))
            progress(f"clip {n} ready", f"{m['title']} | signals: {', '.join(m.get('signals') or [])}")
        if not args.keep:
            shutil.rmtree(wd, ignore_errors=True)
        refused = refused + 1 if later and ytfetch.is_refusal(later) and len(made) == n_before else 0
        if later and len(made) == n_before:
            log.info("not marked as used, a later run can try it again: %s", v["title"])
            progress("download failed: video kept for a later run", v["title"])
            if refused and not queued:
                tried -= 1  # a refused video doesn't use up one of the tries
            continue
        if queued:  # tried once: it leaves the queue whatever happened (the log says why)
            linkqueue.remove(item_id=v["queue_id"])
        con.execute("insert or replace into sources values(?,?,?,?,?,?,?)",
                    (key, v["title"], v["channel"], v["url"], v["license"], v["views"], now_iso()))
        con.commit()
        history.remember(key, v["channel"])  # second, append-only record of used videos

    if not made:
        log.error("no clips produced")
        return 1
    return _post(made, cfg, con, args.no_upload)


def _all_done(v, prev, queued, found=0):
    """Every good moment of this video is already a clip: say so (log + feed) and move on."""
    if queued:
        linkqueue.remove(item_id=v["queue_id"])
    msg = f"all good moments already clipped ({len(prev)} cut{'s' if len(prev) != 1 else ''})"
    detail = (f"{v['title']}: earlier cuts {cuts.describe(prev, ai._hms)}"
              + (f"; the {found} moment(s) found again overlap them" if found else "; no other good moment found"))
    log.info("skip %s: %s", msg, detail)
    progress("skipped: " + msg, detail)


def _free_name(today, n, vid):
    """output/<date>_<n>_<id>.mp4 that doesn't exist yet."""
    while (OUT / f"{today}_{n}_{vid}.mp4").exists():
        n += 1
    return OUT / f"{today}_{n}_{vid}.mp4"


def _post(made, cfg, con, no_upload=False, only=None):
    """Save the clips in the database (unless already there) and post them to every enabled platform
    (only=<platform>: to that one platform, even if its switch is off: you pressed its button)."""
    for meta in made:
        if meta.get("clip_id"):
            continue
        cur = con.execute("insert into clips(video_id,start,\"end\",title,description,file,youtube_id,publish_at,"
                          "created_at) values(?,?,?,?,?,?,?,?,?)",
                          (meta["source"]["id"], meta["moment"]["start"], meta["moment"]["end"], meta["title"],
                           meta["description"], meta["file"], None, None, now_iso()))
        meta["clip_id"] = cur.lastrowid
        try:  # the cut history (a later run on the same video picks a different moment)
            cuts.add(con, meta["source"], meta["moment"], meta["file"], meta["title"])
        except Exception as e:  # noqa: BLE001 - never block posting
            log.warning("could not save the cut history: %s", e)
    con.commit()

    if only:  # the panel's per-platform Upload button: just this one platform
        names = [only]
    elif not cfg.get("auto_upload", True) and not no_upload and cfg.get("upload", True):
        names = []
        log.info("auto upload is off: clips wait in the Editing inbox (upload them from the panel)")
    else:
        names = platforms.enabled(cfg) if cfg.get("upload", True) and not no_upload else []
    if names:
        log.info("posting to: %s", ", ".join(names))
    elif cfg.get("auto_upload", True) or no_upload:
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


def _top(v, arr, min_s, max_s, n):
    """Hottest windows, skipping parts already clipped from this video (the next best ones instead)."""
    prev = v.get("previous_cuts") or []
    return cuts.drop_used(signals.top_windows(arr, min_s, max_s, n + len(prev)), prev)[:n]


def _scan_long(cfg, v, wd, dur, nwin):
    """A long stream without viewer signals that you asked for: download its smallest copy with
    sound, measure loudness / laughter / scene cuts over the whole stream (in pieces) and return
    (local file, hype windows, parts, names). Only the audio around those windows is transcribed."""
    progress("no viewer signals: scanning the whole stream for loud / lively moments",
             f"{ai._hms(dur)} long", actor="ClipPilot")
    small = media.download_small(v["url"], wd)
    scenes = float(cfg.get("weight_scenes", 0.3)) > 0
    mparts, mused = audiosig.media_parts(cfg, small, dur, small if scenes else None)
    windows = []
    if mparts:
        windows = _top(v, signals.combine(mparts, dur), cfg["clip_min_seconds"],
                                      cfg["clip_max_seconds"], nwin)
        progress("hottest moments (sound / picture)", ", ".join(mused) + " -> " + ", ".join(
            f"{ai._hms(a)}-{ai._hms(b)}" for a, b, _ in windows), actor="ClipPilot")
    return small, windows, mparts, mused


def _listen(cfg, v, wd):
    """Viewer + sound / picture signals + transcript.
    Returns (words, lang, hype windows, signals used, notes, hype) where hype = {"parts": per-second
    signals for the 0-100 score, "strict": True when viewer signals exist (clips must hit them),
    "whole": True when the transcript covers the full video}.
    Short clips (Twitch/Kick top clips) are used whole; long streams only around the hype."""
    short = (v.get("duration") or 0) <= cfg["clip_max_seconds"] + 5
    windows, used, notes, parts = [], [], [], []
    nwin = int(cfg.get("hype_windows", 4))
    if not short:
        try:
            parts, used, notes = signals.hype_parts(v, v, cfg, wd)
            if parts:
                windows = _top(v, signals.combine(parts, int(v.get("duration") or 0)),
                                              cfg["clip_min_seconds"], cfg["clip_max_seconds"], nwin)
        except Exception as e:  # noqa: BLE001 - signals are a bonus; the transcript still works
            log.warning("viewer signals failed: %s", e)
        if windows:
            progress("viewer signals: hottest moments found", ", ".join(used) + " -> " + ", ".join(
                f"{ai._hms(a)}-{ai._hms(b)}" for a, b, _ in windows), actor="ClipPilot")
        else:
            used, parts = [], []
            progress("no viewer signals for this video", "using sound / picture signals and the transcript",
                     actor="ClipPilot")
    else:
        used = [f"{creators.LABEL.get(v.get('platform'), '')} top clip ({v.get('views', 0)} views)".strip()]
    langs = None if v.get("allowlisted") or v.get("any_language") else cfg["languages"]
    wargs = (cfg.get("whisper_model", "small"), langs, {"ml": cfg.get("whisper_model_ml", "small")},
             int(cfg.get("ml_max_minutes", 15) * 60))
    dur = v.get("duration") or 0
    # Malayalam is only listened to for ml_max_minutes (slow): with hype windows, listen around
    # them instead of to the start, so peaks late in the video are not missed
    ml_long = bool(windows) and "ml" in (langs or []) and dur > int(cfg.get("ml_max_minutes", 15) * 60)
    whole = not (dur > cfg["max_video_minutes"] * 60 or ml_long)  # the transcript covers the full video
    if not whole:  # long stream: only around the spikes
        local = None
        if not windows:
            if v.get("found_by") != "your link" and not v.get("asked"):  # the daily search has others to try
                log.info("long stream without viewer signals, skipping")
                raise StopIteration
            # a link you pasted / queued: find its loud / lively moments ourselves
            local, windows, mparts, mused = _scan_long(cfg, v, wd, dur, nwin)
            parts, used = parts + mparts, used + mused
            if not windows:
                log.info("long stream: no loud or lively moments found, skipping")
                progress("no stand-out moments found in this stream", "nothing louder or livelier than the rest",
                         actor="ClipPilot")
                raise StopIteration
        words, lang = [], None
        spans = []  # windows +-30 s, merged where they touch
        for a, b, _ in sorted(windows):
            pa, pb = max(0, a - 30), b + 30
            if spans and pa <= spans[-1][1]:
                spans[-1] = (spans[-1][0], max(spans[-1][1], pb))
            else:
                spans.append((pa, pb))
        for i, (pa, pb) in enumerate(spans):
            if local:
                progress(f"cutting the audio {ai._hms(pa)}-{ai._hms(pb)}", f"part {i + 1} of {len(spans)}",
                         actor="ffmpeg")
                audio = media.cut_audio(local, pa, pb, wd / f"audio{i}.m4a")
            else:
                audio = media.download_audio(v["url"], wd, (pa, pb), f"audio{i}")
            w, lang = media.transcribe(audio, *wargs)
            words += [{**x, "start": x["start"] + pa, "end": x["end"] + pa} for x in w]
    else:
        audio = media.download_audio(v["url"], wd)
        if not short and dur:
            try:  # loudness / laughter / scene cuts from the video itself
                low = media.download_lowres(v["url"], wd) if float(cfg.get("weight_scenes", 0.3)) > 0 else None
                mparts, mused = audiosig.media_parts(cfg, audio, dur, low)
            except Exception as e:  # noqa: BLE001 - a bonus, like the viewer signals
                log.warning("sound / picture signals failed: %s", e)
                mparts, mused = [], []
            if mparts:
                parts = parts + mparts
                used = used + mused
                windows = _top(v, signals.combine(parts, dur), cfg["clip_min_seconds"],
                                              cfg["clip_max_seconds"], nwin)
                progress("hottest moments (all signals)", ", ".join(used) + " -> " + ", ".join(
                    f"{ai._hms(a)}-{ai._hms(b)}" for a, b, _ in windows), actor="ClipPilot")
        words, lang = media.transcribe(audio, *wargs)
    if len(words) < (12 if short else 80):
        log.info("too little speech, skipping")
        raise StopIteration
    strict = any(k in signals.VIEWER for k, _, _ in parts)
    return words, lang, windows, used, notes, {"parts": parts, "strict": strict, "whole": whole}


def main():
    p = argparse.ArgumentParser(description="ClipPilot: daily AI short-clip maker")
    p.add_argument("--no-upload", action="store_true", help="make clips but don't upload")
    p.add_argument("--count", type=int, help="override clips_per_day")
    p.add_argument("--video", help="use this YouTube URL instead of searching")
    p.add_argument("--keep", action="store_true", help="keep work files")
    p.add_argument("--trending", action="store_true",
                   help="Find trending: ignore your topics/languages, clip what India / Kerala is watching now")
    p.add_argument("--topic", metavar="TEXT", help='Find & clip: search recent videos about TEXT (e.g. "Avengers: Doomsday")')
    p.add_argument("--topic-file", metavar="FILE", help="like --topic, the text read from a UTF-8 file (web panel)")
    p.add_argument("--include-non-cc", action="store_true",
                   help="with --topic: also use videos that are not Creative Commons (copyright-strike risk)")
    p.add_argument("--publish", metavar="CLIP_JSON",
                   help="post a clip that was already made (its .json in output/) to the enabled platforms")
    p.add_argument("--platform", choices=platforms.NAMES,
                   help="with --publish: post to this one platform only (even if its switch is off)")
    p.add_argument("--discover-only", action="store_true",
                   help="only search + screen videos and list what would be picked (no download, no upload)")
    p.add_argument("--create", metavar="JOB_JSON",
                   help="Create mode: write a script and/or draw an animated Short from a job file (see clipper/create)")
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
    if a.topic_file:
        try:
            a.topic = " ".join(open(a.topic_file, encoding="utf-8").read().split())[:120] or None
        except OSError as e:
            print(f"can't read {a.topic_file}: {e}")
            return 1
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


def publish(meta_file, platform=None):
    """Post one finished clip (output/<name>.json) to the enabled platforms (web panel: Publish),
    or to one platform (Editing: the Upload to YouTube / Facebook / TikTok buttons)."""
    from pathlib import Path
    from .common import load_config as _cfg
    j = Path(meta_file)
    meta = json.loads(j.read_text(encoding="utf-8"))
    meta["file"] = str(j.with_suffix(".mp4"))  # the clip next to its .json, wherever the folder is now
    if not Path(meta["file"]).exists():
        log.error("clip file not found: %s", meta["file"])
        return 1
    cfg = _cfg()
    if platform and platform not in platforms.NAMES:
        log.error("unknown platform: %s", platform)
        return 1
    if not platform and (not cfg.get("upload", True) or not platforms.enabled(cfg)):
        log.error("posting is off (upload: false or no platform enabled): nothing to do")
        progress("posting is off", "turn on Post clips and a platform in Settings", 100, running=False)
        return 1
    con = db()
    try:
        name = Path(meta["file"]).name
        row = next((r for r in con.execute("select id, file from clips order by id desc")
                    if Path(r[1] or "").name == name), None)
        meta["clip_id"] = row[0] if row else None
        progress("publishing a finished clip" + (f" to {platforms.LABELS[platform]}" if platform else ""),
                 meta.get("title", ""))
        _post([meta], cfg, con, only=platform)
        ok = [n for n, r in meta.get("posted", {}).items() if r["status"] == "ok"]
        return 0 if ok else 1
    finally:
        con.close()


def _run_locked(a):
    if a.create:  # an original animated Short: separate from the daily clipping run
        progress_reset()
        from .create import pipeline
        code = 1
        try:
            code = pipeline.run_job(a.create, no_upload=a.no_upload)
        except Exception as e:  # noqa: BLE001
            log.exception("create failed: %s", e)
            progress(f"create failed: {e}"[:200], "see the Logs tab", 100, running=False)
            return 1
        progress("finished: create", "", 100, running=False)
        return code
    if a.publish:
        progress_reset()
        code = 1
        try:
            code = publish(a.publish, a.platform)
        finally:
            progress("finished: clip posted" if code == 0 else "finished: posting failed (see Logs)", "", 100,
                     running=False)
        return code
    if a.discover_only:  # a look only: don't count as today's run (catch-up uses last_run.json)
        progress_reset()
        progress("discovery only: searching and screening videos", "nothing is downloaded or posted")
        code = run(a)
        progress("finished (discovery only)", "", 100, running=False)
        return code
    _write_last_run(start=datetime.datetime.now().isoformat(timespec="seconds"), running=True)
    progress_reset()
    what = ("Find trending: starting" if a.trending else f'Find & clip "{a.topic}": starting' if a.topic
            else "starting the daily run")
    progress(what, "--no-upload: clips only" if a.no_upload else "")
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

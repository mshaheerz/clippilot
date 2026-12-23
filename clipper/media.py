"""Download, transcribe, and render vertical clips."""
import json, os, subprocess
from pathlib import Path
import yt_dlp
from . import ytfetch
from .common import log, progress, ytdlp_hook

_whisper = None


def _url(src):
    """A YouTube video id or any page URL yt-dlp understands (Twitch, Kick, Rumble...)."""
    return src if "://" in str(src) else f"https://www.youtube.com/watch?v={src}"


def _download(opts, src):
    """A download the clip needs: waits and tries again when YouTube refuses (raises ytfetch.Refused)."""
    def once():
        with yt_dlp.YoutubeDL(opts) as y:
            y.download([_url(src)])
    ytfetch.call(once)


def download_audio(src, workdir: Path, section=None, name="audio"):
    """Audio of a video (or only `section` = (start, end) seconds of it, for long streams)."""
    label = "downloading the audio" + (f" {_mmss(section[0])}-{_mmss(section[1])}" if section else "")
    # no separate audio stream (Kick, Twitch VODs): the smallest video WITH sound, not the 1080p one
    opts = {**ytfetch.PAUSE, "quiet": True, "format": "bestaudio/worst[acodec!=none][height>=144]/worst[acodec!=none]/best",
            "outtmpl": str(workdir / f"{name}.%(ext)s"),
            "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "m4a"}],
            "progress_hooks": [ytdlp_hook(label)]}
    if section:
        progress(label, "only the part around the hype", actor="yt-dlp")
        opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [section])
    _download(opts, src)
    return workdir / f"{name}.m4a"


def download_section(src, start, end, out: Path, label="downloading the clip"):
    # cut downloads go through ffmpeg, which reports no byte progress: announce the step here
    progress(label, f"{_mmss(start)}-{_mmss(end)} of the video", actor="yt-dlp")
    opts = {**ytfetch.PAUSE, "progress_hooks": [ytdlp_hook(label)], "quiet": True, "format": "bv*[height<=1080]+ba/b[height<=1080]/b",
            "merge_output_format": "mp4", "outtmpl": str(out),
            "download_ranges": yt_dlp.utils.download_range_func(None, [(start, end)]),
            "force_keyframes_at_cuts": True}
    _download(opts, src)
    if not out.exists():  # yt-dlp may add an extension
        for p in out.parent.glob(out.stem + "*"):
            if p.suffix in (".mp4", ".mkv", ".webm"):
                return p
    return out


def download_video(src, workdir: Path, label="downloading the video"):
    """The full video (up to 1080p) as one file, for a Short joined from several parts of it."""
    f = next((p for p in workdir.glob("full.*") if p.suffix in (".mp4", ".mkv", ".webm")), None)
    if f:
        return f
    progress(label, "up to 1080p, all of it", actor="yt-dlp")
    opts = {**ytfetch.PAUSE, "progress_hooks": [ytdlp_hook(label)], "quiet": True,
            "format": "bv*[height<=1080]+ba/b[height<=1080]/b", "merge_output_format": "mp4",
            "outtmpl": str(workdir / "full.%(ext)s")}
    _download(opts, src)
    f = next((p for p in workdir.glob("full.*") if p.suffix in (".mp4", ".mkv", ".webm")), None)
    if not f:
        raise RuntimeError("the video was not found after the download")
    return f


def download_lowres(src, workdir: Path):
    """The smallest video-only stream (about 144p, a few MB) for counting scene cuts, or None."""
    label = "downloading a tiny 144p copy (scene cuts)"
    opts = {**ytfetch.PAUSE, "quiet": True, "no_warnings": True,
            "format": "worstvideo[height>=144][vcodec!=none]/worst[height>=144]/worstvideo/worst",
            "outtmpl": str(workdir / "lowres.%(ext)s"), "progress_hooks": [ytdlp_hook(label)]}
    try:
        ytfetch.pace()
        with yt_dlp.YoutubeDL(opts) as y:
            y.download([_url(src)])
    except Exception as e:  # noqa: BLE001 - a bonus signal: never stop the clip for it
        log.info("low-res copy for scene cuts failed: %s", e)
        return None
    return next((p for p in workdir.glob("lowres.*") if p.suffix in (".mp4", ".webm", ".mkv")), None)


def download_small(src, workdir: Path):
    """The smallest copy WITH sound (about 144-160p) of a long stream, to find its loud / lively
    moments and cut the audio around them locally. Raises if it can't be downloaded."""
    label = "downloading a small copy of the stream (to find its best moments)"
    progress(label, "lowest quality with sound, analysed on this PC", actor="yt-dlp")
    opts = {**ytfetch.PAUSE, "quiet": True, "no_warnings": True,
            "format": "worst[acodec!=none][vcodec!=none][height>=144]/worst[acodec!=none]",
            "outtmpl": str(workdir / "small.%(ext)s"), "progress_hooks": [ytdlp_hook(label)]}
    _download(opts, src)
    f = next((p for p in workdir.glob("small.*") if p.suffix in (".mp4", ".webm", ".mkv", ".ts")), None)
    if not f:
        raise RuntimeError("small copy not found after download")
    return f


def cut_audio(src: Path, start, end, out: Path):
    """Audio of src between start and end seconds (local file, no download), as m4a."""
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-to", f"{end:.2f}", "-i", str(src),
                        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "aac", "-b:a", "64k", str(out)],
                       capture_output=True, timeout=600)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError(r.stderr.decode(errors="replace").strip()[-300:] or "ffmpeg cut failed")
    return out


class WrongLanguage(Exception):
    pass


def _model(size):
    global _whisper
    from faster_whisper import WhisperModel
    if _whisper is None:
        _whisper = {}
    if size not in _whisper:
        log.info("loading whisper model %s (first time downloads it)", size)
        _whisper[size] = WhisperModel(size, device="auto", compute_type="int8")
    return _whisper[size]


def transcribe(audio: Path, model_size="small", allowed_langs=None, model_by_lang=None, ml_max_seconds=900):
    """_transcribe, remembered next to the audio: a run that kept its work folder (--keep, or stopped
    halfway) doesn't listen to the same sound again (10+ minutes for Malayalam)."""
    saved = audio.with_name(audio.stem + ".words.json")
    key = [model_size, model_by_lang or {}, ml_max_seconds]
    try:
        d = json.loads(saved.read_text(encoding="utf-8"))
        if d["key"] == key and (not allowed_langs or d["lang"] in allowed_langs):
            progress("using the transcript of the earlier run", f"{len(d['words'])} words", actor="Whisper")
            return d["words"], d["lang"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    words, lang = _transcribe(audio, model_size, allowed_langs, model_by_lang, ml_max_seconds)
    try:
        saved.write_text(json.dumps({"key": key, "lang": lang, "words": [
            {**w, "start": float(w["start"]), "end": float(w["end"])} for w in words]}, ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        log.warning("could not save the transcript: %s", e)
    return words, lang


def _transcribe(audio: Path, model_size="small", allowed_langs=None, model_by_lang=None, ml_max_seconds=900):
    """Returns (words, language); words are {start, end, word}.
    If allowed_langs is set (e.g. ["en", "ml"]), stops right after language detection when
    the video is in another language, so we don't spend minutes transcribing it.
    model_by_lang can name a bigger model for a language (e.g. {"ml": "small"})."""
    progress("loading the speech model and detecting the language", f"model {model_size}", actor="Whisper")
    segments, info = _model(model_size).transcribe(str(audio), word_timestamps=True, vad_filter=True)
    lang = info.language
    if allowed_langs and lang not in allowed_langs:
        raise WrongLanguage(f"{lang} ({info.language_probability:.0%})")
    better = (model_by_lang or {}).get(lang)
    if lang == "ml":
        # Whisper's Malayalam text is unreliable (it drifts into English anyway), so translate
        # to English on purpose: the AI understands the clip, captions are left off for ml.
        # Only the first ml_max_minutes are used to keep CPU time reasonable.
        cut = audio.with_name("audio_ml.m4a")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio), "-t", str(ml_max_seconds),
                        "-c", "copy", str(cut)], check=True)
        size = better or model_size
        log.info("detected ml, translating first %d min with whisper %s", ml_max_seconds // 60, size)
        progress("Malayalam detected: loading the bigger model to translate it", f"model {size}", actor="Whisper")
        segments, info = _model(size).transcribe(str(cut), word_timestamps=True, vad_filter=True,
                                                  language="ml", task="translate")
    elif better and better != model_size:
        log.info("detected %s, transcribing with whisper %s", lang, better)
        progress(f"loading the {lang} speech model", f"model {better}", actor="Whisper")
        segments, info = _model(better).transcribe(str(audio), word_timestamps=True, vad_filter=True,
                                                    language=lang)
    words = []
    total = getattr(info, "duration", 0) or 0
    what = "translating the speech to English" if lang == "ml" else f"transcribing the speech ({lang})"
    progress(what, f"0:00 of {_mmss(total)}" if total else "", 0 if total else None, actor="Whisper")
    for seg in segments:
        if total:
            progress(what, f"{_mmss(seg.end)} of {_mmss(total)}", min(100.0, seg.end / total * 100),
                     actor="Whisper")
        for w in seg.words or []:
            if w.word.strip():
                words.append({"start": w.start, "end": w.end, "word": w.word.strip()})
    log.info("transcribed %d words (lang=%s)", len(words), lang)
    return words, lang


def clip_words(clip: Path, model_size="base", lang=None):
    """Words of the clip file itself, timed against the exact audio that ends up in the Short.
    Timings from the long video's transcript can be off by up to a second in places (Whisper's
    word times drift on long audio, and a cut never starts exactly where it was asked to), which
    shows as captions running ahead of or behind the speaker. A 30-60 s clip takes a few seconds."""
    wav = clip.with_name(clip.stem + "_cap.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(clip), "-vn", "-ac", "1", "-ar", "16000", str(wav)],
                   check=True, capture_output=True, timeout=300)
    progress("timing the captions on the clip itself", f"model {model_size}", actor="Whisper")
    segs, _ = _model(model_size).transcribe(str(wav), word_timestamps=True, vad_filter=True, language=lang)
    words = [{"start": w.start, "end": w.end, "word": w.word.strip()}
             for seg in segs for w in (seg.words or []) if w.word.strip()]
    wav.unlink(missing_ok=True)
    return words


def _mmss(t):
    return f"{int(t // 60)}:{int(t % 60):02d}"


def transcript_lines(words, every=8.0):
    """Group words into timestamped lines for the AI to read."""
    lines, cur, t0 = [], [], None
    for w in words:
        if t0 is None:
            t0 = w["start"]
        cur.append(w["word"])
        if w["end"] - t0 >= every:
            lines.append(f"[{t0:.1f}] {' '.join(cur)}")
            cur, t0 = [], None
    if cur:
        lines.append(f"[{t0:.1f}] {' '.join(cur)}")
    return "\n".join(lines)


def _ts(t):
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(s):
    return s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def caption_layout(plan):
    """Where the hook and captions go for a framing plan (reframe.analyze), so they never sit on
    a face: {"hook_v": top margin of the hook, "cap_v": bottom margin of the captions}.
    Default (blurred frame): hook near the top, captions in the lower third."""
    hook_v, cap_v = 180, 430
    plan = plan or {}
    if plan.get("mode") == "split":
        # face-cam fills the top panel: the hook goes just under it, on top of the gameplay
        from .reframe import TOP_H
        hook_v = TOP_H + 30
    elif plan.get("mode") == "track" and plan.get("face"):
        top, bottom = plan["face"]                  # share of the frame height (crop keeps full height)
        if top * 1920 < 380:                        # head near the top: hook higher, tighter
            hook_v = 110
        face_bottom = bottom * 1920
        cap_top = 1920 - cap_v - 200                # room for two caption lines
        if cap_top < face_bottom + 40:              # captions would cover the chin/mouth: go lower
            cap_v = max(300, int(1920 - face_bottom - 240))  # never into the Shorts title/buttons area
    return {"hook_v": hook_v, "cap_v": cap_v}


def write_ass(words, start, end, hook, path: Path, credit: str, lang="en", layout=None):
    """Word-by-word style captions plus a hook title on top and a credit line.
    layout = caption_layout(plan) moves the hook/captions off the speaker's face."""
    # Arial Black has no Malayalam letters; Nirmala UI (built into Windows) does
    # (on Linux: Noto Sans Malayalam / DejaVu Sans, installed by install.sh)
    win = os.name == "nt"
    ml_font = "Nirmala UI" if win else "Noto Sans Malayalam"
    lang_font = lang == "ml" or (win and lang in ("hi", "ta", "te", "kn"))  # Nirmala UI has these scripts too
    font = ml_font if lang_font else ("Arial Black" if win else "DejaVu Sans")
    hdr = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Arial Black,80,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,3,2,60,60,430,1
Style: Hook,Arial Black,64,&H0000F0FF,&H00FFFFFF,&H00000000,&HA0000000,1,0,0,0,100,100,0,0,3,4,0,8,60,60,180,1
Style: Credit,Arial,34,&H00DDDDDD,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,2,40,40,90,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""".replace("Arial Black", font)
    lay = layout or {}
    hdr = hdr.replace(",2,60,60,430,1", f",2,60,60,{int(lay.get('cap_v', 430))},1").replace(
        ",8,60,60,180,1", f",8,60,60,{int(lay.get('hook_v', 180))},1")
    if lang_font:
        hdr = hdr.replace("Credit,Arial,", f"Credit,{ml_font},").replace(f"Cap,{ml_font},80,", f"Cap,{ml_font},70,")
    elif not win:
        hdr = hdr.replace("Credit,Arial,", "Credit,DejaVu Sans,")
    dur = end - start
    ev = [f"Dialogue: 1,{_ts(0)},{_ts(dur)},Hook,,0,0,0,,{_esc(hook.upper())}",
          f"Dialogue: 1,{_ts(0)},{_ts(dur)},Credit,,0,0,0,,{_esc(credit)}"]
    clip_words = [w for w in words if w["start"] >= start - 0.05 and w["end"] <= end + 0.3]
    chunk = []
    for i, w in enumerate(clip_words):
        chunk.append(w)
        last = i == len(clip_words) - 1
        if len(chunk) >= 3 or last or w["word"].endswith((".", "?", "!", ",")):
            for j, cw in enumerate(chunk):  # highlight current word
                s = cw["start"] - start
                e = (chunk[j + 1]["start"] if j + 1 < len(chunk) else cw["end"]) - start
                parts = []
                for k, x in enumerate(chunk):
                    t = _esc(x["word"].upper())
                    parts.append("{\\c&H0000FFFF&}" + t + "{\\c&H00FFFFFF&}" if k == j else t)
                ev.append(f"Dialogue: 0,{_ts(s)},{_ts(max(e, s + 0.05))},Cap,,0,0,0,,{' '.join(parts)}")
            chunk = []
    path.write_text(hdr + "\n".join(ev) + "\n", encoding="utf-8")


def render_vertical(src: Path, ass: Path, out: Path, label="rendering 9:16 with captions", seconds=None,
                    reframe_mode="auto", plan=None):
    """9:16 with captions burned in. A clip with a reliable face is cropped to follow it (or, for a
    stream with a face-cam, split face-cam over gameplay); anything else keeps the blurred
    full-frame background with the original video centred."""
    from . import reframe
    plan = plan or reframe.plan_for(src, reframe_mode)
    if plan["mode"] == "track":
        reframe.write_sendcmd(plan["path"], src.parent / f"{src.stem}.cmd")
    vf = reframe.video_filter(plan, ass.name, f"{src.stem}.cmd")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-progress", "pipe:1", "-nostats", "-i", src.name, "-filter_complex", vf,
           "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k", "-r", "30", "-movflags", "+faststart", str(out.resolve())]
    # run inside the clip folder so the subtitles path needs no escaping (Windows-safe)
    progress(label, "", 0 if seconds else None, actor="ffmpeg")
    p = subprocess.Popen(cmd, cwd=src.parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for line in p.stdout:  # -progress: key=value lines, out_time_us = position in the output
        if line.startswith("out_time_us=") and seconds:
            try:
                t = int(line.split("=", 1)[1]) / 1e6
            except ValueError:
                continue
            progress(label, f"{_mmss(t)} of {_mmss(seconds)}", min(100.0, t / seconds * 100), actor="ffmpeg")
    err = p.stderr.read()
    if p.wait() != 0:
        raise subprocess.CalledProcessError(p.returncode, cmd, stderr=err)
    return out

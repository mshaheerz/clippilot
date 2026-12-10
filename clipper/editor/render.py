"""Project -> one ffmpeg command (cut, speed, flip/rotate, colour, framing, fades, music, text) -> MP4."""
import subprocess
from pathlib import Path

from . import ass, store

FPS = 30


def atempo(speed):
    """atempo only takes 0.5..2 per step: chain steps for 0.25..4."""
    parts, s = [], float(speed)
    while s > 2.0:
        parts.append(2.0)
        s /= 2.0
    while s < 0.5:
        parts.append(0.5)
        s /= 0.5
    parts.append(s)
    return ",".join(f"atempo={p:.4f}" for p in parts if abs(p - 1.0) > 1e-4) or "anull"


def layout(mode, W, H, label_in, label_out):
    """Fit the picture into the W x H canvas."""
    if mode == "fit":
        return (f"[{label_in}]scale={W}:{H}:force_original_aspect_ratio=decrease,"
                f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black[{label_out}]")
    if mode == "blur":
        return (f"[{label_in}]split=2[{label_out}a][{label_out}b];"
                f"[{label_out}a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                f"boxblur=20:5,eq=brightness=-0.15[{label_out}bg];"
                f"[{label_out}b]scale={W}:{H}:force_original_aspect_ratio=decrease[{label_out}fg];"
                f"[{label_out}bg][{label_out}fg]overlay=(W-w)/2:(H-h)/2[{label_out}]")
    # fill (and face, after its own crop pass)
    return f"[{label_in}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}[{label_out}]"


def build(project, out, ass_name="edit.ass", path_of=None, info_of=None):
    """(ffmpeg command, duration, ass text or None). path_of(clip) -> file, info_of(path) -> probe dict."""
    path_of = path_of or (lambda c: store.media_path(c["media"]))
    info_of = info_of or store.probe
    W, H = store.CANVAS[project["canvas"]]
    clips = project.get("clips") or []
    if not clips:
        raise ValueError("Add a video to the timeline first.")
    inputs, graph, pairs = [], [], []
    t_total = 0.0
    for i, c in enumerate(clips):
        path = path_of(c)
        if not path:
            raise ValueError("A video on the timeline is missing (deleted?).")
        info = info_of(path)
        freeze = c.get("freeze") or 0
        span = 0.2 if freeze else (c["out"] - c["in"])
        inputs += ["-ss", f"{c['in']:.3f}", "-t", f"{span:.3f}", "-i", str(path)]
        speed = c.get("speed") or 1
        dur = freeze if freeze else span / speed
        v = [f"setpts=PTS-STARTPTS"]
        if freeze:
            v += ["trim=end_frame=1", f"tpad=stop_mode=clone:stop_duration={freeze:.3f}"]
        elif abs(speed - 1) > 1e-3:
            v.append(f"setpts=PTS/{speed:.4f}")
        if c.get("flip_h"):
            v.append("hflip")
        if c.get("flip_v"):
            v.append("vflip")
        v += {90: ["transpose=1"], 180: ["hflip", "vflip"], 270: ["transpose=2"]}.get(c.get("rotate") or 0, [])
        if c.get("brightness") or c.get("contrast", 1) != 1 or c.get("saturation", 1) != 1:
            v.append(f"eq=brightness={c.get('brightness', 0):.3f}:contrast={c.get('contrast', 1):.3f}"
                     f":saturation={c.get('saturation', 1):.3f}")
        graph.append(f"[{i}:v]{','.join(v)}[r{i}]")
        graph.append(layout(c.get("mode", "fill"), W, H, f"r{i}", f"l{i}"))
        tail = [f"fps={FPS}", "setsar=1", "format=yuv420p", f"trim=duration={dur:.3f}"]
        if c.get("fade_in"):
            tail.append(f"fade=t=in:st=0:d={min(c['fade_in'], dur):.3f}")
        if c.get("fade_out"):
            tail.append(f"fade=t=out:st={max(0, dur - c['fade_out']):.3f}:d={min(c['fade_out'], dur):.3f}")
        graph.append(f"[l{i}]{','.join(tail)}[v{i}]")

        if info.get("audio") and not freeze and not c.get("mute"):
            a = ["asetpts=PTS-STARTPTS", atempo(speed), f"volume={c.get('volume', 1):.3f}"]
            if c.get("fade_in"):
                a.append(f"afade=t=in:st=0:d={min(c['fade_in'], dur):.3f}")
            if c.get("fade_out"):
                a.append(f"afade=t=out:st={max(0, dur - c['fade_out']):.3f}:d={min(c['fade_out'], dur):.3f}")
            a += ["aresample=48000", "aformat=sample_fmts=fltp:channel_layouts=stereo",
                  f"apad=whole_dur={dur:.3f}", f"atrim=duration={dur:.3f}"]
            graph.append(f"[{i}:a]{','.join(a)}[a{i}]")
        else:
            graph.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={dur:.3f},aformat=sample_fmts=fltp[a{i}]")
        pairs.append(f"[v{i}][a{i}]")
        t_total += dur
    n = len(clips)
    graph.append(f"{''.join(pairs)}concat=n={n}:v=1:a=1[vc][ac]")
    vlast, alast = "vc", "ac"

    text, has_text = ass.build(project, t_total)
    if has_text:
        graph.append(f"[{vlast}]subtitles={ass_name}[vs]")
        vlast = "vs"
    if (project.get("elements") or {}).get("progress_bar"):
        bh = max(8, H // 160)
        graph.append(f"color=c=0xFF7A4D:s={W}x{bh}:r={FPS}:d={t_total:.3f}[pb]")
        graph.append(f"[{vlast}][pb]overlay=x='-w+w*t/{t_total:.3f}':y={H - bh}:shortest=1[vp]")
        vlast = "vp"

    music = []
    for k, m in enumerate(project.get("audio") or []):
        path = store.media_path(m["media"])
        if not path or m["start"] >= t_total:
            continue
        idx = n + len(music)
        inputs += ["-ss", f"{m['in']:.3f}", "-t", f"{m['out'] - m['in']:.3f}", "-i", str(path)]
        ms = int(m["start"] * 1000)
        graph.append(f"[{idx}:a]asetpts=PTS-STARTPTS,volume={m['volume']:.3f},adelay={ms}:all=1,"
                     f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[m{k}]")
        music.append((f"m{k}", m.get("duck")))
    if music:
        duck = any(d for _, d in music)
        if len(music) > 1:
            graph.append("".join(f"[{l}]" for l, _ in music) + f"amix=inputs={len(music)}:normalize=0[mus]")
            mus = "mus"
        else:
            mus = music[0][0]
        if duck:
            graph.append(f"[{alast}]asplit=2[am][sc];[{mus}][sc]sidechaincompress=threshold=0.04:ratio=8:"
                         f"attack=20:release=400[md]")
            alast, mus = "am", "md"
        graph.append(f"[{alast}][{mus}]amix=inputs=2:duration=first:normalize=0[amx]")
        alast = "amx"

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-progress", "pipe:1", "-nostats", *inputs,
           "-filter_complex", ";".join(graph), "-map", f"[{vlast}]", "-map", f"[{alast}]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "160k", "-t", f"{t_total:.3f}", "-movflags", "+faststart", str(out)]
    return cmd, round(t_total, 3), (text if has_text else None)


def face_pass(clip, src: Path, workdir: Path):
    """'Face follow' on a 9:16 canvas: cut the part, let reframe.py frame it (face tracking, face-cam
    split or blurred frame), and use that 1080x1920 file as the clip's picture."""
    from .. import reframe
    part = workdir / f"face_{clip['id']}_src.mp4"
    done = workdir / f"face_{clip['id']}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{clip['in']:.3f}", "-t",
                    f"{clip['out'] - clip['in']:.3f}", "-i", str(src), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "18", "-c:a", "aac", str(part)], check=True, capture_output=True)
    (workdir / "empty.ass").write_text("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
                                       "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, "
                                       "MarginV, Effect, Text\n", encoding="utf-8")
    plan = reframe.plan_for(part, "auto")
    if plan["mode"] == "track":
        reframe.write_sendcmd(plan["path"], workdir / f"{part.stem}.cmd")
    vf = reframe.video_filter(plan, "empty.ass", f"{part.stem}.cmd")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", part.name, "-filter_complex", vf, "-map", "[v]",
                    "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac",
                    done.name], check=True, capture_output=True, cwd=workdir)
    return done

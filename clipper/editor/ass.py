"""Text, subtitles and elements of a project as one .ass file, burned in by ffmpeg (libass).
libass shapes Malayalam correctly; Nirmala UI (Windows) / Noto Sans Malayalam (Linux) has the letters."""
import os
import re

from .store import CANVAS

WIN = os.name == "nt"
LATIN_BOLD = "Arial Black" if WIN else "DejaVu Sans"
LATIN = "Arial" if WIN else "DejaVu Sans"
ML = "Nirmala UI" if WIN else "Noto Sans Malayalam"
ML_RE = re.compile(r"[ഀ-ൿ]")


def ts(t):
    h, rem = divmod(max(float(t), 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def esc(s):
    return str(s).replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def bgr(hex_rgb, alpha="00"):
    h = hex_rgb.lstrip("#")
    return f"&H{alpha}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def font_for(text, bold=True):
    return ML if ML_RE.search(text or "") else (LATIN_BOLD if bold else LATIN)


# Name, Fontname, Fontsize, Primary, Secondary, Outline, Back, Bold, Italic, Underline, StrikeOut,
# ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
STYLES = {
    "outline": "{f},{s},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,3,5,20,20,20,1",
    "highlight": "{f},{s},&H00101010,&H00FFFFFF,&H004DD8FF,&H004DD8FF,1,0,0,0,100,100,0,0,3,10,0,5,20,20,20,1",
    "box": "{f},{s},&H00FFFFFF,&H00FFFFFF,&H00281810,&H00281810,1,0,0,0,100,100,0,0,3,14,0,5,20,20,20,1",
    "neon": "{f},{s},&H004D7AFF,&H00FFFFFF,&H00102A6B,&H80000000,1,0,0,0,100,100,1,0,1,4,4,5,20,20,20,1",
    "plain": "{f},{s},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,1,5,20,20,20,1",
}
SUB_STYLES = {  # bottom-centre subtitles
    "bold": "{f},{s},&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,3,2,60,60,{m},1",
    "plain": "{f},{s},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,3,1,2,60,60,{m},1",
    "box": "{f},{s},&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,1,0,0,0,100,100,0,0,3,12,0,2,60,60,{m},1",
}


def anim_tags(anim, x, y, dur):
    """Override tags for a text's entrance animation (ASS times in ms)."""
    if anim == "fade":
        return f"\\pos({x},{y})\\fad(300,200)"
    if anim == "pop":
        return f"\\pos({x},{y})\\fscx40\\fscy40\\t(0,180,\\fscx112\\fscy112)\\t(180,280,\\fscx100\\fscy100)"
    if anim == "slide":
        return f"\\move({x},{y + 140},{x},{y},0,320)\\fad(200,0)"
    if anim == "zoom":
        return f"\\pos({x},{y})\\t(0,{int(dur * 1000)},\\fscx122\\fscy122)"
    return f"\\pos({x},{y})"


def build(project, duration):
    """The .ass text for a project of `duration` seconds."""
    W, H = CANVAS[project["canvas"]]
    scale = W / 1080
    styles, events = [], []
    used = {}

    def style(name, tpl, text, size, bold=True, margin=0):
        key = (name, tpl, font_for(text, bold), int(size))
        if key not in used:
            used[key] = f"S{len(used)}"
            styles.append(f"Style: {used[key]}," + tpl.format(f=key[2], s=key[3], m=margin))
        return used[key]

    for t in project.get("texts") or []:
        s, e = t["start"], min(t["end"], duration)
        if s >= duration or e <= s:
            continue
        x, y = int(t["x"] * W), int(t["y"] * H)
        size = t["size"] * scale * (0.9 if ML_RE.search(t["text"]) else 1)
        st = style("T", STYLES[t["style"]], t["text"], size, t["style"] != "plain")
        color = "" if t["style"] in ("highlight", "neon") or t["color"].upper() == "#FFFFFF" else f"\\c{bgr(t['color'])}&"
        events.append(f"Dialogue: 2,{ts(s)},{ts(e)},{st},,0,0,0,,"
                      f"{{{anim_tags(t['anim'], x, y, e - s)}{color}}}{esc(t['text'])}")

    sub_style = project.get("subs_style") or "bold"
    for sb in project.get("subs") or []:
        s, e = sb["start"], min(sb["end"], duration)
        if s >= duration or e <= s:
            continue
        ml = ML_RE.search(sb["text"])
        size = (66 if ml else 74) * scale
        st = style("Sub", SUB_STYLES[sub_style], sb["text"], size, sub_style != "plain", int(H * 0.2))
        txt = sb["text"] if ml else sb["text"].upper()
        events.append(f"Dialogue: 1,{ts(s)},{ts(e)},{st},,0,0,0,,{esc(txt)}")

    el = project.get("elements") or {}
    if el.get("watermark"):
        st = style("WM", STYLES["plain"], el["watermark"], 34 * scale, False)
        events.append(f"Dialogue: 3,{ts(0)},{ts(duration)},{st},,0,0,0,,"
                      f"{{\\pos({W // 2},{int(H * 0.955)})\\alpha&H30&}}{esc(el['watermark'])}")
    if el.get("end_card") and duration > 2.5:
        st = style("End", STYLES["box"], el["end_card"], 76 * scale)
        events.append(f"Dialogue: 4,{ts(duration - 2.5)},{ts(duration)},{st},,0,0,0,,"
                      f"{{{anim_tags('pop', W // 2, H // 2, 2.5)}}}{esc(el['end_card'])}")

    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n"
            "ScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
            "MarginL, MarginR, MarginV, Encoding\n")
    body = "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    return head + "\n".join(styles) + "\n" + body + "\n".join(events) + "\n", bool(events)

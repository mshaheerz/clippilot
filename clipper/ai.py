"""Ask the AI to pick the best moments and write titles/descriptions."""
import json, os, re, shutil, subprocess, tempfile
from pathlib import Path
import requests
from .common import log, progress

GATEWAY = os.environ.get("AI_GATEWAY_BASE_URL", "https://ai-gateway.vercel.sh/v1")

PROMPT = """You are a YouTube Shorts editor whose only goal is VIEWS: clips people do not scroll past,
watch to the end, replay, comment on and share. Below is a timestamped transcript of a video.
Video title: {title}
Channel: {channel}
{signals}
Pick the {n} most SCROLL-STOPPING self-contained moments. Judge like a Shorts viewer, not a teacher:
"valuable" or educational does not matter; what matters is
- hook: something grabs attention in the first 2 seconds (a shocking line, a scream, a wild claim,
  an argument starting, a weird visual moment) - start the clip right on it, no warm-up
- surprise / shock, drama / controversy / heated arguments, humor / roasts / fails,
  raw energy / big reactions, and a payoff (punchline, reveal, outcome) before the clip ends
Rules:
- each clip {min_s}-{max_s} seconds long, clips must not overlap
- never start or end mid-sentence; end right after the payoff
For each clip write:
- "hook": 3-7 word on-screen headline that teases the moment (our take), no emojis
- "title": Shorts title under 70 characters that makes people curious, no lies; put the words people
  would SEARCH for (names, game, topic) in the first 40 characters
- "description": 1-2 sentences in our own words; its first line repeats the main search words
- "hashtags": 3-5 hashtags without the # sign that match THIS clip: 1 broad (e.g. gaming), 2-3 specific
  (the person, game, show, event), plus the language/region (e.g. malayalam) if not English; never
  unrelated or empty ones like viral, fyp, trending
- "tags": 8-12 YouTube search keywords people really type to find this (names, game/show, topic phrases;
  for Malayalam give both Malayalam script and English/Manglish spellings), no # sign
- "category": {categories}
- "hook_strength": 1-10, how strong the first 2 seconds are
- "virality": 1-10, how likely it gets views (10 = everyone shares it)
- "reason": max 12 words, why it works (in English)

Also judge the whole video:
- "is_promotional": true if it is mainly an advertisement / product promotion / sales pitch
  (selling something, prices, dealers, "buy/contact us"), false for real content
- "content_quality": 1-10, how much scroll-stopping material it has (entertainment, drama, humor
  and reactions count fully; 1 = boring, spammy, low effort, unwatchable audio/video)
{story_ask}- "reason": max 12 words, in English

{lang_rule}
Answer ONLY with JSON: {{"source":{{"is_promotional":false,"content_quality":7,{story_json}"reason":"..."}},"clips":[{{"start":12.3,"end":55.0,"hook":"...","title":"...","description":"...","hashtags":["..."],"tags":["..."],"category":"gaming","hook_strength":8,"virality":8,"reason":"..."}}]}}

TRANSCRIPT:
{transcript}
"""


from .agents import AGENTS, GATEWAY_ID, agent_key, find_exe, agents_info  # noqa: F401  (stdlib-only table)

TIMEOUT = 900
AGY_INLINE_MAX = 24000   # longer prompts go to agy as a file (Windows command lines stop near 32k chars)


def _need_exe(key):
    a = AGENTS[key]
    exe = find_exe(a["exe"])
    if not exe:
        raise RuntimeError(f"{a['name']} CLI not found. Install it: {a['install']}, then {a['login']}")
    return exe


def _fail(name, r):
    err = ((r.stderr or "") + "\n" + (r.stdout or "")).strip()
    return RuntimeError(f"{name} failed (exit {r.returncode}): {err[-500:] or 'no output'}")


def chat_claude_cli(prompt, timeout=TIMEOUT):
    """Use the Claude Code app on this PC (your Claude plan), no API key needed."""
    exe = _need_exe("claude-code")
    r = subprocess.run([exe, "-p", "--output-format", "text"], input=prompt, capture_output=True,
                       text=True, encoding="utf-8", timeout=timeout)
    if r.returncode != 0:
        raise _fail("claude", r)
    return r.stdout


def chat_codex(prompt, images=(), timeout=TIMEOUT):
    """OpenAI Codex CLI with your ChatGPT plan: prompt on stdin, read-only sandbox, nothing saved,
    the final answer read from the file -o writes (stdout also carries progress lines)."""
    exe = _need_exe("codex")
    with tempfile.TemporaryDirectory(prefix="clippilot-codex-") as d:
        out = Path(d) / "answer.txt"
        cmd = [exe, "exec", "--skip-git-repo-check", "--sandbox", "read-only", "--ephemeral",
               "--color", "never", "-C", d, "-o", str(out), "-"]
        for img in images:
            cmd += ["-i", str(img)]
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
        text = out.read_text(encoding="utf-8", errors="replace") if out.exists() else ""
        if r.returncode != 0 or not text.strip():
            raise _fail("codex", r)
        return text


def _agy_saved_answer(workdir):
    """agy -p sometimes prints nothing when another program runs it (antigravity-cli issue #76):
    read its last answer from its own saved conversation for our (unique) working folder."""
    base = Path.home() / ".gemini" / "antigravity-cli"
    try:
        convs = json.loads((base / "cache" / "last_conversations.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    want = os.path.normcase(os.path.realpath(workdir))
    items = convs.items() if isinstance(convs, dict) else enumerate(convs if isinstance(convs, list) else [])
    cid = ""
    for k, v in items:
        path = k if isinstance(k, str) else ""
        if isinstance(v, dict):
            path = v.get("cwd") or v.get("workspace") or v.get("path") or path
            v = v.get("conversation_id") or v.get("id") or v.get("cid") or ""
        if path and os.path.normcase(os.path.realpath(str(path))) == want and v:
            cid = str(v)
    if not cid:
        return ""
    answer = ""
    try:
        with open(base / "brain" / cid / ".system_generated" / "logs" / "transcript.jsonl", encoding="utf-8") as f:
            for line in f:
                if "PLANNER_RESPONSE" not in line:
                    continue
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                found = []
                def walk(x):
                    if isinstance(x, dict):
                        for kk, vv in x.items():
                            if kk in ("content", "text", "response") and isinstance(vv, str) and vv.strip():
                                found.append(vv)
                            else:
                                walk(vv)
                    elif isinstance(x, list):
                        for vv in x:
                            walk(vv)
                walk(ev)
                if found:
                    answer = found[-1]
    except OSError:
        return ""
    return answer


def chat_antigravity(prompt, timeout=TIMEOUT):
    """Google Antigravity CLI with your Google sign-in. Short prompts go inline; long ones (and any prompt
    when agy is a .cmd/.bat shim, where cmd.exe would mangle newlines and & | < >) are saved to a file
    in a fresh working folder that agy is asked to read."""
    exe = _need_exe("antigravity")
    with tempfile.TemporaryDirectory(prefix="clippilot-agy-") as d:
        shim = exe.lower().endswith((".cmd", ".bat"))
        if len(prompt) <= AGY_INLINE_MAX and not shim:
            ask = prompt
        else:
            (Path(d) / "prompt.md").write_text(prompt, encoding="utf-8")
            ask = ("Read the file prompt.md in the current folder and do exactly what it asks. "
                   "Reply with only the answer it asks for, nothing else.")
        r = subprocess.run([exe, "-p", ask, "--output-format", "json"], cwd=d, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        out = (r.stdout or "").strip()
        text, err = "", ""
        m = re.search(r"\{.*\}", out, re.S)
        if m:
            try:
                env = json.loads(m.group(0))
                if isinstance(env, dict) and ("response" in env or "status" in env):
                    text = str(env.get("response") or "")
                    e = env.get("error")
                    err = (e.get("message") if isinstance(e, dict) else str(e or "")) or ""
                    if str(env.get("status") or "").upper() in ("ERROR", "FAILED") and not err:
                        err = "status " + str(env.get("status"))
            except ValueError:
                pass
        if not text and out and not m:
            text = out                      # plain text answer
        if not text and not err:
            text = _agy_saved_answer(d)    # silent stdout bug
        if r.returncode != 0 or err or not text.strip():
            if err:
                r = subprocess.CompletedProcess(r.args, r.returncode, r.stdout, (r.stderr or "") + "\n" + err)
            raise _fail("agy", r)
        return text


# Read-only, like Codex's read-only sandbox: everything that writes, runs commands, fetches the web or
# starts subagents is denied; read/glob/grep stay. (Denying every tool made OpenCode's free models answer
# "Free usage limit reached" on OpenCode 2.6.6, while the same call with read tools worked.)
OPENCODE_READ_ONLY = json.dumps({"permission": {t: "deny" for t in (
    "edit", "write", "patch", "multiedit", "bash", "execute", "shell", "webfetch", "websearch", "codesearch",
    "task", "subagent")}})
_OPENCODE_FLAGS = {}


def _run_tree(cmd, input=None, cwd=None, env=None, timeout=TIMEOUT):
    """subprocess.run that really stops at the timeout: on Windows an npm .cmd shim starts the real exe as
    a child that keeps the output pipes open after the shim is killed, so the whole process tree is killed."""
    win = os.name == "nt"
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd,
                         env=env, text=True, encoding="utf-8", errors="replace",
                         **({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if win else {"start_new_session": True}))
    try:
        out, err = p.communicate(input, timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            if win:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=30)
            else:
                import signal
                os.killpg(p.pid, signal.SIGKILL)
        except (OSError, subprocess.SubprocessError):
            pass
        p.kill()
        try:
            p.communicate(timeout=10)
        except subprocess.TimeoutExpired:   # something still holds the pipes: give up on them
            for f in (p.stdout, p.stderr):
                try:
                    f.close()
                except OSError:
                    pass
        raise subprocess.TimeoutExpired(cmd, timeout)
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def _opencode_flags(exe):
    """Which `opencode run` flags this install has (1.x: --dir; 2.x: --standalone, --archived, no --dir).
    Read once per exe from `opencode run --help`."""
    if exe not in _OPENCODE_FLAGS:
        try:
            r = subprocess.run([exe, "run", "--help"], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=60, stdin=subprocess.DEVNULL)
            text = (r.stdout or "") + (r.stderr or "")
        except (OSError, subprocess.SubprocessError):
            text = ""
        _OPENCODE_FLAGS[exe] = {f for f in ("--dir", "--standalone", "--archived") if f in text}
    return _OPENCODE_FLAGS[exe]


def _opencode_model():
    """Settings > AI agent > OpenCode model (provider/model), "" = OpenCode's own default."""
    try:
        from .common import load_config
        m = str(load_config().get("opencode_model") or "").strip()
    except Exception:  # config missing/broken: OpenCode's default model
        return ""
    return m if GATEWAY_ID.fullmatch(m) else ""


def chat_opencode(prompt, model=None, timeout=TIMEOUT):
    """OpenCode CLI (`opencode run`) with whatever provider you signed in to, or a free OpenCode Zen model.
    Prompt on stdin (no command-line length limit, safe through the npm .cmd shim), an empty working
    folder, every tool denied, answer read from the --format json event stream. OpenCode 2.x runs with
    --standalone (its background service ignores the per-run permission config) and --archived."""
    exe = _need_exe("opencode")
    model = _opencode_model() if model is None else model
    flags = _opencode_flags(exe)
    with tempfile.TemporaryDirectory(prefix="clippilot-opencode-") as d:
        cmd = [exe, "run"]
        if "--standalone" in flags:
            cmd.append("--standalone")
        if "--archived" in flags:
            cmd.append("--archived")
        cmd += ["--format", "json"]
        if "--dir" in flags:
            cmd += ["--dir", d]
        if model:
            cmd += ["-m", model]
        env = {**os.environ, "OPENCODE_CONFIG_CONTENT": OPENCODE_READ_ONLY}
        r = _run_tree(cmd, input=prompt, cwd=d, env=env, timeout=timeout)
    parts, err = {}, ""
    for line in (r.stdout or "").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        part = ev.get("part") if isinstance(ev.get("part"), dict) else {}
        if ev.get("type") == "step_start":
            parts = {}                       # keep only the last step's text (earlier steps may be tool calls)
        elif ev.get("type") == "text" and isinstance(part.get("text"), str):
            parts[part.get("id") or len(parts)] = part["text"]
        elif ev.get("type") == "error":
            e = ev.get("error") if isinstance(ev.get("error"), dict) else {}
            data = e.get("data") if isinstance(e.get("data"), dict) else {}
            err = str(data.get("message") or e.get("message") or e.get("name") or "error")   # 1.x: data.message, 2.x: message
    text = "".join(parts.values())
    if r.returncode != 0 or err or not text.strip():
        problem = err or (r.stderr or "").strip()   # stderr first: stdout may be a long help text
        _OPENCODE_FLAGS.pop(exe, None)               # re-read the flags next time (OpenCode may have been updated)
        if problem:
            r = subprocess.CompletedProcess(r.args, r.returncode, "", problem)
        raise _fail("opencode", r)
    return text


def ai_name(model):
    key = agent_key(model)
    if key:
        return AGENTS[key]["name"]
    m = str(model).lower()
    if "claude" in m or "anthropic" in m:
        return "Claude"
    return str(model).split("/")[-1]


def _chat_one(model, prompt, timeout=TIMEOUT):
    key = agent_key(model)
    if key == "claude-code":
        return chat_claude_cli(prompt, timeout=timeout)
    if key == "codex":
        return chat_codex(prompt, timeout=timeout)
    if key == "antigravity":
        return chat_antigravity(prompt, timeout=timeout)
    if key == "opencode":
        return chat_opencode(prompt, timeout=timeout)
    api_key = os.environ.get("AI_GATEWAY_API_KEY")
    if not api_key:
        raise RuntimeError("AI_GATEWAY_API_KEY missing in .env")
    r = requests.post(f"{GATEWAY}/chat/completions", timeout=min(timeout, 300),
                      headers={"Authorization": f"Bearer {api_key}"},
                      json={"model": model, "messages": [{"role": "user", "content": prompt}],
                            "temperature": 0.4})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def fallback_for(model):
    """The backup agent from config (llm_fallback), or None (off, same as the main one, or unreadable)."""
    try:
        from .common import load_config
        fb = agent_key(load_config().get("llm_fallback"))
    except Exception:  # config missing/broken: no fallback, never a crash here
        return None
    return fb if fb and fb != agent_key(model) else None


def chat(model, prompt):
    """Ask the chosen AI. If it fails (not installed, signed out, limit reached) and a backup agent is
    set in Settings (llm_fallback), the same prompt goes to the backup."""
    try:
        return _chat_one(model, prompt)
    except Exception as e:
        fb = fallback_for(model)
        if not fb:
            raise
        log.warning("%s failed (%s); asking %s instead", ai_name(model), str(e)[:300], AGENTS[fb]["name"])
        progress(f"{ai_name(model)} failed, asking {AGENTS[fb]['name']} instead", str(e)[:120],
                 actor=AGENTS[fb]["name"])
        return _chat_one(fb, prompt)


def test_agent(model, timeout=180):
    """Send a tiny prompt -> {"ok", "reply", "seconds", "error"} (never raises)."""
    import time
    t = time.time()
    try:
        reply = _chat_one(model, "Reply with only the word OK.", timeout=timeout).strip()
        return {"ok": bool(reply), "reply": reply[:200], "seconds": round(time.time() - t, 1), "error": ""}
    except subprocess.TimeoutExpired:
        return {"ok": False, "reply": "", "seconds": round(time.time() - t, 1), "error": f"no answer in {timeout} s"}
    except Exception as e:
        return {"ok": False, "reply": "", "seconds": round(time.time() - t, 1), "error": str(e)[-400:]}


SCREEN_PROMPT = """You screen videos before we cut YouTube Shorts from them (credited). We want VIEWS:
moments people do not scroll past. Entertainment beats "valuable": gaming rage, streamer reactions,
fails, roasts, drama, heated arguments, shocking stories and pure chaos are great; slow lectures,
calm tutorials and talking-head monologues usually are not. Use the numbers too (views per hour =
how hot it is right now).
For each video below decide:
- "promotional": true if it is mainly an advertisement, product promotion, sales pitch, paid
  promotion or shop/brand marketing (e.g. selling a product with prices, dealers, phone numbers),
  false for real content.
- "quality": 1-10, minimum quality: is it watchable and real content (1 = spam, low effort,
  unwatchable; 6 = fine)?
- "virality": 1-10, how likely its best moments become Shorts that get views (hook, surprise,
  drama, humor, energy/reactions, payoff).
- "reason": max 12 words, in English.
Answer ONLY with JSON: {{"videos":[{{"id":"...","promotional":false,"quality":7,"virality":7,"reason":"..."}}]}}

VIDEOS:
{videos}
"""


def screen_candidates(cfg, cands):
    """{video_id: {promotional, quality, reason}} from one AI call over the candidates' metadata."""
    who = ai_name(cfg["llm_model"])
    progress(f"screening {len(cands)} videos: ads, quality, viral potential", "titles, descriptions, tags, views/h",
             actor=who)
    items = []
    for c in cands:
        items.append(json.dumps({"id": c["id"], "title": c.get("title"), "channel": c.get("channel"),
                                 "tags": (c.get("tags") or [])[:12], "views": c.get("views"),
                                 "views_per_hour": c.get("views_per_hour"), "age_days": c.get("age_days"),
                                 "platform": c.get("platform", "youtube"),
                                 "description": (c.get("description") or "")[:700]}, ensure_ascii=False))
    data = parse_json(chat(cfg["llm_model"], SCREEN_PROMPT.format(videos="\n".join(items))))
    out = {}
    for v in data.get("videos", []):
        try:
            out[str(v["id"])] = {"promotional": bool(v.get("promotional")), "quality": int(v.get("quality", 0)),
                                 "virality": int(v.get("virality") or 0), "reason": str(v.get("reason", ""))[:120]}
        except (KeyError, TypeError, ValueError):
            continue
    bad = sum(1 for v in out.values() if v["promotional"])
    progress(f"screened {len(out)} videos", f"{bad} look like ads", 100, actor=who)
    return out


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {"clips": []}


LANG_RULES = {
    "ml": ("The video is spoken in Malayalam; the transcript below is an automatic English translation "
           "and may have errors, so use the context. Write hook, title and description in Malayalam script; common English words "
           "may stay in English. Include \"malayalam\" in the hashtags."),
}


TOP_WINDOWS = 3


def signals_text(windows, used, notes, strict=True):
    """The signal hint for the prompt. With viewer signals (strict), clips MUST overlap a top window;
    with only sound / picture signals the windows are a hint."""
    if not windows:
        return ("\nVIEWER SIGNALS: none available for this video (no Most-replayed graph, comment "
                "timestamps or chat); judge from the transcript alone.\n")
    if not strict:
        lines = [f"- {_hms(a)}-{_hms(b)} ({a}-{b} s), score {sc:.2f}" for a, b, sc in windows[:TOP_WINDOWS]]
        return ("\nSOUND / PICTURE SIGNALS (" + ", ".join(used) + "): no viewer data for this video, but these "
                "windows have the loudest reactions, laughter / cheering or fastest cutting (best first):\n" +
                "\n".join(lines) + "\nUse them as a hint: prefer these moments when the transcript agrees, but a "
                "clearly better moment elsewhere is fine.\n")
    lines = [f"- {_hms(a)}-{_hms(b)} ({a}-{b} s), hype {sc:.2f}" for a, b, sc in windows[:TOP_WINDOWS]]
    return ("\nVIEWER SIGNALS (" + ", ".join(used) + "): real viewers rewatched / commented / chatted most "
            "in these windows (best first):\n" + "\n".join(lines) + ("\n" + "\n".join(notes) if notes else "") +
            "\nRULE: every clip MUST be inside or overlapping one of these windows (at least 10 seconds of "
            "overlap). Start/end may extend a little beyond a window to get a clean hook and payoff, but do "
            "not pick moments elsewhere in the video.\n")


def overlaps_hype(c, windows):
    """True if the clip shares at least min(10 s, a third of its length) with one of the windows."""
    need = min(10.0, (c["end"] - c["start"]) / 3)
    return any(min(c["end"], b) - max(c["start"], a) >= need for a, b, _ in windows)


def fallback_clip(window, words, cfg, duration):
    """(start, end) from the best hype window, trimmed to sentence boundaries where the words allow."""
    a, b = float(window[0]), float(window[1])
    min_s, max_s = cfg["clip_min_seconds"], cfg["clip_max_seconds"]
    start, end = a, min(b, a + max_s, duration)
    ws = sorted(words or [], key=lambda w: w["start"])
    if ws:
        def sentence_start(i):
            return i == 0 or ws[i - 1]["word"].endswith((".", "?", "!")) or ws[i]["start"] - ws[i - 1]["end"] > 0.7
        starts = [w["start"] for i, w in enumerate(ws) if a - 5 <= w["start"] <= a + 15 and sentence_start(i)]
        if starts:
            start = min(starts, key=lambda t: abs(t - a))
        else:
            near = [w["start"] for w in ws if w["start"] >= a]
            start = near[0] if near and near[0] <= a + 15 else a
        ends = [w["end"] for w in ws if start + min_s <= w["end"] <= start + max_s
                and w["word"].endswith((".", "?", "!"))]
        if ends:
            end = min(ends, key=lambda t: abs(t - b))
        else:
            inside = [w["end"] for w in ws if start + min_s <= w["end"] <= start + max_s]
            end = max(inside) if inside else min(start + max_s, duration)
    end = min(end, duration, start + max_s)
    if end - start < min_s * 0.8:
        start = max(0.0, end - min_s)
    return round(start, 2), round(end, 2)


def _hms(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def _valid_clips(data, cfg, video, short):
    """Clips with sane times; virality copied into "score". No score filter here."""
    out = []
    for c in data.get("clips", []) if isinstance(data, dict) else []:
        try:
            s, e = float(c["start"]), float(c["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if e - s > cfg["clip_max_seconds"]:
            e = s + cfg["clip_max_seconds"]
        min_len = min(cfg["clip_min_seconds"] * 0.8, video["duration"] * 0.8) if short else cfg["clip_min_seconds"] * 0.8
        if e - s < min_len or s < 0 or e > video["duration"] + 1:
            continue
        try:
            c["score"] = float(c.get("virality", c.get("score", 0)))
        except (TypeError, ValueError):
            c["score"] = 0.0
        c["start"], c["end"] = s, e
        out.append(c)
    return out


def avoid_text(cuts):
    """Prompt lines for the parts of this video that were already made into clips."""
    if not cuts:
        return ""
    return ("\nALREADY CLIPPED: these parts of this video are already clips: " +
            ", ".join(f"{_hms(c['start'])}-{_hms(c['end'])} ({c['start']:g}-{c['end']:g} s)" for c in cuts) +
            ". Pick DIFFERENT moments: no clip may overlap these parts (keep at least 5 seconds away). "
            "If no other moment is good enough, return an empty clips list.\n")


def pick_moments(cfg, video, transcript, n, lang="en", windows=None, used=(), notes=(), words=None, strict=True,
                 avoid=(), whole=True):
    """The best moments as clip dicts. whole = the transcript covers the full video: a video that tells
    one story then gives a single clip with the whole story in "parts" (see story.py)."""
    from . import story
    # keep the prompt a reasonable size for long videos
    transcript = transcript[:120_000]
    short = video.get("duration", 0) <= cfg["clip_max_seconds"] + 5
    sig = signals_text(windows, used, notes, strict) if not short else (
        "\nThis is already a short clip the creator's viewers made popular: use it whole or trim it to the "
        "strongest part (it may be shorter than the usual minimum).\n")
    sig += avoid_text(avoid)
    from .tagging import CATEGORY_HINT
    can_tell = story.possible(cfg, video, lang, whole) and not story.told(cfg, video, avoid)
    lang_rule = LANG_RULES.get(lang, "Write hook, title and description in English.")
    prompt = PROMPT.format(title=video["title"], channel=video["channel"], n=n, signals=sig,
                           story_ask=story.ASK if can_tell else "", story_json='"is_story":false,' if can_tell else "",
                           categories=CATEGORY_HINT,
                           min_s=cfg["clip_min_seconds"], max_s=cfg["clip_max_seconds"],
                           lang_rule=lang_rule,
                           transcript=transcript)
    who = ai_name(cfg["llm_model"])
    progress("reading the transcript, picking the best moments and writing titles",
             f"{len(transcript.splitlines())} transcript lines, wants {n} moment(s)", actor=who)
    data = parse_json(chat(cfg["llm_model"], prompt))
    src = data.get("source") or {}
    why = str(src.get("reason") or "")
    try:
        quality = int(src.get("content_quality")) if src.get("content_quality") is not None else None
    except (TypeError, ValueError):
        quality = None
    min_q = int(cfg.get("min_quality", 6) or 0)
    if cfg.get("skip_promotional", True) and src.get("is_promotional"):
        log.info("AI: skip, looks like an ad / product promotion: %s (%s)", video["title"], why)
        progress("skipped: looks like a product ad", why, actor=who)
        return []
    if min_q and quality is not None and quality < min_q:
        log.info("AI: skip, content quality %s < %s: %s (%s)", quality, min_q, video["title"], why)
        progress(f"skipped: quality {quality}/10 is below {min_q}", why, actor=who)
        return []
    if can_tell and src.get("is_story") is True:
        clip = story.plan(cfg, video, words, lang, lang_rule)
        if clip:
            log.info("AI: whole story in %d parts, %s: %s", len(clip["parts"]), _hms(clip["seconds"]), clip["title"])
            return [clip]
        log.info("AI: could not fit the whole story, using a single moment: %s", video["title"])
        progress("the whole story didn't fit: using a single moment", video["title"], actor=who)
    min_score = int(cfg.get("min_clip_score", 7) or 0)
    clips = _valid_clips(data, cfg, video, short)
    top = list(windows or [])[:TOP_WINDOWS] if (strict and not short) else []
    if top:  # real viewer signals: the clip must be where the viewers reacted
        ok = [c for c in clips if overlaps_hype(c, top)]
        if not ok:
            off = ", ".join(f"{_hms(c['start'])}-{_hms(c['end'])}" for c in clips) or "none usable"
            log.info("AI: clips outside the hype windows (%s), asking again", off)
            progress("clips were outside the hype windows: asking again", off, actor=who)
            retry = prompt + ("\n\nYOUR PREVIOUS ANSWER picked moments outside the viewer hype windows (" + off +
                              "). Answer again with the same JSON format; every clip MUST overlap one of: " +
                              ", ".join(f"{_hms(a)}-{_hms(b)}" for a, b, _ in top) + ".\n")
            again = _valid_clips(parse_json(chat(cfg["llm_model"], retry)), cfg, video, short)
            ok = [c for c in again if overlaps_hype(c, top)]
            clips = clips + again
        if not ok:  # still nothing: cut the best window ourselves, keep Claude's words if any
            s, e = fallback_clip(top[0], words, cfg, video["duration"])
            best = max(clips, key=lambda c: c.get("score", 0), default={})
            ok = [{"start": s, "end": e, "hook": best.get("hook") or "Wait for it",
                   "title": best.get("title") or video["title"][:70],
                   "description": best.get("description") or "The moment viewers replayed the most.",
                   "hashtags": best.get("hashtags") or [], "hook_strength": None,
                   "score": float(max(min_score, best.get("score", 0) or 0)), "fallback": True,
                   "reason": "most-replayed window (Claude's picks missed it)"}]
            log.info("AI: using the best hype window %s-%s directly", _hms(s), _hms(e))
            progress("using the hottest window directly", f"{_hms(s)}-{_hms(e)}", actor="ClipPilot")
        for c in ok:
            c["in_hype_window"] = True
        clips = ok
    kept = []
    for c in clips:
        if min_score and not c.get("fallback") and c["score"] < min_score:
            log.info("AI: clip virality %s < %s, dropped: %s", c["score"], min_score, c.get("title"))
            continue
        kept.append(c)
    clips = kept
    clips.sort(key=lambda c: c.get("score", 0), reverse=True)
    log.info("AI picked %d usable moments", len(clips))
    if quality is not None:
        log.info("AI: content quality %s/10 (%s)", quality, why)
    for c in clips:
        log.info("AI clip: virality %s, hook %s, %s-%s: %s (%s)", c.get("score"), c.get("hook_strength"),
                 _hms(c["start"]), _hms(c["end"]), c.get("title"), c.get("reason", ""))
    progress(f"picked {len(clips)} usable moment(s)" + (f", quality {quality}/10" if quality is not None else ""),
             "; ".join(c.get("title", "") for c in clips[:3]), 100, actor=who)
    return clips


QUERY_PROMPT = """People in Kerala / India search YouTube for this subject: "{topic}"
Write up to 5 YouTube search queries that find recent videos ABOUT it: the subject in English, in
Malayalam script (if it is a Kerala / Malayalam subject), and with words people add (news, debate,
reaction, explained, latest). Short queries, the way people type them.
Answer ONLY with JSON: {{"queries":["...","..."]}}"""


def topic_queries(cfg, topic):
    """Search queries for a subject you typed (English + Malayalam variants). Falls back to simple ones."""
    try:
        progress("writing search queries for your topic", topic, actor=ai_name(cfg["llm_model"]))
        got = [str(q).strip() for q in (parse_json(chat(cfg["llm_model"], QUERY_PROMPT.format(topic=topic)))
                                         .get("queries") or []) if str(q).strip()]
    except Exception as e:  # noqa: BLE001 - the simple queries still work
        log.warning("topic queries from AI failed (%s); using simple ones", e)
        got = []
    out = []
    for q in [topic] + got[:5] + [f"{topic} malayalam", f"{topic} news"]:
        if q.lower() not in (o.lower() for o in out):
            out.append(q[:100])
    return out[:6]


RELEVANCE_PROMPT = """We want to clip a YouTube Short about this subject: "{topic}"
For each video below say if it is really ABOUT that subject (not just a word in common, not an
unrelated video that games the search). Answer ONLY with JSON:
{{"videos":[{{"id":"...","relevant":true,"reason":"max 12 words"}}]}}

VIDEOS:
{videos}
"""


def relevance(cfg, topic, cands):
    """{video_id: (relevant, reason)} from one AI call. Raises on failure (the caller decides)."""
    who = ai_name(cfg["llm_model"])
    progress(f'checking which videos are really about "{topic}"', f"{len(cands)} videos", actor=who)
    items = [json.dumps({"id": c["id"], "title": c.get("title"), "channel": c.get("channel"),
                         "tags": (c.get("tags") or [])[:10], "description": (c.get("description") or "")[:400]},
                        ensure_ascii=False) for c in cands]
    data = parse_json(chat(cfg["llm_model"], RELEVANCE_PROMPT.format(topic=topic, videos="\n".join(items))))
    return {str(v.get("id")): (bool(v.get("relevant")), str(v.get("reason") or "")[:120])
            for v in data.get("videos", []) if v.get("id")}


if __name__ == "__main__":   # python -m clipper.ai --test codex  (the panel's Test button)
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "--test":
        print(json.dumps(test_agent(sys.argv[2])))

"""Voices for Create. Every provider gives (seconds, a time for every spoken word).

edge      free Microsoft Edge voices, no key, exact word times; "+tuned" = livelier pitch, speed and pauses
indicf5   free AI4Bharat IndicF5 (MIT) on its public Hugging Face demo; copies the tone of a short reference clip
sarvam    Sarvam Bulbul (SARVAM_API_KEY)
eleven    ElevenLabs (ELEVENLABS_API_KEY), exact times
IndicF5 and Sarvam send no word times: they are estimated from word lengths and pauses.
Stdlib only at import time (the web panel imports this)."""
import asyncio
import base64
import json
import os
import re
import subprocess
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ENV = ROOT / ".env"
REFS = Path(__file__).parent / "voices"  # IndicF5 reference clips (from its MIT repo) and ready-made samples
SAMPLES = ROOT / "data" / "create" / "samples"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
RATE_OK = re.compile(r"^[+-]\d{1,2}%$")

PROVIDERS = [
    {"id": "edge", "label": "Microsoft Edge", "note": "Free, no key."},
    {"id": "indicf5", "label": "IndicF5", "key": "HF_TOKEN", "optional": True,
     "url": "https://huggingface.co/settings/tokens",
     "note": "Free. Your script text is sent to AI4Bharat's public demo on Hugging Face, which has a daily limit and "
             "can be busy. A free Hugging Face token (optional) raises the limit."},
    {"id": "sarvam", "label": "Sarvam", "key": "SARVAM_API_KEY", "url": "https://indus.sarvam.ai",
     "note": "Paid, about ₹1 to ₹3 per Short; new accounts get ₹100 free. Made for Indian languages."},
    {"id": "eleven", "label": "ElevenLabs", "key": "ELEVENLABS_API_KEY",
     "url": "https://elevenlabs.io/app/settings/api-keys",
     "note": "Very expressive. The free plan is not for commercial use and needs a credit in the title; "
             "a paid plan covers monetised videos."},
]
KEYS = [p["key"] for p in PROVIDERS if p.get("key")]

_SARVAM = [("sarvam:gokul_ta_narration", "Gokul (male, narration, newest model)"),
           ("sarvam:vijay_ta_narration", "Vijay (male, narration, newest model)"),
           ("sarvam:aravind_ta_suspense", "Aravind (male, suspense, newest model)"),
           ("sarvam:kavitha_te_narration", "Kavitha (female, narration, newest model)"),
           ("sarvam:shubh", "Shubh (male)"), ("sarvam:gokul", "Gokul (male)"),
           ("sarvam:ritu", "Ritu (female)"), ("sarvam:kavitha", "Kavitha (female)")]
_ELEVEN = [("eleven:JBFqnCBsd6RMkjVDRZzb", "George (male, warm storyteller)"),
           ("eleven:TX3LPaxmHKxFdv7VOQHJ", "Liam (male, energetic)"),
           ("eleven:nPczCjzI2devNBz1zQrb", "Brian (male, deep)"),
           ("eleven:EXAVITQu4vr4xnSDxMaL", "Sarah (female, confident)"),
           ("eleven:FGY2WhTYpPnrIDTdsKH5", "Laura (female, enthusiastic)"),
           ("eleven:cgSgspJ2msm6clMCkdW9", "Jessica (female, playful)")]
VOICES = {  # the first one is the default
    "ml": [("ml-IN-MidhunNeural+tuned", "Midhun, livelier (male)"),
           ("ml-IN-SobhanaNeural+tuned", "Sobhana, livelier (female)"),
           ("ml-IN-MidhunNeural", "Midhun, plain (male)"), ("ml-IN-SobhanaNeural", "Sobhana, plain (female)"),
           ("indicf5:tam", "Female 1 (cheerful)"), ("indicf5:kan", "Female 2 (cheerful)"),
           ("indicf5:mar", "Male (calm)")] + _SARVAM + _ELEVEN,
    "en": [("en-US-AndrewNeural", "Andrew (US, male)"), ("en-US-AvaNeural", "Ava (US, female)"),
           ("en-US-BrianNeural", "Brian (US, male)"), ("en-GB-SoniaNeural", "Sonia (UK, female)"),
           ("en-IN-PrabhatNeural", "Prabhat (India, male)"), ("en-IN-NeerjaNeural", "Neerja (India, female)")]
    + _SARVAM + _ELEVEN,
}
TUNED = {"ml-IN-MidhunNeural": (8, "+4Hz"), "ml-IN-SobhanaNeural": (6, "+6Hz")}
SAMPLE_TEXT = {
    "ml": "നിങ്ങൾക്കറിയാമോ? നമ്മുടെ ശരീരത്തിൽ, ഇരുനൂറ്റിയാറ് എല്ലുകളുണ്ട്. പക്ഷേ, ഒരു കുഞ്ഞ് ജനിക്കുമ്പോൾ, "
          "മുന്നൂറോളം എല്ലുകളുണ്ട്! അപ്പൊ ബാക്കി എവിടെ പോയി? അതാണ്, ശരിക്കും രസം!",
    "en": "Did you know? An adult has two hundred and six bones. But a newborn baby has around three hundred! "
          "So where did the rest go? That is the fun part.",
}
F5_URL = "https://ai4bharat-indicf5.hf.space/gradio_api"
F5_REF_TEXT = {
    "tam": "நான் நெனச்ச மாதிரியே அமேசான்ல பெரிய தள்ளுபடி வந்திருக்கு. கம்மி காசுக்கே அந்தப் புது சேம்சங் மாடல "
           "வாங்கிடலாம்.",
    "kan": "ನಮ್‌ ಫ್ರಿಜ್ಜಲ್ಲಿ  ಕೂಲಿಂಗ್‌ ಸಮಸ್ಯೆ ಆಗಿ ನಾನ್‌ ಭಾಳ ದಿನದಿಂದ ಒದ್ದಾಡ್ತಿದ್ದೆ, ಆದ್ರೆ ಅದ್ನೀಗ ಮೆಕಾನಿಕ್ ಆಗಿರೋ ನಿಮ್‌ "
           "ಸಹಾಯ್ದಿಂದ ಬಗೆಹರಿಸ್ಕೋಬೋದು ಅಂತಾಗಿ ನಿರಾಳ ಆಯ್ತು ನಂಗೆ.",
    "mar": "या प्रथाला एकोणीसशे पंचातर ईसवी पासून भारतीय दंड संहिताची धारा चारशे अठ्ठावीस आणि चारशे एकोणतीसच्या "
           "अन्तर्गत निषेध केला.",
}


class VoiceError(RuntimeError):
    """A failure that trying again at once won't fix (missing key, no credit, daily limit)."""


def default_voice(lang):
    return VOICES.get(lang, VOICES["en"])[0][0]


def provider(voice):
    p = voice.split(":", 1)[0]
    return p if p in ("indicf5", "sarvam", "eleven") else "edge"


# ------------------------------------------------------------------ keys (.env)

def get_key(name):
    """The key from .env (read fresh, so the panel sees a new one at once) or the environment."""
    try:
        for line in ENV.read_text(encoding="utf-8-sig").splitlines():
            m = re.match(rf"\s*(?:export\s+)?{name}\s*=\s*(.*)$", line)
            if m and (v := m.group(1).strip().strip("\"'")):
                return v
    except OSError:
        pass
    return os.environ.get(name, "")


def save_key(name, value):
    """Put one key in .env (empty = remove it); every other line stays as it is."""
    if name not in KEYS:
        raise ValueError("Unknown key")
    value = str(value or "").strip()
    if value and not re.fullmatch(r"[A-Za-z0-9_.\-]{8,300}", value):
        raise ValueError("That doesn't look like an API key (letters, digits, - and _ only).")
    lines = ENV.read_text(encoding="utf-8-sig").splitlines() if ENV.exists() else []
    lines = [x for x in lines if not re.match(rf"\s*(?:export\s+)?{name}\s*=", x)]
    if value:
        lines.append(f"{name}={value}")
    tmp = ENV.with_name(".env.tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, ENV)


def _need_key(name, label):
    k = get_key(name)
    if not k:
        raise VoiceError(f"{label} needs an API key: add it on the Create page under Voice")
    return k


# ------------------------------------------------------------------ providers: write out, return word times or None

async def _edge_async(text, voice, out, rate, pitch):
    import edge_tts
    words = []
    com = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    with open(out, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append({"t": round(ch["offset"] / 1e7, 3), "d": round(ch["duration"] / 1e7, 3),
                              "text": ch["text"]})
    return words


def livelier(text):
    """Pauses a storyteller makes: a beat on the opening question and after "but..." / "so..." words."""
    text = re.sub(r"^([^.!?…]+)\?", r"\1...?", text.strip())
    return re.sub(r"(^|[.!?…]\s+)(പക്ഷേ|പക്ഷെ|അപ്പോൾ|അപ്പൊ|എന്നാൽ|എന്നിട്ട്)[,\s]+", r"\1\2... ", text)


def _edge(text, voice, out, rate):
    base, _, tuned = voice.partition("+")
    pitch, said = "+0Hz", text
    if tuned and base in TUNED:
        extra, pitch = TUNED[base]
        rate, said = f"{int(rate[:-1]) + extra:+d}%", livelier(text)
    return _punctuate(asyncio.run(_edge_async(said, base, out, rate, pitch)), text)


def _fail(r, label):
    """Turn an API error answer into a short message; never repeats the key."""
    try:
        d = r.json()
        d = d.get("error") or d.get("detail") or d
        msg = d.get("message") if isinstance(d, dict) else d
    except (ValueError, AttributeError):
        msg = ""
    msg = f"{label}: {str(msg or 'request refused')[:200]} (HTTP {r.status_code})"
    raise (RuntimeError if r.status_code >= 500 or r.status_code == 429 else VoiceError)(msg)


def _sarvam(text, voice, out, rate):
    import requests
    speaker = voice.split(":", 1)[1]
    r = requests.post("https://api.sarvam.ai/text-to-speech", timeout=90,
                      headers={"api-subscription-key": _need_key("SARVAM_API_KEY", "Sarvam")},
                      json={"text": text[:2500], "speaker": speaker, "temperature": 0.8,
                            "language_code": "ml-IN" if _is_malayalam(text) else "en-IN",
                            "model": "bulbul:v4-flash" if "_" in speaker else "bulbul:v3",
                            "pace": round(1 + int(rate[:-1]) / 100, 2), "speech_sample_rate": 44100,
                            "output_audio_codec": "mp3"})
    if r.status_code != 200:
        _fail(r, "Sarvam")
    Path(out).write_bytes(b"".join(base64.b64decode(a) for a in r.json()["audios"]))


def _eleven(text, voice, out, rate):
    import requests
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice.split(':', 1)[1]}/with-timestamps",
                      timeout=120, headers={"xi-api-key": _need_key("ELEVENLABS_API_KEY", "ElevenLabs")},
                      json={"text": text, "model_id": "eleven_v4", "language_code": "ml" if _is_malayalam(text) else "en",
                            "voice_settings": {"speed": max(.7, min(1.2, 1 + int(rate[:-1]) / 100))}})
    if r.status_code != 200:
        _fail(r, "ElevenLabs")
    d = r.json()
    Path(out).write_bytes(base64.b64decode(d["audio_base64"]))
    return _chars_to_words(d.get("alignment") or {})


def _indicf5(text, voice, out, rate):
    import requests
    ref = voice.split(":", 1)[1]
    tok = get_key("HF_TOKEN")
    hd = {"Authorization": f"Bearer {tok}"} if tok else {}
    with open(REFS / f"{ref}.flac", "rb") as f:
        r = requests.post(f"{F5_URL}/upload", files={"files": (f"{ref}.flac", f, "audio/flac")}, headers=hd, timeout=60)
    if r.status_code != 200:
        _fail(r, "IndicF5 demo")
    data = [text, {"path": r.json()[0], "meta": {"_type": "gradio.FileData"}}, F5_REF_TEXT[ref]]
    r = requests.post(f"{F5_URL}/call/synthesize_speech", json={"data": data}, headers=hd, timeout=60)
    if r.status_code != 200:
        _fail(r, "IndicF5 demo")
    event = None
    with requests.get(f"{F5_URL}/call/synthesize_speech/{r.json()['event_id']}", headers=hd, stream=True,
                      timeout=(30, 180)) as s:
        for line in s.iter_lines():
            line = line.decode("utf-8")
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:") and event == "error":
                msg = line[5:].strip()
                raise (VoiceError if "quota" in msg.lower() else RuntimeError)(
                    f"IndicF5 demo: {'busy or over its daily limit' if msg in ('null', '') else msg[:200]}")
            elif line.startswith("data:") and event == "complete":
                path = json.loads(line[5:])[0]["path"]
                break
        else:
            raise RuntimeError("IndicF5 demo: no answer")
    wav = requests.get(f"{F5_URL}/file={path}", headers=hd, timeout=60)  # built from our own host, not a URL it sends
    if wav.status_code != 200:
        _fail(wav, "IndicF5 demo")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "pipe:0", "-af", f"atempo={1 + int(rate[:-1]) / 100}",
                        "-f", "mp3", "-b:a", "160k", str(out)], input=wav.content, capture_output=True,
                       creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError("IndicF5 demo: the sound it sent could not be read")


SPEAK = {"edge": _edge, "indicf5": _indicf5, "sarvam": _sarvam, "eleven": _eleven}


# ------------------------------------------------------------------ word times

def duration(path: Path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, creationflags=NO_WINDOW)
    return float(r.stdout.strip() or 0)


def _is_malayalam(text):
    return bool(re.search(r"[\u0d00-\u0d7f]", text))


def _speech_span(path, secs):
    """(first, last) second with sound: the clip without the silence at both ends."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "silencedetect=n=-40dB:d=0.1", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    a = ends[0] if starts and ends and starts[0] <= 0.05 else 0.0
    b = starts[-1] if starts and (len(ends) < len(starts) or ends[-1] >= secs - 0.05) else secs
    return (a, b) if b - a > 0.2 else (0.0, secs)


def _spread(text, a, b):
    """Estimated word times between a and b: long words take longer, punctuation adds a pause."""
    words = [w for w in text.split() if re.search(r"\w", w)]
    size = [len(re.sub(r"[^\w]", "", w)) + 2 for w in words]
    gap = [6 if re.search(r"[.!?…]+$", w) else 3 if re.search(r"[,;:]$", w) else 0 for w in words]
    if gap:
        gap[-1] = 0
    unit, t, out = (b - a) / max(1, sum(size) + sum(gap)), a, []
    for w, s, g in zip(words, size, gap):
        out.append({"t": round(t, 3), "d": round(s * unit, 3), "text": w})
        t += (s + g) * unit
    return out


def _chars_to_words(al):
    out, cur = [], None
    for ch, s, e in zip(al.get("characters") or [], al.get("character_start_times_seconds") or [],
                        al.get("character_end_times_seconds") or []):
        if ch.isspace():
            cur = None
        elif cur is None:
            cur = {"t": round(s, 3), "d": round(e - s, 3), "text": ch}
            out.append(cur)
        else:
            cur["text"] += ch
            cur["d"] = round(e - cur["t"], 3)
    return out


def _punctuate(words, text):
    """Word timings come without punctuation; put the commas / full stops back so phrases break right."""
    pos = 0
    for w in words:
        i = text.find(w["text"], pos)
        if i < 0:
            continue
        j = i + len(w["text"])
        m = re.match(r"[.,!?;:।…\"')\]]+", text[j:])
        if m:
            w["text"] += m.group(0).replace('"', "").replace("'", "")
            j += len(m.group(0))
        pos = j
    return words


# ------------------------------------------------------------------ the two things others call

def speak(text, voice, out: Path, rate="+0%", tries=3):
    """Write out (mp3) and return (seconds, [{t, d, text}]) for one piece of narration."""
    rate = rate if RATE_OK.match(rate or "") else "+0%"
    err = None
    for _ in range(tries):  # the voice services sometimes drop a connection: try again
        try:
            words = SPEAK[provider(voice)](text, voice, out, rate)
            secs = duration(out)
            if secs > 0:
                return secs, words or _spread(text, *_speech_span(out, secs))
        except VoiceError:
            raise
        except Exception as e:  # noqa: BLE001
            err = e
    raise RuntimeError(f"the voice service failed ({voice}): {err}")


_sample_lock = threading.Lock()


def sample_path(voice, lang):
    """Where the example of a voice is: shipped with ClipPilot (IndicF5) or made once on this PC."""
    if provider(voice) == "indicf5":
        return REFS / f"sample_{voice.split(':', 1)[1]}.mp3"
    return SAMPLES / (re.sub(r"[^A-Za-z0-9]+", "_", f"{lang}_{voice}") + ".mp3")


def sample(voice, lang):
    """The example mp3 of a known voice, made on the first play (a paid voice uses a little credit once)."""
    if voice not in [v for v, _ in VOICES.get(lang, [])]:
        raise ValueError("Unknown voice")
    p = sample_path(voice, lang)
    with _sample_lock:
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".part")
            speak(SAMPLE_TEXT[lang], voice, tmp, tries=2)
            os.replace(tmp, p)
    return p

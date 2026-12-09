"""Free Microsoft Edge neural voices (edge-tts, no key) with a time for every spoken word."""
import asyncio
import re
import subprocess
from pathlib import Path

VOICES = {
    "ml": [("ml-IN-SobhanaNeural", "Sobhana (female)"), ("ml-IN-MidhunNeural", "Midhun (male)")],
    "en": [("en-US-AndrewNeural", "Andrew (US, male)"), ("en-US-AvaNeural", "Ava (US, female)"),
           ("en-US-BrianNeural", "Brian (US, male)"), ("en-GB-SoniaNeural", "Sonia (UK, female)"),
           ("en-IN-PrabhatNeural", "Prabhat (India, male)"), ("en-IN-NeerjaNeural", "Neerja (India, female)")],
}
RATE_OK = re.compile(r"^[+-]\d{1,2}%$")


def default_voice(lang):
    return VOICES.get(lang, VOICES["en"])[0][0]


async def _speak(text, voice, out: Path, rate):
    import edge_tts
    words = []
    com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    with open(out, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append({"t": round(ch["offset"] / 1e7, 3), "d": round(ch["duration"] / 1e7, 3),
                              "text": ch["text"]})
    return words


def duration(path: Path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def speak(text, voice, out: Path, rate="+0%", tries=3):
    """Write out (mp3) and return (seconds, [{t, d, text}]) for one piece of narration."""
    rate = rate if RATE_OK.match(rate or "") else "+0%"
    err = None
    for _ in range(tries):  # the voice service sometimes drops a connection: try again
        try:
            words = asyncio.run(_speak(text, voice, out, rate))
            secs = duration(out)
            if secs > 0:
                return secs, _punctuate(words, text)
        except Exception as e:  # noqa: BLE001
            err = e
    raise RuntimeError(f"the voice service failed ({voice}): {err}")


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

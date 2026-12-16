"""Persistent raster assets. Text agents and image generators are separate capabilities.

Only built-in image tools are requested from the CLI providers; never fall back to a
paid API or accept a text answer as a successful image. Imports and generated files
are decoded, bounded and copied into our own content-addressed store.
"""
import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

BUILTIN = Path(__file__).resolve().parent / "assets"
STORE = Path(__file__).resolve().parents[2] / "data" / "create" / "assets"
MAX_BYTES = 10_000_000


def resolve(ref):
    if not isinstance(ref, str) or not re.fullmatch(r"(?:builtin|user)/[A-Za-z0-9_./-]+\.(?:png|jpg|jpeg|webp)", ref):
        raise ValueError("Choose an image from the asset library.")
    kind, name = ref.split("/", 1)
    root = (BUILTIN if kind == "builtin" else STORE).resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Image not found in the asset library.")
    return path


def data_url(ref):
    path = resolve(ref)
    mime = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp"}[path.suffix.lower()]
    return f"data:image/{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def import_image(raw):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Use a PNG, JPEG or WebP image smaller than 10 MB.")
    # Check dimensions before a full decode (imdecode otherwise allocates first).
    import cv2
    import numpy as np
    if raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw) >= 24:
        w, h = int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")
        if not w or not h or w * h > 24_000_000 or max(w, h) > 8192:
            raise ValueError("Image dimensions must be at most 8192 px and 24 megapixels.")
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None or len(im.shape) != 3 or im.shape[2] not in (3, 4):
        raise ValueError("Use a colour PNG, JPEG or WebP image.")
    h, w = im.shape[:2]
    if min(w, h) < 32 or w * h > 24_000_000 or max(w, h) > 8192:
        raise ValueError("Image dimensions must be 32–8192 px and at most 24 megapixels.")
    ok, encoded = cv2.imencode(".png", im)
    if not ok:
        raise ValueError("Could not read this image.")
    blob = encoded.tobytes()
    name = hashlib.sha256(blob).hexdigest()[:32] + ".png"
    STORE.mkdir(parents=True, exist_ok=True)
    path = STORE / name
    if not path.exists():
        path.write_bytes(blob)
    return "user/" + name


def provider_info():
    from ..agents import find_exe
    return [{"key": "manual", "name": "Import images / reuse saved art", "installed": True},
            {"key": "codex", "name": "Codex image tool", "installed": bool(find_exe("codex"))},
            {"key": "antigravity", "name": "Antigravity image tool", "installed": bool(find_exe("agy"))}]


def answer_file(answer):
    """Both providers may wrap the final JSON in an envelope and brief prose."""
    for _ in range(3):
        match = re.search(r"\{.*\}", answer or "", re.S)
        result = json.loads(match.group(0)) if match else {}
        if isinstance(result.get("file"), str):
            return result["file"]
        answer = result.get("response") if isinstance(result.get("response"), str) else ""
    return None


def generate(asset, art, provider="codex", references=(), force=False):
    """Run one isolated image job, return a durable library ref; failure is explicit.

    Availability is established by an actual produced image, not installation or
    a model claiming it can generate. The cache includes prompt, art and references.
    """
    from ..agents import find_exe
    if provider not in ("codex", "antigravity"):
        raise ValueError("Choose Codex or Antigravity to generate art, or import an image.")
    exe = find_exe("codex" if provider == "codex" else "agy")
    if not exe:
        raise RuntimeError(f"{provider} is not installed. Import an image or choose another generator.")
    brief = {"prompt": asset["prompt"], "art": art, "transparent": asset.get("kind") in ("actor", "prop"),
             "provider": provider, "references": [hashlib.sha256(resolve(r).read_bytes()).hexdigest() for r in references]}
    key = hashlib.sha256(json.dumps(brief, sort_keys=True).encode()).hexdigest()
    receipt = STORE / (key + ".json")
    if receipt.is_file() and not force:
        try:
            saved = json.loads(receipt.read_text(encoding="utf-8"))
            resolve(saved["ref"])
            return saved["ref"]
        except (ValueError, KeyError, OSError):
            pass
    transparent = asset.get("kind") in ("actor", "prop")
    with tempfile.TemporaryDirectory(prefix="clippilot-image-") as td:
        wd = Path(td)
        for i, ref in enumerate(references):
            (wd / f"reference_{i}.png").write_bytes(resolve(ref).read_bytes())
        prompt = ("Create ONE raster image using your BUILT-IN generative image tool. Do not write SVG, HTML, "
                  "Python drawing code or use any paid API/CLI fallback. If that tool is unavailable, stop and say so. "
                  "Do not run shell commands or copy the image: the caller will import it. Return ONLY JSON "
                  "{\"file\":\"absolute path to the generated image\"} using the image tool's real saved path. "
                  "Do not modify any project files.\nArt direction: " + art +
                  "\nAsset: " + asset["prompt"] +
                  ("\nUse a genuinely transparent background; preserve alpha." if transparent else "\nNo text, logos, captions or border.") +
                  ("\nUse the reference_*.png files here as visual style/identity references." if references else ""))
        (wd / "prompt.md").write_text(prompt, encoding="utf-8")
        if provider == "codex":
            # Keep login but avoid a stale user's model override. No approval bypass.
            cmd = [exe, "exec", "--ignore-user-config", "--skip-git-repo-check", "--sandbox", "workspace-write",
                   "--ephemeral", "--color", "never", "-C", td, "-o", str(wd / "answer.txt"), "-"]
            for i in range(len(references)):
                cmd += ["-i", str(wd / f"reference_{i}.png")]
            kw = {"input": prompt}
        else:
            cmd = [exe, "-p", "Read prompt.md and follow it exactly.", "--output-format", "json"]
            kw = {"stdin": subprocess.DEVNULL}
        try:
            r = subprocess.run(cmd, cwd=td, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=360, **kw)
        except subprocess.TimeoutExpired as e:
            raise RuntimeError("Image generation timed out. Saved artwork is kept; retry this asset.") from e
        answer = (wd / "answer.txt").read_text(encoding="utf-8") if (wd / "answer.txt").is_file() else r.stdout
        image = wd / "image.png"
        try:
            file = answer_file(answer)
            if file:
                image = Path(file)
                if not image.is_absolute():
                    image = wd / image
        except (ValueError, TypeError, AttributeError):
            pass
        generated_roots = ([Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "generated_images"]
                           if provider == "codex" else [Path.home() / ".gemini" / "antigravity", Path.home() / ".gemini" / "antigravity-cli"])
        allowed = any(image.resolve().is_relative_to(root.resolve()) for root in [wd, *generated_roots])
        if r.returncode or not allowed or not image.is_file() or image.is_symlink():
            detail = (answer or r.stderr or "No image file was produced.").strip()[-500:]
            raise RuntimeError(f"{provider} did not produce an image. {detail}")
        if image.stat().st_size > MAX_BYTES:
            raise RuntimeError("Generated image exceeds the 10 MB import limit.")
        ref = import_image(image.read_bytes())
    receipt.write_text(json.dumps({"ref": ref, "brief": brief}, ensure_ascii=False), encoding="utf-8")
    return ref

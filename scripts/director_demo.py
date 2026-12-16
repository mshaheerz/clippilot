r"""Render the bundled Director film without an AI writing call or overwriting the draft.

  .venv\Scripts\python scripts/director_demo.py --lang en
  .venv\Scripts\python scripts/director_demo.py --lang ml

This is a real creation run (output + cache + log), never a test or an upload.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clipper.create import director, pipeline
from clipper.common import progress
from clipper import runlock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=("en", "ml"), default="en")
    parser.add_argument("--view", choices=("2d", "3d"), default="2d")
    args = parser.parse_args()
    holder = runlock.acquire(what="Director example")
    if holder:
        raise SystemExit(f"A run is already going (started {holder.get('started')}).")
    try:
        film = director.demo(args.lang, args.view)
        meta = pipeline.render_video({"create_ai_check": False}, film,
                                     {"lang": args.lang, "style": "director", "image_provider": "manual"})
        print(meta["file"])
        print(f"Reused shots: {meta['create']['cached_shots']}")
        progress("finished: director example", film["title"], 100, running=False)
    except Exception as e:
        progress("director example failed", str(e)[:200], 100, running=False)
        raise
    finally:
        runlock.release()


if __name__ == "__main__":
    main()

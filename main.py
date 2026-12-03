#!/usr/bin/env python3
"""PUB CRAWL - entry point.

    python3 main.py                 # cabinet mode (fullscreen, reads config.json)
    python3 main.py --window        # desktop window for testing (+ debug keys)
    python3 main.py --window --scale 4 --rotate 90
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(description="PUB CRAWL arcade game")
    ap.add_argument("--window", action="store_true", help="run in a window instead of fullscreen")
    ap.add_argument("--scale", type=int, help="window scale (with --window)")
    ap.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), help="screen rotation override")
    ap.add_argument("--debug-keys", action="store_true", help="Esc quits, F2 = operator menu")
    ap.add_argument("--touch", action="store_true", help="enable the swipe / touch strip (mouse works too)")
    ap.add_argument("--selftest", type=int, metavar="FRAMES",
                    help="headless smoke test: run N frames of scripted play and exit")
    args = ap.parse_args()

    if args.selftest:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        import tempfile                      # never touch the real config / scores
        tmp = tempfile.mkdtemp(prefix="pubcrawl-selftest-")
        os.environ.setdefault("PUBCRAWL_DATA", os.path.join(tmp, "data"))
        os.environ.setdefault("PUBCRAWL_CONFIG", os.path.join(tmp, "config.json"))

    from pubcrawl.config import Config
    from pubcrawl.game import Arcade

    cfg = Config()
    if args.debug_keys or args.window:
        cfg["hardware"]["debug_keys"] = True
    if args.touch:
        cfg["display"]["touch"] = True
    game = Arcade(cfg, window=args.window or bool(args.selftest), scale=args.scale,
                  rotate=args.rotate, headless=bool(args.selftest))
    if args.selftest:
        from pubcrawl.selftest import run
        return run(game, args.selftest)
    game.run()


if __name__ == "__main__":
    sys.exit(main() or 0)

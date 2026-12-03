# /// script
# dependencies = [
#     "numpy",
# ]
# ///
"""PUB CRAWL - browser entry point (pygbag / WebAssembly).

Same game code as the cabinet; only this async loop, localStorage persistence and the
WAV-based audio differ.  Build with web/build.sh.
Touch: swipe to steer, tap to insert coin / start.  Keys: arrows = move, 5 = insert coin, 1 = start (hold 1 + U U D D L R = operator menu).
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pubcrawl.config import Config  # noqa: E402
from pubcrawl.game import Arcade  # noqa: E402


async def main():
    cfg = Config()
    cfg["display"]["touch"] = True              # swipe controls + d-pad strip + vibration
    cfg["display"]["window_scale"] = 2          # 720x660 canvas; the page scales it to fit
    cfg["hardware"]["debug_keys"] = False
    game = Arcade(cfg, window=True, headless=True)
    await game.run_async()


asyncio.run(main())

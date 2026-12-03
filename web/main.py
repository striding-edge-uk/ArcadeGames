"""PUB CRAWL - browser entry point (pygbag / WebAssembly).

Same game code as the cabinet; only this async loop, localStorage persistence and the
OGG audio differ.  Build with web/build.sh.
Touch: swipe to steer, tap to insert coin / start.  Keys: arrows = move,
5 = insert coin, 1 = start (hold 1 + U U D D L R = operator menu).

This file also paints start-up progress and any crash traceback onto the canvas, so a
problem on a phone is visible without a debug console.
"""
import asyncio
import os
import sys
import traceback

import pygame

try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
except NameError:          # some runtimes don't define __file__
    pass

W, H = 720, 660


def say(screen, lines, color=(255, 230, 160)):
    """Paint plain text lines on the canvas (works even before the game's own UI exists)."""
    try:
        screen.fill((20, 10, 8))
        font = pygame.font.Font(None, 26)
        y = 12
        for line in lines:
            for chunk in [line[i:i + 52] for i in range(0, max(1, len(line)), 52)]:
                screen.blit(font.render(chunk, False, color), (10, y))
                y += 22
        pygame.display.flip()
    except Exception as e:  # never let the status painter itself kill the app
        print("say() failed:", e)


async def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    say(screen, ["PUB CRAWL", "", "loading..."])
    await asyncio.sleep(0)
    stage = "imports"
    try:
        from pubcrawl.config import Config
        from pubcrawl.game import Arcade
        stage = "config"
        cfg = Config()
        cfg["display"]["touch"] = True              # swipe controls + d-pad strip + vibration
        cfg["display"]["window_scale"] = 2          # 720x660 canvas; the page scales it to fit
        cfg["hardware"]["debug_keys"] = False
        say(screen, ["PUB CRAWL", "", "loading... (sounds)"])
        await asyncio.sleep(0)
        stage = "starting game"
        game = Arcade(cfg, window=True, headless=True)
        stage = "running"
        await game.run_async()
    except Exception:
        tb = traceback.format_exc()
        print(tb)
        say(screen, ["PUB CRAWL crashed during: " + stage, ""] + tb.strip().splitlines()[-14:], (255, 120, 110))
        while True:                                  # keep the message on screen
            await asyncio.sleep(1)


asyncio.run(main())

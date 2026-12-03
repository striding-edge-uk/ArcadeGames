"""Headless smoke test: drives the real game loop with synthetic key events.

    python3 main.py --selftest 3000

Walks through: attract -> coin -> start -> autopilot play (incl. power-ups, deaths,
level clear) -> initials entry -> operator menu via the secret combo.  Optional
screenshots are written to $PUBCRAWL_SHOTS.
"""
import os
import pygame

from . import ai


def _key(down, key):
    return pygame.event.Event(pygame.KEYDOWN if down else pygame.KEYUP, key=key)


def _tap(game, key, hold=2):
    game.step([_key(True, key)])
    for _ in range(hold):
        game.step([])
    game.step([_key(False, key)])


def _shot(game, name):
    d = os.environ.get("PUBCRAWL_SHOTS")
    if d:
        os.makedirs(d, exist_ok=True)
        pygame.image.save(pygame.transform.scale(game.display.frame, (720, 540)), os.path.join(d, name + ".png"))


def run(game, frames):
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS  " if cond else "FAIL  ") + msg)
        ok = ok and bool(cond)

    # fresh state for repeatable results
    game.scores.reset()
    game.audit.reset()
    game.credits = game.partial = 0
    game.cfg["game"]["free_play"] = False
    game.cfg["game"]["coins_per_credit"] = 2

    for _ in range(90):
        game.step([])
    _shot(game, "01_title")
    _tap(game, pygame.K_1)
    check(game.state == "attract", "Start does nothing without credits")
    _tap(game, pygame.K_5)
    check(game.credits == 0 and game.partial == 1, "first coin of a 2-coin price is a part-credit")
    _tap(game, pygame.K_5)
    check(game.credits == 1, "second coin completes the credit")
    check(game.audit["coins"] == 2, "coin counter audited")
    _tap(game, pygame.K_1)
    check(game.state == "game" and game.credits == 0, "Start consumes the credit")
    check(game.audit["plays"] == 1, "play counter audited")

    s = game.session
    s.player.brain = lambda p: ai.demo_brain(p, s)       # let the bot play
    max_level, saw_fright, saw_death = 1, False, False
    shots = {"ready": "02_ready", "play": "03_play"}
    i = 0
    while game.state == "game" and i < frames:
        game.step([])
        i += 1
        saw_fright = saw_fright or s.fright > 0
        saw_death = saw_death or s.phase == "dying"
        max_level = max(max_level, s.level)
        if s.phase in shots and i > 200:
            _shot(game, shots.pop(s.phase))
        if s.fright > 0 and "fright" not in shots and i > 300:
            _shot(game, "04_fright"); shots["fright"] = 1
        # keep the bot alive long enough to see level changes during the test
        if i % 1500 == 0 and s.lives < 3:
            s.lives += 1
        if s.score > 0 and i == 600:
            _shot(game, "05_midgame")
    print("      played %d frames, score=%d level=%d lives=%d pellets_left=%d" %
          (i, s.score, s.level, s.lives, s.maze.pellets_left))
    check(s.score > 0, "bot scored points")
    check(saw_fright, "power-up (bell) triggered tipsy punters")

    # force a game over with a qualifying score -> initials entry
    if game.state == "name":                      # the bot may already have finished its game
        game.entry.done = True
        game.step([])
    if game.state != "game":
        game.credits = 1
        game.start_game()
        s = game.session
    s.score = 12345
    s.lives = 1
    s.phase, s.timer = "dying", 1
    for _ in range(400):
        game.step([])
        if game.state == "name":
            break
    check(game.state == "name", "qualifying score opens initials entry")
    if game.state == "name":
        _shot(game, "06_name")
        for key in (pygame.K_UP, pygame.K_RIGHT, pygame.K_UP, pygame.K_UP, pygame.K_RIGHT, pygame.K_DOWN, pygame.K_RIGHT):
            _tap(game, key, 1)
        for _ in range(3):
            game.step([])
        print("      state after entry:", game.state, game.entry and game.entry.name, game.entry and game.entry.pos)
        check(game.state == "attract" and any(sc == 12345 for _, sc in game.scores.table), "initials saved to table")
        print("      table top:", game.scores.table[:3])
    _tap(game, pygame.K_ESCAPE)
    check(game.running, "plain Esc is ignored when debug keys are off" if not game.cfg["hardware"]["debug_keys"]
          else "Esc (debug keys on)")

    # operator combo: hold Start, U U D D L R
    game.cfg["hardware"]["debug_keys"] = False
    game.input.cfg["debug_keys"] = False
    game._enter_attract(0)
    game.step([_key(True, pygame.K_1)])
    for k in (pygame.K_UP, pygame.K_UP, pygame.K_DOWN, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT):
        game.step([_key(True, k)]); game.step([_key(False, k)])
    check(game.state == "operator", "hidden operator combo opens the menu")
    _shot(game, "07_operator")
    game.step([_key(False, pygame.K_1)])
    for _ in range(6):                               # move down to 'coins inserted' and tweak volume
        _tap(game, pygame.K_DOWN, 1)
    game.menu.sel = 0
    _tap(game, pygame.K_RIGHT, 1)
    check(game.cfg["game"]["coins_per_credit"] == 3, "operator can change coins per credit")
    game.cfg["game"]["coins_per_credit"] = 1
    game.leave_operator()
    check(game.state == "attract", "operator menu exits to attract")
    # Start+Esc quits
    game.step([_key(True, pygame.K_1)])
    game.step([_key(True, pygame.K_ESCAPE)])
    check(not game.running, "Start+Esc operator combo quits")

    # display scaling maths
    from .ui import Display
    check(Display.compute_scale(1920, 1080, 360, 270) == 4, "1080p -> 4x integer scale")
    check(Display.compute_scale(1080, 1920, 270, 360) == 4, "vertical 1080x1920 -> 4x")
    check(Display.compute_scale(1280, 720, 360, 270) == 2, "720p -> 2x")
    print("SELFTEST", "PASSED" if ok else "FAILED")
    return 0 if ok else 1

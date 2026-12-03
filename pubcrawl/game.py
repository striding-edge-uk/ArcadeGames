"""Gameplay (Session) and the arcade-cabinet state machine (Arcade).

Session  - one game of Pub Crawl: levels, scoring, lives, power-ups, bonus items.
           Also used (with an autopilot) for the attract-mode demo.
Arcade   - attract loop, coins & credits, game, initials entry, operator menu.
"""
import math
import random
import pygame

from .maze import Maze, LAYOUTS, TILE, DIRS, ROWS, COLS
from .entities import Player, Punter
from .sprites import SpriteBank, BONUS_POINTS, BONUS_NAMES
from . import ai, ui
from .audio import Audio
from .config import Config
from .hardware import Input, CoinInput
from .scores import HighScores, Audit
from .touch import TouchControls
from .haptics import Haptics
from .platform_info import WEB

FPS = 60
DOT_SCORE, POWER_SCORE = 10, 50
BUFFER_FRAMES = 30            # a pressed direction is remembered this long (turn buffering)
RELEASE_IDLE = 210            # frames without a dot before the next punter is let out


class _Mute:
    """Stand-in audio for the attract-mode demo."""
    def play(self, *_): pass
    def loop(self, *_): pass
    def stop_all(self): pass


def level_params(level):
    """Difficulty ramp.  Speeds in pixels/second (12 px = 1 tile)."""
    lv = level - 1
    base = 66 + min(lv, 12) * 2.0
    return {
        "player": base,
        "punter": base * min(1.06, 0.86 + 0.025 * lv),
        "fright": base * max(0.45, 0.58 - 0.01 * lv),
        "eaten": base * 2.2,
        "fright_time": max(1.5, 7.5 - 1.0 * lv),      # seconds the bell lasts
        "release": [0, max(0, 10 - 3 * lv), max(0, 22 - 6 * lv)],   # dots before punters 1..3 leave
        "elroy": 18 + 2 * lv,                          # Keith speeds up when this few dots remain
    }


class Session:
    def __init__(self, cfg, audio, bank, demo=False, seed=None, hiscore=0):
        self.cfg = cfg
        self.audio = audio if (audio and not demo) else _Mute()
        self.bank = bank
        self.demo = demo
        self.hiscore = hiscore
        self.rng = random.Random(seed)
        self.score = 0
        self.lives = cfg["game"]["lives"]
        self.level = 0
        self.extra_done = False
        self.tick = 0
        self.finished = False
        self.popups = []
        self.bonus_history = []
        self.start_level(1)

    # ------------------------------------------------------------ set-up
    def start_level(self, n):
        self.level = n
        self.params = level_params(n)
        self.maze = Maze(LAYOUTS[(n - 1) % len(LAYOUTS)])
        self.eaten = 0                      # pellets eaten this level
        self.bonus = None                   # (kind, frames_left)
        self.bonus_spawned = 0
        self.reset_actors()
        self.phase, self.timer = "ready", (150 if n == 1 and not self.demo else 90)
        if n == 1 and not self.demo:
            self.audio.play("start")

    def reset_actors(self):
        self.player = Player(self.maze, self.maze.start)
        if self.demo:
            self.player.brain = lambda p: ai.demo_brain(p, self)
        self.punters = [Punter(self.maze, k, self.rng) for k in range(4)]
        for p in self.punters:
            p.world = self
        self.clock = ai.ModeClock(self.level)
        self.fright = 0                     # frames of tipsiness left
        self.combo = 0
        self.idle = 0
        self.freeze = 0
        self.freeze_ghost = None
        self.popups = []

    @property
    def mode(self):
        return self.clock.mode

    # ------------------------------------------------------------ per-frame
    def update(self, want=None):
        self.tick += 1
        if self.phase == "ready":
            self.timer -= 1
            if self.timer <= 0:
                self.phase = "play"
        elif self.phase == "play":
            self._play(want)
        elif self.phase == "dying":
            self.timer -= 1
            if self.timer <= 0:
                self.lives -= 1
                if self.lives <= 0:
                    self.phase, self.timer = "over", 150
                else:
                    self.reset_actors()
                    self.phase, self.timer = "ready", 90
        elif self.phase == "clear":
            self.timer -= 1
            if self.timer <= 0:
                self.start_level(self.level + 1)
        elif self.phase == "over":
            self.timer -= 1
            if self.timer <= 0:
                self.finished = True
        self.popups = [[t, x, y - 0.25, f - 1] for t, x, y, f in self.popups if f > 1]

    def _play(self, want):
        if self.freeze > 0:                  # brief pause after eating a punter
            self.freeze -= 1
            if self.freeze == 0:
                self.freeze_ghost = None
            return
        P = self.params
        pl = self.player
        if not self.demo:
            pl.set_want(want)

        # tipsy timer / scatter-chase timetable
        if self.fright > 0:
            self.fright -= 1
            if self.fright == 0:
                for p in self.punters:
                    p.frightened = False
                self.combo = 0
        elif self.clock.update(1 / FPS):
            for p in self.punters:
                if p.state == "active":
                    p.force_reverse = True

        # barman
        pl.advance(P["player"] * (1.1 if self.fright else 1.0))
        self._eat_things()

        # punters
        self._release_punters()
        left = self.maze.pellets_left
        for p in self.punters:
            p.advance(self._punter_speed(p, left))
        self._collisions()

        # bonus snack lifetime
        if self.bonus:
            k, f = self.bonus
            self.bonus = (k, f - 1) if f > 1 else None

        # loops
        if any(p.state == "eaten" for p in self.punters):
            self.audio.loop("loop_eyes")
        elif self.fright:
            self.audio.loop("loop_scared")
        else:
            self.audio.loop("loop_normal")

        if self.maze.pellets_left == 0 and self.phase == "play":
            self.phase, self.timer = "clear", 120
            self.audio.stop_all()
            self.audio.play("clear")

    def _punter_speed(self, p, dots_left):
        P = self.params
        if p.state == "house":
            return 0
        if p.state == "eaten":
            return P["eaten"]
        if p.state == "exit":
            return P["punter"] * 0.6
        sp = P["fright"] if p.frightened else P["punter"]
        if p.kind == 0 and not p.frightened:
            if dots_left <= P["elroy"] // 2:
                sp *= 1.12
            elif dots_left <= P["elroy"]:
                sp *= 1.06
        if p.in_tunnel():
            sp *= 0.55
        return sp

    def _release_punters(self):
        self.idle += 1
        waiting = [p for p in self.punters if p.state == "house"]
        if not waiting:
            return
        nxt = waiting[0]
        need = self.params["release"][nxt.kind - 1] if nxt.kind > 0 else 0
        if self.eaten >= need or self.idle > RELEASE_IDLE:
            nxt.state = "exit"
            self.idle = 0

    def _eat_things(self):
        pl = self.player
        tx, ty = pl.tile
        cx, cy = tx * TILE + TILE // 2, ty * TILE + TILE // 2
        if abs(pl.x - cx) > 4 or abs(pl.y - cy) > 4:
            pass
        else:
            t = (tx, ty)
            if t in self.maze.dots:
                self.maze.dots.discard(t)
                self.eaten += 1
                self.idle = 0
                self._award(DOT_SCORE)
                self.audio.play("pickup_a" if self.eaten % 2 else "pickup_b")
                self._maybe_spawn_bonus()
            elif t in self.maze.powers:
                self.maze.powers.discard(t)
                self.eaten += 1
                self.idle = 0
                self._award(POWER_SCORE)
                self._ring_bell()
        if self.bonus:
            bx, by = self.maze.bonus_spot
            if abs(pl.x - (bx * TILE + 6)) < 8 and abs(pl.y - (by * TILE + 6)) < 8:
                k = self.bonus[0]
                self.bonus = None
                self.bonus_history.append(k)
                self._award(BONUS_POINTS[k])
                self._popup("%d" % BONUS_POINTS[k], pl.x, pl.y, (255, 255, 120))
                self.audio.play("bonus")

    def _maybe_spawn_bonus(self):
        if self.bonus is None and self.bonus_spawned < 2 and self.eaten in (70, 150):
            self.bonus_spawned += 1
            self.bonus = (min(self.level - 1, 5), int(9.5 * FPS))

    def _ring_bell(self):
        """Last Orders!  The punters turn tipsy and can be thrown out."""
        self.audio.play("power")
        self.audio.play("bell")
        self.fright = int(self.params["fright_time"] * FPS)
        self.combo = 0
        for p in self.punters:
            if p.state in ("active", "exit", "house") and not p.frightened:
                p.frightened = True
                if p.state == "active":
                    p.force_reverse = True

    def _collisions(self):
        pl = self.player
        for p in self.punters:
            if p.state in ("eaten", "house"):
                continue
            if abs(p.x - pl.x) < 7 and abs(p.y - pl.y) < 7:
                if p.frightened:
                    self.combo += 1
                    pts = 100 * (2 ** self.combo)           # 200, 400, 800, 1600
                    self._award(pts)
                    self._popup(str(pts), p.x, p.y, CYAN_POP)
                    p.state, p.frightened = "eaten", False
                    self.freeze, self.freeze_ghost = 30, p
                    self.audio.play("eat")
                    return
                self._die()
                return

    def _die(self):
        self.phase, self.timer = "dying", 110
        self.audio.stop_all()
        self.audio.play("death")

    # ------------------------------------------------------------ helpers
    def _award(self, pts):
        self.score += pts
        at = self.cfg["game"]["extra_life_at"]
        if at and not self.extra_done and self.score >= at:
            self.extra_done = True
            self.lives += 1
            self.audio.play("extralife")
            self._popup("1UP!", self.player.x, self.player.y - 12, (120, 255, 120))

    def _popup(self, text, x, y, color):
        self.popups.append([(text, color), x, y, 50])

    # ------------------------------------------------------------ drawing
    def draw(self, surf, arcade):
        tick = self.tick
        surf.fill((0, 0, 0))
        ox, oy = ui.MAZE_OX, ui.MAZE_OY
        flash = self.phase == "clear" and (self.timer // 10) % 2 == 0 and self.timer < 100
        surf.blit(self.maze.background(flash), (ox, oy))
        if not (self.phase == "clear" and self.timer < 100):
            for (x, y) in self.maze.dots:
                surf.blit(self.bank.glass, (ox + x * TILE, oy + y * TILE))
            bell = self.bank.bell[(tick // 10) % 2]
            for (x, y) in self.maze.powers:
                surf.blit(bell, (ox + x * TILE, oy + y * TILE))
        if self.bonus:
            bx, by = self.maze.bonus_spot
            if self.bonus[1] > 120 or (tick // 6) % 2:
                surf.blit(self.bank.bonus[self.bonus[0]], (ox + bx * TILE, oy + by * TILE))

        show_actors = not (self.phase == "clear" and self.timer < 100) and self.phase != "over"
        if show_actors:
            flash_f = self.fright and self.fright < 120 and (tick // 8) % 2 == 0
            if self.phase != "dying":
                for p in self.punters:
                    if p is self.freeze_ghost and self.freeze:
                        continue
                    p.draw(surf, self.bank, ox, oy, tick, flash_f)
            if self.phase == "dying":
                self._draw_death(surf, ox, oy)
            else:
                self.player.draw(surf, self.bank, ox, oy)
        if self.phase == "over":
            for p in self.punters:
                p.draw(surf, self.bank, ox, oy, tick)

        for (text, color), x, y, f in self.popups:
            ui.draw_text(surf, text, ox + int(x), oy + int(y) - 6, color, "s", "center")

        cx = ox + COLS * TILE // 2
        if self.phase == "ready" and not self.demo:
            ui.draw_text(surf, "READY!", cx, oy + 12 * TILE + 1, ui.AMBER, "s", "center")
        elif self.phase == "over":
            ui.draw_text(surf, "GAME  OVER", cx, oy + 12 * TILE, ui.RED, "m", "center")
        elif self.phase == "clear" and self.timer < 60:
            ui.draw_text(surf, "LAST ORDERS... CLEARED!", cx, oy + 12 * TILE, ui.AMBER, "s", "center")
        ui.draw_hud(surf, self, self.hiscore, arcade, tick)

    def _draw_death(self, surf, ox, oy):
        t = 110 - self.timer
        img = self.bank.barman["down"][0]
        if t < 20:
            surf.blit(img, (ox + self.player.x - 8, oy + self.player.y - 9))
            return
        k = (t - 20) / 90.0
        spun = pygame.transform.rotozoom(img, k * 900, max(0.05, 1 - k))
        r = spun.get_rect(center=(ox + self.player.x, oy + self.player.y - 1 - int(10 * math.sin(k * math.pi))))
        surf.blit(spun, r)
        for i in range(3):                    # little stars circling the poor barman
            a = k * 14 + i * 2.1
            pygame.draw.rect(surf, (255, 240, 100), (ox + self.player.x + math.cos(a) * 8 - 1,
                                                     oy + self.player.y - 12 + math.sin(a) * 3, 2, 2))


CYAN_POP = (110, 220, 255)


class Arcade:
    """The cabinet: owns hardware, settings, credits and the screen flow."""

    ATTRACT = ("title", "demo", "scores", "intro")

    def __init__(self, cfg=None, window=False, scale=None, rotate=None, headless=False):
        pygame.init()
        self.cfg = cfg or Config()
        if scale:
            self.cfg["display"]["window_scale"] = scale
        if rotate is not None:
            self.cfg["display"]["rotate"] = rotate
        self.display = ui.Display(self.cfg, force_window=window)
        self.audio = Audio(self.cfg["game"]["volume"])
        self.bank = SpriteBank()
        self.scores = HighScores()
        self.audit = Audit()
        hw = self.cfg["hardware"]
        self.input = Input(hw)
        self.coin = CoinInput(hw["coin_gpio_pin"], hw["coin_pulse_ms"], hw["coin_active_low"],
                              enabled=hw["use_gpio"] and not headless)
        self.clock = pygame.time.Clock()
        self.touch = TouchControls(self.display) if self.display.touch else None
        self.haptics = Haptics(self.cfg)
        self.running = True
        self.credits = int(self.audit["credits"])
        self.partial = int(self.audit["partial"])   # coins towards the next credit
        self.state = "attract"
        self.attract_i = 0
        self.t = 0                         # frames in the current screen
        self.tick = 0
        self.session = None
        self.demo = None
        self.entry = None
        self.menu = None
        self.want_name, self.want_t = None, 0
        self._enter_attract(0)

    # ------------------------------------------------------------ settings / credits
    @property
    def free_play(self):
        return self.cfg["game"]["free_play"]

    @property
    def coins_per_credit(self):
        return max(1, int(self.cfg["game"]["coins_per_credit"]))

    def apply_settings(self):
        self.audio.set_volume(self.cfg["game"]["volume"])
        if self.partial >= self.coins_per_credit:
            self.partial = 0

    def can_start(self):
        return self.free_play or self.credits > 0

    def add_credit(self):
        self.credits = min(99, self.credits + 1)
        self.audit.set_credits(self.credits, self.partial)

    def insert_coin(self):
        self.audit.bump("coins")
        self.partial += 1
        if self.partial >= self.coins_per_credit:
            self.partial = 0
            self.add_credit()
        self.audit.set_credits(self.credits, self.partial)
        self.audio.play("coin")

    # ------------------------------------------------------------ state changes
    def _enter_attract(self, i):
        self.state, self.attract_i, self.t = "attract", i % len(self.ATTRACT), 0
        self.demo = None
        self.audio.stop_all()
        if self.ATTRACT[self.attract_i] == "demo":
            self.demo = Session(self.cfg, self.audio, self.bank, demo=True,
                                seed=random.random(), hiscore=self.scores.top)

    def start_game(self):
        if not self.can_start():
            return
        if not self.free_play:
            self.credits -= 1
            self.audit.set_credits(self.credits, self.partial)
            self.audit.bump("credits_used")
        self.audit.bump("plays")
        self.audio.stop_all()
        self.session = Session(self.cfg, self.audio, self.bank, hiscore=self.scores.top)
        self.state, self.t = "game", 0
        self.want_name, self.want_t = None, 0

    def open_operator(self):
        self.audio.stop_all()
        self.menu = ui.OperatorMenu(self)
        self.state = "operator"
        self.audio.play("select")

    def leave_operator(self):
        self.cfg.save()
        self.apply_settings()
        self._enter_attract(0)

    # ------------------------------------------------------------ main loop
    def run(self):
        try:
            while self.running:
                self.step()
                self.clock.tick(FPS)
        finally:
            self.coin.close()
            pygame.quit()

    async def run_async(self):
        """Browser main loop (pygbag): hand control back to the page every frame."""
        import asyncio
        while self.running:
            self.step()
            self.clock.tick(FPS)
            await asyncio.sleep(0)

    def step(self, events=None):
        """One 60 Hz frame: input -> update -> draw -> present."""
        events = pygame.event.get() if events is None else events
        actions = self.input.process(events)
        if self.touch:
            self.touch.process(events, self)
        if self.input.quit_requested and not WEB:
            self.running = False
            return
        n = self.coin.poll()
        for _ in range(n):
            actions.insert(0, "coin")
        if self.input.operator_requested and self.state in ("attract", "name_wait"):
            self.open_operator()
            actions = []
        for a in actions:
            if a == "coin":
                self.insert_coin()
        actions = [a for a in actions if a != "coin"]
        self.tick += 1
        self.t += 1
        getattr(self, "_update_" + self.state)(actions)
        self._draw()
        if self.touch:
            self.touch.draw(self.display.full, self, self.tick)
        self.display.present()

    # ------------------------------------------------------------ per-state updates
    def _update_attract(self, actions):
        which = self.ATTRACT[self.attract_i]
        a = self.cfg["attract"]
        if "start" in actions and self.can_start():
            self.start_game()
            return
        if which == "demo":
            self.demo.update()
            if self.demo.finished or self.t > a["demo_seconds"] * FPS:
                self._enter_attract(self.attract_i + 1)
            return
        limit = {"title": a["title_seconds"], "scores": a["scores_seconds"],
                 "intro": a["intro_seconds"]}[which] * FPS
        if self.t > limit:
            self._enter_attract(self.attract_i + 1)

    def _update_game(self, actions):
        s = self.session
        d = self.input.direction
        if d:
            self.want_name, self.want_t = d, BUFFER_FRAMES
        elif self.want_t > 0:
            self.want_t -= 1
            if self.want_t == 0:
                self.want_name = None
        s.update(self.want_name)
        self.haptics.update(s)
        if s.finished:
            self.audit.bump("total_score", s.score)
            if self.scores.qualifies(s.score):
                rank = sum(1 for _, sc in self.scores.table if sc >= s.score)
                self.entry = ui.NameEntry(s.score, rank)
                self.state = "name"
                self.audio.play("bonus")
            else:
                self._enter_attract(2)

    def _update_name(self, actions):
        for a in actions:
            if a in ("up", "down", "left", "right", "start"):
                self.entry.handle(a)
                self.audio.play("blip")
        self.entry.update()
        if self.entry.done:
            rank = self.scores.add(self.entry.name, self.entry.score)
            self.audio.play("select")
            self.entry = None
            self._enter_attract(2)

    def _update_operator(self, actions):
        for a in actions:
            self.menu.handle(a)

    # ------------------------------------------------------------ drawing
    def _draw(self):
        f = self.display.frame
        if self.state == "game":
            self.session.draw(f, self)
        elif self.state == "name":
            ui.draw_name_entry(f, self, self.entry, self.tick)
        elif self.state == "operator":
            self.menu.draw(f, self.tick)
        else:
            which = self.ATTRACT[self.attract_i]
            if which == "title":
                ui.draw_title(f, self, self.t)
            elif which == "demo":
                self.demo.draw(f, self)
                if ui.blink(self.tick, 25):
                    ui.draw_text(f, "PRESS START" if self.can_start() else "INSERT COIN",
                                 ui.LW // 2, 256, ui.AMBER, "m", "center")
            elif which == "scores":
                ui.draw_hiscores(f, self, self.t)
            else:
                ui.draw_intro(f, self, self.t)

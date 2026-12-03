"""Moving things: the barman (Player) and the four punters (Punter).

Movement is pixel-exact on a tile grid: positions are integer pixels and a mover
advances one pixel at a time (speed is accumulated as a float), so it always lands
exactly on tile centres where steering decisions are made.  That gives perfectly
smooth motion at any speed, with no drifting off the corridors.
"""
import math
import random
import pygame

from .maze import TILE, COLS, DIRS, ORDER, DOOR, HOUSE_CELL, OUTSIDE, TUNNEL_ROW
from . import ai

H = TILE // 2
WRAP = (COLS + 1) * TILE


class Mover:
    def __init__(self, maze, tile):
        self.maze = maze
        self.x = tile[0] * TILE + H
        self.y = tile[1] * TILE + H
        self.dir = (0, 0)
        self.acc = 0.0

    @property
    def tile(self):
        return (self.x // TILE, self.y // TILE)

    def at_center(self):
        return (self.x - H) % TILE == 0 and (self.y - H) % TILE == 0

    def advance(self, speed):
        """Move `speed` pixels/second worth for one 60 Hz frame."""
        self.acc += speed / 60.0
        while self.acc >= 1.0:
            self.acc -= 1.0
            self._step()

    def _step(self):
        if self.at_center():
            self.on_center()
        dx, dy = self.dir
        if dx or dy:
            self.x += dx
            self.y += dy
            if self.x <= -H:                      # through the tunnel
                self.x += WRAP
            elif self.x >= COLS * TILE + H:
                self.x -= WRAP

    def on_center(self):
        pass

    def can_go(self, d, house=False):
        t = self.tile
        return self.maze.passable(t[0] + d[0], t[1] + d[1], house)


class Player(Mover):
    def __init__(self, maze, tile):
        super().__init__(maze, tile)
        self.want = None           # buffered direction (tuple) - applied at the next junction
        self.facing = (-1, 0)
        self.brain = None          # attract-mode autopilot hook
        self.anim = 0.0
        self.moved = False

    def set_want(self, name):
        """Joystick input.  Reversing is allowed instantly, turns wait for a junction."""
        self.want = DIRS[name] if name else None
        if self.want and self.dir != (0, 0) and self.want == (-self.dir[0], -self.dir[1]):
            self.dir = self.want
            self.facing = self.want

    def on_center(self):
        if self.brain:
            n = self.brain(self)
            self.want = DIRS[n] if n else None
        if self.want and self.can_go(self.want):
            self.dir = self.want
        if self.dir != (0, 0) and not self.can_go(self.dir):
            self.dir = (0, 0)
        if self.dir != (0, 0):
            self.facing = self.dir

    def advance(self, speed):
        ox, oy = self.x, self.y
        super().advance(speed)
        self.moved = (ox, oy) != (self.x, self.y)
        if self.moved:
            self.anim += speed / 60.0 / 4.0

    def draw(self, surf, bank, ox, oy):
        name = bank.dir_name(self.facing)
        frame = int(self.anim) % 2 if self.moved else 0
        img = bank.barman[name][frame]
        surf.blit(img, (ox + self.x - 8, oy + self.y - 9))


class Punter(Mover):
    def __init__(self, maze, kind, rng):
        spawn = {0: OUTSIDE, 1: HOUSE_CELL, 2: (HOUSE_CELL[0] - 1, HOUSE_CELL[1]),
                 3: (HOUSE_CELL[0] + 1, HOUSE_CELL[1])}[kind]
        super().__init__(maze, spawn)
        self.kind = kind
        self.rng = rng
        self.state = "active" if kind == 0 else "house"   # house | exit | active | eaten
        self.dir = (-1, 0) if kind == 0 else (0, 0)
        self.frightened = False
        self.force_reverse = False
        self.world = None
        self.anim = 0.0

    # ------------------------------------------------------------ steering
    def on_center(self):
        if self.state == "house":
            self.dir = (0, 0)
            return
        tx, ty = self.tile
        if self.state == "exit":
            if ty == HOUSE_CELL[1] and tx != DOOR[0]:
                self.dir = (1, 0) if tx < DOOR[0] else (-1, 0)
            elif ty > OUTSIDE[1]:
                self.dir = (0, -1)
            if ty == OUTSIDE[1]:
                self.state = "active"
                self.dir = self.rng.choice([(-1, 0), (1, 0)])
            else:
                return
        if self.state == "eaten":
            if (tx, ty) == HOUSE_CELL:
                self.state, self.frightened, self.dir = "exit", False, (0, -1)
                return
            dist = self.maze.home_dist()
            best, bd = None, 10 ** 6
            for n in ORDER:
                d = DIRS[n]
                t = (tx + d[0], ty + d[1])
                if t in dist and dist[t] < bd:
                    best, bd = n, dist[t]
            if best:
                self.dir = DIRS[best]
            return
        # --- active: roam the maze (the door is closed to us) ---
        options = self.maze.exits(tx, ty, house=False)
        back = ai.OPPOSITE.get(self._name(self.dir))
        if self.force_reverse and back in options:
            self.force_reverse = False
            self.dir = DIRS[back]
            return
        self.force_reverse = False
        if back in options and len(options) > 1:
            options.remove(back)
        if self.frightened:
            target = None
        else:
            w = self.world
            target = ai.SCATTER[self.kind] if w.mode == "scatter" else ai.chase_target(self, w)
        choice = ai.pick_direction(options, (tx, ty), target, self.rng)
        if choice:
            self.dir = DIRS[choice]

    @staticmethod
    def _name(d):
        return {(0, -1): "up", (0, 1): "down", (-1, 0): "left", (1, 0): "right"}.get(tuple(d))

    def can_go(self, d, house=False):
        return super().can_go(d, house or self.state in ("exit", "eaten"))

    def in_tunnel(self):
        return self.tile[1] == TUNNEL_ROW and (self.x < 3 * TILE or self.x > (COLS - 3) * TILE)

    # ------------------------------------------------------------ drawing
    def draw(self, surf, bank, ox, oy, tick, flash=False):
        name = bank.dir_name(self.dir if self.dir != (0, 0) else (0, 1))
        frame = (tick // 8) % 2
        y_off = 0
        if self.state == "house":
            y_off = int(round(math.sin(tick / 9.0 + self.kind * 2) * 2))
        if self.state == "eaten":
            img = bank.eyes[name]
        elif self.frightened:
            img = bank.tipsy[(frame, flash)]
        else:
            img = bank.punter[self.kind][name][frame]
        wob = int(math.sin(tick / 4.0) * 1.5) if self.frightened and self.state != "eaten" else 0
        surf.blit(img, (ox + self.x - 8 + wob, oy + self.y - 9 + y_off))

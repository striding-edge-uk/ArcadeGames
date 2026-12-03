"""Enemy brains (the four punters), scatter/chase timing and the attract-mode autopilot.

Each punter picks a *target tile*; at every junction it steers towards the exit
that gets it closest (straight-line) to that target - never reversing on its own.

  0 BIG KEITH   - direct chaser: targets the barman's tile.
  1 TIPSY TINA  - ambusher: targets 4 tiles ahead of where the barman is heading.
  2 GAZ         - flanker: reflects Keith's position through a point 2 tiles ahead
                  of the barman, so he swings in from the opposite side.
  3 WOBBLY PETE - wanderer: staggers randomly, but heads for the barman if he has
                  strayed far away (he's not *that* drunk).
"""
import random
from collections import deque

from .maze import COLS, ROWS, DIRS, ORDER

# Scatter corners are deliberately outside the maze so punters circle their quarter.
SCATTER = {0: (COLS - 2, -3), 1: (1, -3), 2: (COLS - 1, ROWS + 2), 3: (0, ROWS + 2)}
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}


def dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def chase_target(punter, world):
    pl = world.player
    pt, pd = pl.tile, pl.facing
    k = punter.kind
    if k == 0:
        return pt
    if k == 1:
        return (pt[0] + 4 * pd[0], pt[1] + 4 * pd[1])
    if k == 2:
        ahead = (pt[0] + 2 * pd[0], pt[1] + 2 * pd[1])
        kt = world.punters[0].tile
        return (2 * ahead[0] - kt[0], 2 * ahead[1] - kt[1])
    # wanderer
    return pt if dist2(punter.tile, pt) > 64 else None


def pick_direction(options, tile, target, rng):
    """Choose from `options` (names).  target None = random stagger."""
    if not options:
        return None
    if target is None:
        return rng.choice(options)
    best, best_d = None, None
    for name in options:                      # ORDER gives the tie-break priority
        d = DIRS[name]
        dd = dist2((tile[0] + d[0], tile[1] + d[1]), target)
        if best_d is None or dd < best_d:
            best, best_d = name, dd
    return best


class ModeClock:
    """Alternates SCATTER / CHASE on a timetable that tightens with the level."""

    def __init__(self, level):
        s = max(0.35, 1.0 - 0.13 * (level - 1))
        self.schedule = [7 * s, 20, 7 * s, 20, 5 * s, 20, 5 * s, None]
        self.index = 0
        self.t = 0.0

    @property
    def mode(self):
        return "scatter" if self.index % 2 == 0 else "chase"

    def update(self, dt):
        """Advance; returns True on the frame the mode flips."""
        limit = self.schedule[self.index]
        if limit is None:
            return False
        self.t += dt
        if self.t >= limit:
            self.t = 0.0
            self.index += 1
            return True
        return False


# --------------------------------------------------------------------- autopilot
def demo_brain(player, world):
    """Attract-mode player: head for the nearest dot while keeping clear of punters."""
    maze = world.maze
    start = player.tile
    danger = set()
    for p in world.punters:
        if p.state == "active" and not p.frightened:
            for t, d in maze.bfs(p.tile).items():
                if d <= 4:
                    danger.add(t)
    danger.discard(start)
    pellets = maze.dots | maze.powers
    seen = {start}
    q = deque()
    for name in maze.exits(start[0], start[1]):
        n = (start[0] + DIRS[name][0], start[1] + DIRS[name][1])
        if n not in danger:
            q.append((n, name))
            seen.add(n)
    while q:
        t, first = q.popleft()
        if t in pellets:
            return first
        for name in maze.exits(t[0], t[1]):
            n = (t[0] + DIRS[name][0], t[1] + DIRS[name][1])
            if n not in seen and n not in danger and 0 <= n[0] < COLS:
                seen.add(n)
                q.append((n, first))
    # boxed in: run to the exit furthest from the nearest punter
    best, best_d = None, -1
    for name in maze.exits(start[0], start[1]):
        n = (start[0] + DIRS[name][0], start[1] + DIRS[name][1])
        d = min([dist2(n, p.tile) for p in world.punters] or [0])
        if d > best_d:
            best, best_d = name, d
    return best

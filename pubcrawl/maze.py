"""Maze layouts and the Maze class (grid queries, pathfinding, background art).

Layouts are written as the LEFT HALF of the maze (10 chars; the last char is the
centre column) and mirrored automatically, so every maze is left/right symmetric.

Legend:  #  wall            .  dot (a pint glass)     o  Last-Orders bell (power-up)
         (space) empty floor / tunnel                 -  house door (enemies only)
         H  house interior (enemies only)             S  player start (centre column)
         B  bonus-item spot (centre column)
"""
from collections import deque
import pygame

TILE = 12
COLS, ROWS = 19, 21
TUNNEL_ROW = 10
DOOR = (9, 9)          # the pub's back door that the punters spawn from
HOUSE_CELL = (9, 10)   # where eaten punters return to
OUTSIDE = (9, 8)       # tile just outside the door

DIRS = {"up": (0, -1), "left": (-1, 0), "down": (0, 1), "right": (1, 0)}
ORDER = ("up", "left", "down", "right")   # tie-break priority when steering

# fmt: off
_LAYOUTS = [
    dict(name="THE LOCAL", wall=(40, 22, 12), edge=(214, 150, 60), floor=(14, 8, 6), accent=(255, 214, 120),
         half=[
        "##########",
        "#o...#....",
        "#.##.#.##.",
        "#.........",
        "#.##.#.###",
        "#....#....",
        "####.#.##.",
        "####......",
        "####.#.##.",
        "####.#.##-",
        "  .....#HH",
        "####.#.###",
        "####.#...B",
        "####.#.##.",
        "#.........",
        "#.##.###.#",
        "#........S",
        "#.##.#.##.",
        "#.##.#.##.",
        "#o........",
        "##########"]),
    dict(name="THE GREEN MAN", wall=(10, 44, 26), edge=(90, 220, 140), floor=(4, 14, 8), accent=(190, 255, 200),
         half=[
        "##########",
        "#o........",
        "#.#.###.#.",
        "#.#.....#.",
        "#.#.###.#.",
        "#.......#.",
        "###.#.#.#.",
        "#.........",
        "#.##.#.##.",
        "#.##.#.##-",
        "  .....#HH",
        "#.##.#.###",
        "#....#...B",
        "#.##.###.#",
        "#.........",
        "#.#.####.#",
        "#.#......S",
        "#.#.####.#",
        "#o........",
        "##########",
        "##########"]),
    dict(name="THE ROYAL OAK", wall=(24, 20, 56), edge=(150, 140, 255), floor=(6, 5, 20), accent=(210, 205, 255),
         half=[
        "##########",
        "#o.......#",
        "#.##.###.#",
        "#.........",
        "#.##.#.##.",
        "#....#....",
        "###.####.#",
        "#.........",
        "#.##.#.##.",
        "#.##.#.##-",
        "  .....#HH",
        "#.##.#.###",
        "#....#...B",
        "###.####.#",
        "#.........",
        "#.##.#.##.",
        "#........S",
        "#.##.#.##.",
        "#.##.#.##.",
        "#o........",
        "##########"]),
    dict(name="THE RED LION", wall=(52, 14, 14), edge=(255, 100, 90), floor=(16, 4, 4), accent=(255, 190, 170),
         half=[
        "##########",
        "#o...#....",
        "#.##.#.###",
        "#.........",
        "#.##.#.##.",
        "#....#....",
        "#.##.#.##.",
        "#.........",
        "####.#.##.",
        "####.#.##-",
        "  .....#HH",
        "####.#.###",
        "#....#...B",
        "#.##.#.##.",
        "#.........",
        "#.##.###.#",
        "#........S",
        "#.#.####.#",
        "#o........",
        "##########",
        "##########"]),
]
# fmt: on


def _mirror(half):
    return [r + r[-2::-1] for r in half]


class Layout:
    def __init__(self, spec):
        self.name = spec["name"]
        self.wall, self.edge, self.floor, self.accent = spec["wall"], spec["edge"], spec["floor"], spec["accent"]
        rows = _mirror(spec["half"])
        # the door only exists once (row 9); the 'S'/'B' markers sit on the centre column.
        self.rows = rows


LAYOUTS = [Layout(s) for s in _LAYOUTS]


class Maze:
    def __init__(self, layout):
        self.layout = layout
        self.grid = [list(r) for r in layout.rows]
        self.dots, self.powers = set(), set()
        self.start = (9, 17)
        self.bonus_spot = (9, 14)
        for y, row in enumerate(self.grid):
            for x, c in enumerate(row):
                if c == ".":
                    self.dots.add((x, y))
                elif c == "o":
                    self.powers.add((x, y))
                elif c == "S":
                    self.start = (x, y)
                    self.grid[y][x] = " "
                elif c == "B":
                    self.bonus_spot = (x, y)
                    self.grid[y][x] = " "
        self.total_pellets = len(self.dots) + len(self.powers)
        self._home_dist = None
        self._bg = None

    # ----------------------------------------------------------------- queries
    @property
    def pellets_left(self):
        return len(self.dots) + len(self.powers)

    def tile(self, x, y):
        if x < 0 or x >= COLS or y < 0 or y >= ROWS:
            return "#"
        return self.grid[y][x]

    def passable(self, x, y, house=False):
        """May a mover enter tile (x, y)?  `house` = enemy allowed through the door."""
        if y == TUNNEL_ROW and (x == -1 or x == COLS):
            return True  # virtual tunnel cells just outside the screen edge
        c = self.tile(x, y)
        if c == "#":
            return False
        if c in "-H":
            return house
        return True

    def exits(self, x, y, house=False):
        return [d for d in ORDER if self.passable(x + DIRS[d][0], y + DIRS[d][1], house)]

    def home_dist(self):
        """Distance (in tiles) from every house-reachable tile to the house cell."""
        if self._home_dist is None:
            self._home_dist = self.bfs(HOUSE_CELL, house=True)
        return self._home_dist

    def bfs(self, start, house=False, blocked=()):
        dist = {start: 0}
        q = deque([start])
        while q:
            x, y = q.popleft()
            for d in ORDER:
                n = (x + DIRS[d][0], y + DIRS[d][1])
                if n in dist or n in blocked or not (0 <= n[0] < COLS) or not self.passable(n[0], n[1], house):
                    continue
                dist[n] = dist[(x, y)] + 1
                q.append(n)
        return dist

    # ----------------------------------------------------------------- artwork
    def background(self, flash=False):
        """Pre-rendered maze surface (walls + floor).  Cached; `flash` = clear-level blink."""
        key = "flash" if flash else "bg"
        if self._bg is None:
            self._bg = {}
        if key not in self._bg:
            self._bg[key] = self._render(flash)
        return self._bg[key]

    def _render(self, flash):
        L = self.layout
        surf = pygame.Surface((COLS * TILE, ROWS * TILE))
        wall = (240, 240, 250) if flash else L.wall
        edge = (255, 255, 255) if flash else L.edge
        for y in range(ROWS):
            for x in range(COLS):
                r = pygame.Rect(x * TILE, y * TILE, TILE, TILE)
                c = self.grid[y][x]
                if c == "#":
                    surf.fill(wall, r)
                else:
                    # faint chequered flagstone floor
                    f = L.floor
                    k = 6 if (x + y) % 2 else 0
                    surf.fill((f[0] + k, f[1] + k, f[2] + k), r)
        # bevelled edges: bright line on wall sides facing open floor
        for y in range(ROWS):
            for x in range(COLS):
                if self.grid[y][x] != "#":
                    continue
                px, py = x * TILE, y * TILE
                for d, (dx, dy) in DIRS.items():
                    if self.tile(x + dx, y + dy) == "#" and 0 <= x + dx < COLS and 0 <= y + dy < ROWS:
                        continue
                    if not (0 <= x + dx < COLS and 0 <= y + dy < ROWS):
                        continue
                    if dy < 0:
                        pygame.draw.line(surf, edge, (px, py), (px + TILE - 1, py), 2)
                    elif dy > 0:
                        pygame.draw.line(surf, edge, (px, py + TILE - 1), (px + TILE - 1, py + TILE - 1), 2)
                    elif dx < 0:
                        pygame.draw.line(surf, edge, (px, py), (px, py + TILE - 1), 2)
                    else:
                        pygame.draw.line(surf, edge, (px + TILE - 1, py), (px + TILE - 1, py + TILE - 1), 2)
                # wood-grain / brick fleck for texture
                if (x * 7 + y * 13) % 5 == 0:
                    surf.fill(tuple(min(255, v + 14) for v in wall), (px + 4, py + 5, 4, 1))
        # the door
        dx, dy = DOOR
        pygame.draw.rect(surf, (255, 120, 190), (dx * TILE, dy * TILE + 4, TILE, 3))
        return surf

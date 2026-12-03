"""All artwork is drawn in code at native (low) resolution - pixel art, no image files.

Sprites are 16x16 surfaces centred on their entity; maze tiles are 12x12.
"""
import pygame

S = 16  # sprite size
SKIN = (240, 196, 150)
OUT = (20, 12, 8)

# the four punters: name, shirt colour, trim colour
PUNTERS = [
    ("BIG KEITH", (220, 40, 40), (255, 150, 120)),     # chaser   - red football shirt, bald
    ("TIPSY TINA", (255, 110, 190), (255, 230, 120)),  # ambusher - pink dress, big blonde hair
    ("GAZ", (40, 200, 230), (255, 255, 255)),          # flanker  - cyan tracksuit, cap
    ("WOBBLY PETE", (255, 150, 30), (120, 70, 20)),    # wanderer - orange jumper, flat cap
]


def _surf(w=S, h=S):
    return pygame.Surface((w, h), pygame.SRCALPHA)


def _eyes(s, dx, dy, y=7, x0=6, x1=10, big=False):
    for x in (x0, x1):
        pygame.draw.rect(s, (255, 255, 255), (x - 1, y - 1, 3, 3))
        s.set_at((x + dx, y + dy), OUT)


def _legs(s, frame, color):
    if frame == 0:
        pygame.draw.rect(s, color, (5, 13, 2, 3))
        pygame.draw.rect(s, color, (9, 14, 2, 2))
    else:
        pygame.draw.rect(s, color, (5, 14, 2, 2))
        pygame.draw.rect(s, color, (9, 13, 2, 3))


def make_barman(direction, frame):
    """The player: a barman in waistcoat and bow tie."""
    s = _surf()
    dx, dy = direction
    _legs(s, frame, (30, 30, 50))
    pygame.draw.rect(s, (245, 245, 245), (4, 9, 8, 5))          # shirt
    pygame.draw.rect(s, (30, 30, 45), (4, 9, 3, 5))             # waistcoat left
    pygame.draw.rect(s, (30, 30, 45), (9, 9, 3, 5))             # waistcoat right
    pygame.draw.rect(s, (200, 30, 40), (7, 9, 2, 2))            # bow tie
    pygame.draw.circle(s, SKIN, (8, 6), 4)                      # head
    if dy < 0:                                                  # facing away: hair only
        pygame.draw.circle(s, (90, 50, 20), (8, 6), 4)
    else:
        pygame.draw.rect(s, (90, 50, 20), (4, 2, 8, 2))          # hair
        pygame.draw.rect(s, (90, 50, 20), (4, 2, 1, 4))
        pygame.draw.rect(s, (90, 50, 20), (11, 2, 1, 4))
        ex = dx
        for x in (6, 10):
            s.set_at((x + ex, 6), OUT)
            s.set_at((x + ex, 7), OUT)
        if dx or dy == 0:
            pygame.draw.line(s, (170, 60, 50), (7 + dx, 9), (9 + dx, 9))   # smile
    if dx or dy > 0:                                            # moustache
        pygame.draw.line(s, (90, 50, 20), (6 + dx, 8), (10 + dx, 8))
    return s


def make_punter(kind, direction, frame):
    name, shirt, trim = PUNTERS[kind]
    s = _surf()
    dx, dy = direction
    _legs(s, frame, (50, 50, 70))
    pygame.draw.rect(s, shirt, (3, 9, 10, 5))                   # body
    pygame.draw.rect(s, trim, (3, 11, 10, 1))                   # stripe
    pygame.draw.circle(s, SKIN, (8, 6), 4)
    if kind == 0:     # Keith - bald, angry brows, big nose
        pygame.draw.rect(s, (255, 180, 150), (6, 1, 4, 1))
    elif kind == 1:   # Tina - huge blonde hair
        pygame.draw.circle(s, (250, 220, 90), (8, 4), 5)
        pygame.draw.rect(s, (250, 220, 90), (3, 4, 2, 6))
        pygame.draw.rect(s, (250, 220, 90), (11, 4, 2, 6))
        pygame.draw.circle(s, SKIN, (8, 7), 3)
    elif kind == 2:   # Gaz - cap
        pygame.draw.rect(s, (30, 90, 220), (4, 1, 8, 3))
        pygame.draw.rect(s, (30, 90, 220), (4 + 2 * dx, 4, 6, 1))
    else:             # Pete - flat cap and ruddy cheeks
        pygame.draw.rect(s, (110, 90, 60), (3, 2, 10, 2))
        pygame.draw.rect(s, (90, 70, 45), (5, 1, 6, 1))
    if dy >= 0 or dx:
        _eyes(s, dx, dy, y=6 if kind != 1 else 7)
    if kind == 0:
        pygame.draw.line(s, OUT, (5, 5), (7, 6))
        pygame.draw.line(s, OUT, (11, 5), (9, 6))
    pygame.draw.rect(s, (225, 120, 110), (7, 8, 2, 2))          # nose
    return s


def make_tipsy(frame, flash):
    """Frightened punter: blue and woozy with spiral eyes."""
    s = _surf()
    body = (240, 240, 255) if flash else (50, 70, 230)
    trim = (230, 40, 40) if flash else (255, 255, 255)
    _legs(s, frame, (40, 40, 80))
    pygame.draw.rect(s, body, (3, 9, 10, 5))
    pygame.draw.rect(s, trim, (3, 11, 10, 1))
    pygame.draw.circle(s, (210, 200, 255) if not flash else (255, 255, 255), (8, 6), 4)
    for x in (6, 10):
        pygame.draw.line(s, OUT, (x - 1, 5), (x + 1, 7))
        pygame.draw.line(s, OUT, (x + 1, 5), (x - 1, 7))
    pygame.draw.rect(s, (230, 60, 70), (7, 8, 2, 1))
    pygame.draw.line(s, OUT, (6, 10) if frame else (6, 9), (10, 9) if frame else (10, 10))  # wobbly mouth
    return s


def make_eyes(direction):
    """Eaten punter heading home: just a pair of eyes."""
    s = _surf()
    dx, dy = direction
    for x in (5, 10):
        pygame.draw.rect(s, (255, 255, 255), (x - 1, 6, 4, 5))
        pygame.draw.rect(s, (40, 40, 200), (x + dx, 8 + dy, 2, 2))
    return s


def make_glass():
    """A tiny pint glass: the collectible 'dot'. 12x12 tile surface."""
    s = _surf(12, 12)
    pygame.draw.rect(s, (255, 190, 40), (4, 4, 4, 5))       # beer
    pygame.draw.rect(s, (255, 255, 255), (4, 3, 4, 2))      # head
    pygame.draw.rect(s, (200, 220, 230), (3, 3, 1, 6))      # glass edges
    pygame.draw.rect(s, (200, 220, 230), (8, 3, 1, 6))
    pygame.draw.rect(s, (200, 220, 230), (4, 9, 4, 1))
    return s


def make_bell(on):
    """The 'Last Orders' bell (power-up). Two frames so it can flash."""
    s = _surf(12, 12)
    gold = (255, 220, 60) if on else (255, 150, 30)
    pygame.draw.circle(s, gold, (6, 5), 4)
    pygame.draw.rect(s, gold, (2, 5, 8, 4))
    pygame.draw.rect(s, (255, 250, 200), (4, 3, 2, 2))      # shine
    pygame.draw.rect(s, (120, 70, 20), (1, 9, 10, 1))       # rim
    pygame.draw.circle(s, (120, 70, 20), (6, 10), 1)        # clapper
    pygame.draw.rect(s, (120, 70, 20), (5, 0, 2, 1))        # handle
    return s


def make_bonus(kind):
    """Bar snacks, in order of value: crisps, peanuts, pickled egg, pork pie, scotch egg, curry."""
    s = _surf(12, 12)
    if kind == 0:     # packet of crisps
        pygame.draw.rect(s, (230, 40, 40), (2, 1, 8, 10))
        pygame.draw.rect(s, (255, 220, 40), (3, 4, 6, 4))
        pygame.draw.line(s, (255, 255, 255), (2, 1), (9, 1))
    elif kind == 1:   # bag of peanuts
        pygame.draw.rect(s, (200, 150, 80), (2, 2, 8, 9))
        pygame.draw.rect(s, (120, 70, 30), (3, 5, 2, 2))
        pygame.draw.rect(s, (120, 70, 30), (6, 7, 2, 2))
        pygame.draw.rect(s, (120, 70, 30), (6, 4, 2, 2))
    elif kind == 2:   # pickled egg in a jar
        pygame.draw.rect(s, (170, 220, 230), (2, 2, 8, 9), 1)
        pygame.draw.ellipse(s, (255, 250, 230), (4, 4, 4, 5))
        pygame.draw.rect(s, (180, 180, 190), (2, 1, 8, 2))
    elif kind == 3:   # pork pie
        pygame.draw.ellipse(s, (210, 160, 80), (1, 3, 10, 7))
        pygame.draw.rect(s, (210, 160, 80), (1, 5, 10, 3))
        pygame.draw.line(s, (150, 100, 40), (2, 5), (9, 5))
    elif kind == 4:   # scotch egg, cut open
        pygame.draw.circle(s, (200, 140, 60), (6, 6), 5)
        pygame.draw.circle(s, (170, 90, 80), (6, 6), 3)
        pygame.draw.circle(s, (255, 250, 230), (6, 6), 2)
        pygame.draw.circle(s, (255, 190, 40), (6, 6), 1)
    else:             # pint of the good stuff
        pygame.draw.rect(s, (255, 190, 40), (3, 3, 6, 8))
        pygame.draw.rect(s, (255, 255, 255), (3, 1, 6, 3))
        pygame.draw.rect(s, (200, 220, 230), (9, 4, 2, 5), 1)
    return s


BONUS_POINTS = [100, 300, 500, 700, 1000, 2000]
BONUS_NAMES = ["CRISPS", "PEANUTS", "PICKLED EGG", "PORK PIE", "SCOTCH EGG", "PINT OF BEST"]


class SpriteBank:
    """Builds every frame once; the game just blits from here."""

    def __init__(self):
        dirs = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0), "none": (0, 1)}
        self.dirs = dirs
        self.barman = {k: [make_barman(v, f) for f in (0, 1)] for k, v in dirs.items()}
        self.punter = [{k: [make_punter(i, v, f) for f in (0, 1)] for k, v in dirs.items()}
                       for i in range(len(PUNTERS))]
        self.tipsy = {(f, fl): make_tipsy(f, fl) for f in (0, 1) for fl in (False, True)}
        self.eyes = {k: make_eyes(v) for k, v in dirs.items()}
        self.glass = make_glass()
        self.bell = [make_bell(True), make_bell(False)]
        self.bonus = [make_bonus(i) for i in range(6)]
        self.life_icon = self.barman["right"][0]

    @staticmethod
    def dir_name(d):
        return {(0, -1): "up", (0, 1): "down", (-1, 0): "left", (1, 0): "right"}.get(tuple(d), "none")

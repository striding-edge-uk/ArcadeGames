"""Everything that is drawn outside the maze itself, plus the menu widgets.

* Display      - integer pixel-perfect scaling, optional 90/180/270 rotation
* text helpers - cached bitmap-style text with drop shadow
* screens      - title, high-score table, character intro, HUD
* NameEntry    - 3-letter initials widget
* OperatorMenu - the hidden service menu
"""
import math
import pygame

from .maze import TILE, COLS, ROWS
from .platform_info import WEB
from .sprites import PUNTERS, BONUS_POINTS, BONUS_NAMES

LW, LH = 360, 270                       # logical (pre-scale) resolution, 4:3
MAZE_OX = (LW - COLS * TILE) // 2       # maze position on the logical screen
MAZE_OY = (LH - ROWS * TILE) // 2

CREAM = (255, 240, 200)
AMBER = (255, 190, 40)
RED = (230, 60, 50)
GREY = (150, 140, 130)
WHITE = (255, 255, 255)
GREEN = (110, 230, 130)
CYAN = (110, 220, 255)

SIZES = {"s": 15, "m": 20, "l": 30, "xl": 54}


# ===================================================================== display
class Display:
    """Owns the real screen; the game draws on a small logical surface that is
    scaled up by a whole-number factor (no blur, no uneven pixels)."""

    def __init__(self, cfg, force_window=False):
        self.cfg = cfg["display"]
        self.rotate = int(self.cfg["rotate"]) % 360
        self.fullscreen = self.cfg["fullscreen"] and not force_window and not WEB
        self.touch = bool(self.cfg.get("touch"))
        self.strip = 60 if self.touch else 0             # control strip under the game
        self.full = pygame.Surface((LW, LH + self.strip))
        self.frame = self.full.subsurface((0, 0, LW, LH))   # the game draws here
        self._off = (0, 0)
        self._buf = None
        self._scale = 0
        self._open()
        if self.cfg["hide_cursor"]:
            pygame.mouse.set_visible(False)

    def _logical_size(self):
        h = LH + self.strip
        return (h, LW) if self.rotate in (90, 270) else (LW, h)

    def _open(self):
        w, h = self._logical_size()
        if self.fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            s = max(1, int(self.cfg["window_scale"]))
            self.screen = pygame.display.set_mode((w * s, h * s))
        pygame.display.set_caption("PUB CRAWL")
        self._scale = 0

    def set_rotation(self, deg):
        self.rotate = int(deg) % 360
        self.cfg["rotate"] = self.rotate
        if not self.fullscreen:
            self._open()
        self._scale = 0

    @staticmethod
    def compute_scale(screen_w, screen_h, w, h):
        """Largest whole-number scale that fits (at least 1)."""
        return max(1, min(screen_w // w, screen_h // h))

    def present(self):
        img = self.full
        if self.rotate:
            img = pygame.transform.rotate(img, -self.rotate)   # clockwise
        w, h = img.get_size()
        sw, sh = self.screen.get_size()
        scale = self.compute_scale(sw, sh, w, h)
        if scale != self._scale:
            self._scale = scale
            self.screen.fill((0, 0, 0))
            self._buf = pygame.Surface((w * scale, h * scale))
        pygame.transform.scale(img, (w * scale, h * scale), self._buf)
        self._off = ((sw - w * scale) // 2, (sh - h * scale) // 2)
        self.screen.blit(self._buf, self._off)
        pygame.display.flip()

    def to_logical(self, pos):
        """Screen pixel -> logical game pixel (touch input; rotation 0 only)."""
        sc = max(1, self._scale)
        return ((pos[0] - self._off[0]) / sc, (pos[1] - self._off[1]) / sc)


# ======================================================================= text
_fonts, _cache = {}, {}


def _font(size):
    if size not in _fonts:
        _fonts[size] = pygame.font.Font(None, SIZES[size])
    return _fonts[size]


def text_surface(txt, size="s", color=CREAM):
    key = (txt, size, color)
    s = _cache.get(key)
    if s is None:
        s = _font(size).render(txt, False, color)
        if len(_cache) > 600:
            _cache.clear()
        _cache[key] = s
    return s


def draw_text(surf, txt, x, y, color=CREAM, size="s", align="left", shadow=True):
    img = text_surface(txt, size, color)
    w = img.get_width()
    if align == "center":
        x -= w // 2
    elif align == "right":
        x -= w
    if shadow:
        surf.blit(text_surface(txt, size, (0, 0, 0)), (x + 1, y + 1))
    surf.blit(img, (x, y))
    return w


def blink(tick, period=30):
    return (tick // period) % 2 == 0


def credit_text(arcade):
    if arcade.free_play:
        return "FREE PLAY"
    s = "CREDITS: %d" % arcade.credits
    if arcade.partial:
        s += "  (%d/%d)" % (arcade.partial, arcade.coins_per_credit)
    return s


def draw_prompt(surf, arcade, tick, y=250):
    """INSERT COIN / PRESS START line, shared by every attract screen."""
    if arcade.can_start():
        if blink(tick, 25):
            draw_text(surf, "PRESS START", LW // 2, y - 12, AMBER, "m", "center")
    elif blink(tick, 25):
        draw_text(surf, "INSERT COIN", LW // 2, y - 12, AMBER, "m", "center")
    draw_text(surf, credit_text(arcade), LW // 2, y + 6, CREAM, "s", "center")


# ===================================================================== screens
def draw_backdrop(surf, tick):
    """Dark pub wall with a scrolling strip of bunting."""
    surf.fill((18, 10, 8))
    for y in range(0, LH, 18):
        pygame.draw.line(surf, (28, 16, 12), (0, y), (LW, y))
    colors = [RED, AMBER, GREEN, CYAN, (255, 110, 190)]
    for i in range(-1, LW // 24 + 2):
        x = i * 24 - (tick // 2) % 24
        sag = int(math.sin((x + 12) / LW * math.pi) * 10)
        pygame.draw.polygon(surf, colors[(i + (tick // 48)) % 5],
                            [(x, 2 + sag), (x + 22, 2 + sag), (x + 11, 18 + sag)])
    pygame.draw.line(surf, (200, 180, 140), (0, 2), (LW, 2))


def draw_logo(surf, tick, y=46):
    word = "PUB CRAWL"
    widths = [text_surface(c, "xl").get_width() + 2 for c in word]
    x = (LW - sum(widths)) // 2
    for i, c in enumerate(word):
        oy = int(math.sin(tick / 9.0 + i * 0.7) * 3)
        col = AMBER if i < 3 else CREAM
        surf.blit(text_surface(c, "xl", (90, 40, 10)), (x + 2, y + oy + 2))
        surf.blit(text_surface(c, "xl", col), (x, y + oy))
        x += widths[i]


def draw_title(surf, arcade, tick):
    draw_backdrop(surf, tick)
    draw_logo(surf, tick)
    draw_text(surf, "THE BARMAN'S LAST ORDERS", LW // 2, 100, CYAN, "m", "center")
    bank = arcade.bank
    # parade of characters
    for i in range(4):
        x = (LW // 2 - 90) + i * 36 + int(math.sin(tick / 8.0 + i) * 2)
        surf.blit(pygame.transform.scale(bank.punter[i]["down"][(tick // 10) % 2], (32, 32)), (x - 8, 130))
    surf.blit(pygame.transform.scale(bank.barman["down"][(tick // 10) % 2], (32, 32)), (LW // 2 - 90 + 4 * 36 - 8, 130))
    draw_text(surf, "COLLECT EVERY PINT.  DODGE THE PUNTERS.", LW // 2, 176, CREAM, "s", "center")
    draw_text(surf, "RING THE BELL FOR LAST ORDERS!", LW // 2, 190, AMBER, "s", "center")
    price = "FREE PLAY" if arcade.free_play else "%d COIN%s PER CREDIT" % (
        arcade.coins_per_credit, "" if arcade.coins_per_credit == 1 else "S")
    draw_text(surf, price, LW // 2, 214, GREY, "s", "center")
    draw_prompt(surf, arcade, tick)


def draw_hiscores(surf, arcade, tick, highlight=None, table=None, step=15, top=76):
    draw_backdrop(surf, tick)
    draw_text(surf, "THE LEGENDS", LW // 2, 26, AMBER, "l", "center")
    draw_text(surf, "TOP 10 BARFLIES", LW // 2, 50, CYAN, "s", "center")
    table = table or arcade.scores.table
    for i, (name, score) in enumerate(table):
        y = top + i * step
        col = AMBER if i == 0 else CREAM
        if highlight == i and blink(tick, 8):
            col = WHITE
        draw_text(surf, "%2d." % (i + 1), 90, y, GREY)
        draw_text(surf, name, 125, y, col)
        draw_text(surf, "%7d" % score, 270, y, col, align="right")
    if arcade.state != "name":
        draw_prompt(surf, arcade, tick)


def draw_intro(surf, arcade, tick):
    """'Meet the punters' + scoring table."""
    draw_backdrop(surf, tick)
    bank = arcade.bank
    draw_text(surf, "MEET THE PUNTERS", LW // 2, 24, AMBER, "m", "center")
    notes = ["ALWAYS RIGHT BEHIND YOU", "CUTS YOU OFF AT THE PASS",
             "SWINGS ROUND THE OTHER WAY", "NOBODY KNOWS WHERE HE'S GOING"]
    shown = min(4, 1 + tick // 40)
    for i in range(shown):
        y = 44 + i * 30
        surf.blit(pygame.transform.scale(bank.punter[i]["right"][(tick // 8) % 2], (24, 24)), (52, y))
        draw_text(surf, PUNTERS[i][0], 84, y + 1, PUNTERS[i][1], "s")
        draw_text(surf, notes[i], 84, y + 13, GREY, "s")
    y = 170
    surf.blit(bank.glass, (60, y))
    draw_text(surf, "PINT GLASS", 80, y + 1); draw_text(surf, "10", 300, y + 1, AMBER, align="right")
    surf.blit(bank.bell[(tick // 10) % 2], (60, y + 14))
    draw_text(surf, "LAST ORDERS BELL", 80, y + 15); draw_text(surf, "50", 300, y + 15, AMBER, align="right")
    surf.blit(pygame.transform.scale(bank.tipsy[((tick // 8) % 2, False)], (12, 12)), (60, y + 28))
    draw_text(surf, "TIPSY PUNTER", 80, y + 29); draw_text(surf, "200-1600", 300, y + 29, AMBER, align="right")
    bx = 62
    for i in range(6):
        surf.blit(bank.bonus[i], (bx + i * 18, y + 44))
    draw_text(surf, "BAR SNACKS 100-2000", 300, y + 58, AMBER, align="right")
    draw_prompt(surf, arcade, tick, y=254)


# ========================================================================= HUD
def draw_hud(surf, session, hiscore, arcade, tick):
    L, R = 2, LW - 2
    draw_text(surf, "1UP", L + 30, 8, GREEN if blink(tick, 20) else GREY, "s", "center")
    draw_text(surf, "%d" % session.score, L + 62, 22, WHITE, "m", "right")
    draw_text(surf, "HI-SCORE", R - 30, 8, RED, "s", "center")
    draw_text(surf, "%d" % max(hiscore, session.score), R - 2, 22, WHITE, "m", "right")
    draw_text(surf, "LEVEL", L + 30, 60, CYAN, "s", "center")
    draw_text(surf, "%d" % session.level, L + 30, 74, WHITE, "m", "center")
    words = session.maze.layout.name.split(" ", 1)          # two lines so it fits the panel
    for i, w in enumerate(words):
        draw_text(surf, w, L + 32, 100 + i * 13, session.maze.layout.accent, "s", "center")
    # reserve lives
    draw_text(surf, "LIVES", R - 30, 190, CYAN, "s", "center")
    for i in range(max(0, session.lives - 1)):
        surf.blit(session.bank.life_icon, (R - 62 + (i % 4) * 15, 204 + (i // 4) * 14))
    # bonus items collected (most recent)
    for i, k in enumerate(session.bonus_history[-5:]):
        surf.blit(session.bank.bonus[k], (R - 64 + i * 12, 238))
    draw_text(surf, credit_text(arcade), L + 32, 254, CREAM, "s", "center")
    if session.demo:
        if blink(tick, 30):
            draw_text(surf, "DEMO", LW // 2, 0, AMBER, "s", "center")


# ================================================================ name entry
class NameEntry:
    LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ.-"

    def __init__(self, score, rank, timeout=30 * 60):
        self.score, self.rank = score, rank
        self.idx = [0, 0, 0]
        self.pos = 0
        self.done = False
        self.timeout = timeout

    @property
    def name(self):
        return "".join(self.LETTERS[i] for i in self.idx)

    def handle(self, action):
        n = len(self.LETTERS)
        if action == "up":
            self.idx[self.pos] = (self.idx[self.pos] + 1) % n
        elif action == "down":
            self.idx[self.pos] = (self.idx[self.pos] - 1) % n
        elif action in ("right", "start"):
            if self.pos == 2:
                self.done = True
            else:
                self.pos += 1
                self.idx[self.pos] = self.idx[self.pos - 1]
        elif action == "left" and self.pos > 0:
            self.pos -= 1

    def update(self):
        self.timeout -= 1
        if self.timeout <= 0:
            self.done = True


def draw_name_entry(surf, arcade, entry, tick):
    table = list(arcade.scores.table)
    # show the table with a placeholder row where the new score will land
    table.insert(entry.rank, (entry.name, entry.score))
    table = table[:10]
    draw_hiscores(surf, arcade, tick, highlight=entry.rank, table=table, step=11, top=66)
    pygame.draw.rect(surf, (10, 6, 4), (50, 188, 260, 76))
    pygame.draw.rect(surf, AMBER, (50, 188, 260, 76), 1)
    draw_text(surf, "NEW HIGH SCORE!  RANK %d" % (entry.rank + 1), LW // 2, 194, AMBER, "s", "center")
    draw_text(surf, "ENTER YOUR INITIALS", LW // 2, 207, CYAN, "s", "center")
    for i in range(3):
        x = LW // 2 - 40 + i * 30
        col = WHITE if i == entry.pos and blink(tick, 10) else (CREAM if i <= entry.pos else GREY)
        draw_text(surf, entry.LETTERS[entry.idx[i]], x, 222, col, "l", "center")
        pygame.draw.line(surf, AMBER if i == entry.pos else GREY, (x - 10, 244), (x + 10, 244), 2)
    draw_text(surf, "UP/DOWN: LETTER   RIGHT/START: OK   LEFT: BACK", LW // 2, 250, GREY, "s", "center")


# ============================================================= operator menu
class OperatorMenu:
    """Hidden service menu.  Up/Down select, Left/Right change, Start activates."""

    def __init__(self, arcade):
        self.a = arcade
        self.sel = 0
        self.confirm = None       # name of a pending destructive action
        self.message = ""
        self.msg_t = 0

    # each item: (label, value-getter, change-fn(delta) or None, action-fn or None)
    def items(self):
        a, cfg = self.a, self.a.cfg
        g = cfg["game"]
        return [
            ("COINS PER CREDIT", lambda: str(g["coins_per_credit"]),
             lambda d: g.__setitem__("coins_per_credit", max(1, min(9, g["coins_per_credit"] + d))), None),
            ("FREE PLAY", lambda: "ON" if g["free_play"] else "OFF",
             lambda d: g.__setitem__("free_play", not g["free_play"]), None),
            ("LIVES PER GAME", lambda: str(g["lives"]),
             lambda d: g.__setitem__("lives", max(1, min(9, g["lives"] + d))), None),
            ("EXTRA LIFE AT", lambda: "OFF" if not g["extra_life_at"] else str(g["extra_life_at"]),
             lambda d: g.__setitem__("extra_life_at", max(0, min(100000, g["extra_life_at"] + 5000 * d))), None),
            ("VOLUME", lambda: "%d/10" % g["volume"], self._volume, None),
            ("VIBRATION", lambda: "ON" if g["vibration"] else "OFF",
             lambda d: g.__setitem__("vibration", not g["vibration"]), None),
            ("SCREEN ROTATION", lambda: "%d DEG" % a.display.rotate,
             lambda d: a.display.set_rotation(a.display.rotate + 90 * d), None),
            ("COINS INSERTED", lambda: str(a.audit["coins"]), None, None),
            ("TOTAL PLAYS", lambda: str(a.audit["plays"]), None, None),
            ("CREDITS USED", lambda: str(a.audit["credits_used"]), None, None),
            ("AVG SCORE / PLAY", lambda: str(a.audit["total_score"] // max(1, a.audit["plays"])), None, None),
            ("AUDITS SINCE", lambda: a.audit["since"], None, None),
            ("RESET AUDIT COUNTERS", lambda: "", None, "reset_audit"),
            ("RESET HIGH SCORES", lambda: "", None, "reset_scores"),
            ("ADD TEST CREDIT", lambda: "", None, "test_credit"),
            ("SAVE & EXIT", lambda: "", None, "exit"),
            ("QUIT TO OPERATING SYSTEM", lambda: "", None, "quit"),
        ][: -1 if WEB else None]

    def _volume(self, d):
        g = self.a.cfg["game"]
        g["volume"] = max(0, min(10, g["volume"] + d))
        self.a.audio.set_volume(g["volume"])
        self.a.audio.play("blip")

    def handle(self, action):
        items = self.items()
        if action in ("up", "down"):
            self.sel = (self.sel + (1 if action == "down" else -1)) % len(items)
            self.confirm = None
            self.a.audio.play("blip")
        elif action in ("left", "right"):
            fn = items[self.sel][2]
            if fn:
                fn(1 if action == "right" else -1)
                self.a.apply_settings()
        elif action == "start":
            act = items[self.sel][3]
            if not act:
                return
            if act in ("reset_audit", "reset_scores") and self.confirm != act:
                self.confirm = act          # require a second press
                return
            self.confirm = None
            if act == "reset_audit":
                self.a.audit.reset()
                self._say("AUDIT COUNTERS CLEARED")
            elif act == "reset_scores":
                self.a.scores.reset()
                self._say("HIGH SCORES RESET")
            elif act == "test_credit":
                self.a.add_credit()
                self._say("CREDIT ADDED (NOT COUNTED)")
            elif act == "exit":
                self.a.leave_operator()
            elif act == "quit":
                self.a.cfg.save()
                self.a.running = False

    def _say(self, m):
        self.message, self.msg_t = m, 120

    def draw(self, surf, tick):
        surf.fill((0, 0, 24))
        draw_text(surf, "OPERATOR MENU", LW // 2, 4, AMBER, "m", "center")
        items = self.items()
        top = 24
        per = 13
        first = max(0, min(self.sel - 8, len(items) - 17))
        for row, i in enumerate(range(first, min(len(items), first + 17))):
            label, getter, change, action = items[i]
            y = top + row * per
            sel = i == self.sel
            col = WHITE if sel else (CYAN if (change or action) else GREY)
            if sel:
                pygame.draw.rect(surf, (40, 40, 90), (20, y - 1, LW - 40, per))
            draw_text(surf, label, 28, y, col, shadow=False)
            val = getter()
            if change and sel:
                val = "< %s >" % val
            if action and sel and self.confirm == action:
                val, col = "PRESS START AGAIN", RED
            draw_text(surf, val, LW - 28, y, AMBER if not self.confirm else col, align="right", shadow=False)
        if self.msg_t > 0:
            self.msg_t -= 1
            draw_text(surf, self.message, LW // 2, 246, GREEN, "s", "center")
        draw_text(surf, "UP/DOWN SELECT   LEFT/RIGHT CHANGE   START = ACTION", LW // 2, 258, GREY, "s", "center")

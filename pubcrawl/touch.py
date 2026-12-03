"""Touch controls for phones/tablets (also works with a mouse for desktop testing).

* SWIPE anywhere on the screen to steer.  Keep dragging and change direction without
  lifting your finger - the swipe re-anchors every time a direction registers.
* TAP (outside a game) inserts a coin, or starts the game once you have a credit.
* A small d-pad in the strip under the maze lights up with the direction the game
  has registered, so you can see your swipe was understood.

Touch arrives as mouse events (pygbag/SDL translate fingers to the left mouse button).
"""
import pygame

from . import ui
from .ui import LW, LH, draw_text, AMBER, CREAM, GREY

STRIP = 60            # height of the control strip under the game (logical px)
SWIPE_PX = 9          # drag distance that registers a direction (logical px)
TAP_FRAMES = 20       # a press shorter than this with little movement is a tap


class TouchControls:
    def __init__(self, display):
        self.display = display
        self.anchor = None
        self.down_at = 0
        self.moved = False
        self.active = None            # direction currently held by the finger
        self.frame = 0

    def process(self, events, arcade):
        """Translate touch/mouse events into input presses (appended to arcade.input)."""
        inp = arcade.input
        self.frame += 1
        for e in events:
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                self.anchor = self.display.to_logical(e.pos)
                self.down_at, self.moved = self.frame, False
            elif e.type == pygame.MOUSEMOTION and self.anchor and e.buttons[0]:
                p = self.display.to_logical(e.pos)
                dx, dy = p[0] - self.anchor[0], p[1] - self.anchor[1]
                if max(abs(dx), abs(dy)) >= SWIPE_PX:
                    d = ("right" if dx > 0 else "left") if abs(dx) >= abs(dy) else ("down" if dy > 0 else "up")
                    self._set(inp, d)
                    self.anchor, self.moved = p, True
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.anchor:
                if not self.moved and self.frame - self.down_at < TAP_FRAMES:
                    self._tap(inp, arcade)
                self._set(inp, None)
                self.anchor = None

    def _set(self, inp, d):
        if d == self.active:
            return
        if self.active:
            inp.release_dir(self.active)
        self.active = d
        if d:
            inp.press_dir(d)

    @staticmethod
    def _tap(inp, arcade):
        if arcade.state == "name":
            inp.pressed.append("start")
        elif arcade.state == "attract":
            inp.pressed.append("start" if arcade.can_start() else "coin")

    # ------------------------------------------------------------------ drawing
    def draw(self, full, arcade, tick):
        pygame.draw.rect(full, (14, 8, 6), (0, LH, LW, STRIP))
        pygame.draw.line(full, (90, 60, 30), (0, LH), (LW, LH))
        lit = arcade.want_name if arcade.state == "game" else self.active
        cx, cy, r = 46, LH + STRIP // 2, 9
        arrows = {"up": [(cx, cy - r - 8), (cx - 7, cy - 4), (cx + 7, cy - 4)],
                  "down": [(cx, cy + r + 8), (cx - 7, cy + 4), (cx + 7, cy + 4)],
                  "left": [(cx - r - 8, cy), (cx - 4, cy - 7), (cx - 4, cy + 7)],
                  "right": [(cx + r + 8, cy), (cx + 4, cy - 7), (cx + 4, cy + 7)]}
        for name, pts in arrows.items():
            pygame.draw.polygon(full, AMBER if name == lit else (70, 55, 40), pts)
        pygame.draw.circle(full, (40, 30, 20), (cx, cy), 3)
        if arcade.state == "game":
            hint = ["SWIPE ANYWHERE TO STEER", "KEEP DRAGGING TO TURN"]
        elif arcade.state == "name":
            hint = ["SWIPE UP/DOWN: LETTER", "SWIPE RIGHT / TAP: OK"]
        elif arcade.can_start():
            hint = ["TAP THE SCREEN", "TO START"]
        else:
            hint = ["TAP THE SCREEN", "TO INSERT A COIN"]
        for i, h in enumerate(hint):
            draw_text(full, h, 100, LH + 14 + i * 16, CREAM if i == 0 else GREY, "s")
        if arcade.cfg["game"].get("vibration", True):
            draw_text(full, "VIBRATE", LW - 6, LH + 4, GREY, "s", "right")

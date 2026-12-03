"""Cabinet inputs: coin acceptor (GPIO) and the USB arcade encoder (keyboard).

* Coin acceptor: a pulse on a GPIO pin (default BCM 17) via gpiozero.  If gpiozero
  or the GPIO hardware is missing (desktop PC) we silently fall back to the
  keyboard coin key (5).
* Encoder: acts as a USB keyboard.  Arrows = joystick, 1 = Start, 5 = Coin.
* Hidden operator access: HOLD Start and enter the joystick sequence from the
  config.  HOLD Start + Esc quits to the OS.  Plain Esc does nothing (unless
  `debug_keys` is on for desktop testing).

Start is reported on key *release*, and only if no combo input happened while it
was held - that is what lets "hold Start + stick" be a secret chord without
accidentally starting a game.
"""
import threading
import pygame

from .platform_info import WEB

DIR_KEYS = {
    pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left", pygame.K_RIGHT: "right",
    pygame.K_w: "up", pygame.K_s: "down", pygame.K_a: "left", pygame.K_d: "right",
}
START_KEYS = (pygame.K_1, pygame.K_KP1)
COIN_KEYS = (pygame.K_5, pygame.K_KP5)


class CoinInput:
    """Counts pulses from a coin acceptor on a GPIO pin (thread-safe)."""

    def __init__(self, pin=17, pulse_ms=20, active_low=True, enabled=True):
        self._lock = threading.Lock()
        self._pending = 0
        self.available = False
        self.button = None
        if not enabled or WEB:
            return
        try:
            import warnings
            warnings.simplefilter("ignore")          # gpiozero is chatty when no GPIO exists
            from gpiozero import Button  # imported lazily: absent on desktops
            self.button = Button(pin, pull_up=active_low,
                                 bounce_time=max(pulse_ms, 1) / 1000.0)
            self.button.when_pressed = self._pulse
            self.available = True
        except Exception as e:  # ImportError, BadPinFactory, permissions ...
            print("coin: GPIO unavailable (%s) - keyboard '5' only" % type(e).__name__)

    def _pulse(self):
        with self._lock:
            self._pending += 1

    def poll(self):
        """Return and clear the number of coin pulses since the last call."""
        with self._lock:
            n, self._pending = self._pending, 0
        return n

    def close(self):
        if self.button is not None:
            try:
                self.button.close()
            except Exception:
                pass


class Input:
    """Turns pygame events into per-frame arcade actions."""

    def __init__(self, hw_cfg):
        self.cfg = hw_cfg
        self.seq = list(hw_cfg["operator_sequence"])
        self.dir_stack = []        # held directions, most recent last
        self.pressed = []          # actions fired this frame, in order
        self.start_held = False
        self._combo_used = False
        self._seq_pos = 0
        self.operator_requested = False
        self.quit_requested = False

    # ------------------------------------------------------------------ helpers
    @property
    def direction(self):
        """Most recently pressed direction that is still held, else None."""
        return self.dir_stack[-1] if self.dir_stack else None

    def inject(self, action):
        """Programmatic input (used by tests / self-test)."""
        self.pressed.append(action)

    def press_dir(self, d):
        """Direction pressed by something other than the keyboard (touch swipe)."""
        if d in self.dir_stack:
            self.dir_stack.remove(d)
        self.dir_stack.append(d)
        self.pressed.append(d)

    def release_dir(self, d):
        if d in self.dir_stack:
            self.dir_stack.remove(d)

    def process(self, events):
        self.pressed = []
        self.operator_requested = False
        for e in events:
            if e.type == pygame.QUIT:
                continue  # window-close is ignored in the cabinet; use the operator menu
            if e.type == pygame.KEYDOWN:
                self._key_down(e.key)
            elif e.type == pygame.KEYUP:
                self._key_up(e.key)
        return self.pressed

    # ------------------------------------------------------------------ keys
    def _key_down(self, key):
        if key in DIR_KEYS:
            d = DIR_KEYS[key]
            if d in self.dir_stack:
                self.dir_stack.remove(d)
            self.dir_stack.append(d)
            self.pressed.append(d)
            if self.start_held:
                self._combo_used = True
                self._feed_sequence(d)
        elif key in START_KEYS:
            self.start_held = True
            self._combo_used = False
            self._seq_pos = 0
        elif key in COIN_KEYS:
            self.pressed.append("coin")
        elif key == pygame.K_ESCAPE:
            if self.start_held or self.cfg["debug_keys"]:
                self.quit_requested = True
        elif key == pygame.K_F2 and self.cfg["debug_keys"]:
            self.operator_requested = True

    def _key_up(self, key):
        if key in DIR_KEYS:
            d = DIR_KEYS[key]
            if d in self.dir_stack:
                self.dir_stack.remove(d)
        elif key in START_KEYS:
            if self.start_held and not self._combo_used:
                self.pressed.append("start")
            self.start_held = False

    def _feed_sequence(self, d):
        if d == self.seq[self._seq_pos]:
            self._seq_pos += 1
            if self._seq_pos == len(self.seq):
                self._seq_pos = 0
                self.operator_requested = True
        else:
            self._seq_pos = 1 if d == self.seq[0] else 0

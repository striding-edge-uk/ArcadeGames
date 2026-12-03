"""Configuration handling.

`config.json` (next to main.py) holds every operator-tweakable setting.  Missing
keys fall back to DEFAULTS, so an old/partial file never breaks the game.
High scores and audit counters live in the *data directory* (``./data`` or the
``PUBCRAWL_DATA`` environment variable) so the config can be read-only.
"""
import json
import os
import copy

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.environ.get("PUBCRAWL_CONFIG", os.path.join(BASE_DIR, "config.json"))
DATA_DIR = os.environ.get("PUBCRAWL_DATA", os.path.join(BASE_DIR, "data"))

DEFAULTS = {
    "display": {
        "fullscreen": True,       # False = desktop window (for testing)
        "rotate": 0,              # 0/90/180/270: clockwise rotation for vertical monitors
        "window_scale": 3,        # window size multiplier when not fullscreen
        "hide_cursor": True,
    },
    "game": {
        "lives": 3,               # lives per game
        "extra_life_at": 10000,   # score for one bonus life (0 = off)
        "coins_per_credit": 1,    # game price
        "free_play": False,
        "volume": 7,              # 0..10
    },
    "hardware": {
        "use_gpio": True,         # try to read the coin acceptor from GPIO
        "coin_gpio_pin": 17,      # BCM numbering
        "coin_pulse_ms": 20,      # debounce / minimum pulse length
        "coin_active_low": True,  # most acceptors pull the line to GND
        # Hidden operator combo: HOLD Start, then move the stick in this order.
        "operator_sequence": ["up", "up", "down", "down", "left", "right"],
        # Desktop testing helpers: plain Esc quits, F2 opens the operator menu.
        # Leave False in the cabinet so players cannot exit the game.
        "debug_keys": False,
    },
    "attract": {
        "title_seconds": 6,
        "demo_seconds": 28,
        "scores_seconds": 8,
        "intro_seconds": 8,
    },
}


def _merge(base, over):
    """Recursively overlay `over` on `base` (only for keys that exist in base)."""
    for k, v in over.items():
        if k in base and isinstance(base[k], dict) and isinstance(v, dict):
            _merge(base[k], v)
        elif k in base:
            base[k] = v
    return base


class Config:
    def __init__(self, path=CONFIG_PATH):
        self.path = path
        self.data = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                _merge(self.data, json.load(f))
        except FileNotFoundError:
            pass
        except (ValueError, OSError) as e:
            print("config: could not read %s (%s); using defaults" % (self.path, e))

    def save(self):
        """Atomic write so a power cut can never leave a half-written file."""
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2)
            os.replace(tmp, self.path)
        except OSError as e:
            print("config: save failed:", e)

    def get(self, section, key):
        return self.data[section][key]

    def set(self, section, key, value):
        self.data[section][key] = value

    # convenient shortcuts used all over the code
    def __getitem__(self, section):
        return self.data[section]

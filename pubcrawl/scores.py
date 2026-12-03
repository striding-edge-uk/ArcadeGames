"""Persistent high scores and operator audit counters (JSON files)."""
import json
import os
import time

from .config import DATA_DIR

DEFAULT_TABLE = [("BAR", 20000), ("ALE", 15000), ("PUB", 12000), ("TAP", 9000),
                 ("PIE", 7000), ("RUM", 5000), ("GIN", 4000), ("LAG", 3000),
                 ("CUP", 2000), ("NAP", 1000)]


def _atomic_write(path, obj):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2)
        os.replace(tmp, path)
    except OSError as e:
        print("save failed:", path, e)


def _read(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


class HighScores:
    SIZE = 10

    def __init__(self, data_dir=DATA_DIR):
        self.path = os.path.join(data_dir, "highscores.json")
        self.table = []
        self.load()

    def load(self):
        raw = _read(self.path, None)
        try:
            self.table = [(str(e["name"])[:3].upper(), int(e["score"])) for e in raw][: self.SIZE]
        except (TypeError, KeyError, ValueError):
            self.table = list(DEFAULT_TABLE)
        self.table.sort(key=lambda e: -e[1])

    def save(self):
        _atomic_write(self.path, [{"name": n, "score": s} for n, s in self.table])

    def reset(self):
        self.table = list(DEFAULT_TABLE)
        self.save()

    @property
    def top(self):
        return self.table[0][1] if self.table else 0

    def qualifies(self, score):
        if score <= 0:
            return False
        return len(self.table) < self.SIZE or score > self.table[-1][1]

    def add(self, name, score):
        """Insert a score; returns its 0-based rank."""
        name = (name or "???")[:3].upper()
        self.table.append((name, score))
        # stable sort: earlier equal scores stay above the new one
        self.table.sort(key=lambda e: -e[1])
        self.table = self.table[: self.SIZE]
        self.save()
        for i, e in enumerate(self.table):
            if e == (name, score):
                return i
        return self.SIZE


class Audit:
    """Coin / play counters for the operator (survive reboots)."""
    FIELDS = ("coins", "plays", "credits_used", "total_score", "since")

    def __init__(self, data_dir=DATA_DIR):
        self.path = os.path.join(data_dir, "audit.json")
        raw = _read(self.path, {})
        self.d = {"coins": 0, "plays": 0, "credits_used": 0, "total_score": 0,
                  "since": time.strftime("%Y-%m-%d"),
                  # unspent credits survive a crash / power cut (a customer's money!)
                  "credits": 0, "partial": 0}
        if isinstance(raw, dict):
            self.d.update({k: raw[k] for k in self.d if k in raw})

    def bump(self, field, n=1):
        self.d[field] += n
        _atomic_write(self.path, self.d)

    def reset(self):
        """Clear the audit counters (never the customers' unspent credits)."""
        self.d.update(coins=0, plays=0, credits_used=0, total_score=0,
                      since=time.strftime("%Y-%m-%d"))
        _atomic_write(self.path, self.d)

    def set_credits(self, credits, partial):
        if (credits, partial) != (self.d["credits"], self.d["partial"]):
            self.d["credits"], self.d["partial"] = credits, partial
            _atomic_write(self.path, self.d)

    def __getitem__(self, k):
        return self.d[k]

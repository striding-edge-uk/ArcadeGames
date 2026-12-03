"""Phone vibration that builds as the punters close in (Android browsers; iOS Safari has
no vibration API, so it is silently skipped there).

Within RANGE pixels of the nearest hostile punter the phone pulses: the closer they get,
the faster and longer the pulses - like a heartbeat.  Also a thump when you're caught and a
tick when you throw a punter out.
"""
from .platform_info import WEB

RANGE = 7 * 12          # start rumbling at 7 tiles


class Haptics:
    def __init__(self, cfg):
        self.cfg = cfg
        self.last = -999
        self.prev_phase = None
        self.prev_combo = 0
        self.log = []                     # recorded pulses (used by tests)

    @property
    def enabled(self):
        return bool(self.cfg["game"].get("vibration", True))

    def buzz(self, ms):
        ms = int(ms)
        self.log.append(ms)
        if WEB:
            try:
                import platform
                platform.window.navigator.vibrate(ms)
            except Exception:
                pass

    def update(self, s):
        """Call once per frame with the running Session."""
        if not self.enabled or s.demo:
            return
        if s.phase == "dying" and self.prev_phase != "dying":
            self.buzz(450)
        self.prev_phase = s.phase
        if s.combo > self.prev_combo:
            self.buzz(45)
        self.prev_combo = s.combo
        if s.phase != "play" or s.freeze:
            return
        pl = s.player
        d = min((max(abs(p.x - pl.x), abs(p.y - pl.y)) for p in s.punters
                 if p.state in ("active", "exit") and not p.frightened), default=None)
        if d is None or d > RANGE:
            return
        closeness = 1.0 - d / RANGE                      # 0 far .. 1 touching
        interval = int(40 - 32 * closeness)              # frames between pulses
        if s.tick - self.last >= interval:
            self.last = s.tick
            self.buzz(15 + 55 * closeness)

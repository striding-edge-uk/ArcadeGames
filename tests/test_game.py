"""Run with:  python3 -m unittest discover -s tests -v   (headless, no audio device needed)"""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
_tmp = tempfile.mkdtemp()
os.environ["PUBCRAWL_DATA"] = os.path.join(_tmp, "data")
os.environ["PUBCRAWL_CONFIG"] = os.path.join(_tmp, "config.json")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((10, 10))

from pubcrawl import ai  # noqa: E402
from pubcrawl.config import Config  # noqa: E402
from pubcrawl.entities import Player, Punter, TILE  # noqa: E402
from pubcrawl.game import Session, level_params, Arcade  # noqa: E402
from pubcrawl.maze import LAYOUTS, Maze, DOOR, OUTSIDE, HOUSE_CELL, COLS, ROWS  # noqa: E402
from pubcrawl.scores import HighScores, Audit  # noqa: E402
from pubcrawl.sprites import SpriteBank  # noqa: E402
from pubcrawl.ui import Display, NameEntry  # noqa: E402

BANK = SpriteBank()


def new_session(**kw):
    return Session(Config(), None, BANK, **kw)


class MazeTests(unittest.TestCase):
    def test_layouts_are_valid(self):
        self.assertGreaterEqual(len(LAYOUTS), 4)
        for L in LAYOUTS:
            m = Maze(L)
            self.assertEqual(len(L.rows), ROWS)
            self.assertTrue(all(len(r) == COLS for r in L.rows), L.name)
            self.assertTrue(all(r == r[::-1] for r in L.rows), L.name + " is not symmetric")
            self.assertEqual(len(m.powers), 4, L.name)           # exactly four power-ups
            reach = m.bfs(m.start)
            self.assertFalse((m.dots | m.powers) - set(reach), L.name + " has unreachable pellets")
            self.assertIn(m.bonus_spot, reach)
            self.assertIn(HOUSE_CELL, m.bfs(OUTSIDE, house=True))
            for (x, y) in reach:  # no dead ends (the stub in front of the door aside)
                if (x, y) != OUTSIDE:
                    self.assertGreater(len(m.exits(x, y)), 1, "%s dead end at %s" % (L.name, (x, y)))

    def test_tunnel_is_open(self):
        m = Maze(LAYOUTS[0])
        self.assertTrue(m.passable(-1, 10) and m.passable(COLS, 10))
        self.assertFalse(m.passable(-1, 5))


class MovementTests(unittest.TestCase):
    def setUp(self):
        self.m = Maze(LAYOUTS[0])

    def test_turn_buffering(self):
        """A direction pressed early is held and applied at the next junction that allows it."""
        p = Player(self.m, (8, 7))           # corridor above the pub; (7,8) and (8,8) are walls
        p.dir = (-1, 0)
        p.set_want("down")                   # pressed *before* any legal junction
        for _ in range(400):
            p.advance(66)
            if p.dir == (0, 1):
                break
        self.assertEqual(p.dir, (0, 1))
        self.assertEqual(p.x, 6 * TILE + TILE // 2, "turn must happen exactly at the junction centre")
        self.assertEqual(p.tile[0], 6)

    def test_instant_reverse(self):
        p = Player(self.m, (9, 7))
        p.set_want("right")
        for _ in range(8):
            p.advance(66)
        p.set_want("left")
        self.assertEqual(p.dir, (-1, 0))

    def test_stops_at_wall(self):
        p = Player(self.m, (1, 1))
        p.set_want("up")
        for _ in range(60):
            p.advance(66)
        self.assertEqual(p.tile, (1, 1))
        self.assertEqual(p.dir, (0, 0))

    def test_tunnel_wrap(self):
        p = Player(self.m, (2, 10))
        p.set_want("left")
        seen_right_edge = False
        for _ in range(900):
            p.advance(66)
            if p.x > 17 * TILE:
                seen_right_edge = True
                break
        self.assertTrue(seen_right_edge, "player should reappear on the far side of the tunnel")


class AITests(unittest.TestCase):
    def test_distinct_targets(self):
        s = new_session(seed=1)
        s.player.x, s.player.y = 9 * TILE + 6, 15 * TILE + 6
        s.player.facing = (0, -1)
        t = [ai.chase_target(p, s) for p in s.punters[:3]]
        self.assertEqual(t[0], (9, 15))                 # Keith: on top of you
        self.assertEqual(t[1], (9, 11))                 # Tina: 4 ahead
        self.assertNotIn(t[2], (t[0], t[1]))            # Gaz: flank point
        pete = s.punters[3]
        pete.x, pete.y = s.player.x, s.player.y - 3 * TILE      # close: staggers randomly
        self.assertIsNone(ai.chase_target(pete, s))
        pete.x, pete.y = 1 * TILE + 6, 1 * TILE + 6              # far away: heads for you
        self.assertEqual(ai.chase_target(pete, s), s.player.tile)

    def test_scatter_corners_differ(self):
        self.assertEqual(len(set(ai.SCATTER.values())), 4)

    def test_mode_clock_flips_and_tightens(self):
        c = ai.ModeClock(1)
        flips = 0
        for _ in range(60 * 40):
            flips += c.update(1 / 60)
        self.assertGreaterEqual(flips, 2)
        self.assertLess(ai.ModeClock(6).schedule[0], ai.ModeClock(1).schedule[0])


class GameplayTests(unittest.TestCase):
    def test_difficulty_ramp(self):
        a, b = level_params(1), level_params(8)
        self.assertGreater(b["player"], a["player"])
        self.assertGreater(b["punter"], a["punter"])
        self.assertLess(b["fright_time"], a["fright_time"])
        self.assertGreaterEqual(level_params(30)["fright_time"], 1.0)

    def test_punters_leave_house_and_bell_works(self):
        s = new_session(seed=3)
        s.phase = "play"
        s.player.brain = lambda p: ai.demo_brain(p, s)
        for _ in range(60 * 20):
            s.update()
            if s.phase != "play":
                break
        self.assertTrue(all(p.state != "house" for p in s.punters) or s.phase != "play")
        s2 = new_session(seed=3)
        s2.phase = "play"
        s2._ring_bell()
        self.assertTrue(all(p.frightened for p in s2.punters))
        p = s2.punters[0]
        p.x, p.y = s2.player.x, s2.player.y
        before = s2.score
        s2._collisions()
        self.assertEqual(s2.score - before, 200)
        self.assertEqual(p.state, "eaten")

    def test_eaten_punter_returns_home(self):
        s = new_session(seed=2)
        s.phase = "play"
        p = s.punters[0]
        p.state = "eaten"
        for _ in range(60 * 15):
            p.advance(150)
            if p.state != "eaten":
                break
        self.assertEqual(p.state, "exit")

    def test_combo_scores_double(self):
        s = new_session(seed=2)
        s._ring_bell()
        got = []
        for p in s.punters:
            p.state = "active"
            p.x, p.y = s.player.x, s.player.y
            before = s.score
            s._collisions()
            got.append(s.score - before)
            s.freeze = 0
        self.assertEqual(got, [200, 400, 800, 1600])

    def test_dying_and_game_over(self):
        s = new_session(seed=2)
        s.phase = "play"
        s.punters[0].x, s.punters[0].y = s.player.x, s.player.y
        s._collisions()
        self.assertEqual(s.phase, "dying")
        for _ in range(500):
            s.update()
        self.assertEqual(s.lives, 2)
        s.lives = 1
        s.phase, s.timer = "dying", 1
        for _ in range(400):
            s.update()
        self.assertTrue(s.finished)

    def test_extra_life_once(self):
        s = new_session()
        lives = s.lives
        s._award(10000)
        s._award(10000)
        self.assertEqual(s.lives, lives + 1)

    def test_level_clear_advances_and_changes_maze(self):
        s = new_session(seed=5)
        s.phase = "play"
        s.maze.dots.clear()
        s.maze.powers.clear()
        s.update()
        self.assertEqual(s.phase, "clear")
        for _ in range(200):
            s.update()
        self.assertEqual(s.level, 2)
        self.assertEqual(s.maze.layout, LAYOUTS[1])
        self.assertGreater(s.maze.pellets_left, 100)

    def test_bonus_item_spawns_and_scores(self):
        s = new_session(seed=5)
        s.phase = "play"
        s.eaten = 70
        s._maybe_spawn_bonus()
        self.assertIsNotNone(s.bonus)
        bx, by = s.maze.bonus_spot
        s.player.x, s.player.y = bx * TILE + 6, by * TILE + 6
        before = s.score
        s._eat_things()
        self.assertGreater(s.score, before)

    def test_demo_runs(self):
        s = new_session(demo=True, seed=9)
        for _ in range(1500):
            s.update()
        self.assertGreater(s.score, 0)


class CabinetTests(unittest.TestCase):
    def test_coins_credits_and_free_play(self):
        a = Arcade(Config(), window=True, headless=True)
        a.cfg["game"]["coins_per_credit"] = 3
        a.cfg["game"]["free_play"] = False
        for _ in range(2):
            a.insert_coin()
        self.assertEqual((a.credits, a.partial), (0, 2))
        a.insert_coin()
        self.assertEqual(a.credits, 1)
        a.cfg["game"]["free_play"] = True
        a.credits = 0
        self.assertTrue(a.can_start())

    def test_scores_persist_and_rank(self):
        h = HighScores(os.path.join(_tmp, "d2"))
        h.reset()
        self.assertTrue(h.qualifies(1500))
        self.assertFalse(h.qualifies(500))
        self.assertEqual(h.add("zed", 25000), 0)
        h2 = HighScores(os.path.join(_tmp, "d2"))
        self.assertEqual(h2.table[0], ("ZED", 25000))
        self.assertEqual(len(h2.table), 10)

    def test_audit_persists(self):
        a = Audit(os.path.join(_tmp, "d3"))
        a.bump("coins", 5)
        self.assertEqual(Audit(os.path.join(_tmp, "d3"))["coins"], 5)
        a.reset()
        self.assertEqual(a["coins"], 0)

    def test_name_entry(self):
        e = NameEntry(100, 0)
        for a in ("up", "right", "up", "up", "right", "down", "start"):
            e.handle(a)
        self.assertTrue(e.done)
        self.assertEqual(len(e.name), 3)

    def test_integer_scaling(self):
        self.assertEqual(Display.compute_scale(1920, 1080, 360, 270), 4)
        self.assertEqual(Display.compute_scale(1080, 1920, 270, 360), 4)
        self.assertEqual(Display.compute_scale(300, 200, 360, 270), 1)   # never below 1x

    def test_config_roundtrip(self):
        c = Config(os.path.join(_tmp, "c.json"))
        c.set("game", "lives", 5)
        c.save()
        self.assertEqual(Config(os.path.join(_tmp, "c.json"))["game"]["lives"], 5)


if __name__ == "__main__":
    unittest.main()


class TouchHapticsTests(unittest.TestCase):
    def _arcade(self):
        cfg = Config()
        cfg["display"]["touch"] = True
        cfg["display"]["window_scale"] = 2
        return Arcade(cfg, window=True, headless=True)

    @staticmethod
    def _drag(a, pts):
        ev = pygame.event
        a.step([ev.Event(pygame.MOUSEBUTTONDOWN, pos=pts[0], button=1)])
        for p in pts[1:]:
            a.step([ev.Event(pygame.MOUSEMOTION, pos=p, buttons=(1, 0, 0), rel=(0, 0))])
        return ev

    def test_swipe_steers_and_redirects_without_lifting(self):
        a = self._arcade()
        a.credits = 1
        a.start_game()
        a.step([])                                               # present once so the scale is known
        ev = self._drag(a, [(300, 300), (340, 300)])            # swipe right
        self.assertEqual(a.input.direction, "right")
        a.step([ev.Event(pygame.MOUSEMOTION, pos=(340, 340), buttons=(1, 0, 0), rel=(0, 0))])
        self.assertEqual(a.input.direction, "down")              # same touch, new direction
        a.step([ev.Event(pygame.MOUSEBUTTONUP, pos=(340, 340), button=1)])
        self.assertIsNone(a.input.direction)

    def test_tap_inserts_coin_then_starts(self):
        a = self._arcade()
        a.credits = a.partial = 0
        a.cfg["game"]["free_play"] = False
        a.cfg["game"]["coins_per_credit"] = 1
        ev = pygame.event
        a.step([])
        for _ in range(2):
            a.step([ev.Event(pygame.MOUSEBUTTONDOWN, pos=(300, 300), button=1)])
            a.step([ev.Event(pygame.MOUSEBUTTONUP, pos=(300, 300), button=1)])
            if _ == 0:
                self.assertEqual(a.credits, 1)
        self.assertEqual(a.state, "game")

    def test_screen_to_logical(self):
        a = self._arcade()
        a.step([])
        self.assertEqual(a.display.to_logical((200, 100)), (100.0, 50.0))   # window scale 2

    def test_vibration_builds_as_punters_approach(self):
        a = self._arcade()
        a.credits = 1
        a.start_game()
        s = a.session
        s.phase = "play"
        pl = s.player
        pulses = {}
        for dist in (150, 60, 12):
            a.haptics.log.clear()
            a.haptics.last = -999
            s.tick = 1000
            for p in s.punters:
                p.state = "active"
                p.x, p.y = pl.x + 1000, pl.y
            s.punters[0].x = pl.x + dist
            s.punters[0].y = pl.y
            a.haptics.update(s)
            pulses[dist] = list(a.haptics.log)
        self.assertEqual(pulses[150], [])                         # out of range: silent
        self.assertGreater(pulses[12][0], pulses[60][0])          # closer = stronger pulse
        a.cfg["game"]["vibration"] = False
        a.haptics.log.clear(); a.haptics.last = -999
        a.haptics.update(s)
        self.assertEqual(a.haptics.log, [])

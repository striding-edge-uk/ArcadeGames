"""All sound is synthesised at start-up with numpy - no audio files at all.

Square / triangle / noise voices (a nod to old arcade chips) are combined into
short effects and a few original jingles.  If no audio device exists (or numpy
fails) every call silently does nothing, so the game never crashes over sound.
"""
import io
import os
import wave

import pygame

from .platform_info import WEB

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

RATE = 22050

# Note frequencies (equal temperament) for writing jingles by name.
_NOTES = {n: 440.0 * 2 ** ((i - 9) / 12.0) for i, n in enumerate(
    ["C4", "C#4", "D4", "D#4", "E4", "F4", "F#4", "G4", "G#4", "A4", "A#4", "B4",
     "C5", "C#5", "D5", "D#5", "E5", "F5", "F#5", "G5", "G#5", "A5", "A#5", "B5", "C6"])}
_NOTES["R"] = 0.0


def _env(n, attack=0.005, release=0.2):
    """Simple attack/exponential-release amplitude envelope."""
    t = np.arange(n) / RATE
    a = np.minimum(1.0, t / max(attack, 1e-4))
    r = np.exp(-t / max(release, 1e-3) * 3.0)
    return a * r


def tone(freq, dur, wave="square", vol=0.4, release=None, vibrato=0.0):
    n = int(RATE * dur)
    if freq <= 0:
        return np.zeros(n)
    t = np.arange(n) / RATE
    f = freq * (1 + vibrato * np.sin(2 * np.pi * 6 * t))
    ph = np.cumsum(f) / RATE
    if wave == "square":
        w = np.sign(np.sin(2 * np.pi * ph))
    elif wave == "tri":
        w = 2 * np.abs(2 * (ph - np.floor(ph + 0.5))) - 1
    elif wave == "saw":
        w = 2 * (ph - np.floor(ph + 0.5))
    else:
        w = np.sin(2 * np.pi * ph)
    return w * vol * _env(n, release=release if release else dur * 0.6)


def sweep(f0, f1, dur, wave="square", vol=0.4):
    n = int(RATE * dur)
    f = np.linspace(f0, f1, n)
    ph = np.cumsum(f) / RATE
    w = np.sign(np.sin(2 * np.pi * ph)) if wave == "square" else np.sin(2 * np.pi * ph)
    return w * vol * _env(n, release=dur * 0.8)


def noise(dur, vol=0.3, release=None):
    n = int(RATE * dur)
    rng = np.random.RandomState(7)
    return (rng.uniform(-1, 1, n)) * vol * _env(n, release=release if release else dur * 0.5)


def melody(notes, wave="square", vol=0.35, gap=0.01):
    """notes: list of (name, seconds)."""
    parts = []
    for name, d in notes:
        parts.append(tone(_NOTES[name], d, wave, vol, release=d * 0.9))
        parts.append(np.zeros(int(RATE * gap)))
    return np.concatenate(parts)


def mix(*arrs):
    n = max(len(a) for a in arrs)
    out = np.zeros(n)
    for a in arrs:
        out[: len(a)] += a
    return out


def _to_sound(arr):
    """Wrap samples as an in-memory WAV: works everywhere (pygame.sndarray is
    unreliable in the browser build) and survives any mixer format."""
    arr = np.clip(arr, -1, 1)
    data = (arr * 32000).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())
    buf.seek(0)
    return pygame.mixer.Sound(file=buf)


def _build():
    s = {}
    s["pickup_a"] = sweep(500, 800, 0.06, vol=0.25)
    s["pickup_b"] = sweep(800, 500, 0.06, vol=0.25)
    s["power"] = mix(sweep(300, 1400, 0.45, vol=0.3),
                     melody([("C5", .07), ("E5", .07), ("G5", .07), ("C6", .12)], "tri"))
    s["eat"] = np.concatenate([sweep(200, 900, 0.12, vol=0.35), sweep(900, 1800, 0.12, vol=0.3)])
    s["death"] = np.concatenate([sweep(900, 120, 0.9, vol=0.35),
                                 noise(0.25, 0.25), sweep(160, 60, 0.4, vol=0.3)])
    s["coin"] = melody([("B5", .07), ("E5", .22)], "square", 0.3)
    s["bonus"] = melody([("E5", .06), ("G5", .06), ("B5", .06), ("E5", .06), ("G5", .1)], "tri", 0.4)
    s["extralife"] = melody([("C5", .09), ("E5", .09), ("G5", .09), ("C6", .09),
                             ("G5", .09), ("C6", .25)], "square", 0.3)
    s["blip"] = tone(900, 0.04, "square", 0.2)
    s["select"] = melody([("C5", .05), ("G5", .08)], "square", 0.25)
    s["clear"] = melody([("C5", .1), ("D5", .1), ("E5", .1), ("G5", .1), ("C6", .1),
                         ("E5", .1), ("G5", .1), ("C6", .35)], "tri", 0.4)
    # "Last orders!" bell - inharmonic partials with long decay
    t = np.arange(int(RATE * 0.9)) / RATE
    bell = sum(np.sin(2 * np.pi * f * t) * a for f, a in
               ((880, 1), (1318, .6), (1760, .5), (2350, .3))) * np.exp(-t * 5) * 0.18
    s["bell"] = bell
    # Start-of-game jingle: a tipsy little pub tune in 6/8
    s["start"] = melody([("G4", .13), ("C5", .13), ("E5", .13), ("G5", .26),
                         ("E5", .13), ("C5", .13), ("D5", .13), ("G4", .26),
                         ("A4", .13), ("D5", .13), ("F5", .13), ("A5", .26),
                         ("G5", .13), ("E5", .13), ("C5", .4)], "tri", 0.45)
    # Looping ambience: two-note "siren" that speeds up with 'danger'
    s["loop_normal"] = np.concatenate([tone(110, .22, "tri", .22, release=.4),
                                       tone(147, .22, "tri", .22, release=.4)])
    s["loop_scared"] = np.concatenate([sweep(300, 600, .12, "square", .12),
                                       sweep(600, 300, .12, "square", .12)] * 2)
    s["loop_eyes"] = np.concatenate([sweep(1200, 500, .1, "sine", .18)] * 2)
    return s


WAV_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_wav")


def _write_wav(path, arr):
    data = (np.clip(arr, -1, 1) * 32000).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


def export_wavs(directory=WAV_DIR):
    """Pre-render every sound to a WAV file (done at web-build time, so the browser
    needs neither numpy nor start-up synthesis time)."""
    os.makedirs(directory, exist_ok=True)
    for name, arr in _build().items():
        _write_wav(os.path.join(directory, name + ".wav"), arr)


def _load_prerendered():
    names = ["pickup_a", "pickup_b", "power", "eat", "death", "coin", "bonus", "extralife", "blip",
             "select", "clear", "bell", "start", "loop_normal", "loop_scared", "loop_eyes"]
    out = {}
    for n in names:
        for ext in (".ogg", ".wav"):                 # the web build ships OGG (browser-friendly)
            path = os.path.join(WAV_DIR, n + ext)
            if os.path.exists(path):
                out[n] = pygame.mixer.Sound(path)
                break
        else:
            return None
    return out


class Audio:
    LOOPS = ("loop_normal", "loop_scared", "loop_eyes")

    def __init__(self, volume=7):
        self.ok = False
        self.sounds = {}
        self.volume = volume
        self._loop_name = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=RATE, size=-16, channels=1, buffer=512)
            freq, size, ch = pygame.mixer.get_init()
            if not WEB and (ch != 1 or freq != RATE):  # driver gave us something else: re-init
                pygame.mixer.quit()
                pygame.mixer.init(frequency=RATE, size=-16, channels=1, buffer=512)
            pygame.mixer.set_num_channels(8)
            self.sounds = _load_prerendered()
            if self.sounds is None:                     # desktop / Pi: synthesise at start-up
                if np is None:
                    raise RuntimeError("numpy missing")
                self.sounds = {k: _to_sound(v) for k, v in _build().items()}
            self.loop_channel = pygame.mixer.Channel(7)
            self.ok = True
            self.set_volume(volume)
        except Exception as e:
            print("audio disabled:", e)

    def set_volume(self, v):
        self.volume = max(0, min(10, int(v)))
        if self.ok:
            level = (self.volume / 10.0) ** 1.5
            for k, snd in self.sounds.items():
                snd.set_volume(level * (0.6 if k in self.LOOPS else 1.0))

    def play(self, name):
        if self.ok and self.volume > 0 and name in self.sounds:
            self.sounds[name].play()

    def loop(self, name):
        """Start (or keep) a background loop; None stops it."""
        if not self.ok or name == self._loop_name:
            return
        self._loop_name = name
        self.loop_channel.stop()
        if name and self.volume > 0:
            self.loop_channel.play(self.sounds[name], loops=-1)

    def stop_all(self):
        if self.ok:
            pygame.mixer.stop()
            self._loop_name = None

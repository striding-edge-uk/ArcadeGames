# 🍺 PUB CRAWL

An original maze-chase arcade game for a coin-op pub cabinet, written in Python 3 + Pygame and
built to run full-screen on a **Raspberry Pi 4 / 5**.

**The story:** it's closing time. You're the barman, and every pint glass in the pub has to be
collected before the night is over - but four rowdy punters are hunting you down. Grab a
**Last Orders bell** and the punters go tipsy and woozy for a few seconds: now *you* get to throw
*them* out.

Everything is original. All graphics are drawn in code at a tiny native resolution (pixel art, no
image files) and all sound is synthesised with numpy at start-up (no audio files). There are no
third-party assets, and no names, characters, mazes or sounds taken from any existing game.

## Quick start (desktop)

```bash
pip install -r requirements.txt
python3 main.py --window            # 3x window; Esc quits, F2 = operator menu, 5 = coin, 1 = start
python3 main.py --window --rotate 90 --scale 2    # try the vertical-monitor mode
python3 -m unittest discover -s tests -v          # unit tests (headless)
python3 main.py --selftest 3000                   # scripted end-to-end smoke test (headless)
```

## How to play

| Control | Key (USB encoder) |
|---|---|
| Joystick | Arrow keys (WASD also works) |
| Start | `1` |
| Coin | `5` (or the GPIO coin acceptor) |

* Clear every **pint glass** (10 pts) to finish the level. Four mazes (The Local, The Green Man, The
  Royal Oak, The Red Lion) rotate as you progress.
* **Last Orders bells** (4 per maze, 50 pts) turn the punters tipsy. Throw them out for 200 → 400 →
  800 → 1600 in a row. Eaten punters hurry back to the pub's back door and re-enter the game.
* **Bar snacks** appear below the pub twice per level: crisps 100, peanuts 300, pickled egg 500, pork
  pie 700, scotch egg 1000, pint of best 2000 (the snack gets better as levels go up).
* **Extra life** at 10,000 points (configurable). 3 lives per game (configurable).
* **Turn buffering:** push the stick toward a corner *before* you reach it - the barman turns at the
  first junction where that's possible. Reversing is instant.
* **The tunnel** on the middle row wraps around the screen (punters slow down inside it).

### The punters

| Punter | AI |
|---|---|
| **Big Keith** (red) | Direct chaser - heads for the tile you're standing on. Speeds up when few glasses remain. |
| **Tipsy Tina** (pink) | Ambusher - aims 4 tiles *ahead* of where you're heading. |
| **Gaz** (cyan) | Flanker - mirrors Keith's position through a point 2 tiles ahead of you, so he swings in from the other side. |
| **Wobbly Pete** (orange) | Wanderer - staggers randomly, but heads for you if you stray far away. |

All of them alternate **scatter** (retreat to their own corner) and **chase** phases, reversing
direction on each switch. The schedule tightens every level.

### Difficulty ramp (per level)

Barman and punter speed go up, the bell lasts a shorter time (7.5 s → 1.5 s minimum), punters leave
the pub sooner, scatter phases shrink, and Keith gets angry earlier.

## Cabinet features

* **Attract mode** loops: title → autopilot **demo game** → **top-10 table** → character intro.
* **Coins & credits:** `INSERT COIN` / `PRESS START` / `CREDITS: n` (with `(1/2)` for part-credits).
  Credits are saved to disk, so a crash or power cut doesn't eat a customer's money.
* **Top-10 high scores** with 3-letter initials (up/down = letter, right/Start = next, left = back;
  auto-accepts after 30 s). Stored in `data/highscores.json`.
* **60 fps fixed**, pixel-perfect **integer scaling** to any screen (360×270 logical resolution),
  optional **rotation** (0/90/180/270) for vertical monitors.

### Hidden operator menu

Players can't find it by accident: **hold Start, then move the joystick Up, Up, Down, Down, Left,
Right** (change the sequence in `config.json`). Works from the attract screens.

| Setting | Notes |
|---|---|
| Coins per credit | 1-9 (game price) |
| Free play | on/off |
| Lives per game | 1-9 |
| Extra life at | off, or 5,000-point steps |
| Volume | 0-10 |
| Screen rotation | 0/90/180/270, applies immediately |
| Audits | coins inserted, total plays, credits used, average score, date audits started |
| Reset audit counters / Reset high scores | asks you to press Start twice |
| Add test credit | not counted in the audits |
| Save & exit / Quit to OS | |

* **Esc does nothing for players.** To quit to the OS: **hold Start and press Esc**, or use *Quit to
  operating system* in the operator menu. (For desktop testing, `--window` or
  `"debug_keys": true` makes plain Esc quit and F2 open the menu. Keep it `false` in the cabinet.)
* Settings live in `config.json`; audits, credits and scores in `data/` (override with the
  `PUBCRAWL_CONFIG` / `PUBCRAWL_DATA` environment variables).

## Installing on the cabinet (Raspberry Pi OS Lite, Bookworm)

1. Flash **Raspberry Pi OS Lite (64-bit)** with Raspberry Pi Imager, set a user, enable SSH, boot.
2. Get the code onto the Pi and run the installer:

   ```bash
   git clone <this repo> ~/ArcadeGames && cd ~/ArcadeGames
   sudo ./deploy/setup_pi.sh                 # add --rotate 90 for a vertical monitor
   sudo reboot
   ```

The installer: installs pygame/numpy/gpiozero from apt, copies the game to `/opt/pubcrawl`, adds
your user to the `video render input audio gpio` groups, installs a **systemd service** that
starts the game on boot with **no desktop** (SDL's KMS/DRM driver draws straight to the screen),
**restarts it 1 second after any crash**, disables the login prompt on tty1, adds
`quiet logo.nologo vt.global_cursor_default=0 consoleblank=0` to the kernel command line (clean
boot, hidden console cursor, no screen blanking), and the game itself hides the mouse pointer.

Useful commands:

```bash
journalctl -u pubcrawl -f            # live log
sudo systemctl stop pubcrawl         # free the screen to work on the Pi
sudo systemctl restart pubcrawl
sudo ./deploy/setup_pi.sh --uninstall
```

**Audio:** pick the output with `sudo raspi-config` → System Options → Audio (HDMI or headphone jack),
or use a USB sound card / DAC hat. Set the in-game volume from the operator menu.

**Tip for a rock-solid cabinet:** enable the Overlay File System in `raspi-config` (Performance
Options) once everything is set up, so pulling the plug can't corrupt the SD card - but keep `data/`
(scores, credits, audits) on a writable partition, or turn the overlay off when changing settings.

## Play in a browser (WebAssembly)

The same code base also builds to a static web page with [pygbag](https://pypi.org/project/pygbag/):

```bash
./web/build.sh            # -> build/web_app/build/web/  (index.html + .apk; host on any static site)
./web/build.sh --serve    # build and serve at http://localhost:8000
```

* Click/tap the page once to start (browsers block audio until a user gesture).
* **On a phone:** swipe anywhere to steer (keep dragging to change direction without lifting your
  finger). Tap the screen to insert a coin, tap again to start. A little d-pad under the maze lights
  up with the direction the game registered.
* **Rumble:** on Android (Chrome), the phone vibrates like a heartbeat as punters approach - faster
  and stronger the closer they get - with a thump when you're caught. iOS Safari has no vibration
  API, so it's skipped there. Toggle it in the operator menu (`game.vibration` in the config).
* Keyboard still works: arrows = move, `5` = coin, `1` = start; hold `1` then U U D D L R for the
  operator menu. Try the touch UI on a desktop with `python3 main.py --window --touch` (mouse drag = swipe).
* What differs from the cabinet (all handled automatically, see `pubcrawl/platform_info.py`):
  the main loop is async (`web/main.py`), high scores / credits / audits are stored in the browser's
  `localStorage` (`pubcrawl/storage.py`), the GPIO coin input and "quit to OS" are disabled, and the
  canvas is windowed (the page scales it).
* Sound effects are packed as in-memory WAVs, which works in the browser and on the desktop alike.

## Wiring notes

> ⚠️ Pi GPIO pins are **3.3 V only**. Never connect a 12 V coin-acceptor signal directly to a GPIO pin.

### Coin acceptor → GPIO17

Most cabinet coin acceptors (e.g. CH-926 / "multi-coin" types) run on **12 V** and have a **COIN
(signal)** wire that is an open-collector output, or a relay-style contact, producing a pulse per
coin. Set the acceptor to its **fast pulse (≈ 20-50 ms), normally-open / "NO"** option.

```
 12V PSU (+) ───────────── Acceptor +12V
 12V PSU (-) ───────────── Acceptor GND ──────────┐
                                                   │
 OPTOCOUPLER VERSION (recommended: isolated, works with any signal type)

   Acceptor COIN ──[ 1 kΩ ]──► PC817 pin 1 (anode)
   Acceptor GND  ────────────── PC817 pin 2 (cathode)
   PC817 pin 4 (collector) ──── Pi GPIO17 (physical pin 11)
   PC817 pin 3 (emitter)   ──── Pi GND    (physical pin 9)
   (the game enables GPIO17's internal pull-up; a coin pulls the pin LOW)

 DIRECT VERSION (only for dry-contact / relay outputs - no voltage on the wire)

   Acceptor COIN (dry contact) ── Pi GPIO17 (physical pin 11)
   Acceptor COM                ── Pi GND    (physical pin 9)
```

* Defaults (`config.json`): `coin_gpio_pin: 17` (BCM), `coin_active_low: true`, `coin_pulse_ms: 20`
  (debounce). If your acceptor idles LOW and pulses HIGH, set `coin_active_low` to `false`.
* Accepts one pulse = one coin. Use the operator menu's **coins per credit** for the price
  (set the acceptor to 1 pulse per coin).
* Test without hardware: press `5`. A coin acceptor wired into the **USB encoder's "coin" input**
  also works with no GPIO at all - the encoder sends `5`.
* Pi 5 note: `python3-lgpio` (installed by the script) provides GPIO access for gpiozero; no
  daemon needed. If GPIO can't be opened the game logs it and carries on with the keyboard coin.

### USB arcade encoder (Zero Delay, I-PAC, Xin-Mo, ...)

The encoder presents itself as a USB keyboard. Use the default key mapping most encoders ship with:

| Encoder input | Sends | Game function |
|---|---|---|
| P1 joystick up/down/left/right | ↑ ↓ ← → | move |
| P1 Start | `1` | start game / confirm |
| Coin 1 | `5` | insert coin (alternative to GPIO) |
| a hidden, recessed button (optional) | `Esc` | with Start held → quit to OS |

Wire each microswitch between the encoder terminal and the encoder's **GND** terminal (common
ground daisy-chain; no resistors needed). Plug the encoder into any USB port on the Pi. The
joystick **must** be on arrows (or WASD). Only a joystick and Start are needed for a one-player
game; the game ignores other keys.

### Power & misc

* Power the Pi from a proper 5 V / 5 A (Pi 5) or 5 V / 3 A (Pi 4) supply, not from the monitor's USB.
* Use a physical power switch or a monitored "safe shutdown" button if you can; the game saves scores,
  credits and audits instantly (atomic writes), so a sudden power cut is safe.

## Project layout

```
main.py              entry point (cabinet / --window / --selftest)
config.json          operator settings (display, game price, lives, GPIO pin, ...)
requirements.txt
pubcrawl/
  platform_info.py   WEB flag (browser vs. desktop/Pi)
  touch.py           swipe controls + d-pad strip
  haptics.py         proximity vibration
  storage.py         JSON persistence: files on the Pi, localStorage in the browser
  config.py          load/save settings, data paths
  hardware.py        GPIO coin input + keyboard/encoder input, hidden operator combo
  audio.py           numpy-synthesised sound effects and jingles
  maze.py            4 symmetric maze layouts, grid queries, BFS, pre-rendered artwork
  sprites.py         every sprite, drawn procedurally
  entities.py        pixel-exact Mover / Player / Punter
  ai.py              punter targeting, scatter/chase clock, demo autopilot
  game.py            Session (one game) and Arcade (attract, credits, state machine)
  ui.py              display scaling/rotation, screens, HUD, initials entry, operator menu
  scores.py          high-score table and audit counters (JSON)
  selftest.py        headless end-to-end test driver
deploy/
  setup_pi.sh        Raspberry Pi OS Lite installer
  pubcrawl.service   systemd unit template
web/                 browser build: main.py (async entry) + build.sh
tests/test_game.py   unit tests
```

## Adding a maze

Edit `_LAYOUTS` in `pubcrawl/maze.py`: each layout is the left half (10 columns, the last one is the
centre) of a 19×21 maze, mirrored automatically. Keep the 3-row pub in the middle and the tunnel
on row 10 as in the existing mazes, then run the unit tests - they check symmetry, connectivity,
dead ends and the number of power-ups.

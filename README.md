# Nightreign Overlay

A free, unofficial helper overlay for **ELDEN RING NIGHTREIGN**. It watches your screen and,
when it sees a weapon, a boss or a Nightlord, shows a small card with the numbers the game
doesn't show you: stat scaling, damage split, status build-up, skill damage, boss negations
and resistances.

<!-- screenshots: docs/menu.jpg, docs/boss.jpg, docs/map.jpg -->

> Not affiliated with or endorsed by FromSoftware or Bandai Namco.

> **Accuracy.** The numbers are read from the game's own data tables, but not every rule the game
> uses to combine them is known, so some values may be off or incomplete; text recognition can
> also mistake one name for another. Treat the cards as a guide, not as exact truth. If something
> looks wrong, please report it (see below).

> **Modded games.** The overlay is made and tested for the unmodded game. With mods it may or may
> not work: mods that change weapons, bosses or other game data (often loaded from their own
> folder) can make the numbers wrong, and mods that change the menus, fonts or text can stop the
> screen reading. Please mention any mods when you report a problem.

## What it shows

**Weapon card**, wherever a weapon's details are on screen:

- the equipment menu,
- the **status page**, your own and your **teammates'** (check their weapon's scaling
  without asking them to drop it),
- shops,
- **dormant power / reward picks** (choose one of three weapons).

```
Scaling   Str B  Dex C  Fai C
██████▓▓▓▓▓▓▓▓▓▓▓▓
Attack    [phys] 30%  [holy] 70%
Status    [bleed] 30
Type      Pierce / Standard   Crit 100
Skill     [phys] 30%  [holy] 70%  ×3.75  FP 20
Buffed    [phys] 22%  [holy] 78%  [holy] +35
Guard     [phys] 100 [mag] 30 [fire] 30 [ltng] 30 [holy] 60   Boost 10
```

- scaling letters (with Nightreign's own S/A/B/C/D/E thresholds),
- how the normal attack's damage is split between physical / magic / fire / lightning / holy,
- status build-up (bleed, poison, frost, ...) with the game's own status icons,
- physical damage type (slash / strike / pierce / standard) and critical,
- the skill actually on the weapon (read from the screen, so random skills are right): its damage
  split, its strongest hit as a multiple of the weapon's attack (×), status it adds and its FP
  cost; for weapon buffs (Golden Tempering, Sacred Blade, ...) what the buff adds,
- for staves and seals, both spells: damage split, status, FP cost,
- guard damage negation and guard boost.

**Boss line**, under (or above, your choice) each boss health bar, lined up with its right end:
damage negation per type and status resistances. Several bars get one line each.

**Nightlord card**, on character selection and on the in-run map (same place on both), one line
per Nightlord part or phase. The Nightlord is told by its icon: at the top left of character
selection, and in the badge at the map's lower left. Everdark versions are shown where they differ.

Every number is read from **your own installed game**, at the first start and after each game
update, so it always matches your game version. Nothing is copied from wikis.

## Download and start

1. Download `NightreignOverlay-<version>-win64.zip` from the
   [Releases](https://github.com/CasualUwU/nightreign-overlay/releases) page, unzip it anywhere and run `NightreignOverlay.exe`.
   It's a single file: no installer, nothing else to download.
   Windows SmartScreen may warn about an unknown publisher: *More info > Run anyway*.
2. The first start finds the game through Steam, reads names and stats from it (about 15
   seconds) and opens the settings. Pick the language for the cards. That's all.
3. Set the game to **Borderless Windowed** or **Windowed**: screen capture can't see
   exclusive fullscreen.

The app runs in the tray (bottom-right of the taskbar). Click its icon for the settings;
**Ctrl+Shift+F8** shows/hides the overlay. It can start with Windows (General page).

Requirements: Windows 10 (2004 or later) or 11, 64-bit; the game installed through Steam.

## Is it safe?

- It **only looks at the screen**, like streaming or recording software. It never reads or
  changes the game's memory, injects nothing into the game, and doesn't touch online play.
- It reads your game's files from disk (read-only) to get names and numbers.
- The circle timer also reads the in-game clock from your save file (read-only, never changed; you
  can turn that off on the General page).
- It works **offline**: no account, no telemetry, nothing uploaded. It only goes online to ask
  GitHub for the latest version number when the game starts and once a day (you can turn that off in Settings > About), and
  when you click a link, an update or an extra language reader yourself.
- Everything it keeps (settings, data read from the game, logs of the last 3 runs, at most 1 MB
  each) is in `%LOCALAPPDATA%\NightreignOverlay`. Delete that folder to reset everything.
- It's light: with the game closed it only looks for the game window every few seconds (about
  0.04% of one CPU core). With the game open it reads text only while a menu or boss bar is on screen.

As with any third-party tool, use it at your own risk.

## Uninstall

**Settings > About > Uninstall** (asks twice). It removes the start-with-Windows entry, the
`%LOCALAPPDATA%\NightreignOverlay` folder and the exe itself. Nothing else is installed: no
registry entries besides start-with-Windows, no services.

## Settings

| Page | What's there |
|---|---|
| General | Card and app language, show the overlay / Nightlord card / boss lines, show-hide hotkey, start with Windows |
| Layout and look | Four screens (equipment, Nightlord, boss, circle timer) shown with real game pictures and their card on them. Each card can be switched off; drag a card where you want it, drag a corner to resize; the boss line goes on top of or under the health bar. **Edit in full screen** shows it all at real size. On the right: themes, colours, opacity, fonts, which lines to show; every change shows at once |
| Game data | Game folder; read the game's data again (done automatically after updates) |
| About | Version, credits, accuracy note, open the settings and log folders, **uninstall** |

## Languages

Names are recognised in every language the game ships (English, 繁體中文, 简体中文, 日本語,
한국어, Français, Deutsch, Italiano, Español, Português, Polski, Русский, ไทย, العربية). The
cards and the app can be shown in English, 繁體中文, 简体中文 or 日本語, independently of the
game's language.

The built-in text reader is made for Chinese, Japanese and Latin-script languages. For a game in
Korean, Russian, Thai or Arabic you can download a reader made for that language (Game data page,
about 10 MB each, from RapidOCR on modelscope.cn). This is optional and only happens when you click
Download; each file is checked before use and can be deleted again.

## Troubleshooting

| Problem | Try |
|---|---|
| No cards at all | Game in Borderless Windowed or Windowed; overlay on (tray icon or Ctrl+Shift+F8); the status in the settings sidebar says "Watching" |
| "The game screen can't be captured (it looks black)" | Switch the game from Fullscreen to Borderless Windowed |
| One weapon / boss / Nightlord is never recognised | Report it (below) with a full-screen screenshot |
| Cards in the wrong place | Layout and look page: drag them, or "Place on the game" |
| Numbers look wrong after a game update | Game data page: "Read the game data again" |

## Report a problem

Open an issue on GitHub ([Issues](https://github.com/CasualUwU/nightreign-overlay/issues)). Include:

1. **A full-screen screenshot** of the moment it went wrong (Win+Shift+S, then the full-screen
   option, or the Steam screenshot key). A full screen matters: the app finds things by where
   they are on the screen.
2. **What went wrong**, one of:
   - **Couldn't read**: no card appeared (weapon, skill, boss or Nightlord not recognised),
   - **Misread**: the card shows another weapon, skill or boss,
   - **Wrong numbers**: the right card, but a number looks off (say which, and what you expected),
   - **Other**: crash, card in the wrong place, settings, anything else.
3. **App version** (in the settings window, under the app name) and **game language**.

For crashes or "it doesn't start", also attach the log: `%LOCALAPPDATA%\NightreignOverlay\logs\nightreign_overlay.log`
(paste that path in the File Explorer address bar).

## What the numbers mean

- **Attack** split: share of the weapon's base attack per damage type (before your stats).
- **Skill** split: the skill's hits combined: the weapon's own damage times the
  skill's multiplier, plus damage the skill adds by itself (for example holy for
  Blade of Gold). **×** is the strongest hit of the skill compared with the weapon's
  attack rating: ×1.45 hits for 145% of the weapon's attack (before the target's negation).
- **Buffed**: the weapon's damage split while a buff skill is active, and what it adds.
- **Status**: build-up per hit. On the skill line, extra build-up the skill adds.
- **Guard**: percent of each damage type blocked; **Boost** (guard boost) is how much stamina
  a block saves: higher means fewer guard breaks.
- **Nightlord / boss lines**: negation per damage type (positive = takes less damage,
  negative = takes more; weak points are green, 40+ red), then status resistances: how
  much build-up a status needs (lower is easier, green ≤ 154).

## How it works

To save CPU, text is only read while a menu is open. A few-millisecond check looks for the
menus' frame lines (the tab row of the equipment menu and map, the icon frame of the status,
shop and reward popups). It uses line positions, not colours, so the see-through panels and the
world behind them don't matter, and it works in every language and with keyboard or pad.
Boss health bars are found by their shape, and the Nightlord by the map's badge icon.
Text is read by PaddleOCR models that ship inside the exe.

## Run from source

```powershell
python -m pip install -r requirements.txt
python -m nro            # --help for options
```

Build the single-file exe (use a clean virtual environment; PyInstaller bundles
everything it finds):

```powershell
python -m venv .venv-build
.venv-build\Scripts\python -m pip install -r requirements.txt pyinstaller
.venv-build\Scripts\python packaging\build.py
```

Output: `dist\NightreignOverlay.exe` and a zip with the exe and this README.

```
nro/                  the app
  app.py              tray, controller, wiring
  scanner.py          background thread: which screen is up -> the one view to show
  watchers.py         the readers it runs (weapon name, boss bars, Nightlord icon) and the
                      switch that picks one card: weapon > map Nightlord > boss lines > selection
  screens.py          quick "is a menu open?" checks run before any OCR
  nightlord.py        Nightlord detection from its icons (character selection, map badge)
  bossbar.py          boss health bars: names, bar positions
  capture.py          game window, 16:9 picture, screen capture
  ocr.py              text recognition (RapidOCR / PaddleOCR models)
  data.py             names read from the game + language-independent matching
  gamefiles.py        reads names and icons from the game's archives (read-only)
  params.py           reads the game's parameter tables (regulation.bin)
  stats.py            weapon / skill / spell / Nightlord numbers from those tables
  effects.py          what buffs, heals and items do, and for how long
  timer.py            the circle timer's clock
  stormsigns.py       the DAY banner and the rain messages on screen
  savefile.py         the in-game clock in the save file (read-only)
  updates.py          update check, download and swap
  update_popup.py     the window that offers a new version when the game starts
  card.py             card contents and renderer
  overlay_window.py   click-through windows, global hotkey
  settings_ui.py      settings window
  layout_editor.py    the layout editor
  resources/          translations, icon, OCR models, table layouts, layout editor pictures
tools/                make_paramdefs.py, make_skillrows.py, make_buffs.py, translations.py
tests/fake_menu.py    a mock equipment menu window for testing without the game
```

Test without the game: `python tests\fake_menu.py 60 zh-TW` and
`python -m nro --window "NIGHTREIGN TEST WINDOW" --always`.

Translate the app: add a column to `tools/translations.py` and run it.

## Licence and credits

The app's code is under the MIT License:

> Copyright (c) 2026 Nightreign Overlay contributors
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
> associated documentation files (the "Software"), to deal in the Software without restriction,
> including without limitation the rights to use, copy, modify, merge, publish, distribute,
> sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions: The above copyright notice and this
> permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
> NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
> NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES
> OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
> CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

**Game data.** All names, numbers and icons are read at run time from the user's
own installed copy of the game; none are included with the app.
ELDEN RING NIGHTREIGN © Bandai Namco Entertainment Inc. / © FromSoftware, Inc.

**File formats.** Table layouts (`nro/resources/paramdefs.json`), the skill-to-attack
and skill-to-buff row lists (`nro/resources/skill_rows.json`, `buff_effects.json`) and the archive public keys come from
[Smithbox](https://github.com/vawser/Smithbox) (MIT License, © vawser and contributors).

**Bundled components** (each under its own licence; full texts on the project pages):

| Component | Licence | Project |
|---|---|---|
| Qt 6 / Qt for Python (PySide6, shiboken6) | LGPL-3.0 | https://www.qt.io/qt-for-python |
| RapidOCR | Apache-2.0 | https://github.com/RapidAI/RapidOCR |
| PaddleOCR models (PP-OCRv6), in `nro/resources/models` | Apache-2.0 | https://github.com/PaddlePaddle/PaddleOCR |
| ONNX Runtime | MIT | https://github.com/microsoft/onnxruntime |
| OpenCV | Apache-2.0 | https://github.com/opencv/opencv-python |
| NumPy | BSD-3-Clause | https://numpy.org |
| Pillow | MIT-CMU | https://python-pillow.org |
| pywin32 | PSF-2.0 | https://github.com/mhammond/pywin32 |
| cryptography | Apache-2.0 / BSD-3-Clause | https://github.com/pyca/cryptography |
| zstandard | BSD-3-Clause | https://github.com/indygreg/python-zstandard |
| Shapely, pyclipper, OmegaConf, PyYAML | BSD-3 / MIT | used by RapidOCR |
| Python | PSF-2.0 | https://www.python.org |

Qt is used under the LGPL-3.0 as unmodified, dynamically loaded libraries. The
complete source of this app and its build script are in this repository, so the
exe can be rebuilt against any compatible Qt version; Qt's source is at
https://download.qt.io.

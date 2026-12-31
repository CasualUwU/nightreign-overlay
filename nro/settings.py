"""User settings (JSON in the user data folder), with defaults and presets.

Positions are fractions of the game's 16:9 picture (black bars excluded), measured
on 1920x1080, so they work at any resolution and aspect ratio.
"""
import copy
import json
import logging

from . import paths

log = logging.getLogger(__name__)

# Equipment-menu detail panel on a 1920x1080 screen (measured in game): weapon
# name at y~316 from x=733; skill / spell rows from y~446 (catalysts list two).
# A bit larger than the text so long names still fit.
DEFAULT_BOXES = {
    "weapon": [722 / 1920, 288 / 1080, 470 / 1920, 56 / 1080],
    "skill": [680 / 1920, 414 / 1080, 512 / 1920, 132 / 1080],
}
# The shop's item popup (measured in game and on screenshots): name at y ~279-305 from
# x=765; skill row at y~405, a seal's or staff's second
# spell 66 px below it (in every popup). Read only when the popup's frame is seen (screens.py). The box ends before
# the red "Min. Level" note some shops show on the right.
SHOP_BOXES = {
    "weapon": [758 / 1920, 268 / 1080, 322 / 1920, 43 / 1080],
    "skill": [705 / 1920, 394 / 1080, 420 / 1920, 124 / 1080],
}
# The reward picker ("Dormant Power": pick one of three weapons) shows the same popup moved
# 159 px right and 19 px down (measured on screenshots): name from x=924 at y~300-322.
REWARD_BOXES = {
    "weapon": [917 / 1920, 289 / 1080, 323 / 1920, 41 / 1080],
    "skill": [864 / 1920, 412 / 1080, 436 / 1920, 125 / 1080],
}
# The status page (a tab of the menu, also for teammates) shows a weapon popup with its icon frame at
# x 492: name at x~620, y 356-393 (the page's own stats show through on its right), skill at x~577, y~506.
STATUS_BOXES = {
    "weapon": [612 / 1920, 350 / 1080, 300 / 1920, 48 / 1080],
    "skill": [566 / 1920, 484 / 1080, 330 / 1920, 122 / 1080],
}

THEMES = {
    "Nightreign": {
        "title_font": "Georgia", "font": "Segoe UI", "font_size": 10.0,
        "title_color": "#e8c77a", "text_color": "#e9e1cf", "muted_color": "#8d8573",
        "skill_color": "#c9a8ff", "bg_color": "#16130f", "bg_opacity": 0.86,
        "border_color": "#6b5a3a", "border_width": 1.0, "radius": 8.0, "padding": 10.0,
        "element_colors": {"physical": "#c4bcaa", "magic": "#5aa0ff", "fire": "#ff7a2e",
                           "lightning": "#ffe04a", "holy": "#f3e7a6"},
        "letter_colors": {"S": "#ffcc33", "A": "#ffb347", "B": "#8fe36b", "C": "#d9d2c0",
                          "D": "#9a9280", "E": "#6f6a5e"},
    },
    "Minimal": {
        "title_font": "Segoe UI Semibold", "font": "Segoe UI", "font_size": 10.0,
        "title_color": "#ffffff", "text_color": "#e6e6e6", "muted_color": "#9a9a9a",
        "skill_color": "#b9a6ff", "bg_color": "#000000", "bg_opacity": 0.55,
        "border_color": "#000000", "border_width": 0.0, "radius": 6.0, "padding": 8.0,
        "element_colors": {"physical": "#cfcfcf", "magic": "#6aa8ff", "fire": "#ff8a3d",
                           "lightning": "#ffe45c", "holy": "#fff1b0"},
        "letter_colors": {"S": "#ffd24d", "A": "#ffb85c", "B": "#8ae06a", "C": "#e0e0e0",
                          "D": "#a0a0a0", "E": "#777777"},
    },
    "Text only": {
        "title_font": "Segoe UI Semibold", "font": "Segoe UI", "font_size": 10.5,
        "title_color": "#ffe8a8", "text_color": "#ffffff", "muted_color": "#d0d0d0",
        "skill_color": "#d7c8ff", "bg_color": "#000000", "bg_opacity": 0.0,
        "border_color": "#000000", "border_width": 0.0, "radius": 0.0, "padding": 4.0,
        "element_colors": {"physical": "#ffffff", "magic": "#8cc0ff", "fire": "#ffa060",
                           "lightning": "#fff07a", "holy": "#fff6c8"},
        "letter_colors": {"S": "#ffd24d", "A": "#ffc070", "B": "#a6f08a", "C": "#ffffff",
                          "D": "#d0d0d0", "E": "#b0b0b0"},
    },
    "Light": {
        "title_font": "Georgia", "font": "Segoe UI", "font_size": 10.0,
        "title_color": "#6b4a12", "text_color": "#26221c", "muted_color": "#6d665a",
        "skill_color": "#5b3ea8", "bg_color": "#f4efe4", "bg_opacity": 0.92,
        "border_color": "#c9b58c", "border_width": 1.0, "radius": 8.0, "padding": 10.0,
        "element_colors": {"physical": "#6d665a", "magic": "#2b6fd6", "fire": "#d95a14",
                           "lightning": "#b89400", "holy": "#a08a2c"},
        "letter_colors": {"S": "#b8860b", "A": "#c46a00", "B": "#2f8a1f", "C": "#3d3a33",
                          "D": "#7a746a", "E": "#9a948a"},
    },
}

DEFAULTS = {
    "version": 2,
    # Language the card and this app are shown in. Names are recognised in every
    # language regardless; "auto" = Windows' display language (English if not a game language).
    "language": "auto",
    "game_dir": "",                 # empty = find automatically
    "start_with_windows": False,
    "overlay_enabled": True,
    "hotkey_toggle": "Ctrl+Shift+F8",
    "scan_hz": 10,
    "text_brightness": 150,
    "min_score": 0.85,
    "only_when_game_active": True,
    "boxes": copy.deepcopy(DEFAULT_BOXES),      # 16:9 (also used inside the 16:9 picture of other shapes)
    "boxes_by_aspect": {},                      # "21:9" -> boxes, only where the player adjusted them
    "card": {"x": 677 / 1920, "y": 32 / 1080, "scale": 1.0, "hide_delay": 0.25},
    # Nightlord card: top-centre point on character selection and on the in-run map
    "boss_card": {"scale": 1.0, "select": {"cx": 0.5, "y": 12 / 1080}, "map": {"cx": 1378 / 1920, "y": 24 / 1080}},
    # line under a boss health bar: its top-right corner relative to the bar's bottom-right end,
    # in 1080p pixels
    "bar_line": {"place": "below", "scale": 0.85},  # under / above the boss bar, right-aligned
    # damage: damage types as the game's own icons (read from the player's install) with text;
    # plain text only when the icons couldn't be read
    "show": {"weapon": True, "title": False, "scaling": True, "bar": True, "split_text": True, "status": True, "types": True,
             "crit": True, "scaling_mode": "letter", "skill": True, "skill_names": False, "guard": True, "item_levels": True, "damage": "both",
             "nightlord": True, "boss_bars": True, "timer": True},
    # circle timer: its bottom-right point; read_save: also use the in-game clock in the save file (read only)
    "timer": {"right": 1890 / 1920, "bottom": 1050 / 1080, "scale": 1.6, "read_save": True},
    "theme": "Nightreign",
    "style": copy.deepcopy(THEMES["Nightreign"]),
    "first_run_done": False,
    "check_updates": True,  # at game start and once a day, from GitHub; nothing is downloaded without a click
    "update_checked": 0,
}

CARD_PRESETS = {  # name -> (x, y) of the card's top-left
    "Above the item panel (default)": (677 / 1920, 32 / 1080),
    "Right of the item panel": (1200 / 1920, 262 / 1080),
    "Right edge, middle": (1560 / 1920, 380 / 1080),
    "Left edge, below HUD": (40 / 1920, 300 / 1080),
    "Bottom centre": (800 / 1920, 860 / 1080),
}


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load():
    f = paths.settings_file()
    data = {}
    if f.exists():
        try:
            data = json.loads(f.read_text(encoding="utf8"))
        except Exception:
            log.exception("settings file unreadable; using defaults")
            f.replace(f.with_suffix(".broken.json"))
    if data.get("version", 1) < 2:  # 0.1 -> 0.2: new card contents, fast hide, automatic OCR model
        data.pop("show", None)
        data.pop("ocr_language", None)
        data.pop("ocr_engine", None)
        data.pop("boxes", None)  # re-measured in game for 0.2
        data.get("card", {}).pop("hide_delay", None)
        data["version"] = 2
    data.pop("select_name_spot", None)  # character selection is read from its icon now
    (data.get("show") or {}).pop("damage", None)  # no longer a setting: always icons and text
    card = data.get("card") or {}
    if abs(card.get("y", 0) - 63 / 1080) < 1e-4 and abs(card.get("x", 0) - 677 / 1920) < 1e-4:
        card["y"] = DEFAULTS["card"]["y"]  # still at the old default: now clear of the item names below it
    if "cx" in (data.get("timer") or {}):  # a test version's place
        data["timer"] = {"read_save": data["timer"].get("read_save", True)}
    return _merge(DEFAULTS, data)


def save(s):
    f = paths.settings_file()
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf8")
    tmp.replace(f)


def boxes_for(s, aspect):
    return s.get("boxes_by_aspect", {}).get(aspect) or s["boxes"]


def reset_layout(s):
    s["boxes"] = copy.deepcopy(DEFAULT_BOXES)
    s["boxes_by_aspect"] = {}
    for k in ("card", "boss_card", "bar_line"):
        s[k] = copy.deepcopy(DEFAULTS[k])
    s["timer"].update({k: DEFAULTS["timer"][k] for k in ("right", "bottom", "scale")})


def apply_theme(s, name):
    s["theme"] = name
    s["style"] = copy.deepcopy(THEMES[name])

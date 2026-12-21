"""Mock of the equipment-menu detail panel, laid out like a 1920x1080 screenshot
(scaled to the window). Opens/closes the panel and logs what it showed.
    python tests/fake_menu.py [seconds] [lang]      e.g.  python tests/fake_menu.py 30 zh-TW
"""
import ctypes
import json
import random
import sys
import time
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H = 1600, 900
S = W / 1920
import os
# (weapon, skill or spells): spells are (MagicName) rows; catalysts show two
PAIRS = [("Spear", ["Charge Forth"]), ("Glintstone Staff", ["*Glintstone Pebble", "*Glintstone Arc"]),
         ("Blade of Calling", ["Blade of Gold"]), ("Halberd", ["Impaling Thrust"]),
         ("Devourer's Scepter", ["Devourer of Worlds"]), ("Undertaker's Hammer", ["Prayerful Strike"])]
TEXT = Path(os.environ.get("NRO_TEXT") or ROOT / "cache" / "text")
LOG = Path(__file__).resolve().parent / "fake_menu.log"


def localise(lang):
    t = json.loads((TEXT / f"{lang}.json").read_text(encoding="utf8"))
    en = json.loads((TEXT / "en.json").read_text(encoding="utf8"))
    def tr(fmg, name):
        for i, v in en[fmg].items():
            if v == name and i in t[fmg]:
                return t[fmg][i]
        return name
    return [(tr("WeaponName", w), [tr("MagicName", x[1:]) if x.startswith("*") else tr("ArtsName", x) for x in sk])
            for w, sk in PAIRS]


def stamp():
    t = time.time()
    return time.strftime("%H:%M:%S", time.localtime(t)) + f",{int(t % 1 * 1000):03d}"


def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 30
    lang = sys.argv[2] if len(sys.argv) > 2 else "en"
    items = localise(lang)
    labels = {"en": ("Greatsword", "Attack", "Status"), "zh-TW": ("大劍", "攻擊", "異常狀態")}.get(lang, ("", "", ""))
    font = "SimSun" if lang.startswith("zh") or lang == "ja" else "Georgia"
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    root = tk.Tk()
    root.title("NIGHTREIGN TEST WINDOW")
    root.geometry(f"{W}x{H}+{os.environ.get('FAKE_X', '40')}+{os.environ.get('FAKE_Y', '40')}")
    root.attributes("-topmost", True)
    cv = tk.Canvas(root, width=W, height=H, bg="#3a4630", highlightthickness=0)
    cv.pack()
    rnd = random.Random(2)
    for _ in range(2500):  # "game world": grass, wood, crates
        x, y = rnd.randrange(W), rnd.randrange(H)
        c = rnd.choice(["#4a5a3a", "#2e3a24", "#5c5040", "#6b6250", "#3d3328", "#7a7464"])
        cv.create_rectangle(x, y, x + rnd.randrange(4, 50), y + rnd.randrange(4, 30), fill=c, width=0)
    log = LOG.open("w", encoding="utf8")
    start = time.time()
    fg = "#ece4d0"

    def show(i=0):
        if time.time() - start > secs:
            root.destroy()
            return
        cv.delete("menu")
        w, sk = items[i % len(items)]
        # semi-dark purple panel with texture showing through
        cv.create_rectangle(600 * S, 262 * S, 1180 * S, 400 * S, fill="#2a2032", stipple="gray75", width=0, tags="menu")
        cv.create_rectangle(630 * S, 418 * S, 1180 * S, 540 * S, fill="#241c2c", stipple="gray75", width=0, tags="menu")
        cv.create_text(608 * S, 240 * S, text=labels[0], anchor="w", fill=fg, font=(font, int(20 * S)), tags="menu")
        cv.create_text(733 * S, 316 * S, text=w, anchor="w", fill=fg, font=(font, int(22 * S)), tags="menu")
        cv.create_text(733 * S, 350 * S, text=labels[1], anchor="w", fill=fg, font=(font, int(20 * S)), tags="menu")
        cv.create_text(955 * S, 353 * S, text="201", anchor="w", fill=fg, font=(font, int(20 * S)), tags="menu")
        cv.create_text(733 * S, 383 * S, text=labels[2], anchor="w", fill=fg, font=(font, int(20 * S)), tags="menu")
        for j, name in enumerate(sk):
            y = 446 + j * 56
            cv.create_rectangle(632 * S, (y - 21) * S, 675 * S, (y + 24) * S, fill="#8a5cc8", width=0, tags="menu")
            cv.create_text(686 * S, y * S, text=name, anchor="w", fill=fg, font=(font, int(22 * S)), tags="menu")
        log.write(f"{stamp()} OPEN {w} | {' / '.join(sk)}\n")
        log.flush()

        def close():
            cv.delete("menu")
            root.update_idletasks()
            log.write(f"{stamp()} CLOSE\n")
            log.flush()
            root.after(2000, lambda: show(i + 1))
        root.after(3000, close)

    if os.environ.get("FAKE_ANIM"):  # game world moving behind the menu
        def anim():
            cv.delete("anim")
            for _ in range(120):
                x, y = rnd.randrange(W), rnd.randrange(H)
                cv.create_rectangle(x, y, x + 40, y + 25, fill=rnd.choice(["#4a5a3a", "#7a7464", "#2e3a24"]),
                                    width=0, tags="anim")
            cv.tag_lower("anim", "menu") if cv.find_withtag("menu") else None
            root.after(100, anim)
        anim()
    root.after(1500, show)
    root.mainloop()
    log.close()


if __name__ == "__main__":
    main()

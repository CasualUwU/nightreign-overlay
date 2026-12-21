"""Cards: what they say (CardModel, built from the game's own numbers) and how
they are drawn (CardRenderer).

A card is a list of rows; most rows are "label  item item item", where an item is
an optional damage-type icon plus a short coloured text. The same renderer draws
the overlay, the Appearance preview and the Layout editor, so settings show
exactly what the game will.
"""
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, QSizeF
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap

from . import i18n, paths, stats

STATUSES = ("poison", "rot", "bleed", "frost", "sleep", "madness", "death")


class IconCache:
    """Damage-type and status icons read from the player's game, loaded on first use."""

    def __init__(self):
        self.icons = {}

    def get(self):
        if not self.icons:
            d = paths.text_dir() / "icons"
            for e in i18n.ELEMENTS:
                pm = QPixmap(str(d / f"{e}.png"))
                if not pm.isNull():
                    self.icons[e] = pm
            for k in STATUSES:
                pm = QPixmap(str(d / "status" / f"{k}.png"))
                if not pm.isNull():
                    self.icons[k] = pm
        return self.icons

    def clear(self):
        self.icons.clear()


_icons = IconCache()


def damage_icons():
    """Damage-type and status icons (empty if not read from the game yet)."""
    return _icons.get()


def reload_icons():
    _icons.clear()


@dataclass
class CardModel:
    """rows: ("title", text) | ("sub", text) | ("bar", [(element, pct)])
             | ("line", label, [(icon key or None, text, colour key)])"""
    rows: list = field(default_factory=list)
    kind: str = "weapon"
    lang: str = "en"
    key: str = ""  # identifies what is shown (for logging / change detection)


def _split(values):
    tot = sum(values)
    if tot <= 0:
        return []
    out = [(i18n.ELEMENTS[i], round(100 * v / tot)) for i, v in enumerate(values) if v > 0]
    diff = 100 - sum(p for _, p in out)  # rounding: make it add up to 100
    if out and diff:
        j = max(range(len(out)), key=lambda k: out[k][1])
        out[j] = (out[j][0], out[j][1] + diff)
    return out


def _el_items(split, L):
    return [(e, f"{p}%", e) for e, p in split]


def _status_items(st, L, plus=""):
    return [(k, f"{plus}{v}", "status") for k, v in st.items() if v]


def _skill_items(w, sk, L):
    """A skill's hit: damage split, strongest hit as a multiple of the weapon's attack, status."""
    items = []
    if sk["mv"] or sum(sk["flat"]):
        items = _attack_items(w, sk["mv"], sk["flat"], L)
        if sk["mv"]:
            items.append((None, f"×{sk['mv'] / 100:.2f}", "muted"))
    return items + _status_items(sk.get("status") or {}, L)


def _buff_items(buff, L, w=None):
    """What a weapon buff adds; with the weapon, also its damage split once buffed."""
    items = []
    if w is not None and any(buff["flat"]):
        items += _el_items(_split([w["attack"][i] + buff["flat"][i] for i in range(5)]), L)
    items += [(i18n.ELEMENTS[i], f"+{v}", i18n.ELEMENTS[i]) for i, v in enumerate(buff["flat"]) if v]
    return items + _status_items(buff["status"], L, "+")


def _fp(x):
    return [(None, f"FP {x['fp']}", "muted")] if x.get("fp", 0) > 0 else []


def _attack_items(w, mv, flat, L):
    """Split of a skill/spell hit: the weapon part (its own split x motion value) plus flat damage."""
    vals = [w["attack"][i] * mv / 100 + flat[i] for i in range(5)]
    return _el_items(_split(vals), L)


def build_model(weapon, gd, lang, show, spells=None, skill_id=None):
    """Weapon card in display language `lang`. `skill_id` overrides the weapon's own
    skill (weapons with a random skill); `spells` are spell ids read on screen."""
    L = i18n.labels(lang)
    m = CardModel(lang=lang, key=f"{weapon['name']} skill={skill_id} spells={spells}")
    if show.get("title", False):
        m.rows.append(("title", gd.weapon_name(weapon, lang)))
    w = weapon
    if show.get("scaling", True):
        items = []
        mode = show.get("scaling_mode", "letter")  # "letter" | "value" | "both"
        for i, v in enumerate(w["scaling"]):
            letter = stats.letter(v, gd.letters)
            if letter == "-":
                continue
            items.append((None, L["stats"][i], "muted"))
            if mode == "value":
                items.append((None, str(v), "grade:" + letter))
            elif mode == "both":
                items.append((None, f"{letter} {v}", "grade:" + letter))
            else:
                items.append((None, letter, "grade:" + letter))
        m.rows.append(("line", L["scaling"], items or [(None, L["no_scaling"], "muted")]))
    split = _split(w["attack"])
    if split and show.get("bar", True):
        m.rows.append(("bar", split))
    if split and show.get("split_text", True):
        m.rows.append(("line", L["attack"], _el_items(split, L)))
    if show.get("status", True) and w.get("status"):
        m.rows.append(("line", L["status_row"], _status_items(w["status"], L)))
    extra = []
    if show.get("types", True) and w["dmg_types"]:
        mv = w.get("moves") or {}
        seq = lambda k: "\u2192".join(L["phys"][t] for t in mv[k])  # hits of a combo in order: 突刺→標準
        if mv and mv["light"] != mv["heavy"]:  # one-handed; e.g. great spears: pierce light, standard heavy
            for k in ("light", "heavy"):
                extra += [(None, L[k], "muted"), (None, seq(k), "text")]
        elif mv:
            extra.append((None, seq("light"), "text"))
        else:  # bows, staffs, seals: no moveset in the game data
            extra.append((None, " / ".join(L["phys"][t] for t in w["dmg_types"]), "text"))
    if show.get("crit", True):
        extra += [(None, L["crit"], "muted"), (None, str(w["crit"]), "text")]
    if extra:
        m.rows.append(("line", L["type"] if w["dmg_types"] and show.get("types", True) else "", extra))
    if show.get("skill", True):
        spell_ids = spells or w.get("spells") or []
        if spell_ids and w.get("catalyst"):
            for sid in spell_ids[:2]:
                sp = gd.spells.get(str(sid))
                if not sp:
                    continue
                label = gd.spell_name(sid, lang) if show.get("skill_names", False) else L[sp["kind"]]
                items = _el_items(_split(sp["flat"]), L) + _status_items(sp.get("status") or {}, L)
                if sp.get("buff"):  # buffs the weapon in the other hand: show only what it adds
                    items += _buff_items(sp["buff"], L)
                items = (items or [(None, L["buff"], "muted")]) + _fp(sp)
                m.rows.append(("line", label, items))
        else:
            sid = skill_id or (None if w.get("random_skill") else w.get("skill"))
            sk = gd.skills.get(str(sid)) if sid else None
            if sk:
                label = gd.skill_name(sid, lang) if show.get("skill_names", False) else L["skill"]
                items = _skill_items(w, sk, L)
                if sk.get("buff") and not items:
                    items, buffed = _buff_items(sk["buff"], L, w), None
                else:
                    buffed = sk.get("buff")
                m.rows.append(("line", label, (items or [(None, L["buff"], "muted")]) + _fp(sk)))
                if buffed:
                    m.rows.append(("line", L["buffed"], _buff_items(buffed, L, w)))
    if show.get("guard", True) and (w["type"] not in (stats.STAFF, stats.SEAL) or show.get("guard_all", False)):
        items = [(i18n.ELEMENTS[i], str(v), i18n.ELEMENTS[i]) for i, v in enumerate(w["guard"])]
        items += [(None, L["boost"], "muted"), (None, str(w["guard_boost"]), "text")]
        m.rows.append(("line", L["guard"], items))
    return m


_NEG_ICON = {"magic": "magic", "fire": "fire", "lightning": "lightning", "holy": "holy"}


def _tone(v):
    return "weak" if v < 0 else "resist" if v >= 40 else "text"


def stats_items(neg, res, L):
    """One line: physical types (short text), elements and statuses (game icons)."""
    items = [(None, f"{L['phys_short'][k]} {neg[k]}", _tone(neg[k])) for k in ("standard", "slash", "strike", "pierce")]
    items += [(e, str(neg[k]), _tone(neg[k])) for k, e in _NEG_ICON.items()]
    for k in STATUSES:
        if k not in res:
            continue
        v = res[k]
        items.append((k, L["immune"] if v >= 999 else str(v), "resist" if v >= 999 else "weak" if v <= 154 else "text"))
    return items


def _short(name):
    for q in ("」", "』"):  # 「epithet」name
        name = name.split(q)[-1] or name
    for sep in (",", "，", "、", " - "):
        name = name.split(sep)[0]
    return name.strip()


def build_boss_model(boss, gd, lang, show=None):
    """Nightlord card: one line per part / phase; Everdark only where it differs."""
    L = i18n.labels(lang)
    m = CardModel(kind="boss", lang=lang, key=f"boss {boss['name']}")
    normal = boss["normal"]
    many = len(normal) > 1

    def label(p, ever=False):
        bits = [L["everdark"]] if ever else []
        if p["tag"]:
            bits.append(L.get(p["tag"], p["tag"]))
        elif many or ever and len(boss.get("everdark") or []) > 1:
            bits.append(_short(gd.npc_name(p["name"], lang)))
        return " ".join(bits)

    for p in normal:
        m.rows.append(("line", label(p), stats_items(p["neg"], p["res"], L)))
    for p in boss.get("everdark") or []:
        if any(q["neg"] == p["neg"] and q["res"] == p["res"] for q in normal):
            continue  # same as the normal fight: not shown
        m.rows.append(("line", label(p, True), stats_items(p["neg"], p["res"], L)))
    return m


def build_bar_model(st, lang, key=""):
    """The line under a boss health bar: no title, no labels."""
    L = i18n.labels(lang)
    return CardModel(kind="bar", lang=lang, key=f"bar {key}", rows=[("line", "", stats_items(st["neg"], st["res"], L))])


def sample_model(gd, lang, show, which=0):
    """A real weapon for previews (localised from the game's names)."""
    picks = ["Blade of Calling", "Alabaster Lord's Sword", "Glintstone Staff", "Moonveil"]
    want = picks[which % len(picks)]
    if not gd.weapons:
        return CardModel(rows=[("sub", i18n.labels(lang)["no_stats"])])
    w = next((x for x in gd.weapons if x["name"] == want), gd.weapons[0])
    return build_model(w, gd, lang, show)


def sample_boss(gd, lang):
    b = gd.boss(131062) or (gd.bosses[0] if gd.bosses else None)
    if b is None:
        return CardModel(rows=[("sub", i18n.labels(lang)["no_stats"])])
    return build_boss_model(b, gd, lang)


class CardRenderer:
    """Lays out and paints a card. `scale` is in device-independent pixels per
    reference pixel (1.0 = designed for a 1080p game)."""

    def __init__(self, style, show, scale=1.0):
        self.st, self.show, self.scale = style, show, scale
        mode = show.get("damage", "both")  # "text" | "icons" | "both"
        self.icons = damage_icons() if mode in ("icons", "both") else {}
        self.mode = mode if self.icons else "text"
        self.L = None
        self.pad = style.get("padding", 10.0) * scale
        self.gap = 4.0 * scale
        self.item_gap = 8.0 * scale
        self.lang = None
        self._fonts(None)

    def _fonts(self, lang):
        """Chinese, Japanese and Korean blur at the Latin size, so they get a size up and
        semi-bold, in that script's own Windows font."""
        style, scale = self.st, self.scale
        cjk = lang in i18n.CJK_FONTS
        px = style.get("font_size", 10.0) * 1.333 * scale * (1.17 if cjk else 1.0)
        self.f_title = i18n.font(style.get("title_font", "Georgia"), lang=lang)
        self.f_title.setPixelSize(max(6, round(px * 1.25)))
        self.f_title.setBold(True)
        self.f_body = i18n.font(style.get("font", "Segoe UI"), lang=lang)
        self.f_body.setPixelSize(max(5, round(px)))
        if cjk:
            self.f_body.setWeight(QFont.DemiBold)
        self.f_bold = QFont(self.f_body)
        self.f_bold.setBold(True)
        self.f_small = QFont(self.f_body)
        self.f_small.setPixelSize(max(5, round(px * 0.88)))
        self.m_title, self.m_body = QFontMetricsF(self.f_title), QFontMetricsF(self.f_body)
        self.m_bold, self.m_small = QFontMetricsF(self.f_bold), QFontMetricsF(self.f_small)

    def set_language(self, lang):
        if lang != self.lang:
            self._fonts(lang)
        self.lang = lang

    # --- layout
    def _icon_px(self):
        return round(self.m_body.height() * 1.15)

    def _icon_w(self, icon):
        pm = self.icons[icon]
        return round(self._icon_px() * min(1.4, pm.width() / max(1, pm.height())))

    def _item_text(self, icon, text):
        if icon and icon in self.icons and self.mode == "both" and text.endswith("%"):
            return text
        if icon and (icon not in self.icons or self.mode == "text"):
            L = i18n.labels(self.lang or "en")
            lab = L["elements"][i18n.ELEMENTS.index(icon)] if icon in i18n.ELEMENTS else L["status"].get(icon, icon)
            return f"{lab} {text}"
        return text

    def _item_w(self, icon, text, colour):
        f = self.m_bold if colour.startswith("grade:") else self.m_body
        w = f.horizontalAdvance(self._item_text(icon, text))
        if icon and icon in self.icons and self.mode != "text":
            w += self._icon_w(icon) + 3 * self.scale
        return w

    def _label_w(self, rows):
        ws = [self.m_small.horizontalAdvance(r[1]) for r in rows if r[0] == "line" and r[1]]
        return (max(ws) + 10 * self.scale) if ws else 0

    def _row_size(self, row, label_w):
        kind = row[0]
        if kind == "title":
            return self.m_title.horizontalAdvance(row[1]), self.m_title.height()
        if kind == "sub":
            return self.m_small.horizontalAdvance(row[1]), self.m_small.height()
        if kind == "bar":
            return 140 * self.scale, max(4.0, 5.0 * self.scale)
        items = row[2]
        w = label_w + sum(self._item_w(*it) for it in items)
        w += sum(self._gap_after(items, i) for i in range(len(items) - 1))
        h = max(self.m_body.height(), self._icon_px() if any(i[0] in self.icons for i in items) and
                self.mode != "text" else 0)
        return w, h

    @staticmethod
    def _gap_kind(items, i):
        # "Str" then "B": a small gap; between pairs a wider one
        return items[i][2] == "muted" and items[i + 1][2] != "muted"

    def _gap_after(self, items, i):
        return 4 * self.scale if self._gap_kind(items, i) else self.item_gap

    def size(self, m):
        self.set_language(m.lang)
        lw = self._label_w(m.rows)
        sizes = [self._row_size(r, lw) for r in m.rows] or [(0, 0)]
        w = max(s[0] for s in sizes) + 2 * self.pad
        h = sum(s[1] for s in sizes) + self.gap * (len(sizes) - 1) + 2 * self.pad
        return QSizeF(max(w, 120 * self.scale), h)

    # --- painting
    def _colour(self, key):
        st = self.st
        if key.startswith("grade:"):
            return st.get("letter_colors", {}).get(key[6:], st.get("text_color"))
        if key in i18n.ELEMENTS:
            return st.get("element_colors", {}).get(key, st.get("text_color"))
        return {"muted": st.get("muted_color"), "weak": st.get("weak_color", "#7ddc6a"),
                "resist": st.get("resist_color", "#e0705a"),
                "status": st.get("status_color", "#d8a0e8")}.get(key, st.get("text_color"))

    def _text(self, p, x, y, font, color, text):
        p.setFont(font)
        if self.st.get("text_shadow"):
            p.setPen(QColor(0, 0, 0, 200))
            p.drawText(QPointF(x + max(1.0, self.scale), y + max(1.0, self.scale)), text)
        p.setPen(QColor(color))
        p.drawText(QPointF(x, y), text)

    def paint(self, p: QPainter, m, origin=QPointF(0, 0), size=None):
        st = self.st
        natural = self.size(m)  # also sets self.lang
        size = size or natural
        rect = QRectF(origin, size)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        bg = QColor(st.get("bg_color", "#16130f"))
        bg.setAlphaF(max(0.0, min(1.0, st.get("bg_opacity", 0.86))))
        bw = st.get("border_width", 1.0) * self.scale
        r = st.get("radius", 8.0) * self.scale
        path = QPainterPath()
        inset = bw / 2
        path.addRoundedRect(rect.adjusted(inset, inset, -inset, -inset), r, r)
        if bg.alpha() > 0:
            p.fillPath(path, bg)
        if bw > 0:
            p.setPen(QPen(QColor(st.get("border_color", "#6b5a3a")), bw))
            p.drawPath(path)
        x0 = origin.x() + self.pad
        y = origin.y() + self.pad
        inner_w = size.width() - 2 * self.pad
        lw = self._label_w(m.rows)
        for row in m.rows:
            kind = row[0]
            _, h = self._row_size(row, lw)
            if kind == "title":
                self._text(p, x0, y + self.m_title.ascent(), self.f_title, st.get("title_color"), row[1])
            elif kind == "sub":
                self._text(p, x0, y + self.m_small.ascent(), self.f_small, st.get("skill_color"), row[1])
            elif kind == "bar":
                x = x0
                bar = QPainterPath()
                bar.addRoundedRect(QRectF(x0, y, inner_w, h), h / 2, h / 2)
                p.save()
                p.setClipPath(bar)
                for e, pct in row[1]:
                    seg = inner_w * pct / 100
                    p.fillRect(QRectF(x, y, seg + 0.5, h), QColor(self._colour(e)))
                    x += seg
                p.restore()
            else:
                label, items = row[1], row[2]
                base = y + (h - self.m_body.height()) / 2 + self.m_body.ascent()
                if label:
                    sb = y + (h - self.m_small.height()) / 2 + self.m_small.ascent()
                    self._text(p, x0, sb, self.f_small, st.get("muted_color"), label)
                x = x0 + lw
                for i, (icon, text, colour) in enumerate(items):
                    if icon and icon in self.icons and self.mode != "text":
                        ip, iw = self._icon_px(), self._icon_w(icon)
                        p.drawPixmap(QRectF(x, y + (h - ip) / 2, iw, ip), self.icons[icon],
                                     QRectF(self.icons[icon].rect()))
                        x += iw + 3 * self.scale
                    t = self._item_text(icon, text)
                    font = self.f_bold if colour.startswith("grade:") else self.f_body
                    self._text(p, x, base, font, self._colour(colour), t)
                    x += (self.m_bold if font is self.f_bold else self.m_body).horizontalAdvance(t)
                    if i < len(items) - 1:
                        x += self._gap_after(items, i)
            y += h + self.gap
        return size

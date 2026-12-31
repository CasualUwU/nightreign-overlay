"""Weapon database + names from the game, and fuzzy matching of OCR text to names."""
import difflib
import functools
import json
import re
import unicodedata

from . import gamefiles, i18n, paths

_UNSPACED = r"぀-ヿ㐀-鿿豈-﫿฀-๿"
_UNSPACED_GAP = re.compile(rf"(?<=[{_UNSPACED}]) | (?=[{_UNSPACED}])")


# characters the reader often returns in their simplified form in traditional Chinese text
_VARIANTS = str.maketrans("击砾癫军虫唤", "擊礫癲軍蟲喚")


def key(s):
    """Language-neutral match key: NFKC, case-folded, letters/digits/marks of any
    script, single spaces; spaces next to CJK/Thai characters dropped (OCR adds them)."""
    s = unicodedata.normalize("NFKC", s or "").casefold().translate(_VARIANTS)
    s = "".join(c if unicodedata.category(c)[0] in "LNM" else ("" if unicodedata.category(c)[0] == "C" else " ")
                for c in s)
    return _UNSPACED_GAP.sub("", " ".join(s.split()))


def close_unique(q, names, cutoff):
    """Best fuzzy match, only if clearly better than the runner-up."""
    sm = difflib.SequenceMatcher(None)
    sm.set_seq2(q)
    scored = []
    for n in names:
        if abs(len(n) - len(q)) > max(2, len(q) // 2):
            continue
        sm.set_seq1(n)
        if sm.real_quick_ratio() >= cutoff and sm.quick_ratio() >= cutoff:
            r = sm.ratio()
            if r >= cutoff:
                scored.append((r, n))
    scored.sort(reverse=True)
    if scored and (len(scored) == 1 or scored[0][0] > scored[1][0]):
        return scored[0][1], scored[0][0]
    return None


class GameData:
    """Names and stats read from the player's own game files (nro.gamefiles / nro.stats)."""

    SKIP = {"Unarmed", "Test", ""}

    def __init__(self):
        self.version = 0  # bumped when names/stats are re-read from the game
        self._texts = {}
        self._load_stats()

    def _load_stats(self):
        from . import stats
        st = stats.load() or {}
        self.stats = st
        self.letters = st.get("letters") or stats.LETTERS_FALLBACK
        self.skills = st.get("skills", {})
        self.spells = st.get("spells", {})
        self.bosses = st.get("bosses", [])
        self.npcs = st.get("npcs", {})
        # the Nightlord fights' own NpcParam rows (stats.BOSSES): their names don't follow
        # the 9CCCCxxx = character CCCC rule (Libra's name is 7550, its body 7560, and
        # 7610 / 7620 are other Nightlords' bodies)
        self._npc_named = {}
        for b in self.bosses:
            for p in b.get("normal", []) + b.get("everdark", []):
                if p.get("name"):
                    self._npc_named.setdefault(str(p["name"]), {"neg": p["neg"], "res": p["res"]})
        self._npc_alias = None
        en = self.text("en").get("WeaponName", {})
        self.by_text_id = {}
        for tid, w in st.get("weapons", {}).items():
            name = en.get(tid, "")
            if name not in self.SKIP:
                self.by_text_id[tid] = dict(w, text_id=tid, name=name)
        self.weapons = list(self.by_text_id.values())
        self.items = {i: dict(v, text_id=i, name=n) for i, v in st.get("items", {}).items()
                      if (n := self.text("en").get("GoodsName", {}).get(i))}

    def available_languages(self):
        return ["en"] + sorted(p.stem for p in paths.text_dir().glob("*.json")
                               if p.stem in i18n.LANGUAGES and p.stem != "en")

    def text(self, lang):
        if lang not in self._texts:
            f = paths.text_dir() / f"{lang}.json"
            try:
                self._texts[lang] = json.loads(f.read_text(encoding="utf8"))
            except (OSError, ValueError):
                self._texts[lang] = {}
        return self._texts[lang]

    def reload_texts(self):
        self._texts.clear()
        self._load_stats()
        self.version += 1

    def has_names(self, lang="en"):
        return bool(self.text(lang).get("WeaponName")) and bool(self.weapons)

    def _name(self, fmg, i, lang):
        for l in (lang, "en"):
            t = self.text(l).get(fmg, {}).get(str(i))
            if t:
                return t
        return ""

    def weapon_name(self, w, lang):
        return self._name("WeaponName", w["text_id"], lang) or w["name"]

    def item_name(self, item, lang):
        return self._name("GoodsName", item["text_id"], lang) or item["name"]

    def skill_name(self, skill_id, lang):
        return self._name("ArtsName", skill_id, lang)

    def spell_name(self, spell_id, lang):
        return self._name("MagicName", spell_id, lang)

    def npc_name(self, i, lang):
        return self._name("NpcName", i, lang)

    def nightlord_name(self, i, lang):
        return self._name("NightlordName", i, lang)

    def storm_text(self, i, lang):
        """The game's message when the first (0) / second (1) circle starts to close."""
        return self._name("StormText", gamefiles.STORM_IDS[i], lang)

    def npc_stats(self, name_id):
        """Negation / resistances for a boss health bar name: a Nightlord's own rows, else
        NpcName 9CCCCxxx -> character CCCC, else a boss whose name is part of this one
        ("Night-Swallowed Golden Hippopotamus" -> "Golden Hippopotamus")."""
        k = str(int(name_id))
        hit = self._npc_named.get(k)
        if 907500000 <= int(name_id) < 907700000:  # Nightlord ids: own rows, else their Nightlord's
            hit = hit or self._npc_named.get(str(int(name_id) // 10000 * 10000))
        elif hit is None and len(k) == 9:  # 6-digit ids (invading shadows, merchants) have no character
            hit = self.npcs.get(str((int(name_id) // 1000) % 10000))
        if hit is None:
            if self._npc_alias is None:
                self._npc_alias = self._build_npc_alias()
            hit = self._npc_alias.get(k)
        return hit

    def _build_npc_alias(self):
        en = self.text("en").get("NpcName", {})
        def own(i):
            if i in self._npc_named:
                return self._npc_named[i]
            if 907500000 <= int(i) < 907700000 or len(i) != 9:
                return None
            return self.npcs.get(str((int(i) // 1000) % 10000))
        known = sorted(((n.lower(), own(i)) for i, n in en.items() if len(n) >= 5 and own(i)), key=lambda x: -len(x[0]))
        def words(n):
            return {w for w in re.findall(r"[a-z]{4,}", n.lower())}
        named = {(int(j) // 1000) % 10000 for j in en if len(j) == 9}
        out = {}
        for i, n in en.items():
            if own(i) or not n or len(i) != 9 or 909800000 <= int(i) < 909900000:
                continue  # no guesses for the invading shadows or the group fights (several foes)
            low = " " + n.lower() + " "
            hit = next((s for kn, s in known if kn != n.lower() and " " + kn + " " in low), None)
            if hit is None and len(i) == 9:
                # a variant of a character (CCCC -> CCC0) that shares a word with its other names:
                # "Frost Crayfish" -> "Giant Crayfish", "Godskin Duo" -> "Godskin Noble"
                base = (int(i) // 1000) % 10000 // 10 * 10
                st = self.npcs.get(str(base))
                if st and any(words(n) & words(m) for j, m in en.items()
                              if len(j) == 9 and (int(j) // 1000) % 10000 == base):
                    hit = st
            if hit is None:
                # the same kind of foe ("Cracked Golem" -> "Guardian Golem"), when all agree
                last = re.sub(r"s$", "", n.lower().split()[-1])
                same = [s for kn, s in known if len(last) >= 4 and re.sub(r"s$", "", kn.split()[-1]) == last]
                if same and all(s == same[0] for s in same):
                    hit = same[0]
            if hit is None:
                # a character with no rows of its own next to one with rows but no name: its body
                # ("Royal Carian Knight" is 3253, its rows are 3252)
                c = (int(i) // 1000) % 10000
                spare = [b for b in range(c // 10 * 10, c // 10 * 10 + 10)
                         if b != c and str(b) in self.npcs and b not in named]
                if str(c) not in self.npcs and len(spare) == 1:
                    hit = self.npcs[str(spare[0])]
            if hit:
                out[i] = hit
        return out

    def boss(self, name_id):
        return next((b for b in self.bosses if b["name"] == name_id), None)


_SCRIPTS = ("CJK", "HIRAGANA", "KATAKANA", "HANGUL", "THAI", "ARABIC", "CYRILLIC", "GREEK")


def script(k):
    """Writing system of a key, used to compare OCR text only with names in the same script."""
    for c in k:
        if c.isalpha():
            w = unicodedata.name(c, "LATIN").split()[0]
            if w in ("HIRAGANA", "KATAKANA", "CJK"):
                return "CJK"
            return w if w in _SCRIPTS else "LATIN"
    return "LATIN"


UNSPACED_SCRIPTS = {"CJK", "THAI"}


def _bucket(keys):
    out = {}
    for k in keys:
        out.setdefault(script(k), []).append(k)
    return out


class WeaponMatcher:
    """Decides whether one OCR'd line names a weapon or an item (and which), in any game language."""

    def __init__(self, gd, min_score=0.85):
        self.gd, self.min_score = gd, min_score
        langs = gd.available_languages()
        keys = {}
        for l in langs:
            for tid, t in gd.text(l).get("WeaponName", {}).items():
                w = gd.by_text_id.get(tid)
                if w is not None:
                    keys.setdefault(key(t), w)
        for l in langs:  # after all the weapons: a name that is both stays the weapon
            for i, t in gd.text(l).get("GoodsName", {}).items():
                if i in gd.items:
                    keys.setdefault(key(t), gd.items[i])
        keys.pop("", None)
        self.keys = keys
        self.buckets = _bucket(keys)
        self.by_len = sorted(keys.items(), key=lambda kv: -len(kv[0]))
        # every other in-game name: text that is one of these is not a weapon
        other = set()
        for l in langs:
            for fmg, d in gd.text(l).items():
                if fmg != "WeaponName":
                    other.update(key(t) for t in d.values())
        self.other = other - set(keys)
        self.other_buckets = _bucket(self.other)

    def _closer_to_other(self, k, sc, score):
        sm = difflib.SequenceMatcher(None)
        sm.set_seq2(k)
        for n in self.other_buckets.get(sc, ()):
            if abs(len(n) - len(k)) <= 2:
                sm.set_seq1(n)
                if sm.real_quick_ratio() >= score and sm.quick_ratio() >= score and sm.ratio() >= score:
                    return True
        return False

    @functools.lru_cache(maxsize=4096)
    def find(self, text):
        """(weapon dict, score) or None."""
        k = key(text)
        if not k or k in self.other:
            return None
        if k in self.keys:  # exact, including one-character CJK names (矛, 戟)
            return self.keys[k], 1.0
        sc = script(k)
        if len(k) < 2 or (sc in UNSPACED_SCRIPTS and len(k) < 2):
            return None
        names = self.buckets.get(sc, [])
        hits = difflib.get_close_matches(k, names, n=1, cutoff=self.min_score)
        if hits:
            return self.keys[hits[0]], difflib.SequenceMatcher(None, k, hits[0]).ratio()
        if sc not in UNSPACED_SCRIPTS:
            # a name inside a longer line ("Picked up Uchigatana")
            for name, w in self.by_len:
                if 5 <= len(name) <= len(k) and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", k):
                    return w, 0.95
            words = k.split()
            if 2 <= len(words) <= 10:  # OCR typo inside a longer line
                for n in range(min(6, len(words)), 0, -1):
                    for i in range(len(words) - n + 1):
                        chunk = " ".join(words[i:i + n])
                        if len(chunk) >= 5:
                            h = difflib.get_close_matches(chunk, names, n=1, cutoff=self.min_score)
                            if h:
                                return self.keys[h[0]], difflib.SequenceMatcher(None, chunk, h[0]).ratio()
        else:
            # one misread character in a short name ("白玉劍" for "白王劍")
            hit = close_unique(k, names, 0.66)
            if hit and not self._closer_to_other(k, sc, hit[1]):
                return self.keys[hit[0]], hit[1]
        return None


class NameMatcher:
    """Matches OCR lines to names from some FMG tables. find() -> (fmg, id) or None."""

    FMGS = ("ArtsName", "MagicName")

    def __init__(self, gd, min_score=0.85, fmgs=None, langs=None):
        self.min_score = min_score
        self.names = {}  # key -> [(fmg, id), ...]  (a name can be both a skill and a spell)
        for l in langs or gd.available_languages():
            for fmg in fmgs or self.FMGS:
                for i, t in gd.text(l).get(fmg, {}).items():
                    k = key(t)
                    if k and t not in ("No Skill", "Test", "???"):
                        hits = self.names.setdefault(k, [])
                        if (fmg, int(i)) not in hits and not any(f == fmg for f, _ in hits):
                            hits.append((fmg, int(i)))
        self.buckets = _bucket(self.names)

    @functools.lru_cache(maxsize=2048)
    def find_all(self, text):
        """Every (fmg, id) the line names, e.g. a skill and a spell of the same name."""
        k = key(text)
        if not k:
            return ()
        if k in self.names:
            return tuple(self.names[k])
        if len(k) < 2:
            return ()
        names = self.buckets.get(script(k), [])
        hit = difflib.get_close_matches(k, names, n=1, cutoff=self.min_score)
        if not hit and len(k) <= 8:
            u = close_unique(k, names, 0.66)
            hit = [u[0]] if u else None
        return tuple(self.names[hit[0]]) if hit else ()

    def find(self, text):
        hits = self.find_all(text)
        return hits[0] if hits else None


class SkillMatcher(NameMatcher):
    FMGS = ("ArtsName", "MagicName")


class NightlordMatcher(NameMatcher):
    FMGS = ("NightlordName",)

    def __init__(self, gd, min_score=0.85, langs=None):
        super().__init__(gd, min_score, langs=langs)
        # expedition name (131050+) -> its Nightlord (131060+); Balancers/Dreglord are 131058/9 -> 131068/9
        self.boss_of = {b["expedition"]: b["name"] for b in gd.bosses}

    def find(self, text):
        hit = super().find(text)
        if not hit:
            return None
        i = hit[1]
        return self.boss_of.get(i, i)

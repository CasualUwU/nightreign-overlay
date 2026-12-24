"""Game languages and the few words the overlay card prints itself."""

# code: (native name, English name, Steam language id, game msg folder)
LANGUAGES = {
    "en": ("English", "English", "english", "engus"),
    "zh-TW": ("繁體中文", "Chinese (Traditional)", "tchinese", "zhotw"),
    "zh-CN": ("简体中文", "Chinese (Simplified)", "schinese", "zhocn"),
    "ja": ("日本語", "Japanese", "japanese", "jpnjp"),
    "ko": ("한국어", "Korean", "koreana", "korkr"),
    "fr": ("Français", "French", "french", "frafr"),
    "de": ("Deutsch", "German", "german", "deude"),
    "it": ("Italiano", "Italian", "italian", "itait"),
    "es": ("Español (España)", "Spanish (Spain)", "spanish", "spaes"),
    "es-419": ("Español (Latinoamérica)", "Spanish (Latin America)", "latam", "spaar"),
    "pt-BR": ("Português (Brasil)", "Portuguese (Brazil)", "brazilian", "porbr"),
    "pl": ("Polski", "Polish", "polish", "polpl"),
    "ru": ("Русский", "Russian", "russian", "rusru"),
    "th": ("ไทย", "Thai", "thai", "thath"),
    "ar": ("العربية", "Arabic", "arabic", "araae"),
}
STEAM_TO_CODE = {v[2]: k for k, v in LANGUAGES.items()}
UNSPACED = {"zh-TW", "zh-CN", "ja", "th"}

STATS = ["str", "dex", "mag", "fth", "arc"]
ELEMENTS = ["physical", "magic", "fire", "lightning", "holy"]

_LABELS = {
    "en": {"level": "Lv", "foe_neg": "Foe takes", "foe": "Foe", "charged": "Charged", "shield": "1st hit", "max_hp": "Max HP", "max_fp": "Max FP",
           "max_st": "Max stam.", "st_rec": "Stam. regen", "runes": "Runes", "drop": "Discovery", "guard_st": "Guard stam.",
           "stance": "Stance", "stats_all": "All stats", "fp_cost": "FP cost", "resists": "Resists", "buildup": "Build-up",
           "light": "Light", "heavy": "Heavy", "phys_short": {"standard": "Std", "slash": "Slsh", "strike": "Strk", "pierce": "Prc"},
           "buffed": "Buffed",
           "stats": ["Str", "Dex", "Int", "Fai", "Arc"],
           "elements": ["Phys", "Mag", "Fire", "Ltng", "Holy"],
           "phys": {"standard": "Standard", "slash": "Slash", "strike": "Strike", "pierce": "Pierce"},
           "status": {"poison": "Poison", "rot": "Rot", "bleed": "Bleed", "frost": "Frost", "sleep": "Sleep",
                      "madness": "Madness", "death": "Death"},
           "scaling": "Scaling", "status_row": "Status", "attack": "Attack", "skill": "Skill", "sorcery": "Sorcery",
           "incantation": "Incant.", "guard": "Guard", "boost": "Boost", "crit": "Crit", "type": "Type",
           "no_scaling": "None", "buff": "No damage", "negation": "Negation", "resist": "Resist",
           "immune": "Immune", "everdark": "Everdark", "same": "same as normal", "phase1": "Phase 1",
           "phase2": "Phase 2", "no_stats": "Game data not read yet",
           "circle": "Circle", "circle_closing": "Closing"},
    "zh-TW": {"level": "Lv", "foe_neg": "敵方受傷", "foe": "敵方", "charged": "蓄力攻擊", "shield": "首擊減傷", "max_hp": "最大HP", "max_fp": "最大FP",
              "max_st": "最大精力", "st_rec": "精力恢復", "runes": "盧恩", "drop": "發現力", "guard_st": "防禦耗精力",
              "stance": "削韌", "stats_all": "全能力", "fp_cost": "FP消耗", "resists": "異常抗性", "buildup": "異常累積",
              "light": "輕攻擊", "heavy": "重攻擊", "phys_short": {"standard": "標準", "slash": "斬擊", "strike": "打擊", "pierce": "突刺"}, "buffed": "附加後",
              "stats": ["力氣", "靈巧", "智力", "信仰", "感應"],
              "elements": ["物理", "魔力", "火", "雷", "聖"],
              "phys": {"standard": "標準", "slash": "斬擊", "strike": "打擊", "pierce": "突刺"},
              "status": {"poison": "毒", "rot": "腐敗", "bleed": "出血", "frost": "凍傷", "sleep": "睡眠",
                         "madness": "發狂", "death": "咒死"},
              "scaling": "能力加成", "status_row": "異常狀態", "attack": "攻擊", "skill": "戰技", "sorcery": "魔法",
              "incantation": "禱告", "guard": "防禦", "boost": "防禦強度", "crit": "致命", "type": "類型",
              "no_scaling": "無", "buff": "無傷害", "negation": "減傷", "resist": "抗性",
              "immune": "免疫", "everdark": "永夜", "same": "與一般相同", "phase1": "第一階段",
              "phase2": "第二階段", "no_stats": "尚未讀取遊戲資料",
              "circle": "縮圈", "circle_closing": "縮圈中"},
    "zh-CN": {"level": "Lv", "foe_neg": "敌方受伤", "foe": "敌方", "charged": "蓄力攻击", "shield": "首击减伤", "max_hp": "最大HP", "max_fp": "最大FP",
              "max_st": "最大精力", "st_rec": "精力恢复", "runes": "卢恩", "drop": "发现力", "guard_st": "防御耗精力",
              "stance": "削韧", "stats_all": "全能力", "fp_cost": "FP消耗", "resists": "异常抗性", "buildup": "异常累积",
              "light": "轻攻击", "heavy": "重攻击", "phys_short": {"standard": "标准", "slash": "斩击", "strike": "打击", "pierce": "突刺"}, "buffed": "附加后",
              "stats": ["力气", "灵巧", "智力", "信仰", "感应"],
              "elements": ["物理", "魔力", "火", "雷", "圣"],
              "phys": {"standard": "标准", "slash": "斩击", "strike": "打击", "pierce": "突刺"},
              "status": {"poison": "毒", "rot": "腐败", "bleed": "出血", "frost": "冻伤", "sleep": "睡眠",
                         "madness": "发狂", "death": "咒死"},
              "scaling": "能力加成", "status_row": "异常状态", "attack": "攻击", "skill": "战技", "sorcery": "魔法",
              "incantation": "祷告", "guard": "防御", "boost": "防御强度", "crit": "致命", "type": "类型",
              "no_scaling": "无", "buff": "无伤害", "negation": "减伤", "resist": "抗性",
              "immune": "免疫", "everdark": "永夜", "same": "与普通相同", "phase1": "第一阶段",
              "phase2": "第二阶段", "no_stats": "尚未读取游戏数据",
              "circle": "缩圈", "circle_closing": "缩圈中"},
    "ja": {"level": "Lv", "foe_neg": "敵被ダメージ", "foe": "敵", "charged": "タメ攻撃", "shield": "初撃カット", "max_hp": "最大HP", "max_fp": "最大FP",
           "max_st": "最大スタミナ", "st_rec": "スタミナ回復", "runes": "ルーン", "drop": "発見力", "guard_st": "ガード消費",
           "stance": "体勢", "stats_all": "全能力", "fp_cost": "消費FP", "resists": "異常耐性", "buildup": "異常蓄積",
           "light": "弱攻撃", "heavy": "強攻撃", "phys_short": {"standard": "標準", "slash": "斬撃", "strike": "打撃", "pierce": "刺突"}, "buffed": "付与後",
           "stats": ["筋力", "技量", "知力", "信仰", "神秘"],
           "elements": ["物理", "魔力", "炎", "雷", "聖"],
           "phys": {"standard": "標準", "slash": "斬撃", "strike": "打撃", "pierce": "刺突"},
           "status": {"poison": "毒", "rot": "腐敗", "bleed": "出血", "frost": "冷気", "sleep": "睡眠",
                      "madness": "発狂", "death": "死"},
           "scaling": "能力補正", "status_row": "状態異常", "attack": "攻撃", "skill": "戦技", "sorcery": "魔術",
           "incantation": "祈祷", "guard": "ガード", "boost": "ガード強度", "crit": "致命", "type": "属性",
           "no_scaling": "なし", "buff": "ダメージなし", "negation": "カット率", "resist": "耐性",
           "immune": "無効", "everdark": "常夜", "same": "通常と同じ", "phase1": "第1形態",
           "phase2": "第2形態", "no_stats": "ゲームデータ未読込",
           "circle": "収縮", "circle_closing": "収縮中"},
}


def labels(lang):
    out = dict(_LABELS["en"])
    out.update(_LABELS.get(lang, {}))
    return out


def native(code):
    return LANGUAGES.get(code, (code,))[0]


# ---------------------------------------------------------------- display language
def windows_language():
    """Windows' display language as one of LANGUAGES, or None."""
    import ctypes
    try:
        buf = ctypes.create_unicode_buffer(85)
        k32 = ctypes.windll.kernel32
        lcid = k32.GetUserDefaultUILanguage()
        if not k32.LCIDToLocaleName(lcid, buf, 85, 0):
            return None
        tag = buf.value  # e.g. "zh-TW", "es-MX", "pt-BR", "fr-FR"
    except Exception:
        return None
    lang, _, region = tag.partition("-")
    if lang == "zh":
        return "zh-TW" if region in ("TW", "HK", "MO") or "Hant" in tag else "zh-CN"
    if lang == "es":
        return "es" if region in ("ES", "") else "es-419"
    if lang == "pt":
        return "pt-BR"
    return lang if lang in LANGUAGES else None


def resolve(setting):
    if setting and setting != "auto" and setting in LANGUAGES:
        return setting
    return windows_language() or "en"


# ---------------------------------------------------------------- app UI text
# English strings are the keys; resources/lang/<code>.json maps them to translations.
# Missing strings fall back to English, so partial translations are fine.
class Translator:
    """The app's own language: its UI strings and the CJK font that goes with it."""

    def __init__(self):
        self.code, self.strings = "en", {}

    def set(self, code):
        import json
        from . import paths
        self.code = code
        f = paths.RES / "lang" / f"{code}.json"
        try:
            self.strings = json.loads(f.read_text(encoding="utf8")) if code != "en" else {}
        except (OSError, ValueError):
            self.strings = {}

    def tr(self, text):
        return self.strings.get(text) or text


_translator = Translator()

# Windows' own UI fonts for these scripts: clear at small sizes. Without them Qt falls back to
# whatever font has the characters (often a thin or bitmap-like one).
CJK_FONTS = {"zh-TW": "Microsoft JhengHei UI", "zh-CN": "Microsoft YaHei UI", "ja": "Yu Gothic UI",
             "ko": "Malgun Gothic"}


def families(first, lang=None):
    """Font family list: the chosen font, then the UI font for the language's script (the
    app's language unless `lang` is given), then the others (names in other scripts still look right)."""
    out = [first]
    code = lang or _translator.code
    if code in CJK_FONTS:
        out.append(CJK_FONTS[code])
    out += [f for f in CJK_FONTS.values() if f not in out]
    return out


def font(first, app=None, lang=None):
    from PySide6.QtGui import QFont
    f = QFont(first)
    f.setFamilies(families(first, lang))
    return f


def set_ui_language(code):
    _translator.set(code)


def tr(text):
    return _translator.tr(text)


def ui_languages():
    from . import paths
    have = {p.stem for p in (paths.RES / "lang").glob("*.json")}
    return ["en"] + [c for c in LANGUAGES if c in have]

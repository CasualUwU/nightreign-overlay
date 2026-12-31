"""Weapon, skill, spell and Nightlord numbers read from the player's regulation.bin.

Everything shown on the cards comes from here, so it always matches the game
version the player has installed (no wiki data, nothing to go stale).
"""
import json
import logging

from . import effects, params, paths

log = logging.getLogger(__name__)
FORMAT = 10
ELEMENTS = ("physical", "magic", "fire", "lightning", "holy")
STATS = ("str", "dex", "int", "fai", "arc")
PHYS_TYPES = {0: "slash", 1: "strike", 2: "pierce", 3: "standard"}
# MenuValueTableParam 100-106 + menu text 11320-11326 ("-", S..E): value >= threshold
LETTERS_FALLBACK = [(73, "S"), (60, "A"), (45, "B"), (30, "C"), (15, "D"), (1, "E")]
STAFF, SEAL = 57, 61

# NpcParam rows of each Nightlord fight, picked from the game's boss rows
# (normal fight / Everdark Sovereign). Values are read live from the params.
# Each part: (NpcName text id or None, NpcParam row, label key)
BOSSES = [
    # expedition text, boss text, normal parts, everdark parts
    (131050, 131060, [(907500000, 75000020, "")], [(907500000, 75000210, "")]),
    (131051, 131061, [(907510000, 75100020, "")], [(907510000, 75110010, "")]),
    (131052, 131062, [(907520000, 75200020, ""), (907530000, 75300010, "")],
                     [(907520000, 75200120, ""), (907530000, 75300120, ""), (907520002, 75210010, "")]),
    (131053, 131063, [(907540000, 75400020, "")],
                     [(907540000, 75400100, "phase1"), (907540000, 75410000, "phase2")]),
    (131054, 131064, [(907550000, 75600020, "")], [(907550000, 75610010, "")]),
    (131055, 131065, [(907610000, 76000010, "")], [(907610000, 76001010, "")]),
    (131056, 131066, [(907620000, 49000010, "")], [(907620000, 49010010, "")]),
    (131057, 131067, [(907580000, 75800000, "phase1"), (907580001, 75802000, "phase2")], []),
    (131058, 131068, [(907640000, 76200010, "")],
                     [(907640000, 76200310, "phase1"), (907640000, 46410000, "phase2")]),
    (131059, 131069, [(907630000, 76100010, "phase1"), (907630001, 76109000, "phase2")], []),
]
_CUT = ("neutralDamageCutRate", "slashDamageCutRate", "blowDamageCutRate", "thrustDamageCutRate",
        "magicDamageCutRate", "fireDamageCutRate", "thunderDamageCutRate", "darkDamageCutRate")
NEG_KEYS = ("standard", "slash", "strike", "pierce", "magic", "fire", "lightning", "holy")
_RES = ("resist_poison", "resist_desease", "resist_blood", "resist_freeze", "resist_sleep", "resist_madness")
RES_KEYS = ("poison", "rot", "bleed", "frost", "sleep", "madness")


def stats_file():
    return paths.text_dir() / "stats.json"


_STATUS = (("poizonAttackPower", "poison"), ("diseaseAttackPower", "rot"), ("bloodAttackPower", "bleed"),
           ("freezeAttackPower", "frost"), ("sleepAttackPower", "sleep"), ("madnessAttackPower", "madness"),
           ("curseAttackPower", "death"))
# BehaviorParam_PC judge ids (AtkParam_Pc names: 000 "R1-1", 010 "R1-2"..., 100 "R2-1", 105 "Charged R2-1",
# 110 "R2-2", 200s two-handed R1, 300 "2H R2-1", 305 charged). Judges between the tens (005, 001...) are
# small extra hits of a swing, and charged heavies use the same type as uncharged ones, so neither is shown.
_GROUPS = {"light": range(0, 100, 10), "light2h": range(200, 300, 10), "heavy": (100, 110), "heavy2h": (300, 310)}
_BUFF_ATK = ("physicsAttackPower", "magicAttackPower", "fireAttackPower", "thunderAttackPower", "darkAttackPower")
_PARAMS = ["EquipParamWeapon", "SwordArtsParam", "AtkParam_Pc", "Magic", "Bullet", "NpcParam", "NightBossMenuParam",
           "MenuValueTableParam", "SpEffectParam", "ReinforceParamWeapon", "BehaviorParam_PC", "EquipParamGoods"]

_CORR = ("atkPhysCorrection", "atkMagCorrection", "atkFireCorrection", "atkThunCorrection", "atkDarkCorrection")
_FLAT = ("atkPhys", "atkMag", "atkFire", "atkThun", "atkDark")
# skills that do one thing or another depending on the button pressed next: AtkParam_Pc rows of each.
# Night-and-Flame Stance: the blade hits, and then a magic beam (light attack) or a sweep of flame
# (heavy attack). The beam is several hits and the tables don't say how often each one lands, so the
# card shows no multiplier.
SKILL_MOVES = {1019: {"light": ("R1", [300214906, 300214907, 300214908, 300214909]),
                      "heavy": ("R2", [300214925, 300214926])}}
# EquipParamGoods rows shown on item cards: pots, food, boluses, greases, throwables, stones, bells and
# other tools, aromatics, crystal tears
ITEMS = [(300, 699), (820, 999), (1100, 1290), (1400, 1759), (3000, 3699), (11000, 11099)]


class StatsBuilder:
    """Reads the game's params once and turns them into the stats the cards show."""

    def __init__(self, game_dir, oodle=None):
        self.P = params.load_params(game_dir, _PARAMS, oodle)
        self.sp = self.P.get("SpEffectParam")
        try:
            self.buffs = json.loads((paths.RES / "buff_effects.json").read_text(encoding="utf8"))
        except (OSError, ValueError):
            self.buffs = {}
        self.A = self.P["AtkParam_Pc"]
        self.effects = effects.EffectReader(self.P, self.bullet_atks)

    # ---- shared pieces
    def letters(self):
        mv = self.P.get("MenuValueTableParam")
        out = []
        if mv is not None:
            for r in range(100, 107):
                if r in mv:
                    v, t = mv.get(r, "value"), mv.get(r, "textId")
                    if 11321 <= t <= 11326 and v > 0:
                        out.append((v, "SABCDE"[t - 11321]))
        return sorted(out, reverse=True) or LETTERS_FALLBACK

    def weapon_effects(self, g):
        """The weapon's status effects as the game uses them: its upgrade row (ReinforceParamWeapon)
        moves each one up by spEffectId1-3 steps, e.g. Mohgwyn's Sacred Spear bleed 105110 (56) + 3 =
        105113 (77), the number the game's own status page shows."""
        R = self.P.get("ReinforceParamWeapon")
        ids = [g["spEffectBehaviorId0"], g["spEffectBehaviorId1"], g["spEffectBehaviorId2"]]
        rt = int(g.get("reinforceTypeId", -1))
        if R is None or rt not in R:
            return ids
        offs = R.row(rt, ["spEffectId1", "spEffectId2", "spEffectId3"])
        out = []
        for e, k in zip(ids, ("spEffectId1", "spEffectId2", "spEffectId3")):
            e2 = e + int(offs[k]) if e and e > 0 else e
            out.append(e2 if e2 and self.sp is not None and e2 in self.sp else e)
        return out

    def status(self, ids):
        """Highest build-up per status over some SpEffect ids."""
        out = {}
        for e in ids:
            if e is None or e <= 0 or self.sp is None or e not in self.sp:
                continue
            for f, k in _STATUS:
                v = self.sp.get(e, f)
                if v > out.get(k, 0):
                    out[k] = v
        return out

    def behaviors(self):
        """{variation: {judge: atkAttribute}} for the player's weapon attacks."""
        Bh, out = self.P.get("BehaviorParam_PC"), {}
        if Bh is None:
            return out
        for r in Bh.ids():
            g = Bh.row(r, ["variationId", "behaviorJudgeId", "refType", "refId"])
            if g["refType"] == 0 and g["refId"] in self.A:
                out.setdefault(g["variationId"], {})[g["behaviorJudgeId"]] = self.A.get(g["refId"], "atkAttribute")
        return out

    @staticmethod
    def move_types(g, beh):
        """Physical type of each move group, in the order the hits of a combo use them (253 = the weapon's
        first type, 252 = its second). Light attacks keep types used by at least a third of the combo;
        the two-handed groups are left out when they match the one-handed ones."""
        v = g["behaviorVariationId"]
        d = dict(beh.get(v // 100 * 100, {}))
        d.update(beh.get(v, {}))
        out = {}
        for name, judges in _GROUPS.items():
            got = []
            for j in judges:
                a = d.get(j)
                a = g["atkAttribute"] if a == 253 else g["atkAttribute2"] if a == 252 else a
                if a in PHYS_TYPES:
                    got.append(PHYS_TYPES[a])
            if name.startswith("light"):
                got = [t for t in got if got.count(t) * 3 >= len(got)]
            seq = []
            for t in got:
                if t not in seq:
                    seq.append(t)
            if seq:
                out[name] = seq
        if "light" not in out or "heavy" not in out:
            return {}
        for k in ("light", "heavy"):
            if out.get(k + "2h") == out[k]:
                out.pop(k + "2h")
        return out

    def atk_summary(self, rows):
        """What a set of AtkParam_Pc rows does: the strongest hit in % of each of the weapon's damage
        types ("corr" when they differ, "mv" the highest), flat damage per element and its physical type."""
        A = self.A
        corr, flat, ptype, effects = [0] * 5, [0] * 5, None, []
        for r in rows:
            if r not in A:
                continue
            effects += [A.get(r, f"spEffectId{i}") for i in range(5)]
            g = A.row(r, [*_CORR, *_FLAT, "atkAttribute"])
            corr = [max(c, g[k]) for c, k in zip(corr, _CORR)]
            vals = [g[k] for k in _FLAT]
            if sum(vals) > sum(flat):
                flat = vals
                ptype = PHYS_TYPES.get(g["atkAttribute"]) if vals[0] else ptype
        out = {"mv": max(corr), "flat": flat, "ptype": ptype, "status": self.status(effects)}
        if len(set(corr)) > 1:
            out["corr"] = corr  # scales with some of the weapon's damage types only
        return out

    def status_rate(self, rows):
        """% of the weapon's own status build-up a skill's hits apply."""
        return max([self.A.get(r, "statusAilmentAtkPowerCorrectRate") for r in rows if r in self.A] or [0])

    def bullet_atks(self, bid, seen, depth=0, effects=None):
        """AtkParam rows of a projectile and the projectiles it spawns; their SpEffects go to `effects`."""
        B = self.P["Bullet"]
        if bid in seen or bid not in B or depth > 10:
            return []
        seen.add(bid)
        b = B.row(bid, ["atkId_Bullet", "HitBulletID", "intervalCreateBulletId"] + [f"spEffectId{i}" for i in range(5)])
        if effects is not None:
            effects += [b[f"spEffectId{i}"] for i in range(5)]
        out = [b["atkId_Bullet"]] if b["atkId_Bullet"] > 0 else []
        for nxt in (b["HitBulletID"], b["intervalCreateBulletId"]):
            if nxt > 0:
                out += self.bullet_atks(nxt, seen, depth + 1, effects)
        return out

    def buff(self, ids):
        """Attack and status build-up a weapon buff adds: SpEffect rows lasting 5 s or more. Build-up
        from rows that aren't on the weapon is what the hit itself does ("hit")."""
        flat, status, hit, dur = [0] * 5, {}, {}, 0
        sp = self.sp
        for e in ids or ():
            if sp is None or e not in sp or sp.get(e, "effectEndurance") < 5:
                continue
            if any(sp.get(e, f) > 0 for f in _BUFF_ATK) or sp.get(e, "atkOccurrenceSpEffectId") > 0:
                dur = max(dur, round(sp.get(e, "effectEndurance")))
            for i, f in enumerate(_BUFF_ATK):
                flat[i] = max(flat[i], sp.get(e, f))
            coat = sp.get(e, "wepParamChange") == 1
            for into, rows in ((status if coat else hit, [e]),
                               (status, [sp.get(e, "atkOccurrenceSpEffectId")] if coat else [])):
                for k, v in self.status(rows).items():
                    if v >= 10:
                        into[k] = max(into.get(k, 0), v)
        return {"flat": flat, "status": status, "dur": dur, "hit": hit} if any(flat) or status or hit else None

    def add_buff(self, s, listed):
        """Puts a skill's or spell's weapon buff and other effects into its stats."""
        b = self.buff(listed)
        if b:
            for k, v in b.pop("hit").items():
                s["status"][k] = max(s["status"].get(k, 0), v)
        s["buff"] = b if b and (any(b["flat"]) or b["status"]) else None

    # ---- the tables
    def spell(self, mid):
        M = self.P["Magic"]
        if mid not in M:
            return None
        atks, seen, effects, own = [], set(), [], []
        for i in range(1, 11):
            cat, ref = M.get(mid, f"refCategory{i}"), M.get(mid, f"refId{i}")
            if ref <= 0:
                continue
            if cat == 0:
                atks.append(ref)
            elif cat == 1:
                atks += self.bullet_atks(ref, seen, 0, effects)
            elif cat == 2:
                own.append(ref)
        s = self.atk_summary(atks)
        for k, v in self.status(effects).items():
            s["status"][k] = max(s["status"].get(k, 0), v)
        listed = self.buffs.get("MagicName", {}).get(str(mid)) or []
        self.add_buff(s, listed)
        s["effect"] = self.effects.summary(own + effects + listed)[0]
        s.pop("mv")
        s.pop("corr", None)
        s["kind"] = "incantation" if mid >= 6000 else "sorcery"
        s["fp"] = M.get(mid, "mp")
        return s

    def weapons(self, spells):
        """{weapon id: stats}; the spells weapons come with are added to `spells`."""
        W, weapons = self.P["EquipParamWeapon"], {}
        beh = self.behaviors()
        for r in W.ids():
            g = W.row(r, ["correctStrength", "correctAgility", "correctMagic", "correctFaith", "correctLuck",
                          "attackBasePhysics", "attackBaseMagic", "attackBaseFire", "attackBaseThunder",
                          "attackBaseDark", "atkAttribute", "atkAttribute2", "physGuardCutRate", "magGuardCutRate",
                          "fireGuardCutRate", "thunGuardCutRate", "darkGuardCutRate", "staminaGuardDef",
                          "criticalAtkRate", "swordArtsParamId", "swordArtsTableId", "wepType",
                          "equippedSpell_R1", "equippedSpell_R2", "enableMagic", "enableMiracle",
                          "spEffectBehaviorId0", "spEffectBehaviorId1", "spEffectBehaviorId2", "reinforceTypeId",
                          "behaviorVariationId"])
            atk = [g["attackBasePhysics"], g["attackBaseMagic"], g["attackBaseFire"], g["attackBaseThunder"],
                   g["attackBaseDark"]]
            spl = [s for s in (g["equippedSpell_R1"], g["equippedSpell_R2"]) if s > 0]
            cat = "sorcery" if g["enableMagic"] else "incantation" if g["enableMiracle"] else None
            weapons[str(r)] = {
                "type": g["wepType"],
                "scaling": [round(g[k]) for k in ("correctStrength", "correctAgility", "correctMagic",
                                                  "correctFaith", "correctLuck")],
                "attack": atk,
                "dmg_types": sorted({PHYS_TYPES.get(g["atkAttribute"]), PHYS_TYPES.get(g["atkAttribute2"])} - {None},
                                    key=list(PHYS_TYPES.values()).index) if atk[0] else [],
                "moves": self.move_types(g, beh) if atk[0] else {},
                "guard": [round(g[k]) for k in ("physGuardCutRate", "magGuardCutRate", "fireGuardCutRate",
                                                "thunGuardCutRate", "darkGuardCutRate")],
                "guard_boost": round(g["staminaGuardDef"]),  # Guard Boost (not guardBaseRepel)
                "crit": round(g["criticalAtkRate"] * 100),
                "skill": g["swordArtsParamId"] if g["swordArtsParamId"] > 10 else None,
                "random_skill": g["swordArtsTableId"] > 0,
                "spells": spl,
                "catalyst": cat,
                "status": self.status(self.weapon_effects(g)),
            }
            for s in spl:
                if str(s) not in spells:
                    sp = self.spell(s)
                    if sp:
                        spells[str(s)] = sp
        return weapons

    def skills(self):
        S, A, skills = self.P["SwordArtsParam"], self.A, {}
        try:
            skill_rows = json.loads((paths.RES / "skill_rows.json").read_text(encoding="utf8"))
        except (OSError, ValueError):
            skill_rows = {}
        for s in S.ids():
            base = S.get(s, "atkParamId")
            if base > 0 and base not in A and base + 1 in A:
                base += 1  # Mighty Shot: its listed row is gone, its arrow uses the next one
            rows = skill_rows.get(str(s)) or ([base] if base > 0 else [])
            sk = self.atk_summary(rows)
            sk["srate"] = self.status_rate(rows)
            if s in SKILL_MOVES:
                sk["moves"] = {k: dict(self.atk_summary(r), fp=max(0, S.get(s, f"useMagicPoint_{b}")))
                               for k, (b, r) in SKILL_MOVES[s].items()}
            sk["fp"] = max(0, *(S.get(s, f"useMagicPoint_{k}") for k in ("L1", "L2", "R1", "R2")))
            listed = self.buffs.get("ArtsName", {}).get(str(s)) or []
            self.add_buff(sk, listed)
            sk["effect"] = self.effects.summary(listed)[0]
            if (sk["buff"] or sk["effect"]) and str(s) not in skill_rows:  # a pure buff: the base row is not an attack
                sk.update(mv=0, flat=[0] * 5, srate=0)
            skills[str(s)] = sk
        return skills

    def item_level(self, bullet, ref, before=None):
        """What an item does at one level: its strongest hit, build-up and effects. `before` is the
        level below: a new hit this level adds next to the same main one goes to "extra"."""
        found = []
        atks = self.bullet_atks(ref, set(), 0, found) if bullet else []
        out = self.atk_summary(atks)
        out.pop("corr", None)
        ids = found + [self.A.get(a, f"spEffectId{i}") for a in atks if a in self.A for i in range(5)]
        if not bullet:
            ids = [ref]
        out["effect"], more = self.effects.summary(ids, stack=True)
        buff = [e for e in ids if e in self.sp]
        out["buff"] = self.buff([e for e in buff if any(self.sp.get(e, f) > 0 for f in _BUFF_ATK)])
        on_hit = [e for e in buff if self.sp.get(e, "atkOccurrenceSpEffectId") > 0]
        coats = self.status([self.sp.get(e, "atkOccurrenceSpEffectId") for e in on_hit])
        if coats:  # greases: build-up added to each hit
            out["buff"] = {"flat": [0] * 5, "status": coats,
                           "dur": round(max(self.sp.get(e, "effectEndurance") for e in on_hit))}
        for k, v in self.status(ids).items():
            out["status"][k] = max(out["status"].get(k, 0), v)
        if sum(out["flat"]) > 5:
            for ef in out["effect"]:
                if ef[0] == "neg" and max(ef[1]) < 0:
                    ef[0] = "foe_neg"  # darts: whoever is hit takes more damage
        if not (out["effect"] or out["buff"] or any(out["status"].values()) or sum(out["flat"]) > 5):
            dur = round(max([self.sp.get(e, "effectEndurance") for e in self.effects.chain(ids)[0]] or [0]))
            out["dur"] = dur if dur >= 5 else 0
        out["hits"] = {tuple(self.A.get(a, f) for f in _FLAT) for a in atks + more if a in self.A}
        if before:
            main, new = before["flat"], [h for h in out["hits"] if h not in before["hits"] and sum(h) > 5]
            if tuple(main) in out["hits"] or not atks:
                out["flat"], out["ptype"] = main, before["ptype"]
                if new:
                    out["extra"] = list(max(new, key=sum))
        return out

    def items(self):
        """{goods id: {"fp", "levels": [as found, Scholar's level 2, level 3]}}"""
        G, out = self.P.get("EquipParamGoods"), {}
        if G is None:
            return out
        for r in G.ids():
            if not any(a <= r <= b for a, b in ITEMS):
                continue
            g = G.row(r, ["refId_default", "refCategory", "consumeMP", "level2RefId", "level3RefId"])
            levels = []
            for ref in (g["refId_default"], g["level2RefId"], g["level3RefId"]):
                if ref > 0:
                    levels.append(self.item_level(g["refCategory"] == 1, ref, levels[-1] if levels else None))
            for lv in levels:
                del lv["hits"]
            if levels:
                out[str(r)] = {"fp": max(0, g["consumeMP"]), "levels": levels}
        return out

    def npc_part(self, name_id, row, tag):
        N = self.P["NpcParam"]
        if row not in N:
            return None
        g = N.row(row, list(_CUT) + list(_RES))
        return {"name": name_id, "tag": tag,
                "neg": {k: round((1 - g[c]) * 100) for k, c in zip(NEG_KEYS, _CUT)},
                "res": {k: g[c] for k, c in zip(RES_KEYS, _RES)}}

    def bosses(self):
        out = []
        for exp, name, normal, ever in BOSSES:
            out.append({"expedition": exp, "name": name,
                        "normal": [p for p in (self.npc_part(*x) for x in normal) if p],
                        "everdark": [p for p in (self.npc_part(*x) for x in ever) if p]})
        return out

    def npcs(self):
        """Boss health bars show NpcName 9CCCCxxx (CCCC = character id); NpcParam rows of that
        character are CCCCxxxx. Keep the most common negation / resistances of its versions."""
        by_chr = {}
        for r in self.P["NpcParam"].ids():
            p = self.npc_part(0, r, "")
            sig = json.dumps([p["neg"], p["res"]], sort_keys=True)
            c = by_chr.setdefault(str(r // 10000), {})
            c[sig] = c.get(sig, 0) + 1
        out = {}
        for c, sigs in by_chr.items():
            neg, res = json.loads(max(sigs.items(), key=lambda kv: kv[1])[0])
            out[c] = {"neg": neg, "res": res}
        return out

    def boss_icons(self):
        nb, icons = self.P.get("NightBossMenuParam"), {}
        if nb is not None:
            for r in nb.ids():
                n = nb.get(r, "bossNameId")
                if n > 0:
                    icons.setdefault(str(n), []).extend(i for i in (nb.get(r, "bossIconId"), nb.get(r, "largeBossIconId"))
                                                         if i > 0)
        return icons

    def build(self):
        spells = {}
        weapons = self.weapons(spells)
        skills = self.skills()
        M = self.P["Magic"]
        for m in M.ids():
            if str(m) not in spells:
                sp = self.spell(m)
                if sp:
                    spells[str(m)] = sp
        return {"format": FORMAT, "letters": self.letters(), "weapons": weapons, "skills": skills, "spells": spells,
                "items": self.items(),
                "bosses": self.bosses(), "boss_icons": self.boss_icons(), "npcs": self.npcs()}


def build(game_dir, oodle=None):
    return StatsBuilder(game_dir, oodle).build()


def extract(game_dir, oodle=None, out_dir=None):
    data = build(game_dir, oodle)
    f = (out_dir / "stats.json") if out_dir else stats_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
    log.info("stats: %d weapons, %d skills, %d spells", len(data["weapons"]), len(data["skills"]),
             len(data["spells"]))
    return data


def load():
    try:
        d = json.loads(stats_file().read_text(encoding="utf8"))
        return d if d.get("format") == FORMAT else None
    except (OSError, ValueError):
        return None


def letter(value, letters):
    for t, l in letters:
        if value >= t:
            return l
    return "-"

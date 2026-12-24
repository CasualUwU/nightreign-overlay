"""What buffs, heals and items do, read from SpEffectParam: attack and negation changes,
healing, and how long each lasts.

An effect is a list of [key, value, seconds]: seconds is 0 for one-time effects and for the ones
that only last while standing in them. Keys: "atk" / "neg" / "shield" / "foe_atk" / "foe_neg" (five
percentages, one per element), "hp" / "fp" ([points, % of maximum, per second?]), and single numbers
for the rest (see _RATES).
"""
ELEMENTS = 5
_ATK = ("physics", "magic", "fire", "thunder", "dark")
_NEG = ("neutral", "magic", "fire", "thunder", "dark")
_RATES = {  # key: (field, what it is when nothing changes, 100 for a share shown in %)
    "max_hp": ("maxHpRate", 1, 100), "max_fp": ("maxMpRate", 1, 100), "max_st": ("maxStaminaRate", 1, 100),
    "st_rec": ("staminaRecoverChangeSpeed", 0, 1), "runes": ("soulRate", 1, 100), "drop": ("itemDropRate", 0, 100),
    "boost": ("guardStaminaCutRate", 1, 100), "guard_st": ("guardStaminaMult", 1, 100),
    "stance": ("saAttackPowerRate", 1, 100), "stats": ("addStrengthStatus", 0, 1), "fp_cost": ("magicConsumptionRate", 1, 100),
    "resist": ("changeBloodResistPoint", 0, 1),
}
_BUILDUP = {"poison": "poisonDefDamageRate", "rot": "diseaseDefDamageRate", "bleed": "bloodDefDamageRate",
            "death": "curseDefDamageRate", "frost": "freezeDefDamageRate", "sleep": "sleepDefDamageRate",
            "madness": "madnessDefDamageRate"}
_STATUS_ATK = ("poizonAttackPower", "diseaseAttackPower", "bloodAttackPower", "curseAttackPower",
               "freezeAttackPower", "sleepAttackPower", "madnessAttackPower")
# not part of the spell or item itself: a relic's bonus every incantation carries (7037001), healing
# spells hurting the undead (474, 475, 46451, 46452), a charmed enemy's own buff (708680)
SKIP = {7037001, 474, 475, 46451, 46452, 708680}
_ITEM_BEHAVIOURS = 760000000  # BehaviorParam_PC rows of the bonuses items get at the Scholar's level 3


class EffectReader:
    def __init__(self, tables, bullet_atks):
        self.sp, self.behaviours = tables.get("SpEffectParam"), tables.get("BehaviorParam_PC")
        self.bullet_atks = bullet_atks

    def chain(self, ids):
        """{effect id: seconds} of these effects and the ones they start, and the AtkParam rows of
        projectiles they set off. A row an effect keeps renewing lasts as long as that effect."""
        out, atks, todo = {}, [], [(i, 0.0) for i in ids]
        while todo:
            e, parent = todo.pop(0)
            if self.sp is None or e is None or e <= 0 or e in SKIP or e not in self.sp:
                continue
            g = self.sp.row(e, ["effectEndurance", "replaceSpEffectId", "cycleOccurrenceSpEffectId", "behaviorId"])
            dur = max(g["effectEndurance"], parent)
            if e in out and dur <= out[e]:
                continue
            out[e] = dur
            todo.append((g["replaceSpEffectId"], 0.0))
            todo.append((g["cycleOccurrenceSpEffectId"], dur))
            b = g["behaviorId"]
            if b >= _ITEM_BEHAVIOURS and self.behaviours is not None and b in self.behaviours:
                r = self.behaviours.row(b, ["refType", "refId"])
                if r["refType"] == 1:
                    found = []
                    atks += self.bullet_atks(r["refId"], set(), 0, found)
                    todo += [(x, 0.0) for x in found]
                elif r["refType"] == 2:
                    todo.append((r["refId"], 0.0))
        return out, atks

    def _row(self, e, dur):
        """[(key, value, seconds)] of one SpEffect row."""
        sp = self.sp
        if any(sp.get(e, f) > 0 for f in _STATUS_ATK):
            return []  # a status effect on whoever is hit: shown as build-up
        out = []
        t = sp.row(e, ["effectTargetOpposeTarget", "effectTargetFriendlyTarget", "effectTargetSelfTarget"])
        foe = t["effectTargetOpposeTarget"] and not (t["effectTargetFriendlyTarget"] and t["effectTargetSelfTarget"])
        atk = [round((sp.get(e, n + "AttackRate") * sp.get(e, n + "AttackPowerRate") - 1) * 100, 1) for n in _ATK]
        neg = [round((1 - sp.get(e, n + "DamageCutRate")) * 100, 1) for n in _NEG]
        if any(atk):
            out.append(("foe_atk" if foe else "charged" if sp.get(e, "magicSubCategoryChange1") == 100 else "atk",
                        atk, dur))
        if any(neg) and not (dur < 2 and min(neg) >= 100):  # not a dodge's moment of invulnerability
            once = sp.get(e, "deleteCriteriaDamage") == 1  # used up by the first hit taken
            out.append(("foe_neg" if foe else "shield" if once else "neg", neg, dur))
        for key, rate, point in (("hp", "changeHpRate", "changeHpPoint"), ("fp", "changeMpRate", "changeMpPoint")):
            v = [max(0, -sp.get(e, point)), max(0, -sp.get(e, rate))]
            if any(v):
                tick = sp.get(e, "motionInterval")
                over_time = dur >= 1 and 0 < tick <= dur
                if over_time:
                    v = [x / tick for x in v]
                out.append((key, [round(v[0], 1), round(v[1], 1), over_time], dur if over_time else 0))
        for key, (f, base, mult) in _RATES.items():
            v = round((sp.get(e, f) - base) * mult, 1)
            if v and not foe and not (key == "stance" and dur < 2):  # (one hit's own stance damage)
                out.append((key, v, dur))
        for status, f in _BUILDUP.items():
            v = round((sp.get(e, f) - 1) * 100)
            if v and not foe:
                out.append(("buildup:" + status, v, dur))
        return out

    def summary(self, ids, stack=False):
        """The effect of these rows together. Rows that change the same thing are versions of one
        another (for allies, or without enough FP): the longest, then strongest, counts. `stack`:
        they all apply at once (items)."""
        rows, atks = self.chain(ids)
        best = {}
        for e, dur in rows.items():
            for key, v, d in self._row(e, dur):
                d = 0 if d < 2 else round(d, 1)
                old = best.get(key)
                if old is None:
                    best[key] = [key, v, d]
                    continue
                if stack and d == old[2] and key in ("atk", "neg"):
                    sign = 1 if key == "atk" else -1
                    old[1] = [round(sign * ((1 + sign * a / 100) * (1 + sign * b / 100) - 1) * 100, 1)
                              for a, b in zip(old[1], v)]
                elif stack and key == "hp" and d == old[2] and v[2] and old[1][2]:
                    old[1] = [old[1][0] + v[0], old[1][1] + v[1], True]
                elif (d, self._size(v)) > (old[2], self._size(old[1])):
                    best[key] = [key, v, d]
        return list(best.values()), atks

    @staticmethod
    def _size(v):
        return sum(abs(x) for x in v) if isinstance(v, list) else abs(v)

"""Build nro/resources/buff_effects.json: skill / spell id -> its SpEffectParam rows.

Weapon buffs (Golden Tempering, Sacred Blade, Black Flame Blade, ...) are applied
through animations, so the SpEffect rows are matched by name: Smithbox's community
row names (MIT, "[AoW] Skill - part", "[Incantation] Spell ...") against the game's
English skill and spell names. Only row ids are shipped; the numbers are read from
the player's own regulation.bin at run time (nro/stats.py keeps only rows that last
a while and add attack or status build-up).

    python tools/make_buffs.py <SpEffectParam row-name json> <en.json from nro.gamefiles>
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAGS = {"AoW": "ArtsName", "Sorcery": "MagicName", "Incantation": "MagicName"}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def main(rownames, en_json):
    rows = json.loads(Path(rownames).read_text(encoding="utf8"))["Entries"]
    en = json.loads(Path(en_json).read_text(encoding="utf8"))
    ids = {fmg: {} for fmg in set(TAGS.values())}
    for fmg in ids:
        for i, t in en.get(fmg, {}).items():
            ids[fmg].setdefault(norm(t), []).append(int(i))
    out = {"ArtsName": {}, "MagicName": {}}
    for r in rows:
        lab = r["Entries"][0] if r["Entries"] else ""
        m = re.match(r"^\[(AoW|Sorcery|Incantation)\]\s*(.+)$", lab or "")
        if not m or re.search(r"\bLeft\b", lab):
            continue
        fmg = TAGS[m.group(1)]
        name = re.split(r"\s+-\s+|\s*\(", m.group(2))[0]
        for i in ids[fmg].get(norm(name), []):
            out[fmg].setdefault(str(i), []).append(r["ID"])
    dst = ROOT / "nro" / "resources" / "buff_effects.json"
    dst.write_text(json.dumps(out, separators=(",", ":")), encoding="utf8")
    print(f"{len(out['ArtsName'])} skills, {len(out['MagicName'])} spells -> {dst}")


if __name__ == "__main__":
    main(*sys.argv[1:3])

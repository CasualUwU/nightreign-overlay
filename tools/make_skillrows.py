"""Build nro/resources/skill_rows.json: weapon skill id -> its AtkParam_Pc rows.

Weapon skills reach their attacks only through animation files, so the rows are
matched by name: Smithbox's community row names (MIT, "[AoW ...] Skill - part")
against the game's English skill names. Only row ids are shipped; the numbers
are read from the player's own regulation.bin at run time.

    python tools/make_skillrows.py <AtkParam_Pc row-name json> <en.json from nro.gamefiles>
"""
import json
import re
import sys
from pathlib import Path

# rows without a community name: Magic Dagger, on Duchess' Dagger (attack variation 117 -> 300117900...)
UNNAMED = {"1056": [300117900, 300117905]}
ROOT = Path(__file__).resolve().parents[1]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def main(rownames, en_json):
    labels = {r["ID"]: r["Entries"][0] for r in json.loads(Path(rownames).read_text(encoding="utf8"))["Entries"]
              if r["Entries"] and r["Entries"][0]}
    arts = json.loads(Path(en_json).read_text(encoding="utf8"))["ArtsName"]
    by_name = {}
    for rid, lab in labels.items():
        m = re.match(r"^\[(AoW[^\]]*)\]\s*(.+)$", lab)
        if not m:
            continue
        name = re.split(r" - | \[|\(", m.group(2))[0]
        if "No FP" in lab:  # weaker fallback version when out of FP
            continue
        by_name.setdefault(norm(name), []).append(rid)
    out, missing = {}, []
    for sid, name in arts.items():
        rows = by_name.get(norm(name)) or by_name.get(norm(name.split("(")[0]))
        if rows:
            out[sid] = sorted(rows)
        else:
            missing.append(name)
    out.update(UNNAMED)
    dst = ROOT / "nro" / "resources" / "skill_rows.json"
    dst.write_text(json.dumps(out, separators=(",", ":")), encoding="utf8")
    print(f"{len(out)} skills mapped, {len(missing)} without rows: {missing}")


if __name__ == "__main__":
    main(*sys.argv[1:3])

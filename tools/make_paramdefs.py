"""Compile tools/paramdefs/*.xml (from Smithbox, MIT) into nro/resources/paramdefs.json.

Get the XMLs from https://github.com/vawser/Smithbox/tree/main/src/Smithbox.Data/Assets/PARAM/NR/Defs
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nro.params import compile_paramdef  # noqa: E402

out = {}
for f in sorted((ROOT / "tools" / "paramdefs").glob("*.xml")):
    name = {"Magic": "Magic"}.get(f.stem, f.stem)
    out[name] = compile_paramdef(f.read_text(encoding="utf8"))
(ROOT / "nro" / "resources" / "paramdefs.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf8")
print({k: v["size"] for k, v in out.items()})

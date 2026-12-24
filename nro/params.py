"""Read the game's parameter tables (regulation.bin) from the player's install.

regulation.bin = AES-256-CBC (IV in the first 16 bytes) -> DCX -> BND4 of .param
files. Row layouts come from Smithbox's paramdefs (MIT), compacted into
resources/paramdefs.json by tools/make_paramdefs.py.
"""
import json
import struct
from pathlib import Path

from . import paths

REGULATION_KEY = bytes.fromhex("9a8ee90c4c01a43168a17d9d75e4a7d02107ebcf43d5acb0554f941601b57918")

_SIZES = {"s8": 1, "u8": 1, "dummy8": 1, "s16": 2, "u16": 2, "s32": 4, "u32": 4, "f32": 4, "angle32": 4,
          "b32": 4, "f64": 8, "fixstr": 1, "fixstrW": 2}
_FMT = {"s8": "b", "u8": "B", "s16": "h", "u16": "H", "s32": "i", "u32": "I", "f32": "f", "angle32": "f",
        "b32": "i", "f64": "d"}


def compile_paramdef(xml_text):
    """Paramdef XML -> list of [name, type, byte offset, bit offset or -1, bits]."""
    import re
    fields, off, bit_unit, bit_pos, bit_type = [], 0, 0, 0, None
    for m in re.finditer(r'<Field Def="([^"]+)"([^>]*)', xml_text):
        if "RemovedVersion" in m.group(2):
            continue  # no longer in the game's file
        d = m.group(1).split("=")[0].strip()
        typ, rest = d.split(" ", 1)
        rest = rest.strip()
        count, bits = 1, None
        if "[" in rest:
            name, n = rest.split("[")
            count = int(n.rstrip("]"))
        elif ":" in rest:
            name, b = rest.split(":")
            bits = int(b)
        else:
            name = rest
        size = _SIZES[typ]
        if bits is not None:
            unit_bits = size * 8
            if bit_type != size or bit_pos + bits > unit_bits:
                if bit_type is not None:
                    off += bit_type
                bit_unit, bit_pos, bit_type = off, 0, size
            if not typ.startswith("dummy"):
                fields.append([name, typ, bit_unit, bit_pos, bits])
            bit_pos += bits
            continue
        if bit_type is not None:
            off += bit_type
            bit_type, bit_pos = None, 0
        if not typ.startswith("dummy") and typ not in ("fixstr", "fixstrW") and count == 1:
            fields.append([name, typ, off, -1, 0])
        off += size * count
    if bit_type is not None:
        off += bit_type
    return {"size": off, "fields": fields}


def decrypt_regulation(data):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    iv, body = data[:16], data[16:]
    body = body[:len(body) // 16 * 16]
    return Cipher(algorithms.AES(REGULATION_KEY), modes.CBC(iv)).decryptor().update(body)


def _dcx(data, oodle=None):
    if data[:4] != b"DCX\0":
        return data
    fmt = data[0x28:0x2C]
    usize, csize = struct.unpack_from(">ii", data, 0x1C)
    start = data.index(b"DCA\0") + 8
    comp = data[start:start + csize]
    if fmt == b"ZSTD":
        import zstandard
        return zstandard.ZstdDecompressor().decompress(comp, max_output_size=usize)
    if fmt == b"DFLT":
        import zlib
        return zlib.decompress(comp)
    if oodle is not None:
        return oodle.dcx(data)
    raise NotImplementedError(fmt)


class Param:
    def __init__(self, data, layout):
        self.layout = layout
        str_off = struct.unpack_from("<I", data, 0)[0]
        count = struct.unpack_from("<H", data, 0x0A)[0]
        self.rows = {}
        size = layout["size"]
        self._data = data
        for i in range(count):
            rid, _pad, doff, _noff = struct.unpack_from("<iiqq", data, 0x40 + i * 24)
            self.rows[rid] = doff
        self._fields = {f[0]: f for f in layout["fields"]}
        self.size = size
        self._str_off = str_off

    def ids(self):
        return list(self.rows)

    def get(self, rid, name):
        f = self._fields[name]
        off = self.rows[rid] + f[2]
        if f[3] >= 0:
            unit = {1: "B", 2: "H", 4: "I"}[_SIZES[f[1]]]
            v = struct.unpack_from("<" + unit, self._data, off)[0]
            return (v >> f[3]) & ((1 << f[4]) - 1)
        return struct.unpack_from("<" + _FMT[f[1]], self._data, off)[0]

    def row(self, rid, names=None):
        return {n: self.get(rid, n) for n in (names or self._fields)}

    def __contains__(self, rid):
        return rid in self.rows


_DEF_OF = {"AtkParam_Pc": "AtkParam", "AtkParam_Npc": "AtkParam", "BehaviorParam_PC": "BehaviorParam"}


def load_params(game_dir, names, oodle=None):
    """{param name: Param} for the requested params."""
    from .gamefiles import _bnd4_files
    defs = json.loads((paths.RES / "paramdefs.json").read_text(encoding="utf8"))
    raw = (Path(game_dir) / "regulation.bin").read_bytes()
    files = _bnd4_files(_dcx(decrypt_regulation(raw), oodle))
    out = {}
    for n in names:
        data = files.get(n + ".param")
        d = _DEF_OF.get(n, n)
        if data is not None and d in defs:
            out[n] = Param(data, defs[d])
    return out

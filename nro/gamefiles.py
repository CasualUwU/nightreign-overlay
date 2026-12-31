"""Find the game install and read item/NPC names in every language from it.

The names are read from the player's own copy of the game (nothing game-made is
shipped with this app). Read-only: the game's files are never modified, and the
game does not need to be running.

Pipeline: dataN.bhd (RSA, public keys) -> file entry by path hash -> .bdt bytes
(AES ranges) -> DCX (Oodle, via the game's own oo2core dll) -> BND4 -> FMG text.

Command line (for maintainers):  python -m nro.gamefiles [--game DIR] [--out DIR]
"""
import ctypes
import json
import logging
import re
import struct
import winreg
from pathlib import Path

from . import i18n, paths

log = logging.getLogger(__name__)

APP_ID = "2622380"
GAME_FOLDER = "ELDEN RING NIGHTREIGN"
EXE_NAME = "nightreign.exe"
ARCHIVES = ["data0", "data1", "data2", "data3", "dlc01"]
MSGBNDS = ["item", "item_dlc01", "menu_dlc01"]
NIGHTLORD_IDS = range(131050, 131070)  # CL_MenuText: expedition + Nightlord names
STORM_IDS = (423100, 423120)  # CL_MenuText: the messages when the first / second circle starts to close
FMGS = ("WeaponName", "ArtsName", "NpcName", "GoodsName", "ProtectorName",
        "AccessoryName", "MagicName", "AntiqueName")
FORMAT = 14  # bump when the extracted file layout changes (6: Guard Boost, 7: status upgrade shift, 8: Mighty Shot, 9-10: move types, 11-13: items and effects, 14: skill hits)


# ------------------------------------------------------------------ finding the game
def _reg(root, key, name):
    try:
        with winreg.OpenKey(root, key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def steam_libraries():
    roots = []
    for root, key, name in [(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath")]:
        v = _reg(root, key, name)
        if v:
            roots.append(Path(v))
    roots.append(Path(r"C:\Program Files (x86)\Steam"))
    libs = []
    for r in roots:
        vdf = r / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf8", errors="ignore")):
                libs.append(Path(m.group(1).replace("\\\\", "\\")))
        libs.append(r)
    seen, out = set(), []
    for l in libs:
        k = str(l).lower()
        if k not in seen and l.exists():
            seen.add(k)
            out.append(l)
    return out


def find_game_dir(running_exe=None):
    """The game's 'Game' folder (the one holding nightreign.exe), or None."""
    if running_exe and Path(running_exe).name.lower() == EXE_NAME:
        return Path(running_exe).parent
    for lib in steam_libraries():
        g = lib / "steamapps" / "common" / GAME_FOLDER / "Game"
        if (g / EXE_NAME).exists() or (g / "data0.bhd").exists():
            return g
    return None


def is_game_dir(p):
    p = Path(p)
    return (p / "data0.bhd").exists() and any(p.glob("oo2core_*_win64.dll"))


def steam_language(game_dir):
    """Language Steam runs the game in (e.g. 'zh-TW'), or None."""
    if not game_dir:
        return None
    steamapps = Path(game_dir).parents[2]  # .../steamapps/common/<game>/Game
    acf = steamapps / f"appmanifest_{APP_ID}.acf"
    if not acf.exists():
        return None
    text = acf.read_text(encoding="utf8", errors="ignore")
    m = re.search(r'"UserConfig"\s*\{[^}]*?"language"\s+"([^"]+)"', text) or \
        re.search(r'"language"\s+"([^"]+)"', text)
    return i18n.STEAM_TO_CODE.get(m.group(1).lower()) if m else None


# ------------------------------------------------------------------ archives
def path_hash(path):
    h = 0
    for c in path.lower().replace("\\", "/"):
        h = (h * 0x85 + ord(c)) & 0xFFFFFFFFFFFFFFFF
    return h


def _rsa_decrypt(data, pem):
    """Raw RSA with the archive's public key (how the game's BHD headers are encrypted)."""
    from cryptography.hazmat.primitives.serialization import load_pem_public_key
    pub = load_pem_public_key(pem.encode()).public_numbers()
    k = (pub.n.bit_length() + 7) // 8
    out = bytearray()
    for i in range(0, len(data), k):
        c = int.from_bytes(data[i:i + k], "big")
        out += pow(c, pub.e, pub.n).to_bytes(k - 1, "big")
    return bytes(out)


class _Archive:
    def __init__(self, game_dir, name, pem):
        self.bdt = game_dir / f"{name}.bdt"
        bhd = _rsa_decrypt((game_dir / f"{name}.bhd").read_bytes(), pem)
        if bhd[:4] != b"BHD5":
            raise ValueError(f"{name}.bhd: unexpected header (game update changed the keys?)")
        bucket_count, buckets_off = struct.unpack_from("<ii", bhd, 0x10)
        self.files = {}
        for b in range(bucket_count):
            count, off = struct.unpack_from("<ii", bhd, buckets_off + 8 * b)
            for f in range(count):
                h, padded, unpadded, data_off, _sha, aes_off = struct.unpack_from("<QiiqqQ", bhd, off + 0x28 * f)
                aes = None
                if aes_off:
                    key = bhd[aes_off:aes_off + 16]
                    (n,) = struct.unpack_from("<i", bhd, aes_off + 16)
                    aes = (key, [struct.unpack_from("<qq", bhd, aes_off + 20 + 16 * r) for r in range(n)])
                self.files[h] = (data_off, padded, unpadded, aes)

    def read(self, path):
        e = self.files.get(path_hash(path))
        if not e:
            return None
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        off, padded, unpadded, aes = e
        with open(self.bdt, "rb") as fh:
            fh.seek(off)
            data = bytearray(fh.read(padded))
        if aes:
            key, ranges = aes
            dec = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
            for s, t in ranges:
                if s != -1 and t != -1 and s != t:
                    data[s:t] = dec.update(bytes(data[s:t]))
        return bytes(data[:unpadded] if unpadded else data)


class _Oodle:
    def __init__(self, game_dir):
        dlls = sorted(Path(game_dir).glob("oo2core_*_win64.dll"))
        if not dlls:
            raise FileNotFoundError("oo2core_*_win64.dll not found in the game folder")
        self.dll = ctypes.WinDLL(str(dlls[-1]))
        self.dll.OodleLZ_Decompress.restype = ctypes.c_int64

    def dcx(self, data):
        if data[:4] != b"DCX\0":
            return data
        usize, csize = struct.unpack_from(">ii", data, 0x1C)
        fmt = data[0x28:0x2C]
        start = data.index(b"DCA\0") + 8
        comp = data[start:start + csize]
        if fmt == b"KRAK":
            out = ctypes.create_string_buffer(usize)
            n = self.dll.OodleLZ_Decompress(comp, ctypes.c_int64(csize), out, ctypes.c_int64(usize),
                                            0, 0, 0, None, 0, None, None, None, 0, 3)
            if n != usize:
                raise ValueError(f"Oodle returned {n} bytes, expected {usize}")
            return out.raw
        if fmt == b"DFLT":
            import zlib
            return zlib.decompress(comp)
        raise NotImplementedError(f"DCX compression {fmt!r}")


def _bnd4_files(data):
    if data[:4] != b"BND4":
        raise ValueError("not a BND4 archive")
    count = struct.unpack_from("<i", data, 0x0C)[0]
    hdr_size = struct.unpack_from("<q", data, 0x20)[0]
    unicode, raw = data[0x30], data[0x31]
    bit_big = not data[0x0A]
    fmt = raw if (bit_big or (raw & 1 and not raw & 0x80)) else int(f"{raw:08b}"[::-1], 2)
    out = {}
    for i in range(count):
        p = 0x40 + i * hdr_size + 8
        csize = struct.unpack_from("<q", data, p)[0]
        p += 8
        if fmt & 0x20:
            p += 8
        if fmt & 0x10:
            off = struct.unpack_from("<q", data, p)[0]
            p += 8
        else:
            off = struct.unpack_from("<I", data, p)[0]
            p += 4
        if fmt & 0x02:
            p += 4
        name = f"file{i}"
        if fmt & 0x0C:
            noff = struct.unpack_from("<I", data, p)[0]
            if unicode:
                end = noff
                while data[end:end + 2] != b"\0\0":
                    end += 2
                name = data[noff:end].decode("utf-16-le")
            else:
                name = data[noff:data.index(b"\0", noff)].decode("shift_jis")
        out[name.replace("\\", "/").split("/")[-1]] = data[off:off + csize]
    return out


def _fmg_entries(data):
    wide = data[2] == 2
    group_count = struct.unpack_from("<i", data, 0x0C)[0]
    if wide:
        offs_off, g, gsz, w = struct.unpack_from("<q", data, 0x18)[0], 0x28, 16, 8
    else:
        offs_off, g, gsz, w = struct.unpack_from("<i", data, 0x14)[0], 0x1C, 12, 4
    out = {}
    for i in range(group_count):
        idx, first, last = struct.unpack_from("<iii", data, g + i * gsz)
        for j, id_ in enumerate(range(first, last + 1)):
            so = struct.unpack_from("<q" if wide else "<i", data, offs_off + (idx + j) * w)[0]
            if so <= 0:
                continue
            end = so
            while data[end:end + 2] != b"\0\0":
                end += 2
            t = data[so:end].decode("utf-16-le")
            if t and t != "[ERROR]":
                out[str(id_)] = t
    return out


# ------------------------------------------------------------------ icons
# Damage-type icons from the game's menu atlas (01_common_h). The game has framed
# icons for the four elements; for physical, its plain sword icon is put on a tile.
ICON_ATLAS = "SB_PropertyIcon_0"
ICONS = {"magic": "40146", "fire": "40148", "lightning": "40150", "holy": "40145", "physical": "34101"}


def _tpf_textures(data):
    count = struct.unpack_from("<i", data, 8)[0]
    out = {}
    for i in range(count):
        off, size, _fmt, _typ, _mips, _fl, noff = struct.unpack_from("<IiBBBBI", data, 16 + i * 0x14)
        end = noff
        while data[end:end + 2] != b"\0\0":
            end += 2
        out[data[noff:end].decode("utf-16-le")] = data[off:off + size]
    return out


STATUS_ICONS = {"bleed": "bleed", "frost": "Cold", "death": "Death", "madness": "Mad", "rot": "Plague",
                "poison": "Poison", "sleep": "Sleep"}


# ------------------------------------------------------------------ extraction
def signature(game_dir):
    g = Path(game_dir)
    sig = {"format": FORMAT}
    # the archives (names, icons) and regulation.bin (every number on the cards: balance
    # patches often change only this file)
    for a in ARCHIVES + ["regulation"]:
        f = g / (f"{a}.bhd" if a != "regulation" else "regulation.bin")
        if f.exists():
            st = f.stat()
            sig[a] = [st.st_size, int(st.st_mtime)]
    return sig


def names_are_current(game_dir, out_dir=None):
    out = Path(out_dir or paths.text_dir())
    f = out / "signature.json"
    try:
        return json.loads(f.read_text()) == signature(game_dir) and (out / "en.json").exists()
    except Exception:
        return False


class Extractor:
    """Reads names, icons and stats out of one game install into the user's data folder."""

    def __init__(self, game_dir, out_dir=None, progress=None):
        self.game_dir = Path(game_dir)
        self.out = Path(out_dir or paths.text_dir())
        self.out.mkdir(parents=True, exist_ok=True)
        self.say = progress or (lambda *_: None)
        keys = json.loads((paths.RES / "archive_keys.json").read_text())["keys"]
        self.say(0, "Opening game archives...")
        self.arcs = [_Archive(self.game_dir, a, keys[a]) for a in ARCHIVES
                     if (self.game_dir / f"{a}.bhd").exists() and a in keys]
        self.oodle = _Oodle(self.game_dir)

    def read(self, path):
        """A file from the archives, decompressed."""
        for a in self.arcs:
            r = a.read(path)
            if r is not None:
                return self.oodle.dcx(r)
        raise FileNotFoundError(path)

    def names(self, langs):
        """<out>/<lang>.json = {fmg_name: {id: text}} per language; returns how many were read."""
        done = 0
        for code in langs:
            folder = i18n.LANGUAGES[code][3]
            texts = {}
            for bnd in MSGBNDS:
                raw = None
                for a in self.arcs:
                    raw = a.read(f"/msg/{folder}/{bnd}.msgbnd.dcx")
                    if raw is not None:
                        break
                if raw is None:
                    continue
                for fname, fdata in _bnd4_files(self.oodle.dcx(raw)).items():
                    base = fname.split(".")[0]
                    if base.startswith(FMGS):
                        texts.setdefault(base.split("_dlc")[0], {}).update(_fmg_entries(fdata))
                    elif base.startswith("CL_MenuText"):
                        texts.setdefault("NightlordName", {}).update(
                            (k, v) for k, v in _fmg_entries(fdata).items() if int(k) in NIGHTLORD_IDS)
                        texts.setdefault("StormText", {}).update(
                            (k, v) for k, v in _fmg_entries(fdata).items() if int(k) in STORM_IDS)
            if texts:
                (self.out / f"{code}.json").write_text(json.dumps(texts, ensure_ascii=False), encoding="utf8")
            done += 1
            self.say(int(100 * done / len(langs)), f"Read names: {i18n.LANGUAGES[code][1]}")
        return done

    def icons(self):
        import io
        from PIL import Image, ImageDraw
        layouts = _bnd4_files(self.read("/menu/01_common_h.sblytbnd.dcx"))
        atlas = Image.open(io.BytesIO(_tpf_textures(self.read("/menu/01_common_h.tpf.dcx"))[ICON_ATLAS])).convert("RGBA")
        xml = layouts[ICON_ATLAS + ".layout"].decode("utf8", "ignore")
        icons = self.out / "icons"
        icons.mkdir(exist_ok=True)
        for name, num in ICONS.items():
            m = re.search(rf'<SubTexture name="MENU_PropertyIcon_{num}\.png"([^>]*)>', xml)
            if not m:
                continue
            at = dict(re.findall(r'(\w+)="(\d+)"', m.group(1)))
            x, y, w, h = (int(at[k]) for k in ("x", "y", "width", "height"))
            img = atlas.crop((x, y, x + w, y + h))
            if name == "physical":  # line-art icon: put it on a tile like the others
                tile = Image.new("RGBA", (74, 74), (0, 0, 0, 0))
                ImageDraw.Draw(tile).rounded_rectangle((3, 3, 70, 70), 6, fill=(38, 36, 33, 255),
                                                       outline=(92, 86, 74, 255), width=3)
                img.thumbnail((50, 50))
                tile.alpha_composite(img, ((74 - img.width) // 2, (74 - img.height) // 2))
                img = tile
            img.save(icons / f"{name}.png")




    def status_icons(self):
        """Status build-up icons (menu atlas SB_Condition_*) as icons/status/<status>.png."""
        import io
        from PIL import Image
        layouts = _bnd4_files(self.read("/menu/01_common_h.sblytbnd.dcx"))
        tex = _tpf_textures(self.read("/menu/01_common_h.tpf.dcx"))
        dst = self.out / "icons" / "status"
        dst.mkdir(parents=True, exist_ok=True)
        for lname, x in layouts.items():
            t = x.decode("utf8", "ignore")
            atlas_name = lname.rsplit(".", 1)[0]
            for key, game in STATUS_ICONS.items():
                m = re.search(rf'<SubTexture name="MENU_RE_{game}\.png"([^>]*)>', t, re.I)
                if not m or atlas_name not in tex or (dst / f"{key}.png").exists():
                    continue
                at = dict(re.findall(r'(\w+)="(\d+)"', m.group(1)))
                x0, y0, w, h = (int(at[k]) for k in ("x", "y", "width", "height"))
                img = Image.open(io.BytesIO(tex[atlas_name])).convert("RGBA").crop((x0, y0, x0 + w, y0 + h))
                img = img.crop(img.getbbox() or (0, 0, w, h))
                img.thumbnail((64, 64))
                img.save(dst / f"{key}.png")


    def boss_icons(self, icons):
        """Nightlord icons (menu atlas SB_MenuIcon_*) as icons/boss/<boss name id>_<n>.png.
        The later Nightlords (Harmonia, Straghess) are in the DLC's menu files."""
        import io
        from PIL import Image
        layouts, tex = {}, {}
        for pack in ("01_common_h", "21_common_dlc01_h"):
            try:
                layouts.update(_bnd4_files(self.read(f"/menu/{pack}.sblytbnd.dcx")))
                tex.update(_tpf_textures(self.read(f"/menu/{pack}.tpf.dcx")))
            except Exception as e:  # no DLC files in this install
                log.info("menu files %s not read: %s", pack, e)
        where = {}
        for lname, x in layouts.items():
            t = x.decode("utf8", "ignore")
            for m in re.finditer(r'<SubTexture name="MENU_MenuIcon_(\d+)\.png"([^>]*)>', t):
                where.setdefault(int(m.group(1)), (lname.rsplit(".", 1)[0], dict(re.findall(r'(\w+)="(\d+)"', m.group(2)))))
        dst = self.out / "icons" / "boss"
        dst.mkdir(parents=True, exist_ok=True)
        atlases = {}
        for boss, ids in icons.items():
            for n, i in enumerate(ids):
                if i not in where or where[i][0] not in tex:
                    continue
                atlas_name, at = where[i]
                if atlas_name not in atlases:
                    atlases[atlas_name] = Image.open(io.BytesIO(tex[atlas_name])).convert("RGBA")
                x, y, w, h = (int(at[k]) for k in ("x", "y", "width", "height"))
                img = atlases[atlas_name].crop((x, y, x + w, y + h))
                img.thumbnail((128, 128))
                img.save(dst / f"{boss}_{n}.png")

    def run(self, languages=None):
        done = self.names(languages or list(i18n.LANGUAGES))
        try:
            self.icons()
            self.status_icons()
        except Exception:
            log.exception("damage-type icons could not be read (text will be used)")
        self.say(97, "Reading weapon and boss stats...")
        from . import stats
        try:
            st = stats.extract(self.game_dir, self.oodle, self.out)
        except Exception:
            log.exception("stats could not be read")
            st = None
        if st is not None:
            try:
                self.boss_icons(st["boss_icons"])
            except Exception:
                log.exception("Nightlord icons could not be read")
            # only now: without stats the next start tries again
            (self.out / "signature.json").write_text(json.dumps(signature(self.game_dir)))
        log.info("extracted names for %d languages from %s", done, self.game_dir)
        return done


def extract(game_dir, out_dir=None, progress=None, languages=None):
    """Write <out>/<lang>.json = {fmg_name: {id: text}} for every game language, plus icons and stats."""
    return Extractor(game_dir, out_dir, progress).run(languages)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", help="the game's Game folder (default: find via Steam)")
    ap.add_argument("--out", help="output folder (default: user data folder)")
    a = ap.parse_args()
    g = Path(a.game) if a.game else find_game_dir()
    if not g:
        raise SystemExit("Game not found; pass --game")
    print("game:", g, "| Steam language:", steam_language(g))
    extract(g, a.out, progress=lambda p, m: print(f"{p:3d}% {m}"))

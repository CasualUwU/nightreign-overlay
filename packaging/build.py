"""Build dist/NightreignOverlay.exe (single file) and dist/NightreignOverlay-<version>-win64.zip
(the .exe, README.md, LICENSE and CHANGELOG.md).

    python packaging/build.py [output folder, default dist]

Needs: pip install -r requirements.txt pyinstaller
"""
import re
import zipfile
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nro import APP_NAME, __version__  # noqa: E402

PKG = ROOT / "packaging"
DIST = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "dist"


def version_file():
    nums = [int(x) for x in re.findall(r"\d+", __version__)[:3]] + [0]
    while len(nums) < 4:
        nums.append(0)
    t = tuple(nums[:4])
    (PKG / "version_info.txt").write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0,
                    date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', '{APP_NAME} contributors'),
      StringStruct('FileDescription', '{APP_NAME}'),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('InternalName', 'NightreignOverlay'),
      StringStruct('LegalCopyright', 'MIT License'),
      StringStruct('OriginalFilename', 'NightreignOverlay.exe'),
      StringStruct('ProductName', '{APP_NAME}'),
      StringStruct('ProductVersion', '{__version__}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])]
)
""", encoding="utf8")


def main():
    version_file()
    subprocess.check_call([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                           "--distpath", str(DIST), "--workpath", str(ROOT / "build"),
                           str(PKG / "NightreignOverlay.spec")])
    exe = DIST / "NightreignOverlay.exe"
    z = DIST / f"NightreignOverlay-{__version__}-win64.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(exe, exe.name)
        for f in ("README.md", "LICENSE", "CHANGELOG.md"):
            if (ROOT / f).exists():
                zf.write(ROOT / f, f)
    print(f"\nBuilt {exe} ({exe.stat().st_size / 2 ** 20:.0f} MB)\nZip:  {z} ({z.stat().st_size / 2 ** 20:.0f} MB)")


if __name__ == "__main__":
    main()

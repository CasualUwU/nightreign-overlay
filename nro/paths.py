"""Where things live, both when run from source and inside the PyInstaller build."""
import os
import sys
from pathlib import Path

from . import APP_ID

FROZEN = getattr(sys, "frozen", False)
if FROZEN:  # PyInstaller: bundled files are unpacked under sys._MEIPASS
    RES = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "nro" / "resources"
else:
    RES = Path(__file__).resolve().parent / "resources"

# Per-user writable data (settings, names read from the game, OCR models, logs).
# Overridable for tests/portable use with --profile or NRO_PROFILE.
DEFAULT_USER = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / APP_ID


class UserData:
    """The per-user data folder and the folders inside it."""

    def __init__(self, root):
        self.root = Path(root)

    def dir(self, *parts):
        p = self.root.joinpath(*parts)
        p.mkdir(parents=True, exist_ok=True)
        return p


_user = UserData(os.environ.get("NRO_PROFILE") or DEFAULT_USER)


def set_profile(path):
    _user.root = Path(path).resolve()


def user_root():
    return _user.root


def user_dir(*parts):
    return _user.dir(*parts)


def settings_file():
    return user_dir() / "settings.json"


def text_dir():
    return user_dir("text")


def model_dir():
    return user_dir("models")


def log_dir():
    return user_dir("logs")


def exe_command():
    """Command line that starts this app (for 'start with Windows')."""
    if FROZEN:
        return f'"{sys.executable}" --background'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    py = pyw if pyw.exists() else Path(sys.executable)
    return f'"{py}" -m nro --background'

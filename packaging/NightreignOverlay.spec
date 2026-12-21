# PyInstaller build for Nightreign Overlay.  Build with:  python packaging/build.py
# Single-file build: one NightreignOverlay.exe (unpacks itself to a temp folder when started).
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

datas = [(os.path.join(ROOT, "nro", "resources"), os.path.join("nro", "resources"))]
# RapidOCR's config files (its own model folder is not shipped; the models we use are in nro/resources/models)
datas += collect_data_files("rapidocr", excludes=["models/*", "**/*.onnx"])

hidden = collect_submodules("rapidocr.inference_engine", filter=lambda m: "onnxruntime" in m or m.endswith("base"))
hidden += ["win32timezone"]

excludes = [
    "tkinter", "zstandard.cffi", "matplotlib", "scipy", "pandas", "IPython", "jupyter", "pytest", "torch", "paddle", "openvino",
    "tensorrt", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtMultimedia", "PySide6.QtWebEngine",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtOpenGL", "PySide6.QtDBus", "PySide6.QtConcurrent",
]

a = Analysis(
    [os.path.join(ROOT, "packaging", "launcher.py")],
    pathex=[ROOT],
    datas=datas,
    hiddenimports=hidden,
    excludes=excludes,
    noarchive=False,
)
# Drop large parts nothing uses: video I/O, software OpenGL, AVIF images, TLS/network plugins.
_DROP = ("opencv_videoio_ffmpeg", "opengl32sw.dll", "_avif", "plugins\\tls", "plugins/tls",
         "plugins\\networkinformation", "plugins/networkinformation", "Qt6Pdf", "Qt6Qml", "Qt6Quick")
a.binaries = [b for b in a.binaries if not any(d in b[0] for d in _DROP)]
a.datas = [d for d in a.datas if not any(x in d[0] for x in _DROP)]

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="NightreignOverlay",
    icon=os.path.join(ROOT, "nro", "resources", "icon.ico"),
    version=os.path.join(ROOT, "packaging", "version_info.txt"),
    console=False,
    upx=False,
)

# -*- mode: python ; coding: utf-8 -*-
# PyInstaller 打包設定：產生「轉檔工廠」程式資料夾（Mac 是 .app，Windows 是 .exe 資料夾）
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules, collect_dynamic_libs

ROOT = Path(SPECPATH).parent
datas = [(str(ROOT / "static"), "static"), (str(ROOT / "assets"), "assets")]
for pkg in ("rapidocr_onnxruntime", "faster_whisper", "cv2", "pdf2docx", "pillow_heif", "docx", "pptx"):
    datas += collect_data_files(pkg)
binaries = []
for pkg in ("onnxruntime", "ctranslate2", "pymupdf"):
    binaries += collect_dynamic_libs(pkg)
ff = ROOT / "vendor" / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
if ff.exists():
    binaries.append((str(ff), "bin"))
# opencc 的核心是 opencc/clib 裡的原生程式庫，要整包收進來
_d, _b, _h = collect_all("opencc")
datas += _d
binaries += _b
hidden = _h + (collect_submodules("tools") + collect_submodules("core") + collect_submodules("rapidocr_onnxruntime")
          + ["app", "selftest", "pilk"])

a = Analysis([str(ROOT / "launcher.py")], pathex=[str(ROOT)], binaries=binaries, datas=datas,
             hiddenimports=hidden, excludes=["tkinter", "matplotlib", "IPython", "pytest", "torch", "numba", "llvmlite", "scipy", "skimage",
                       "pymatting", "rembg", "sklearn", "pandas", "imageio_ffmpeg"], noarchive=False)
pyz = PYZ(a.pure)
icon = str(ROOT / "packaging" / ("icon.icns" if sys.platform == "darwin" else "icon.ico"))
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="轉檔工廠", console=False,
          icon=icon if Path(icon).exists() else None, target_arch=None)
coll = COLLECT(exe, a.binaries, a.datas, name="轉檔工廠")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="轉檔工廠.app", icon=icon if Path(icon).exists() else None,
                 bundle_identifier="tw.formatfactory.app",
                 info_plist={"CFBundleDisplayName": "轉檔工廠", "CFBundleShortVersionString": "1.1.0",
                             "LSMinimumSystemVersion": "14.0", "NSHighResolutionCapable": True})

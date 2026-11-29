"""共用工具：路徑、外部程式、錯誤、檔名、頁碼解析。"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

APP_NAME = "轉檔工廠"
VERSION = "1.1.1"

# 程式本體所在（PyInstaller 打包後是 _MEIPASS）
BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
# Mac 的 .app 裡，大型附件（LibreOffice、離線模型）放在 Contents/Resources
EXTRA_DIRS = [BASE, BASE.parent / "Resources"]
ASSETS = BASE / "assets"
FONT_REG = ASSETS / "fonts" / "NotoSansTC-Regular.otf"
FONT_BOLD = ASSETS / "fonts" / "NotoSansTC-Bold.otf"


def data_dir() -> Path:
    """使用者資料：設定、授權、模型、素材。"""
    if os.environ.get("FF_DATA_DIR"):
        d = Path(os.environ["FF_DATA_DIR"])
    elif sys.platform == "darwin":
        d = Path.home() / "Library" / "Application Support" / APP_NAME
    elif sys.platform == "win32":
        d = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
    else:
        d = Path.home() / ".local" / "share" / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


DATA = data_dir()
MODELS = DATA / "models"
MY_ASSETS = DATA / "assets"
for _d in (MODELS, MY_ASSETS):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- 設定

_SETTINGS = DATA / "settings.json"
_lock = threading.Lock()
DEFAULTS = {
    "theme": "霧玫瑰",
    "output_dir": str(Path.home() / "Downloads" / APP_NAME),
    "shared_assets_dir": "",
    "phone_enabled": False,
    "watch_rules": [],
}


def load_settings() -> dict:
    s = dict(DEFAULTS)
    try:
        s.update(json.loads(_SETTINGS.read_text(encoding="utf-8")))
    except Exception:
        pass
    return s


def save_settings(patch: dict) -> dict:
    with _lock:
        s = load_settings()
        s.update(patch)
        _SETTINGS.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
        return s


def output_dir() -> Path:
    p = Path(load_settings()["output_dir"]).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p


# ---------------------------------------------------------------- 外部程式

NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def ffmpeg_path() -> str | None:
    bundled = BASE / "bin" / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
    if bundled.exists():
        return str(bundled)
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def soffice_path() -> str | None:
    cands = [p for d in EXTRA_DIRS for p in (
        d / "libreoffice" / "LibreOffice.app" / "Contents" / "MacOS" / "soffice",
        d / "libreoffice" / "program" / "soffice.exe",
        d / "libreoffice" / "program" / "soffice")] + [
        shutil.which("soffice"), shutil.which("libreoffice"),
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        r"C:\Program Files\LibreOffice\program\soffice.exe",
    ]
    for c in cands:
        if c and Path(c).exists():
            return str(c)
    return None


def run(cmd, timeout=None, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=NO_WINDOW, timeout=timeout, **kw)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-6:]
        raise RuntimeError("轉換程式回報錯誤：\n" + "\n".join(tail))
    return r


class UserError(Exception):
    """給使用者看的中文錯誤。code='need_password' 時介面會跳出輸入密碼。"""

    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


# ---------------------------------------------------------------- 檔名與頁碼


def out_name(outdir: Path, stem: str, ext: str) -> Path:
    ext = ext.lstrip(".")
    p = outdir / f"{stem}.{ext}"
    i = 1
    while p.exists():
        p = outdir / f"{stem} ({i}).{ext}"
        i += 1
    return p


def out_folder(outdir: Path, name: str) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    i = 0
    while True:  # 兩個工作同時建同名資料夾時不會撞
        p = outdir / (name if i == 0 else f"{name} ({i})")
        try:
            p.mkdir()
            return p
        except FileExistsError:
            i += 1


def tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="ff_"))


def parse_pages(spec: str, total: int) -> list[int]:
    """'1-3,5,8-' → 0-based 頁碼（保留順序）。空白 = 全部。"""
    spec = (spec or "").replace("，", ",").replace("～", "-").replace("~", "-").replace(" ", "")
    if not spec:
        return list(range(total))
    pages: list[int] = []
    for part in spec.split(","):
        if not part:
            continue
        m = re.fullmatch(r"(\d*)-(\d*)", part)
        if m:
            a = int(m.group(1) or 1)
            b = int(m.group(2) or total)
            step = 1 if b >= a else -1
            rng = range(a, b + step, step)
        elif part.isdigit():
            rng = [int(part)]
        else:
            raise UserError(f"頁碼「{part}」看不懂，請用像 1-3,5,8 這樣的寫法")
        for n in rng:
            if not 1 <= n <= total:
                raise UserError(f"第 {n} 頁不存在（這份檔案共 {total} 頁）")
            pages.append(n - 1)
    return pages


def parse_groups(spec: str, total: int) -> list[list[int]]:
    spec = (spec or "").replace("；", ";")
    return [parse_pages(g, total) for g in re.split(r"[;\n]", spec) if g.strip()]


def human(n: float) -> str:
    for u in ["B", "KB", "MB", "GB"]:
        if n < 1024:
            return f"{n:.1f} {u}" if u != "B" else f"{int(n)} B"
        n /= 1024
    return f"{n:.1f} TB"


def tsec(s) -> float | None:
    """'1:02:30' / '0:15' / '15' → 秒。"""
    s = str(s or "").strip().replace("：", ":")
    if not s:
        return None
    try:
        v = 0.0
        for p in s.split(":"):
            v = v * 60 + float(p)
        return v
    except ValueError:
        raise UserError(f"時間「{s}」看不懂，請用 0:15 或 1:02:30 這樣的寫法")


def hex_rgb(h: str):
    h = (h or "#888888").lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


# ---------------------------------------------------------------- 我的素材

ASSET_KINDS = {
    "logo": "Logo", "stamp": "印章", "signature": "簽名", "intro": "片頭影片", "outro": "片尾影片",
    "music": "背景音樂", "font": "字型", "image": "圖片素材",
}


def asset_dirs() -> list[Path]:
    dirs = [MY_ASSETS]
    shared = load_settings().get("shared_assets_dir")
    if shared and Path(shared).expanduser().is_dir():
        dirs.append(Path(shared).expanduser())
    return dirs


def list_assets(kind: str | None = None) -> list[dict]:
    out = []
    for base in asset_dirs():
        shared = base != MY_ASSETS
        for k in ([kind] if kind else ASSET_KINDS):
            d = base / k
            if not d.is_dir():
                continue
            for f in sorted(d.iterdir()):
                if f.is_file() and not f.name.startswith("."):
                    out.append({"kind": k, "name": f.name, "shared": shared,
                                "id": ("shared/" if shared else "my/") + f"{k}/{f.name}",
                                "size": f.stat().st_size})
    return out


def asset_path(asset_id: str) -> Path:
    if not asset_id:
        raise UserError("請先選擇素材（可以到「我的素材」上傳）")
    src, kind, name = asset_id.split("/", 2)
    base = MY_ASSETS if src == "my" else Path(load_settings().get("shared_assets_dir") or "").expanduser()
    p = (base / kind / name).resolve()
    if not str(p).startswith(str(base.resolve())) or not p.exists():
        raise UserError("找不到這個素材，可能已被刪除")
    return p


def pick_upload_or_asset(files_extra: dict, key: str, opts: dict) -> Path:
    """選項可以是「上傳的檔案」或「我的素材」。"""
    if files_extra.get(key):
        return files_extra[key]
    return asset_path(opts.get(key, ""))


def ascii_path(p: Path) -> str:
    """OpenCV 在 Windows 打不開含中文的路徑：換成短路徑，不行就複製到純英文資料夾。"""
    sp = str(p)
    if sp.isascii() or sys.platform != "win32":
        return sp
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(sp, buf, 1024) and buf.value.isascii():
            return buf.value
    except Exception:
        pass
    for base in (tempfile.gettempdir(), os.path.join(os.environ.get("SystemDrive", "C:") + "\\", "ProgramData", "FormatFactory"),
                 os.path.join(os.environ.get("SystemDrive", "C:") + "\\", "Users", "Public", "FormatFactory")):
        if not base.isascii():
            continue
        try:
            os.makedirs(base, exist_ok=True)
            dst = os.path.join(base, "m_" + p.name.encode("ascii", "ignore").decode() or "model.bin")
            if not os.path.exists(dst) or os.path.getsize(dst) != p.stat().st_size:
                shutil.copy(p, dst)
            return dst
        except Exception:
            continue
    return sp

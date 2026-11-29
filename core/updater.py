"""自動更新：下載新版安裝檔 → 關掉程式 → 安裝 → 重新打開。"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from .common import EXTRA_DIRS, UserError, data_dir

STATE = {"status": "idle", "progress": 0.0, "msg": "", "file": "", "name": ""}

MAC_SCRIPT = r'''#!/bin/bash
# 等轉檔工廠關掉 → 用新版取代 → 重新打開
PID="$1"; DMG="$2"; APP="$3"
for i in $(seq 1 120); do kill -0 "$PID" 2>/dev/null || break; sleep 0.5; done
MNT="$(mktemp -d)"
if ! hdiutil attach -nobrowse -noverify -quiet -mountpoint "$MNT" "$DMG"; then open "$DMG"; exit 1; fi
SRC="$(ls -d "$MNT"/*.app | head -1)"
NEW="$APP.new"
rm -rf "$NEW"
if ditto "$SRC" "$NEW"; then
  rm -rf "$APP" && mv "$NEW" "$APP"
else
  rm -rf "$NEW"; hdiutil detach -quiet "$MNT"; open "$DMG"; exit 1
fi
hdiutil detach -quiet "$MNT"
xattr -dr com.apple.quarantine "$APP" 2>/dev/null
rm -f "$DMG"
open "$APP"
'''


def is_offline_build() -> bool:
    return any((d / "models").is_dir() and any((d / "models").iterdir()) for d in EXTRA_DIRS)


def pick_asset(assets: list[dict]) -> dict | None:
    """依這台電腦（Mac／Windows、一般版／離線版）挑對的安裝檔。"""
    if sys.platform == "darwin":
        cands = [a for a in assets if a["name"].endswith(".dmg") and "_Mac_" in a["name"]]
    elif sys.platform == "win32":
        cands = [a for a in assets if a["name"].endswith(".exe") and "_Windows_" in a["name"]]
    else:
        return None
    off = is_offline_build()
    pref = [a for a in cands if ("_Offline" in a["name"]) == off]
    return (pref or cands or [None])[0]


def app_bundle() -> Path | None:
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        p = Path(sys.executable).resolve().parents[2]
        return p if p.suffix == ".app" else None
    return None


def can_auto() -> bool:
    if not getattr(sys, "frozen", False):
        return False
    if sys.platform == "win32":
        return True
    if sys.platform == "darwin":
        app = app_bundle()
        return bool(app and os.access(app.parent, os.W_OK))
    return False


def _download(asset: dict):
    d = data_dir() / "updates"
    d.mkdir(parents=True, exist_ok=True)
    for old in d.iterdir():
        if old.name != asset["name"]:
            try:
                old.unlink()
            except OSError:
                pass
    dst = d / asset["name"]
    if dst.exists() and dst.stat().st_size == asset.get("size"):
        STATE.update(status="ready", progress=1, file=str(dst), msg="下載完成")
        return
    part = dst.with_suffix(dst.suffix + ".part")
    try:
        req = urllib.request.Request(asset["url"], headers={"User-Agent": "FormatFactory"})
        with urllib.request.urlopen(req, timeout=30) as r, open(part, "wb") as f:
            total = int(r.headers.get("Content-Length") or asset.get("size") or 0)
            got, t0 = 0, time.time()
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
                got += len(b)
                if total:
                    sp = got / max(time.time() - t0, 0.1)
                    left = (total - got) / sp if sp else 0
                    STATE.update(progress=got / total,
                                 msg=f"下載中 {got / 1048576:.0f} / {total / 1048576:.0f} MB，約剩 {int(left // 60)} 分 {int(left % 60)} 秒")
        if total and part.stat().st_size != total:
            raise IOError("下載不完整")
        part.replace(dst)
        STATE.update(status="ready", progress=1, file=str(dst), msg="下載完成")
    except Exception as e:  # noqa
        try:
            part.unlink()
        except OSError:
            pass
        STATE.update(status="error", msg=f"下載失敗（{e}），請檢查網路後再試一次")


def start(asset: dict):
    if STATE["status"] == "downloading":
        return
    STATE.update(status="downloading", progress=0, msg="開始下載…", name=asset["name"], file="")
    threading.Thread(target=_download, args=(asset,), daemon=True).start()


def install():
    f = Path(STATE.get("file") or "")
    if STATE["status"] != "ready" or not f.exists():
        raise UserError("新版還沒下載好")
    if sys.platform == "win32":
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen([str(f), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                         creationflags=flags, close_fds=True)
    elif sys.platform == "darwin":
        app = app_bundle()
        if not app:
            raise UserError("找不到程式位置")
        sh = data_dir() / "updates" / "install.sh"
        sh.write_text(MAC_SCRIPT, encoding="utf-8")
        subprocess.Popen(["/bin/bash", str(sh), str(os.getpid()), str(f), str(app)],
                         start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        raise UserError("這台電腦不支援自動更新")
    STATE.update(status="installing", msg="安裝中，程式會自動關閉再重新打開…")
    threading.Thread(target=lambda: (time.sleep(1.2), os._exit(0)), daemon=True).start()

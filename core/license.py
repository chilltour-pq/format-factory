"""激活碼：綁定電腦、永久有效。

機器碼 = 這台電腦的硬體編號經過雜湊後的 16 碼。
激活碼 = 用「授權私鑰」對機器碼簽章（只有管理員手上的私鑰能產生），程式裡只放公鑰來驗證。
"""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from .common import DATA, NO_WINDOW

PUBLIC_KEY = bytes.fromhex("3ee0474a2139bc1a78bb7183f5291ba2756db328133f666c9e196b139b97649e")
REQUIRE_ACTIVATION = False  # 2026-11-29 決定：同事下載後直接能用，不需要激活碼
REVOKED: set[str] = set()  # 停用名單：同事離職時把機器碼加進來，發新版後失效
_LIC = DATA / "license.json"
_KEY_NAMES = ["授權私鑰.pem"]


def _hw_id() -> str:
    try:
        if sys.platform == "darwin":
            out = subprocess.run(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], capture_output=True, text=True).stdout
            for line in out.splitlines():
                if "IOPlatformUUID" in line:
                    return line.split('"')[-2]
        elif sys.platform == "win32":
            out = subprocess.run(["reg", "query", r"HKLM\SOFTWARE\Microsoft\Cryptography", "/v", "MachineGuid"],
                                 capture_output=True, text=True, creationflags=NO_WINDOW).stdout
            return out.strip().split()[-1]
        else:
            for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
                if Path(p).exists():
                    return Path(p).read_text().strip()
    except Exception:
        pass
    import uuid
    return str(uuid.getnode())


def machine_code() -> str:
    h = hashlib.sha256(("FF-v1|" + _hw_id()).encode()).hexdigest().upper()[:16]
    return "-".join(h[i:i + 4] for i in range(0, 16, 4))


def _msg(mc: str) -> bytes:
    return ("FF1|" + mc.replace("-", "").upper()).encode()


def norm_code(code: str) -> str:
    return "".join(ch for ch in code.upper() if ch.isalnum())


def verify(code: str, mc: str | None = None) -> bool:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    mc = mc or machine_code()
    if mc in REVOKED:
        return False
    try:
        c = norm_code(code)
        sig = base64.b32decode(c + "=" * (-len(c) % 8))
        Ed25519PublicKey.from_public_bytes(PUBLIC_KEY).verify(sig, _msg(mc))
        return True
    except Exception:
        return False


def is_activated() -> bool:
    if not REQUIRE_ACTIVATION:
        return True
    try:
        d = json.loads(_LIC.read_text(encoding="utf-8"))
        return verify(d["code"])
    except Exception:
        return False


def activate(code: str) -> bool:
    if verify(code):
        _LIC.write_text(json.dumps({"code": norm_code(code), "machine": machine_code()}), encoding="utf-8")
        return True
    return False


# ---------------------------------------------------------------- 管理員：授權產生器

def private_key_path() -> Path | None:
    for n in _KEY_NAMES:
        p = DATA / n
        if p.exists():
            return p
    return None


def is_admin() -> bool:
    return REQUIRE_ACTIVATION and private_key_path() is not None


def make_code(mc: str) -> str:
    from cryptography.hazmat.primitives import serialization
    p = private_key_path()
    if not p:
        raise PermissionError("這台電腦沒有授權私鑰")
    key = serialization.load_pem_private_key(p.read_bytes(), password=None)
    mc = mc.strip().upper()
    if len(mc.replace("-", "")) != 16:
        raise ValueError("機器碼格式不對，應該是 16 碼，例如 A1B2-C3D4-E5F6-7890")
    if "-" not in mc:
        mc = "-".join(mc[i:i + 4] for i in range(0, 16, 4))
    sig = key.sign(_msg(mc))
    s = base64.b32encode(sig).decode().rstrip("=")
    return "-".join(s[i:i + 6] for i in range(0, len(s), 6))


_LOG = DATA / "授權紀錄.json"


def log_issue(name: str, mc: str, code: str):
    import datetime
    try:
        rows = json.loads(_LOG.read_text(encoding="utf-8"))
    except Exception:
        rows = []
    rows.insert(0, {"name": name, "machine": mc, "code": code, "date": datetime.date.today().isoformat()})
    _LOG.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return rows


def issued() -> list:
    try:
        return json.loads(_LOG.read_text(encoding="utf-8"))
    except Exception:
        return []

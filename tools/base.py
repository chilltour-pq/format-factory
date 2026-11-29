"""工具的共用結構：每個工具 = 一個函式 + 一段介面描述。"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from core.common import UserError, asset_path


@dataclass
class Ctx:
    files: list[Path]
    outdir: Path
    opts: dict
    progress: Callable[[float, str], None]
    extra: dict = field(default_factory=dict)  # 額外上傳的檔案（Logo、片頭…），key = 選項名稱
    notes: list = field(default_factory=list)  # 完成後顯示給使用者的說明

    def o(self, key, default=None):
        v = self.opts.get(key, default)
        return default if v in (None, "") else v

    def oi(self, key, default=0):
        try:
            return int(float(self.o(key, default)))
        except (TypeError, ValueError):
            raise UserError(f"「{key}」要填數字")

    def of(self, key, default=0.0):
        try:
            return float(self.o(key, default))
        except (TypeError, ValueError):
            raise UserError(f"「{key}」要填數字")

    def ob(self, key):
        return bool(self.opts.get(key))

    def asset(self, key) -> Path:
        """選項是素材：優先用這次額外上傳的檔，否則用「我的素材」裡選的。"""
        if self.extra.get(key):
            return self.extra[key]
        return asset_path(self.opts.get(key, ""))

    def note(self, s: str):
        self.notes.append(s)


TOOLS: list[dict] = []


def tool(**meta):
    """註冊工具。meta：id, cat, sub, icon, name, desc, accept, opts, multi, needs, model, star, new"""
    def deco(fn):
        meta["fn"] = fn
        meta.setdefault("opts", [])
        meta.setdefault("sub", "")
        TOOLS.append(meta)
        return fn
    return deco


# -------- 選項小幫手（給介面）

def sel(key, label, choices, default=None, adv=False, show=None):
    d = dict(key=key, label=label, type="select", choices=choices,
             default=default if default is not None else choices[0][0], adv=adv)
    if show:
        d["show"] = show
    return d


def txt(key, label, default="", placeholder="", adv=False, show=None):
    d = dict(key=key, label=label, type="text", default=default, placeholder=placeholder, adv=adv)
    if show:
        d["show"] = show
    return d


def num(key, label, default=0, mn=None, mx=None, adv=False, show=None, step=None):
    d = dict(key=key, label=label, type="number", default=default, min=mn, max=mx, adv=adv)
    if step:
        d["step"] = step
    if show:
        d["show"] = show
    return d


def chk(key, label, default=False, adv=False, show=None):
    d = dict(key=key, label=label, type="checkbox", default=default, adv=adv)
    if show:
        d["show"] = show
    return d


def color(key, label, default="#888888", adv=False):
    return dict(key=key, label=label, type="color", default=default, adv=adv)


def asset_opt(key, label, kind, accept, adv=False, show=None):
    """可以選「我的素材」，也可以當場上傳一個檔。"""
    d = dict(key=key, label=label, type="asset", kind=kind, accept=accept, adv=adv)
    if show:
        d["show"] = show
    return d


PAGES_HINT = "例：1-3,5,8-（8- 代表第 8 頁到最後）"

PDF = ["pdf"]
IMG_IN = ["jpg", "jpeg", "png", "webp", "heic", "heif", "bmp", "gif", "tif", "tiff", "ico", "avif"]
VID_IN = ["mp4", "mov", "m4v", "mkv", "avi", "wmv", "flv", "webm", "3gp", "mts", "m2ts", "ts", "mpg", "mpeg"]
AUD_IN = ["mp3", "m4a", "aac", "wav", "flac", "ogg", "opus", "wma", "amr", "silk", "slk"]
WORD_IN = ["doc", "docx", "odt", "rtf", "txt", "wps", "pages", "html", "htm"]
EXCEL_IN = ["xls", "xlsx", "ods", "csv", "numbers"]
PPT_IN = ["ppt", "pptx", "odp", "key"]
OFFICE_IN = WORD_IN + EXCEL_IN + PPT_IN

"""自動化與整理。"""
from __future__ import annotations

import datetime as dt
import shutil
from pathlib import Path

from core.common import UserError, out_folder
from .base import IMG_IN, VID_IN, Ctx, chk, num, sel, tool, txt

# 手機連線、自動轉檔資料夾是「設定頁」，不是一般工具：介面看到 page 欄位就打開專屬面板
from .base import TOOLS
TOOLS.append(dict(id="phone", cat="auto", icon="📲", name="手機也能用", new=True, page="phone", accept=[], opts=[],
                  desc="同一個 Wi-Fi 下，手機掃 QR Code 就能上傳、轉檔、下載", fn=None))
TOOLS.append(dict(id="watch", cat="auto", icon="📂", name="自動轉檔資料夾", new=True, page="watch", accept=[], opts=[],
                  desc="設好規則，檔案丟進資料夾就自動處理", fn=None))


def shot_time(p: Path) -> dt.datetime:
    try:
        from PIL import Image
        ex = Image.open(p).getexif()
        v = ex.get_ifd(0x8769).get(36867) or ex.get(306)
        if v:
            return dt.datetime.strptime(str(v)[:19], "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass
    return dt.datetime.fromtimestamp(p.stat().st_mtime)


@tool(id="photo_organize", cat="auto", icon="🗓️", name="照片自動整理", new=True, accept=IMG_IN + VID_IN,
      desc="一團的照片依拍攝日期分成 Day1、Day2… 資料夾",
      opts=[sel("style", "資料夾名稱", [("day", "Day1、Day2…"), ("date", "日期（2026-11-29）"), ("both", "Day1_11-29")]),
            txt("name", "最外層資料夾名稱", placeholder="例：PQ1129 照片")])
def photo_organize(c: Ctx):
    items = sorted(((shot_time(f), f) for f in c.files), key=lambda x: x[0])
    first = items[0][0].date()
    root = out_folder(c.outdir, c.o("name", "照片整理"))
    for t, f in items:
        n = (t.date() - first).days + 1
        style = c.o("style", "day")
        sub = {"day": f"Day{n}", "date": t.strftime("%Y-%m-%d"), "both": f"Day{n}_{t:%m-%d}"}[style]
        d = root / sub
        d.mkdir(exist_ok=True)
        dst = d / f.name
        k = 1
        while dst.exists():
            dst = d / f"{f.stem} ({k}){f.suffix}"
            k += 1
        shutil.copy2(f, dst)
    c.note(f"共 {len(items)} 個檔案，分成 {len({x[0].date() for x in items})} 天；沒有拍攝時間的照片用檔案時間")
    return [root]


def dhash(p: Path, size=16):
    from PIL import Image
    from .img import open_image
    im = open_image(p).convert("L").resize((size + 1, size), Image.LANCZOS)
    px = list(im.getdata())
    return int("".join("1" if px[r * (size + 1) + c] > px[r * (size + 1) + c + 1] else "0"
                       for r in range(size) for c in range(size)), 2)


def sharpness(p: Path):
    import cv2
    import numpy as np
    from .img import open_image
    g = np.array(open_image(p).convert("L").resize((600, 600)))
    return cv2.Laplacian(g, cv2.CV_64F).var()


@tool(id="dup_photos", cat="auto", icon="👯", name="挑出重複、相似照片", new=True, accept=IMG_IN,
      desc="連拍的幾乎一樣的照片分成一組，每組留最清楚的一張",
      opts=[sel("level", "多像才算重複", [("12", "很像（連拍）"), ("6", "幾乎一樣"), ("20", "有點像")])])
def dup_photos(c: Ctx):
    th = c.oi("level", 12)
    hs = []
    for i, f in enumerate(c.files):
        c.progress(0.7 * i / len(c.files), f"比對 {f.name}")
        try:
            hs.append((dhash(f), f))
        except Exception:
            pass
    parent = list(range(len(hs)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for i in range(len(hs)):
        for j in range(i + 1, len(hs)):
            if bin(hs[i][0] ^ hs[j][0]).count("1") <= th:
                parent[find(i)] = find(j)
    groups: dict[int, list[Path]] = {}
    for i, (_, f) in enumerate(hs):
        groups.setdefault(find(i), []).append(f)
    root = out_folder(c.outdir, "照片篩選")
    keep, dup = root / "建議保留", root / "重複的（可刪）"
    keep.mkdir()
    dup.mkdir()
    n_dup = 0
    for gi, g in enumerate(groups.values()):
        c.progress(0.7 + 0.3 * gi / len(groups), "挑最清楚的")
        best = max(g, key=sharpness) if len(g) > 1 else g[0]
        for f in g:
            if f is best:
                shutil.copy2(f, keep / f.name)
            else:
                shutil.copy2(f, dup / f.name)
                n_dup += 1
    c.note(f"{len(c.files)} 張裡找到 {n_dup} 張重複，留下 {len(groups)} 張；原本的照片沒有動，請自己確認後再刪")
    return [root]


@tool(id="batch_rename", cat="auto", icon="🔤", name="批次重新命名", new=True, accept=["*"],
      desc="例如「團號_日期_序號.jpg」，任何檔案都可以",
      opts=[txt("pattern", "新檔名格式", "{name}_{n}", placeholder="{name}_{n}"),
            num("start", "序號從幾號開始", 1, 0), num("digits", "序號位數", 3, 1, 6),
            sel("order", "排序依據", [("upload", "放進來的順序"), ("time", "拍攝／修改時間"), ("name", "原檔名")], adv=True)])
def batch_rename(c: Ctx):
    pat = c.o("pattern", "{name}_{n}")
    if "{n}" not in pat and len(c.files) > 1:
        raise UserError("格式裡要有 {n}（序號），不然檔名會重複")
    files = list(c.files)
    if c.o("order") == "time":
        files.sort(key=shot_time)
    elif c.o("order") == "name":
        files.sort(key=lambda p: p.name)
    root = out_folder(c.outdir, "重新命名")
    for i, f in enumerate(files):
        t = shot_time(f)
        new = (pat.replace("{n}", str(c.oi("start", 1) + i).zfill(c.oi("digits", 3)))
               .replace("{name}", f.stem).replace("{date}", t.strftime("%Y%m%d")).replace("{time}", t.strftime("%H%M%S")))
        for ch in '<>:"/\\|?*':
            new = new.replace(ch, "_")
        shutil.copy2(f, root / (new + f.suffix.lower()))
    c.note("可用代號：{n} 序號、{name} 原檔名、{date} 日期、{time} 時間")
    return [root]

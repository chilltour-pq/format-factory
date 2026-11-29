"""1.5 階段 C 批：懶人配方、Excel 批次套印、找大檔案、重複檔案清理、螢幕錄影（介面頁）。"""
from __future__ import annotations

import hashlib
import os
import shutil
import time
from pathlib import Path

from core.common import UserError, human, list_assets, load_settings, out_folder, out_name, tmpdir
from .base import TOOLS, Ctx, chk, num, sel, tool, txt

# ---------------------------------------------------------------- 懶人配方

PRESET_RECIPES = [
    {"name": "照片發 IG：去定位 → 裁 4:5 → 加 Logo", "preset": True, "steps": [
        {"tool": "strip_gps", "opts": {}},
        {"tool": "social_crop", "opts": {"r_4x5": True, "r_1x1": False, "mode": "smart"}},
        {"tool": "add_logo", "opts": {}}]},
    {"name": "掃描檔 → 可搜尋 PDF → 壓縮", "preset": True, "steps": [
        {"tool": "ocr", "opts": {}},
        {"tool": "pdf_compress_lossless", "opts": {}}]},
    {"name": "手機照片 → JPG → 縮小到 2000px", "preset": True, "steps": [
        {"tool": "image_convert", "opts": {"target": "jpg"}},
        {"tool": "image_resize", "opts": {"max_side": 2000, "target": "keep"}}]},
]


def all_recipes() -> list[dict]:
    return PRESET_RECIPES + list(load_settings().get("recipes") or [])


def expand(paths) -> list[Path]:
    out = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            out += sorted(x for x in p.rglob("*") if x.is_file() and not x.name.startswith("."))
        elif p.exists():
            out.append(p)
    return out


def run_steps(steps: list[dict], files: list[Path], outdir: Path, progress, extra=None) -> tuple[list[Path], list[str]]:
    from . import TOOL_MAP
    notes, cur = [], list(files)
    for i, st in enumerate(steps):
        t = TOOL_MAP.get(st.get("tool"))
        if not t or not t.get("fn"):
            raise UserError(f"配方第 {i + 1} 步的功能已不存在，請重新編輯配方")
        acc = t.get("accept") or ["*"]
        if "*" not in acc:
            ok = [f for f in cur if f.suffix.lower().lstrip(".") in acc]
            if not ok:
                raise UserError(f"第 {i + 1} 步「{t['name']}」收不到能處理的檔案（上一步產出的是 "
                                f"{'、'.join(sorted({f.suffix for f in cur})) or '沒有檔案'}）")
            cur = ok
        opts = {o["key"]: o.get("default") for o in t["opts"]}
        opts.update(st.get("opts") or {})
        for o in t["opts"]:  # 素材沒選：用「我的素材」裡的第一個
            if o["type"] == "asset" and not opts.get(o["key"]):
                a = list_assets(o["kind"])
                if not a:
                    raise UserError(f"第 {i + 1} 步「{t['name']}」要用到{o['label']}，請先到「我的素材」上傳")
                opts[o["key"]] = a[0]["id"]
        last = i == len(steps) - 1
        od = outdir if last else tmpdir()
        sub = lambda fr, m="", i=i: progress((i + fr) / len(steps), f"第 {i + 1}/{len(steps)} 步：{t['name']}　{m}")
        ctx = Ctx(files=cur, outdir=od, opts=opts, progress=sub, extra=dict(extra or {}))
        outs = [Path(p) for p in (t["fn"](ctx) or [])]
        notes += [f"{t['name']}：{n}" for n in ctx.notes]
        if last:
            return outs, notes
        cur = expand(outs)
    return cur, notes


@tool(id="recipe_run", cat="auto", icon="🧪", name="懶人配方", new=True, star=True, accept=["*"],
      desc="把好幾個步驟存成一個配方，放檔案按一下全部做完（例：去定位→裁切→加 Logo）",
      opts=[dict(key="recipe", label="選配方", type="recipe")])
def recipe_run(c: Ctx):
    name = c.o("recipe")
    r = next((x for x in all_recipes() if x["name"] == name), None)
    if not r:
        raise UserError("請先選一個配方（可以在「懶人配方」頁面新增自己的）")
    outs, notes = run_steps(r["steps"], c.files, c.outdir, c.progress, c.extra)
    for n in notes:
        c.note(n)
    return outs


# ---------------------------------------------------------------- Excel 批次套印

@tool(id="mail_merge", cat="doc", sub="辦公工具", icon="🖨️", name="Excel 批次套印", new=True, multi=True, accept=["docx", "xlsx", "xls", "csv"],
      desc="一個 Word 範本＋一份名單，每一列自動做出一份（行程確認單、證明、名牌）",
      opts=[txt("name_col", "檔名用哪一欄（不填就用第一欄）", "", placeholder="例如：團號"),
            sel("out", "做成", [("pdf1", "合成一份 PDF（方便一次列印）"), ("pdf", "每人一份 PDF"), ("docx", "每人一份 Word"),
                               ("both", "Word＋PDF 都要")])])
def mail_merge(c: Ctx):
    from docx import Document
    from .doc import soffice_convert
    from .office import load_rows, replace_in_paragraph
    tpl = [f for f in c.files if f.suffix.lower() == ".docx"]
    data = [f for f in c.files if f.suffix.lower() in (".xlsx", ".xls", ".csv")]
    if len(tpl) != 1 or len(data) != 1:
        raise UserError("請放一個 Word 範本（.docx）＋ 一個名單（Excel 或 CSV）")
    table = [r for r in load_rows(data[0])[0][1] if any(v not in (None, "") for v in r)]
    if len(table) < 2:
        raise UserError("名單至少要有標題列＋一列資料")
    head, rows = [fmt_cell(h) for h in table[0]], table[1:]
    rows = [r for r in rows if any(str(v).strip() for v in r)]
    if not rows:
        raise UserError("名單裡沒有資料")
    probe = Document(tpl[0])
    alltext = "\n".join(p.text for p in iter_paragraphs(probe))
    used = [h for h in head if h and "{{" + h + "}}" in alltext]
    if not used:
        raise UserError("Word 範本裡找不到任何 {{欄位名稱}}。請在範本裡要填的地方打上例如 {{姓名}}、{{團號}}，"
                        f"名稱要跟名單第一列一樣。名單的欄位有：{'、'.join(h for h in head if h)}")
    nc = c.o("name_col") or head[0]
    if nc not in head:
        raise UserError(f"名單裡沒有「{nc}」這一欄")
    want = c.o("out", "pdf1")
    folder = tmpdir() if want == "pdf1" else out_folder(c.outdir, f"{tpl[0].stem}_套印")
    docs = []
    for i, r in enumerate(rows):
        c.progress(0.7 * i / len(rows), f"第 {i + 1}/{len(rows)} 份")
        rec = {h: fmt_cell(v) for h, v in zip(head, r)}
        d = Document(tpl[0])
        pairs = [("{{" + h + "}}", rec.get(h, "")) for h in used]
        for p in iter_paragraphs(d):
            replace_in_paragraph(p, pairs)
        nm = safe(rec.get(nc) or f"{i + 1:03d}")
        dst = out_name(folder, f"{i + 1:03d}_{nm}", "docx")
        d.save(dst)
        docs.append(dst)
    missing = [h for h in head if h and h not in used]
    if missing:
        c.note(f"名單裡這些欄位範本沒用到：{'、'.join(missing)}")
    if want == "docx":
        return [folder]
    c.progress(0.75, "轉成 PDF")
    pdfs = []
    for i, d in enumerate(docs):
        c.progress(0.75 + 0.2 * i / len(docs), f"轉 PDF {i + 1}/{len(docs)}")
        pdfs.append(soffice_convert(d, folder, "pdf"))
    if want in ("pdf", "pdf1"):
        for d in docs:
            d.unlink(missing_ok=True)
    if want == "pdf1":
        import fitz
        out = fitz.open()
        for p in sorted(pdfs):
            with fitz.open(p) as x:
                out.insert_pdf(x)
        dst = out_name(c.outdir, f"{tpl[0].stem}_套印_{len(rows)}份", "pdf")
        out.save(dst, garbage=3, deflate=True)
        return [dst]
    c.note(f"共 {len(rows)} 份")
    return [folder]


def iter_paragraphs(doc):
    yield from doc.paragraphs
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                yield from cell.paragraphs
    for s in doc.sections:
        for part in (s.header, s.footer):
            if part.is_linked_to_previous:  # 沒有自己的頁首頁尾：不要碰，碰了會新建一個空的
                continue
            yield from part.paragraphs
            for t in part.tables:
                for row in t.rows:
                    for cell in row.cells:
                        yield from cell.paragraphs


def fmt_cell(v) -> str:
    import datetime as dt
    if v is None:
        return ""
    if isinstance(v, dt.datetime):
        return v.strftime("%Y/%m/%d") if (v.hour, v.minute) == (0, 0) else v.strftime("%Y/%m/%d %H:%M")
    if isinstance(v, dt.date):
        return v.strftime("%Y/%m/%d")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def safe(s: str) -> str:
    return "".join("_" if ch in '\\/:*?"<>|\n\r\t' else ch for ch in str(s)).strip()[:40] or "無名"


# ---------------------------------------------------------------- 找出大檔案

SKIP_DIRS = {".git", "node_modules", "$RECYCLE.BIN", "System Volume Information", ".Trash", "Library", "AppData"}


def walk(root: Path, progress, skip_hidden=True):
    n = 0
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS and not (skip_hidden and d.startswith("."))]
        for fn in fns:
            if skip_hidden and fn.startswith("."):
                continue
            p = Path(dp) / fn
            try:
                st = p.stat()
            except OSError:
                continue
            if not p.is_file() or p.is_symlink():
                continue
            n += 1
            if n % 500 == 0:
                progress(0.05, f"已掃描 {n:,} 個檔案…")
            yield p, st


def folder_opt(key="folder", label="要檢查的資料夾"):
    return dict(key=key, label=label, type="folder", default="")


def need_folder(c: Ctx) -> Path:
    raw = (c.o("folder") or "").strip().strip('"')
    if not raw:
        raise UserError("請先選擇要檢查的資料夾")
    p = Path(os.path.expanduser(raw))
    if not p.is_dir():
        raise UserError(f"找不到資料夾：{raw}")
    return p


@tool(id="big_files", cat="auto", icon="🐘", name="找出大檔案", new=True, nofiles=True, accept=[],
      desc="電腦快滿了？列出某個資料夾裡最佔空間的檔案和資料夾",
      opts=[folder_opt(), num("min_mb", "只列大於幾 MB", 100, 1, 100000), num("top", "最多列幾個", 200, 10, 5000)])
def big_files(c: Ctx):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    root = need_folder(c)
    lim = c.of("min_mb", 100) * 1024 * 1024
    big, dirs, total, n = [], {}, 0, 0
    for p, st in walk(root, c.progress):
        n += 1
        total += st.st_size
        rel = p.parent.relative_to(root)
        top = rel.parts[0] if rel.parts else "（最上層的檔案）"
        dirs[top] = dirs.get(top, 0) + st.st_size
        if st.st_size >= lim:
            big.append((st.st_size, p, st.st_mtime))
    big.sort(reverse=True)
    big = big[:c.oi("top", 200)]
    wb = Workbook()
    ws = wb.active
    ws.title = "大檔案"
    ws.append(["大小", "MB", "檔名", "類型", "最後修改", "所在資料夾"])
    for s, p, m in big:
        ws.append([human(s), round(s / 1048576, 1), p.name, p.suffix.lower(), time.strftime("%Y/%m/%d", time.localtime(m)), str(p.parent)])
    ws2 = wb.create_sheet("各資料夾")
    ws2.append(["資料夾", "大小", "GB"])
    for k, v in sorted(dirs.items(), key=lambda x: -x[1]):
        ws2.append([k, human(v), round(v / 1073741824, 2)])
    for w in (ws, ws2):
        for cell in w[1]:
            cell.font = Font(bold=True)
        for col, wd in zip("ABCDEF", (12, 10, 40, 8, 12, 60)):
            w.column_dimensions[col].width = wd
    dst = out_name(c.outdir, f"大檔案報告_{root.name or '磁碟'}", "xlsx")
    wb.save(dst)
    c.note(f"掃描 {n:,} 個檔案，共 {human(total)}；大於 {c.o('min_mb')} MB 的有 {len(big)} 個，"
           f"加起來 {human(sum(b[0] for b in big))}。這個功能只列清單，不會刪任何檔案")
    return [dst]


# ---------------------------------------------------------------- 重複檔案清理

def sha1(p: Path, head_only=False) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        if head_only:
            h.update(f.read(65536))
        else:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
    return h.hexdigest()


@tool(id="dup_files", cat="auto", icon="🧹", name="重複檔案清理", new=True, nofiles=True, accept=[],
      desc="找出內容完全一樣的檔案（不管檔名），多的移到「重複檔案」資料夾，確認後再自己刪",
      opts=[folder_opt(), num("min_kb", "忽略小於幾 KB 的檔案", 10, 0, 1000000),
            sel("action", "找到之後", [("report", "只列清單，不動檔案"), ("move", "把多的移到「重複檔案」資料夾（每組留一份）")]),
            sel("keep", "每組留哪一份", [("old", "最早的那份"), ("short", "路徑最短的那份"), ("new", "最新的那份")])])
def dup_files(c: Ctx):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    root = need_folder(c)
    lim = c.of("min_kb", 10) * 1024
    by_size: dict[int, list] = {}
    trash = root / "重複檔案"
    for p, st in walk(root, c.progress):
        if st.st_size >= max(lim, 1) and trash not in p.parents:
            by_size.setdefault(st.st_size, []).append((p, st.st_mtime))
    cands = [v for v in by_size.values() if len(v) > 1]
    groups, k, tot = [], 0, sum(len(v) for v in cands)
    for v in cands:
        heads: dict[str, list] = {}
        for p, m in v:
            k += 1
            if k % 50 == 0:
                c.progress(0.1 + 0.8 * k / max(tot, 1), f"比對內容 {k}/{tot}")
            try:
                heads.setdefault(sha1(p, True), []).append((p, m))
            except OSError:
                pass
        for hv in heads.values():
            if len(hv) < 2:
                continue
            full: dict[str, list] = {}
            for p, m in hv:
                try:
                    full.setdefault(sha1(p), []).append((p, m))
                except OSError:
                    pass
            groups += [g for g in full.values() if len(g) > 1]
    keep = c.o("keep", "old")
    key = {"old": lambda x: x[1], "new": lambda x: -x[1], "short": lambda x: (len(str(x[0])), x[1])}[keep]
    wb = Workbook()
    ws = wb.active
    ws.title = "重複檔案"
    ws.append(["組別", "處理", "大小", "檔名", "所在資料夾", "最後修改"])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    saved, moved = 0, 0
    fill = PatternFill("solid", fgColor="EEF4E8")
    for gi, g in enumerate(sorted(groups, key=lambda g: -g[0][0].stat().st_size), 1):
        g.sort(key=key)
        size = g[0][0].stat().st_size
        saved += size * (len(g) - 1)
        for j, (p, m) in enumerate(g):
            act = "保留" if j == 0 else ("已移到「重複檔案」" if c.o("action") == "move" else "可刪")
            ws.append([gi, act, human(size), p.name, str(p.parent), time.strftime("%Y/%m/%d %H:%M", time.localtime(m))])
            if j == 0:
                for cell in ws[ws.max_row]:
                    cell.fill = fill
            elif c.o("action") == "move":
                rel = p.relative_to(root)
                dst = trash / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists():
                    dst = dst.with_name(f"{dst.stem}_{gi}{dst.suffix}")
                shutil.move(str(p), dst)
                moved += 1
    for col, wd in zip("ABCDEF", (6, 18, 10, 40, 60, 16)):
        ws.column_dimensions[col].width = wd
    dst = out_name(c.outdir, f"重複檔案報告_{root.name or '磁碟'}", "xlsx")
    wb.save(dst)
    if not groups:
        c.note("沒有找到內容完全一樣的檔案 🎉")
    elif c.o("action") == "move":
        c.note(f"找到 {len(groups)} 組，已把 {moved} 個多的檔案移到「{trash}」，可省 {human(saved)}。"
               "確認沒問題後，再自己把那個資料夾刪掉")
    else:
        c.note(f"找到 {len(groups)} 組重複，刪掉多的可省 {human(saved)}。檔案都沒有動")
    return [dst]


# ---------------------------------------------------------------- 螢幕錄影（介面頁，錄影由 app.py 控制）

TOOLS.append(dict(id="screen_record", cat="vid", sub="剪輯", icon="⏺️", name="螢幕錄影", new=True, page="record", accept=[], opts=[],
                  desc="把螢幕操作錄成 MP4，做教學影片、系統操作說明", fn=None))
TOOLS.append(dict(id="recipes_page", cat="auto", icon="📝", name="編輯懶人配方", new=True, page="recipes", accept=[], opts=[],
                  desc="新增、修改自己的配方", fn=None))

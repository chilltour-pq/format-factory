"""PDF 工具箱。"""
from __future__ import annotations

import difflib
import shutil
import tempfile
from pathlib import Path

from core.common import (FONT_REG, UserError, hex_rgb, human, out_folder, out_name, parse_groups,
                         parse_pages, tmpdir)
from .base import IMG_IN, PAGES_HINT, PDF, Ctx, asset_opt, chk, color, num, sel, tool, txt

CJK = "ntc"  # 文件中註冊的思源黑體名稱


def open_pdf(path: Path, ctx: Ctx | None = None):
    import pymupdf
    try:
        doc = pymupdf.open(path)
    except Exception:
        raise UserError(f"「{path.name}」打不開，可能不是 PDF 或檔案損壞")
    if doc.needs_pass:
        pw = (ctx.opts.get("_password") if ctx else "") or ""
        if not pw or not doc.authenticate(pw):
            raise UserError(f"「{path.name}」有密碼保護，請輸入密碼" + ("（剛剛的密碼不對）" if pw else ""),
                            code="need_password")
    return doc


def save_pdf(doc, path: Path):
    doc.save(path, garbage=4, deflate=True)
    doc.close()


def font():
    import pymupdf
    return pymupdf.Font(fontfile=str(FONT_REG))


_SUBSETS: dict = {}


def font_buf(text: str) -> bytes:
    """只把用到的字放進 PDF（完整中文字型 16 MB，子集只有幾 KB）。"""
    import io
    from fontTools import subset
    chars = frozenset(text) | frozenset(" 0123456789/-.:()")
    if chars not in _SUBSETS:
        opt = subset.Options()
        opt.name_IDs, opt.notdef_outline, opt.layout_features = ["*"], True, ["*"]
        opt.retain_gids = True  # 保留字形編號，PDF 裡的中文才不會亂掉
        f = subset.load_font(str(FONT_REG), opt)
        sub = subset.Subsetter(opt)
        sub.populate(text="".join(chars))
        sub.subset(f)
        buf = io.BytesIO()
        f.save(buf)
        _SUBSETS[chars] = buf.getvalue()
    return _SUBSETS[chars]


def add_font(page, text: str = ""):
    page.insert_font(fontname=CJK, fontbuffer=font_buf(text))


# ---------------------------------------------------------------- 壓縮

@tool(id="pdf_compress_lossless", cat="pdf", sub="壓縮", icon="💎", name="PDF 無損壓縮", star=True, accept=PDF,
      desc="畫質、文字完全不變，只整理檔案結構讓它變小",
      opts=[chk("strip_meta", "順便清除隱藏的編輯紀錄資訊", True),
            ])
def pdf_compress_lossless(c: Ctx):
    res = []
    for f in c.files:
        before = f.stat().st_size
        tmp = tmpdir()
        c.progress(0.1, f"整理結構 {f.name}")
        a = tmp / "a.pdf"
        doc = open_pdf(f, c)
        if c.ob("strip_meta"):
            doc.del_xml_metadata()
        doc.save(a, garbage=4, deflate=True, deflate_images=True, deflate_fonts=True, clean=True, use_objstms=1)
        doc.close()
        best = a
        after = best.stat().st_size
        dst = out_name(c.outdir, f.stem + "_無損壓縮", "pdf")
        if after >= before:
            shutil.copy(f, dst)
            c.note(f"{f.name}：原檔已經很精簡，無損方式壓不下去（{human(before)}）")
        else:
            shutil.copy(best, dst)
            c.note(f"{f.name}：{human(before)} → {human(after)}（省 {100 - after * 100 / before:.0f}%），畫質不變")
        shutil.rmtree(tmp, ignore_errors=True)
        res.append(dst)
    return res


def strong_compress(src: Path, dst: Path, dpi=150, q=75, gray=False, ctx=None) -> tuple[int, int]:
    before = src.stat().st_size
    doc = open_pdf(src, ctx)
    doc.rewrite_images(dpi_threshold=dpi + 10, dpi_target=dpi, quality=q, lossy=True, lossless=True,
                       bitonal=True, color=True, gray=True, set_to_gray=gray)
    tmp = tmpdir() / "x.pdf"
    doc.save(tmp, garbage=4, deflate=True, clean=True, use_objstms=1)
    doc.close()
    after = tmp.stat().st_size
    shutil.copy(tmp if after < before else src, dst)
    return before, min(after, before)


@tool(id="pdf_compress_strong", cat="pdf", sub="壓縮", icon="🗜️", name="PDF 強力壓縮", accept=PDF,
      desc="照片降解析度，檔案小很多（照片會稍微變糊）",
      opts=[sel("dpi", "照片清晰度", [("200", "清楚"), ("150", "一般（推薦）"), ("110", "螢幕看"), ("72", "最小")], "150"),
            num("quality", "照片品質（1-100）", 75, 1, 100, adv=True),
            chk("gray", "照片轉黑白", False, adv=True)])
def pdf_compress_strong(c: Ctx):
    res = []
    for f in c.files:
        c.progress(0.2, f"重壓照片 {f.name}")
        dst = out_name(c.outdir, f.stem + "_強力壓縮", "pdf")
        b, a = strong_compress(f, dst, c.oi("dpi", 150), c.oi("quality", 75), c.ob("gray"), c)
        c.note(f"{f.name}：{human(b)} → {human(a)}（省 {100 - a * 100 / b:.0f}%）")
        res.append(dst)
    return res


# ---------------------------------------------------------------- 合併、分割、頁面

@tool(id="pdf_merge", cat="pdf", sub="頁面", icon="➕", name="合併 PDF", accept=PDF + IMG_IN, multi=True,
      desc="多份 PDF（也可夾圖片）依序合成一份，可拖拉調整順序",
      opts=[txt("name", "合併後檔名", placeholder="合併")])
def pdf_merge(c: Ctx):
    import pymupdf
    if len(c.files) < 2:
        raise UserError("合併至少要放 2 個檔案")
    out = pymupdf.open()
    toc = []
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f"加入 {f.name}")
        start = len(out)
        if f.suffix.lower() == ".pdf":
            src = open_pdf(f, c)
            out.insert_pdf(src)
            src.close()
        else:
            from .img import img_to_pdf_bytes
            out.insert_pdf(pymupdf.open("pdf", img_to_pdf_bytes(f)))
        toc.append([1, f.stem, start + 1])
    out.set_toc(toc)
    dst = out_name(c.outdir, Path(c.o("name", "合併")).stem, "pdf")
    save_pdf(out, dst)
    return [dst]


@tool(id="pdf_split", cat="pdf", sub="頁面", icon="✂️", name="分割 PDF", accept=PDF,
      desc="一頁一檔、每 N 頁一檔，或自訂範圍",
      opts=[sel("mode", "分割方式", [("each", "每一頁一個檔"), ("every", "每 N 頁一個檔"), ("ranges", "自訂範圍")]),
            num("every", "每幾頁一個檔", 2, 1, show="mode=every"),
            txt("ranges", "自訂範圍（用分號隔開每一份）", placeholder="例：1-3;4-10;11-", show="mode=ranges")])
def pdf_split(c: Ctx):
    import pymupdf
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        n = len(doc)
        mode = c.o("mode", "each")
        if mode == "each":
            groups = [[i] for i in range(n)]
        elif mode == "every":
            k = max(1, c.oi("every", 1))
            groups = [list(range(i, min(i + k, n))) for i in range(0, n, k)]
        else:
            groups = parse_groups(c.o("ranges", ""), n)
            if not groups:
                raise UserError("請填寫要怎麼分，例如：1-3;4-10;11-")
        folder = out_folder(c.outdir, f"{f.stem}_分割")
        for gi, g in enumerate(groups):
            c.progress(gi / len(groups), f"第 {gi + 1} 份")
            part = pymupdf.open()
            for p in g:
                part.insert_pdf(doc, from_page=p, to_page=p)
            if len(g) == 1:
                label = f"第{g[0] + 1}頁"
            elif g == list(range(g[0], g[-1] + 1)):
                label = f"第{g[0] + 1}-{g[-1] + 1}頁"
            else:
                label = f"第{gi + 1}份"
            part.save(folder / f"{f.stem}_{label}.pdf", garbage=3, deflate=True)
            part.close()
        doc.close()
        res.append(folder)
    return res


def _select(c: Ctx, suffix, pick):
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        s = pick(doc)
        if not s:
            raise UserError("這樣會一頁都不剩，請檢查頁碼")
        doc.select(s)
        dst = out_name(c.outdir, f.stem + suffix, "pdf")
        save_pdf(doc, dst)
        res.append(dst)
    return res


@tool(id="pdf_extract", cat="pdf", sub="頁面", icon="📑", name="擷取頁面", accept=PDF, desc="只拿出指定幾頁成為新檔",
      opts=[txt("pages", "要拿出的頁", placeholder=PAGES_HINT)])
def pdf_extract(c: Ctx):
    if not c.o("pages"):
        raise UserError("請填要拿出的頁碼")
    return _select(c, "_擷取", lambda d: parse_pages(c.o("pages"), len(d)))


@tool(id="pdf_delete", cat="pdf", sub="頁面", icon="🗑️", name="刪除頁面", accept=PDF, desc="刪掉不要的頁",
      opts=[txt("pages", "要刪除的頁", placeholder=PAGES_HINT)])
def pdf_delete(c: Ctx):
    if not c.o("pages"):
        raise UserError("請填要刪除的頁碼")

    def pick(d):
        kill = set(parse_pages(c.o("pages"), len(d)))
        return [i for i in range(len(d)) if i not in kill]
    return _select(c, "_刪頁", pick)


@tool(id="pdf_reorder", cat="pdf", sub="頁面", icon="🔀", name="重新排列頁面", accept=PDF, desc="自訂頁面順序（也能複製某頁）",
      opts=[txt("order", "新順序", placeholder="例：3,1,2,4-（第 3 頁放最前面）")])
def pdf_reorder(c: Ctx):
    if not c.o("order"):
        raise UserError("請填新的頁面順序，例如 3,1,2,4-")
    return _select(c, "_重排", lambda d: parse_pages(c.o("order"), len(d)))


@tool(id="pdf_reverse", cat="pdf", sub="頁面", icon="🔃", name="頁面反序", accept=PDF, desc="最後一頁變第一頁（掃描順序反了時用）")
def pdf_reverse(c: Ctx):
    return _select(c, "_反序", lambda d: list(range(len(d) - 1, -1, -1)))


@tool(id="pdf_rotate", cat="pdf", sub="頁面", icon="🔄", name="旋轉頁面", accept=PDF, desc="轉正橫的、倒的頁面",
      opts=[sel("angle", "方向", [("90", "順時針 90°"), ("270", "逆時針 90°"), ("180", "180°")]),
            txt("pages", "哪幾頁（留空＝全部）", placeholder=PAGES_HINT)])
def pdf_rotate(c: Ctx):
    ang = c.oi("angle", 90)
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        for p in parse_pages(c.o("pages", ""), len(doc)):
            doc[p].set_rotation((doc[p].rotation + ang) % 360)
        dst = out_name(c.outdir, f.stem + "_旋轉", "pdf")
        save_pdf(doc, dst)
        res.append(dst)
    return res


@tool(id="pdf_insert_blank", cat="pdf", sub="頁面", icon="📃", name="插入空白頁", accept=PDF, desc="在指定位置插入空白頁",
      opts=[num("after", "插在第幾頁後面（0＝最前面）", 0, 0), num("count", "插幾頁", 1, 1)])
def pdf_insert_blank(c: Ctx):
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        after = c.oi("after", 0)
        if not 0 <= after <= len(doc):
            raise UserError(f"這份 PDF 只有 {len(doc)} 頁")
        ref = doc[max(after - 1, 0)].rect
        for _ in range(c.oi("count", 1)):
            doc.new_page(pno=after, width=ref.width, height=ref.height)
        dst = out_name(c.outdir, f.stem + "_插頁", "pdf")
        save_pdf(doc, dst)
        res.append(dst)
    return res


@tool(id="pdf_nup", cat="pdf", sub="頁面", icon="🗒️", name="多頁印一張", new=True, accept=PDF,
      desc="2 合 1、4 合 1 列印排版，省紙",
      opts=[sel("n", "每張放幾頁", [("2", "2 合 1"), ("4", "4 合 1"), ("6", "6 合 1"), ("9", "9 合 1")]),
            sel("paper", "紙張", [("a4", "A4"), ("letter", "Letter")]),
            chk("border", "每頁加細框線", True, adv=True)])
def pdf_nup(c: Ctx):
    import pymupdf
    n = c.oi("n", 2)
    cols, rows = {2: (2, 1), 4: (2, 2), 6: (3, 2), 9: (3, 3)}[n]
    W, H = pymupdf.paper_size(c.o("paper", "a4"))
    if cols > rows:  # 2 合 1、6 合 1 用橫式
        W, H = H, W
    res = []
    for f in c.files:
        src = open_pdf(f, c)
        out = pymupdf.open()
        m, gap = 18, 10
        cw = (W - 2 * m - (cols - 1) * gap) / cols
        ch = (H - 2 * m - (rows - 1) * gap) / rows
        for i in range(len(src)):
            if i % n == 0:
                page = out.new_page(width=W, height=H)
            k = i % n
            r, col = divmod(k, cols)
            rect = pymupdf.Rect(m + col * (cw + gap), m + r * (ch + gap), m + col * (cw + gap) + cw, m + r * (ch + gap) + ch)
            page.show_pdf_page(rect, src, i, keep_proportion=True)
            if c.ob("border"):
                page.draw_rect(rect, color=(0.75, 0.75, 0.75), width=0.5)
        dst = out_name(c.outdir, f.stem + f"_{n}合1", "pdf")
        save_pdf(out, dst)
        src.close()
        res.append(dst)
    return res


# ---------------------------------------------------------------- 加工

@tool(id="pdf_watermark", cat="pdf", sub="加工", icon="💧", name="加浮水印", accept=PDF,
      desc="文字或 Logo 浮水印（支援中文）",
      opts=[sel("mode", "浮水印類型", [("text", "文字"), ("logo", "Logo 圖片")]),
            txt("text", "浮水印文字", placeholder="例：內部資料 請勿外傳", show="mode=text"),
            asset_opt("logo", "Logo", "logo", ["png", "jpg", "jpeg", "webp"], show="mode=logo"),
            sel("layout", "排列", [("diagonal", "斜放中間"), ("tile", "滿版重複"), ("center", "水平中間"), ("corner", "右下角")]),
            num("opacity", "透明度 %（越小越淡）", 20, 1, 100),
            num("size", "大小（文字字級／Logo 寬度 %）", 48, 5, 300, adv=True),
            color("color", "文字顏色", "#8a8f98", adv=True)])
def pdf_watermark(c: Ctx):
    import pymupdf
    from PIL import Image
    mode = c.o("mode", "text")
    opacity = c.of("opacity", 20) / 100
    layout = c.o("layout", "diagonal")
    res = []
    if mode == "text":
        text = (c.o("text") or "").strip()
        if not text:
            raise UserError("請填浮水印文字")
        size = c.of("size", 48)
        rgb = hex_rgb(c.o("color"))
        fnt = font()
        tw = fnt.text_length(text, fontsize=size)
    else:
        logo = c.asset("logo")
        im = Image.open(logo).convert("RGBA")
        a = im.getchannel("A").point(lambda v: int(v * opacity))
        im.putalpha(a)
        lp = tmpdir() / "logo.png"
        im.save(lp)
        ratio = im.height / im.width
    for f in c.files:
        doc = open_pdf(f, c)
        for i, page in enumerate(doc):
            c.progress(i / len(doc), f"第 {i + 1} 頁")
            r = page.rect
            if mode == "text":
                add_font(page, text)
                spots = []
                if layout == "tile":
                    for y in range(int(size * 2), int(r.height + size), int(size * 4)):
                        for x in range(-int(tw / 2), int(r.width), int(tw + size * 2)):
                            spots.append(pymupdf.Point(x, y))
                elif layout == "corner":
                    s2 = size / 3
                    spots.append(pymupdf.Point(r.width - fnt.text_length(text, fontsize=s2) - 24, r.height - 24))
                else:
                    spots.append(pymupdf.Point(r.width / 2 - tw / 2, r.height / 2 + size / 3))
                for pt in spots:
                    fs = size / 3 if layout == "corner" else size
                    morph = None
                    if layout in ("diagonal", "tile"):
                        morph = (pymupdf.Point(pt.x + tw / 2, pt.y - size / 3), pymupdf.Matrix(35))
                    page.insert_text(pt, text, fontsize=fs, fontname=CJK, color=rgb,
                                     fill_opacity=opacity, stroke_opacity=opacity, morph=morph, overlay=True)
            else:
                w = r.width * c.of("size", 30) / 100
                h = w * ratio
                rects = []
                if layout == "tile":
                    for y in range(0, int(r.height), int(h * 2.2) or 1):
                        for x in range(0, int(r.width), int(w * 1.6) or 1):
                            rects.append(pymupdf.Rect(x, y, x + w, y + h))
                elif layout == "corner":
                    w2, h2 = w / 2, h / 2
                    rects.append(pymupdf.Rect(r.width - w2 - 24, r.height - h2 - 24, r.width - 24, r.height - 24))
                else:
                    rects.append(pymupdf.Rect((r.width - w) / 2, (r.height - h) / 2, (r.width + w) / 2, (r.height + h) / 2))
                for rc in rects:
                    page.insert_image(rc, filename=str(lp), overlay=True,
                                      rotate=0 if layout != "diagonal" else 0)
        dst = out_name(c.outdir, f.stem + "_浮水印", "pdf")
        save_pdf(doc, dst)
        res.append(dst)
    return res


@tool(id="pdf_page_numbers", cat="pdf", sub="加工", icon="#️⃣", name="加頁碼", accept=PDF, desc="自動在每頁加上頁碼",
      opts=[sel("position", "位置", [("bc", "下方置中"), ("br", "右下"), ("bl", "左下"), ("tc", "上方置中"), ("tr", "右上")]),
            txt("format", "格式（{n}＝頁碼，{total}＝總頁數）", "{n} / {total}"),
            num("skip", "前面跳過幾頁不編（例如封面）", 0, 0),
            num("start", "從幾號開始", 1, adv=True), num("size", "字體大小", 10, 6, 40, adv=True)])
def pdf_page_numbers(c: Ctx):
    fmt = c.o("format", "{n} / {total}")
    pos = c.o("position", "bc")
    size, start, skip = c.of("size", 10), c.oi("start", 1), c.oi("skip", 0)
    fnt = font()
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        total = len(doc) - skip + start - 1
        alltext = fmt + "".join(str(k) for k in range(10))
        for i, page in enumerate(doc):
            if i < skip:
                continue
            add_font(page, alltext)
            s = fmt.replace("{n}", str(i - skip + start)).replace("{total}", str(total))
            w = fnt.text_length(s, fontsize=size)
            r, m = page.rect, 28
            x = {"l": m, "c": (r.width - w) / 2, "r": r.width - m - w}[pos[1]]
            y = m + size if pos[0] == "t" else r.height - m
            page.insert_text((x, y), s, fontsize=size, fontname=CJK, color=(0.25, 0.25, 0.25))
        dst = out_name(c.outdir, f.stem + "_頁碼", "pdf")
        save_pdf(doc, dst)
        res.append(dst)
    return res


@tool(id="pdf_stamp", cat="pdf", sub="加工", icon="🖋️", name="蓋章／簽名", new=True, accept=PDF,
      desc="印章、手寫簽名放到指定頁面的指定位置",
      opts=[asset_opt("stamp", "印章或簽名圖", "stamp", ["png", "jpg", "jpeg", "webp", "heic"]),
            txt("pages", "蓋在哪幾頁（留空＝最後一頁）", placeholder="例：1,3 或 1-"),
            sel("position", "位置", [("br", "右下"), ("bc", "下方置中"), ("bl", "左下"), ("tr", "右上"), ("custom", "自訂")]),
            num("width", "寬度（公分）", 4, 0.5, 20, step=0.5),
            num("x", "距離左邊 %", 70, 0, 100, show="position=custom"),
            num("y", "距離上方 %", 80, 0, 100, show="position=custom"),
            chk("remove_white", "去掉白色背景（手機拍的簽名、印章用）", True)])
def pdf_stamp(c: Ctx):
    from .img import open_image, remove_white
    im = open_image(c.asset("stamp")).convert("RGBA")
    if c.ob("remove_white"):
        im = remove_white(im)
    sp = tmpdir() / "stamp.png"
    im.save(sp)
    import pymupdf
    w = c.of("width", 4) / 2.54 * 72
    h = w * im.height / im.width
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        pages = parse_pages(c.o("pages"), len(doc)) if c.o("pages") else [len(doc) - 1]
        for p in pages:
            r = doc[p].rect
            m = 36
            pos = c.o("position", "br")
            if pos == "custom":
                x0, y0 = r.width * c.of("x", 70) / 100, r.height * c.of("y", 80) / 100
            else:
                x0 = {"l": m, "c": (r.width - w) / 2, "r": r.width - m - w}[pos[1]]
                y0 = m if pos[0] == "t" else r.height - m - h
            doc[p].insert_image(pymupdf.Rect(x0, y0, x0 + w, y0 + h), filename=str(sp), overlay=True)
        dst = out_name(c.outdir, f.stem + "_已蓋章", "pdf")
        save_pdf(doc, dst)
        res.append(dst)
    return res


@tool(id="pdf_compare", cat="pdf", sub="加工", icon="🔍", name="PDF 兩版比對", new=True, accept=PDF, multi=True, exact=2,
      desc="放入舊版、新版：刪掉的字標紅、新增的標綠，另出差異報告",
      opts=[])
def pdf_compare(c: Ctx):
    import pymupdf
    if len(c.files) != 2:
        raise UserError("請放 2 份 PDF：第 1 份是舊版，第 2 份是新版（可拖拉調整順序）")
    old_p, new_p = c.files

    def chars(doc):
        seq = []
        for pno, page in enumerate(doc):
            d = page.get_text("rawdict")
            for b in d["blocks"]:
                for ln in b.get("lines", []):
                    for sp in ln["spans"]:
                        for ch in sp["chars"]:
                            if ch["c"].strip():
                                seq.append((ch["c"], pno, pymupdf.Rect(ch["bbox"])))
        return seq

    a_doc, b_doc = open_pdf(old_p, c), open_pdf(new_p, c)
    c.progress(0.1, "讀取文字")
    A, B = chars(a_doc), chars(b_doc)
    if not A or not B:
        raise UserError("其中一份 PDF 讀不到文字（可能是掃描檔），請先用「掃描檔辨識文字」處理再比對")
    c.progress(0.3, "比對中")

    def tokens(seq):
        """數字、英文連在一起算一個詞，中文一個字一個詞，比對結果才好讀。"""
        out = []
        for i, (ch, _, _) in enumerate(seq):
            w = ch.isascii() and (ch.isalnum() or ch in ".,%$")
            if w and out and out[-1][2] and out[-1][1] == i:
                out[-1] = (out[-1][0] + ch, i + 1, True)
            else:
                out.append((ch, i + 1, w))
        res, start = [], 0
        for txt_, end, _ in out:
            res.append((txt_, start, end))
            start = end
        return res
    TA, TB = tokens(A), tokens(B)
    sm = difflib.SequenceMatcher(None, [t[0] for t in TA], [t[0] for t in TB], autojunk=False)
    ops = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        a1 = TA[i1][1] if i1 < len(TA) else len(A)
        a2 = TA[i2 - 1][2] if i2 > i1 else a1
        b1 = TB[j1][1] if j1 < len(TB) else len(B)
        b2 = TB[j2 - 1][2] if j2 > j1 else b1
        ops.append((tag, a1, a2, b1, b2))

    def mark(doc, seq, i1, i2, rgb):
        by_page = {}
        for ch, pno, rect in seq[i1:i2]:
            by_page.setdefault(pno, []).append(rect)
        for pno, rects in by_page.items():
            page = doc[pno]
            merged = []
            for rc in rects:  # 同一行相鄰的字併成一塊
                if merged and abs(merged[-1].y0 - rc.y0) < 2 and rc.x0 - merged[-1].x1 < 4:
                    merged[-1] |= rc
                else:
                    merged.append(pymupdf.Rect(rc))
            for rc in merged:
                an = page.add_highlight_annot(rc)
                an.set_colors(stroke=rgb)
                an.update()

    RED, GREEN = (1, 0.55, 0.55), (0.55, 0.9, 0.55)
    lines = []
    for tag, i1, i2, j1, j2 in ops:
        old_t = "".join(x[0] for x in A[i1:i2])
        new_t = "".join(x[0] for x in B[j1:j2])
        if tag in ("delete", "replace"):
            mark(a_doc, A, i1, i2, RED)
        if tag in ("insert", "replace"):
            mark(b_doc, B, j1, j2, GREEN)
        pg = (B[j1][1] + 1) if j1 < len(B) else (A[min(i1, len(A) - 1)][1] + 1)
        if tag == "replace":
            lines.append((pg, f"修改：「{old_t[:60]}」→「{new_t[:60]}」"))
        elif tag == "delete":
            lines.append((pg, f"刪除：「{old_t[:80]}」"))
        else:
            lines.append((pg, f"新增：「{new_t[:80]}」"))
    folder = out_folder(c.outdir, f"比對結果_{new_p.stem}")
    a_doc.save(folder / f"舊版_{old_p.stem}_紅色是刪掉的.pdf", garbage=4, deflate=True)
    b_doc.save(folder / f"新版_{new_p.stem}_綠色是新增的.pdf", garbage=4, deflate=True)
    # 差異報告
    rep = pymupdf.open()
    page = None
    y = 0
    head = [f"PDF 比對報告", f"舊版：{old_p.name}", f"新版：{new_p.name}", f"共 {len(lines)} 處不同", ""]
    body = head + ([f"新版第 {p} 頁　{t}" for p, t in lines] or ["兩份文字內容完全相同。"])
    alltext = "".join(body)
    for k, line in enumerate(body):
        if page is None or y > 800:
            page = rep.new_page()
            add_font(page, alltext)
            y = 56
        size = 16 if k == 0 else 10.5
        rect = pymupdf.Rect(48, y - size, 547, y + 200)
        used = page.insert_textbox(rect, line, fontsize=size, fontname=CJK)
        y += max(size * 1.6, (200 - used) + 4 if used > 0 else size * 1.6)
    rep.save(folder / "差異報告.pdf")
    c.note(f"找到 {len(lines)} 處不同" if lines else "兩份文字內容完全相同")
    return [folder]


# ---------------------------------------------------------------- 安全

@tool(id="pdf_encrypt", cat="pdf", sub="安全", icon="🔒", name="加密碼保護", accept=PDF,
      desc="設開啟密碼，或禁止列印、複製、修改",
      opts=[txt("user_pw", "開啟密碼（打開檔案要輸入）"),
            chk("no_print", "禁止列印"), chk("no_copy", "禁止複製文字"), chk("no_edit", "禁止修改"),
            txt("owner_pw", "權限密碼（修改限制用，可留空）", adv=True)])
def pdf_encrypt(c: Ctx):
    import pymupdf
    upw, opw = c.o("user_pw", ""), c.o("owner_pw", "")
    if not upw and not opw and not (c.ob("no_print") or c.ob("no_copy") or c.ob("no_edit")):
        raise UserError("請設開啟密碼，或至少勾一項限制")
    if not opw:  # 權限密碼要跟開啟密碼不同，限制才有效
        import secrets
        opw = secrets.token_urlsafe(16)
        if upw:
            c.note("沒有設權限密碼：之後如果要解除列印、複製、修改的限制，請保留原檔")
    perm = pymupdf.PDF_PERM_ACCESSIBILITY
    if not c.ob("no_print"):
        perm |= pymupdf.PDF_PERM_PRINT | pymupdf.PDF_PERM_PRINT_HQ
    if not c.ob("no_copy"):
        perm |= pymupdf.PDF_PERM_COPY
    if not c.ob("no_edit"):
        perm |= pymupdf.PDF_PERM_MODIFY | pymupdf.PDF_PERM_ANNOTATE | pymupdf.PDF_PERM_FORM | pymupdf.PDF_PERM_ASSEMBLE
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        dst = out_name(c.outdir, f.stem + "_加密", "pdf")
        doc.save(dst, garbage=3, deflate=True, encryption=pymupdf.PDF_ENCRYPT_AES_256,
                 owner_pw=opw, user_pw=upw, permissions=perm)
        doc.close()
        res.append(dst)
    return res


@tool(id="pdf_decrypt", cat="pdf", sub="安全", icon="🔓", name="移除密碼", accept=PDF,
      desc="你知道密碼時，存一份不用密碼的版本",
      opts=[txt("password", "目前的密碼")])
def pdf_decrypt(c: Ctx):
    import pymupdf
    res = []
    for f in c.files:
        doc = pymupdf.open(f)
        if doc.needs_pass and not doc.authenticate(c.o("password", "") or c.opts.get("_password", "")):
            raise UserError(f"「{f.name}」密碼不對")
        dst = out_name(c.outdir, f.stem + "_解鎖", "pdf")
        doc.save(dst, garbage=3, deflate=True, encryption=pymupdf.PDF_ENCRYPT_NONE)
        doc.close()
        res.append(dst)
    return res


@tool(id="pdf_flatten", cat="pdf", sub="安全", icon="🧱", name="PDF 圖片化（攤平）", accept=PDF,
      desc="每頁變成圖片：無法複製改字，表單和註解也一起固定",
      opts=[sel("dpi", "清晰度", [("150", "一般"), ("200", "清楚"), ("300", "印刷")], "200")])
def pdf_flatten(c: Ctx):
    import pymupdf
    dpi = c.oi("dpi", 200)
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        out = pymupdf.open()
        for i, page in enumerate(doc):
            c.progress(i / len(doc), f"第 {i + 1} 頁")
            pix = page.get_pixmap(dpi=dpi, annots=True)
            np_ = out.new_page(width=page.rect.width, height=page.rect.height)
            np_.insert_image(np_.rect, stream=pix.tobytes("jpg", jpg_quality=88))
        doc.close()
        dst = out_name(c.outdir, f.stem + "_圖片化", "pdf")
        save_pdf(out, dst)
        res.append(dst)
    return res


@tool(id="pdf_metadata", cat="pdf", sub="安全", icon="🏷️", name="修改文件資訊", accept=PDF,
      desc="改標題、作者，或清除所有隱藏資訊",
      opts=[txt("title", "標題"), txt("author", "作者"), chk("clear", "全部清空（不留作者等資訊）"),
            txt("subject", "主旨", adv=True), txt("keywords", "關鍵字", adv=True)])
def pdf_metadata(c: Ctx):
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        md = doc.metadata or {}
        if c.ob("clear"):
            md = {k: "" for k in md}
            doc.del_xml_metadata()
        for k in ("title", "author", "subject", "keywords"):
            if c.o(k):
                md[k] = c.o(k)
        doc.set_metadata(md)
        dst = out_name(c.outdir, f.stem + "_資訊", "pdf")
        save_pdf(doc, dst)
        res.append(dst)
    return res

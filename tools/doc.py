"""文檔：Office、PDF 轉換、簡繁、OCR、語音轉文字。"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from core.common import FONT_REG, UserError, out_folder, out_name, parse_pages, soffice_path, tmpdir
from .base import (AUD_IN, EXCEL_IN, IMG_IN, OFFICE_IN, PDF, PPT_IN, VID_IN, WORD_IN, Ctx, chk, num, sel, tool, txt)
from .pdf import CJK, add_font, font_buf, open_pdf, save_pdf


def soffice_convert(src: Path, outdir: Path, target: str, stem: str | None = None) -> Path:
    from core.common import run
    so = soffice_path()
    if not so:
        raise UserError("找不到 Office 轉換元件（LibreOffice），請重新安裝轉檔工廠")
    work = Path(tempfile.mkdtemp())
    profile = Path(tempfile.mkdtemp()).as_uri()
    filt = {"txt": "txt:Text (encoded):UTF8", "csv": "csv:Text - txt - csv (StarCalc):44,34,76"}.get(target, target)
    run([so, f"-env:UserInstallation={profile}", "--headless", "--norestore", "--convert-to", filt,
         "--outdir", str(work), str(src)], timeout=900)
    made = list(work.glob(f"*.{target}"))
    if not made:
        raise UserError(f"「{src.name}」轉不出 {target.upper()}，這兩種格式可能不能互轉")
    dst = out_name(outdir, stem or src.stem, target)
    shutil.move(str(made[0]), dst)
    return dst


def office_to_pdf_tmp(src: Path) -> Path:
    return soffice_convert(src, tmpdir(), "pdf")


# ---------------------------------------------------------------- Office

@tool(id="office_to_pdf", cat="doc", sub="Office 轉 PDF", icon="📄", name="Office 轉 PDF", accept=OFFICE_IN, needs="soffice",
      desc="Word、Excel、PPT、Pages、Keynote、文字檔 → PDF")
def office_to_pdf(c: Ctx):
    res = []
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f"轉換 {f.name}")
        res.append(soffice_convert(f, c.outdir, "pdf"))
    return res


def _fmt_tool(tid, sub, name, accept, choices, desc):
    @tool(id=tid, cat="doc", sub=sub, icon="🔁", name=name, accept=accept, needs="soffice", desc=desc,
          opts=[sel("target", "轉成", choices)])
    def fn(c: Ctx):
        res = []
        for i, f in enumerate(c.files):
            c.progress(i / len(c.files), f"轉換 {f.name}")
            res.append(soffice_convert(f, c.outdir, c.o("target")))
        return res
    return fn


_fmt_tool("word_convert", "Word", "Word 格式互轉", WORD_IN,
          [("docx", "Word（docx）"), ("doc", "舊版 Word（doc）"), ("odt", "ODT"), ("rtf", "RTF"), ("txt", "純文字 TXT"), ("html", "網頁 HTML")],
          "doc、docx、odt、rtf、txt、網頁 互轉")
_fmt_tool("excel_convert", "Excel", "Excel 格式互轉", EXCEL_IN,
          [("xlsx", "Excel（xlsx）"), ("xls", "舊版 Excel（xls）"), ("csv", "CSV"), ("ods", "ODS")],
          "xls、xlsx、ods、csv 互轉")
_fmt_tool("ppt_convert", "PPT", "PPT 格式互轉", PPT_IN,
          [("pptx", "PowerPoint（pptx）"), ("ppt", "舊版 PPT（ppt）"), ("odp", "ODP")],
          "ppt、pptx、odp 互轉")


@tool(id="ppt_to_images", cat="doc", sub="PPT", icon="🖼️", name="PPT 轉圖片", new=True, accept=PPT_IN, needs="soffice",
      desc="每張投影片存成一張圖，方便傳 LINE",
      opts=[sel("format", "圖片格式", [("jpg", "JPG"), ("png", "PNG")]),
            sel("width", "寬度", [("1920", "1920（清楚）"), ("1280", "1280"), ("3840", "3840（超清楚）")])])
def ppt_to_images(c: Ctx):
    res = []
    for f in c.files:
        c.progress(0.1, f"轉換 {f.name}")
        pdf = office_to_pdf_tmp(f)
        doc = open_pdf(pdf)
        folder = out_folder(c.outdir, f"{f.stem}_投影片")
        for i, page in enumerate(doc):
            c.progress(0.3 + 0.7 * i / len(doc), f"第 {i + 1} 張")
            z = int(c.o("width", 1920)) / page.rect.width
            import pymupdf
            pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
            p = folder / f"{f.stem}_第{i + 1:02d}張.{c.o('format', 'jpg')}"
            pix.save(p, jpg_quality=92) if c.o("format", "jpg") == "jpg" else pix.save(p)
        res.append(folder)
    return res


@tool(id="ppt_to_video", cat="doc", sub="PPT", icon="🎞️", name="PPT 轉影片", new=True, accept=PPT_IN + PDF, needs="soffice",
      desc="投影片自動輪播，存成 MP4（PDF 也可以）",
      opts=[num("secs", "每張停幾秒", 4, 1, 60), sel("size", "影片尺寸", [("1920x1080", "1080p 橫式"), ("1280x720", "720p"), ("1080x1920", "直式 1080×1920")])])
def ppt_to_video(c: Ctx):
    import pymupdf
    from .video import ffrun
    W, H = map(int, c.o("size", "1920x1080").split("x"))
    res = []
    for f in c.files:
        c.progress(0.05, f"讀取 {f.name}")
        pdf = f if f.suffix.lower() == ".pdf" else office_to_pdf_tmp(f)
        doc = open_pdf(pdf, c)
        tmp = tmpdir()
        lines = []
        for i, page in enumerate(doc):
            z = min(W / page.rect.width, H / page.rect.height)
            page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False).save(tmp / f"s{i:03d}.png")
            lines += [f"file 's{i:03d}.png'", f"duration {c.oi('secs', 4)}"]
        lines.append(f"file 's{len(doc) - 1:03d}.png'")
        (tmp / "list.txt").write_text("\n".join(lines), encoding="utf-8")
        dst = out_name(c.outdir, f.stem, "mp4")
        ffrun(["-f", "concat", "-safe", "0", "-i", "list.txt", "-vf",
               f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=white,fps=30,format=yuv420p",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-movflags", "+faststart", str(dst)],
              c.progress, "做影片", len(doc) * c.oi("secs", 4), cwd=str(tmp))
        res.append(dst)
    return res


# ---------------------------------------------------------------- PDF 轉出

@tool(id="pdf_to_word", cat="doc", sub="PDF 轉換", icon="📝", name="PDF 轉 Word", accept=PDF, desc="保留排版，轉成可以編輯的 docx")
def pdf_to_word(c: Ctx):
    from pdf2docx import Converter
    res = []
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f"分析版面 {f.name}（頁數多會比較久）")
        open_pdf(f, c).close()
        dst = out_name(c.outdir, f.stem, "docx")
        cv = Converter(str(f), password=c.opts.get("_password") or None)
        try:
            cv.convert(str(dst))
        finally:
            cv.close()
        res.append(dst)
    return res


@tool(id="pdf_to_excel", cat="doc", sub="PDF 轉換", icon="📊", name="PDF 表格轉 Excel", accept=PDF,
      desc="自動找出每頁的表格，每個表格一個工作表")
def pdf_to_excel(c: Ctx):
    from openpyxl import Workbook
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        wb = Workbook()
        wb.remove(wb.active)
        n = 0
        for pno, page in enumerate(doc):
            c.progress(pno / max(len(doc), 1), f"找表格：第 {pno + 1} 頁")
            for ti, tab in enumerate(page.find_tables().tables):
                n += 1
                ws = wb.create_sheet(f"P{pno + 1}-表{ti + 1}"[:31])
                for row in tab.extract():
                    ws.append([("" if v is None else str(v)) for v in row])
        doc.close()
        if not n:
            raise UserError(f"「{f.name}」裡找不到表格（如果是掃描檔，請先用「掃描檔辨識文字」）")
        dst = out_name(c.outdir, f.stem, "xlsx")
        wb.save(dst)
        res.append(dst)
    return res


@tool(id="pdf_to_ppt", cat="doc", sub="PDF 轉換", icon="📽️", name="PDF 轉 PPT", new=True, accept=PDF,
      desc="每頁變一張投影片（內容是圖片，適合直接報告）",
      opts=[sel("dpi", "清晰度", [("150", "一般"), ("200", "清楚"), ("300", "超清楚")], "200")])
def pdf_to_ppt(c: Ctx):
    import io
    from pptx import Presentation
    from pptx.util import Emu
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        prs = Presentation()
        r = doc[0].rect
        prs.slide_width = Emu(int(r.width * 12700))
        prs.slide_height = Emu(int(r.height * 12700))
        for i, page in enumerate(doc):
            c.progress(i / len(doc), f"第 {i + 1} 頁")
            s = prs.slides.add_slide(prs.slide_layouts[6])
            img = io.BytesIO(page.get_pixmap(dpi=c.oi("dpi", 200), alpha=False).tobytes("jpg", jpg_quality=90))
            s.shapes.add_picture(img, 0, 0, prs.slide_width, prs.slide_height)
        dst = out_name(c.outdir, f.stem, "pptx")
        prs.save(dst)
        res.append(dst)
    return res


@tool(id="pdf_to_text", cat="doc", sub="PDF 轉換", icon="🔤", name="PDF 轉文字", accept=PDF, desc="把文字抽出來存成 TXT")
def pdf_to_text(c: Ctx):
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        text = "\n\n".join(f"===== 第 {i + 1} 頁 =====\n{p.get_text()}" for i, p in enumerate(doc))
        doc.close()
        if not text.replace("=", "").replace("第", "").strip():
            c.note(f"{f.name} 幾乎沒有文字，可能是掃描檔，請改用「掃描檔辨識文字」")
        dst = out_name(c.outdir, f.stem, "txt")
        dst.write_text(text, encoding="utf-8")
        res.append(dst)
    return res


@tool(id="pdf_to_images", cat="doc", sub="PDF 轉換", icon="🖼️", name="PDF 轉圖片", accept=PDF, desc="每頁存成一張 JPG 或 PNG",
      opts=[sel("format", "圖片格式", [("jpg", "JPG（檔案小）"), ("png", "PNG（最清楚）")]),
            sel("dpi", "清晰度", [("96", "螢幕看"), ("150", "一般"), ("200", "清楚"), ("300", "印刷")], "150"),
            txt("pages", "只轉這些頁（留空＝全部）", placeholder="例：1-3,5", adv=True)])
def pdf_to_images(c: Ctx):
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        pages = parse_pages(c.o("pages", ""), len(doc))
        folder = out_folder(c.outdir, f"{f.stem}_圖片")
        for k, pno in enumerate(pages):
            c.progress(k / len(pages), f"第 {pno + 1} 頁")
            pix = doc[pno].get_pixmap(dpi=c.oi("dpi", 150), alpha=False)
            p = folder / f"{f.stem}_第{pno + 1:03d}頁.{c.o('format', 'jpg')}"
            pix.save(p, jpg_quality=92) if c.o("format", "jpg") == "jpg" else pix.save(p)
        doc.close()
        res.append(folder)
    return res


@tool(id="images_to_pdf", cat="doc", sub="PDF 轉換", icon="📚", name="圖片合成 PDF", accept=IMG_IN, multi=True,
      desc="多張圖片按順序合成一份 PDF（不降畫質）",
      opts=[sel("page", "頁面大小", [("fit", "跟圖片一樣大"), ("a4", "A4 直式（留白邊）")]),
            txt("name", "檔名", placeholder="合成")])
def images_to_pdf(c: Ctx):
    import pymupdf
    from .img import img_to_pdf_bytes
    doc = pymupdf.open()
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f"加入 {f.name}")
        src = pymupdf.open("pdf", img_to_pdf_bytes(f))
        if c.o("page") == "a4":
            page = doc.new_page(width=595, height=842)
            page.show_pdf_page(page.rect + (24, 24, -24, -24), src, 0, keep_proportion=True)
        else:
            doc.insert_pdf(src)
    dst = out_name(c.outdir, Path(c.o("name") or (c.files[0].stem + "_合成")).stem, "pdf")
    save_pdf(doc, dst)
    return [dst]


# ---------------------------------------------------------------- 簡繁

TRAVEL_TW = {"酒店": "飯店", "大巴": "遊覽車", "中巴": "中型巴士", "打車": "叫車", "地陪": "當地導遊"}
CONV = [("s2twp", "簡體 → 繁體（台灣用語）"), ("s2t", "簡體 → 繁體"), ("s2hk", "簡體 → 繁體（香港）"),
        ("t2s", "繁體 → 簡體"), ("tw2sp", "繁體（台灣用語）→ 簡體（大陸用語）")]
TEXT_EXT = ["txt", "csv", "srt", "md", "json", "html", "htm"]


def converter(cfg: str, travel: bool):
    import opencc
    cv = opencc.OpenCC(cfg)

    def f(s: str) -> str:
        if not s:
            return s
        s = cv.convert(s)
        if travel and cfg in ("s2twp", "s2t"):
            for a, b in TRAVEL_TW.items():
                s = s.replace(a, b)
        return s
    return f


def read_text_any(p: Path) -> str:
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "gb18030", "big5"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def conv_docx(src, dst, cv):
    import docx
    d = docx.Document(src)

    def paras(container):
        for p in container.paragraphs:
            for r in p.runs:
                r.text = cv(r.text)
        for t in container.tables:
            for row in t.rows:
                for cell in row.cells:
                    paras(cell)
    paras(d)
    for s in d.sections:
        for part in (s.header, s.footer, s.first_page_header, s.first_page_footer):
            try:
                paras(part)
            except Exception:
                pass
    d.save(dst)


def conv_pptx(src, dst, cv):
    from pptx import Presentation
    prs = Presentation(src)

    def shapes(shs):
        for sh in shs:
            if sh.shape_type == 6:  # 群組
                shapes(sh.shapes)
            if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
                for p in sh.text_frame.paragraphs:
                    for r in p.runs:
                        r.text = cv(r.text)
            if getattr(sh, "has_table", False) and sh.has_table:
                for row in sh.table.rows:
                    for cell in row.cells:
                        for p in cell.text_frame.paragraphs:
                            for r in p.runs:
                                r.text = cv(r.text)
    for s in prs.slides:
        shapes(s.shapes)
        if s.has_notes_slide:
            for p in s.notes_slide.notes_text_frame.paragraphs:
                for r in p.runs:
                    r.text = cv(r.text)
    prs.save(dst)


def conv_xlsx(src, dst, cv):
    from openpyxl import load_workbook
    wb = load_workbook(src)
    for ws in wb.worksheets:
        ws.title = cv(ws.title)[:31]
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and not cell.value.startswith("="):
                    cell.value = cv(cell.value)
    wb.save(dst)


@tool(id="chinese_convert", cat="doc", sub="辦公工具", icon="🀄", name="簡繁互轉", new=True, star=True,
      accept=["docx", "doc", "pptx", "ppt", "xlsx", "xls", "pdf"] + TEXT_EXT,
      desc="Word、PPT、Excel、PDF、文字檔簡繁互轉，可選台灣用語",
      opts=[sel("mode", "轉換方向", CONV), chk("travel", "旅遊用語（酒店→飯店、大巴→遊覽車…）", True)])
def chinese_convert(c: Ctx):
    cfg = c.o("mode", "s2twp")
    cv = converter(cfg, c.ob("travel"))
    tag = "繁體" if cfg.startswith("s2") else "簡體"
    res = []
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f"轉換 {f.name}")
        ext = f.suffix.lower().lstrip(".")
        stem = cv(f.stem) + f"_{tag}"
        if ext in ("doc", "ppt", "xls"):  # 舊格式先轉新格式
            f = soffice_convert(f, tmpdir(), ext + "x")
            ext += "x"
        if ext == "docx":
            dst = out_name(c.outdir, stem, "docx")
            conv_docx(f, dst, cv)
        elif ext == "pptx":
            dst = out_name(c.outdir, stem, "pptx")
            conv_pptx(f, dst, cv)
        elif ext == "xlsx":
            dst = out_name(c.outdir, stem, "xlsx")
            conv_xlsx(f, dst, cv)
        elif ext == "pdf":
            from pdf2docx import Converter
            tmp = tmpdir()
            mid = tmp / "a.docx"
            cvt = Converter(str(f), password=c.opts.get("_password") or None)
            try:
                cvt.convert(str(mid))
            finally:
                cvt.close()
            conv_docx(mid, tmp / f"{stem}.docx", cv)
            dst = soffice_convert(tmp / f"{stem}.docx", c.outdir, "pdf", stem)
            c.note("PDF 會先轉成 Word 再轉回 PDF，排版可能有小變動；同時附上 Word 檔方便修改")
            shutil.copy(tmp / f"{stem}.docx", out_name(c.outdir, stem, "docx"))
        else:
            dst = out_name(c.outdir, stem, ext)
            dst.write_text(cv(read_text_any(f)), encoding="utf-8")
        res.append(dst)
    return res


# ---------------------------------------------------------------- OCR

_ocr = None


def ocr_engine():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    return _ocr


def ocr_image(img_bytes: bytes):
    """回傳 [(四角座標, 文字, 信心)]。"""
    res, _ = ocr_engine()(img_bytes)
    return res or []


@tool(id="ocr", cat="doc", sub="辨識與語音", icon="🔠", name="掃描檔辨識文字（OCR）", new=True, accept=PDF + IMG_IN,
      desc="掃描的 PDF、照片變成能搜尋、能複製文字的 PDF，外觀不變",
      opts=[chk("txt", "另外輸出一份純文字 TXT", True), sel("script", "辨識出的文字", [("t", "繁體（推薦）"), ("keep", "照原樣"), ("s", "簡體")], adv=True)])
def ocr(c: Ctx):
    import pymupdf
    from .img import img_to_pdf_bytes
    conv = {"keep": lambda s: s, "t": converter("s2t", False), "tw": converter("s2t", False), "s": converter("t2s", False)}[c.o("script", "t")]
    res = []
    for f in c.files:
        src = open_pdf(f, c) if f.suffix.lower() == ".pdf" else pymupdf.open("pdf", img_to_pdf_bytes(f))
        all_text, found = [], []
        for pno, page in enumerate(src):
            c.progress(0.9 * pno / len(src), f"辨識第 {pno + 1} 頁")
            zoom = 2.0
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            items = [(box, conv(text)) for box, text, conf in ocr_image(pix.tobytes("png"))]
            found.append(items)
            lines = sorted((min(p[1] for p in b), min(p[0] for p in b), t) for b, t in items)
            all_text.append(f"===== 第 {pno + 1} 頁 =====\n" + "\n".join(t for _, _, t in lines))
        chars = "".join(t for items in found for _, t in items)
        fnt = pymupdf.Font(fontbuffer=font_buf(chars))
        for page, items in zip(src, found):
            if not items:
                continue
            add_font(page, chars)
            for box, text in items:
                xs = [p[0] / zoom for p in box]
                ys = [p[1] / zoom for p in box]
                x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
                h = max(y1 - y0, 4)
                fs = h * 0.85
                L = fnt.text_length(text, fontsize=fs) or 1
                # 隱形文字層：看不到但可以搜尋、複製
                page.insert_text((x0, y1 - h * 0.18), text, fontsize=fs, fontname=CJK, render_mode=3,
                                 morph=(pymupdf.Point(x0, y1), pymupdf.Matrix((x1 - x0) / L, 1)))
        dst = out_name(c.outdir, f.stem + "_可搜尋", "pdf")
        src.save(dst, garbage=4, deflate=True)
        res.append(dst)
        if c.ob("txt"):
            t = out_name(c.outdir, f.stem + "_文字", "txt")
            t.write_text("\n\n".join(all_text), encoding="utf-8")
            res.append(t)
    return res


# ---------------------------------------------------------------- 語音轉文字

@tool(id="speech_to_text", cat="doc", sub="辨識與語音", icon="🎙️", name="語音轉文字", new=True, accept=AUD_IN + VID_IN, model="whisper",
      desc="LINE、微信語音訊息、會議錄音、影片轉成文字",
      opts=[sel("lang", "說的語言", [("zh", "中文"), ("auto", "自動偵測"), ("en", "英文"), ("vi", "越南文"), ("yue", "粵語")]),
            sel("script", "輸出文字", [("tw", "繁體（台灣用語）"), ("t", "繁體"), ("s", "簡體"), ("none", "不轉換")]),
            chk("times", "每句前面加上時間", False), chk("srt", "另外輸出字幕檔（SRT）", False, adv=True)])
def speech_to_text(c: Ctx):
    from .video import audio_input, to_trad, transcribe, write_srt
    res = []
    for f in c.files:
        segs = to_trad(transcribe(audio_input(f), c, c.o("lang", "zh")), c.o("script", "tw"))
        if not segs:
            raise UserError(f"「{f.name}」聽不到說話的聲音")

        def ts(t):
            return f"[{int(t // 60):02d}:{int(t % 60):02d}] "
        body = "\n".join((ts(a) if c.ob("times") else "") + t for a, b, t in segs)
        dst = out_name(c.outdir, f.stem + "_文字", "txt")
        dst.write_text(body, encoding="utf-8")
        res.append(dst)
        if c.ob("srt"):
            s = out_name(c.outdir, f.stem, "srt")
            write_srt(segs, s)
            res.append(s)
    return res

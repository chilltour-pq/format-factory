"""1.5 階段 A 批：辦公文件工具。"""
from __future__ import annotations

import re
import shutil
import subprocess
import urllib.request
from pathlib import Path

from core.common import NO_WINDOW, UserError, out_folder, out_name, tmpdir
from .base import EXCEL_IN, IMG_IN, PDF, WORD_IN, Ctx, chk, num, sel, tool, txt

COMMON = set("的一是不了人我在有他這这中大來来上國国個个到說说們们為为子和你地出道也時时年得就那要下以生會会自著着去之過过家學学對对可她裡里後后小麼么心多天而能好都然沒没日於于起還还發发成事只作當当想看文無无開开手十用主行方又如前所本見见經经頭头面公同三已老從从動动兩两長长知民樣样現现分將将外但身些與与高意進进把法此實实回二理美點点月明其種种聲声全工己話话兒儿者向情部正名定女問问力機机給给等幾几很業业最間间新什打便位因重被走電电四第門门相次東东政海口使教西再平真聽听世氣气信北少關关並并內内加化由卻却代軍军產产入先山五太水萬万市眼體体別别處处總总才場场師师書书比住員员九笑性通目華华報报立馬马命張张活難难神數数件安表原車车白應应路期叫死常提感金何更反合放做系計计或司利受光王果親亲界及今京務务制解各任至清物台象記记邊边共風风戰战干接它許许八特覺觉望直服毛林題题建南度統统色字請请交愛爱讓让認认算論论百吃義义科怎元社術术結结六功指思非流每青管夫連连遠远資资隊队跟帶带花快條条院變变聯联言權权往展該该領领傳传近留紅红治決决周保達达辦办運运武半候七必城父強强步完革深區区即求品士轉转量空甚眾众技輕轻程告江語语英基派滿满式李息寫写呢識识極极令黃黄德收臉脸錢钱黨党倒未持取設设始版雙双歷历越史商千片容研像找友孩站廣广改議议形委早房音火際际則则首單单據据導导影失拿網网香似斯專专石若兵弟誰谁校讀读志飛飞觀观爭争究包組组造落視视濟济喜離离雖虽壞坏興兴奇母團团客人數數價价號号元店酒飯饭機场場旅遊游行程導遊導游")
TEXT_IN = ["csv", "txt", "tsv", "srt", "md", "json", "html", "htm", "xml", "ini", "log"]


# ---------------------------------------------------------------- 亂碼修復

@tool(id="encoding_fix", cat="doc", sub="辦公工具", icon="🔧", name="中文亂碼修復", new=True, accept=TEXT_IN,
      desc="CSV、TXT 打開變亂碼（Big5、GBK、UTF-8 不合），一鍵修好",
      opts=[sel("target", "存成", [("utf-8-sig", "UTF-8（Excel 打開不亂碼，推薦）"), ("utf-8", "UTF-8（純文字）"), ("big5", "Big5（舊系統用）")])])
def encoding_fix(c: Ctx):
    from charset_normalizer import from_bytes
    res = []
    for f in c.files:
        raw = f.read_bytes()
        text = None
        for enc in ("utf-8-sig", "utf-16"):
            try:
                if enc == "utf-16" and not raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
                    continue
                text = raw.decode(enc)
                found = enc
                break
            except UnicodeDecodeError:
                pass
        if text is None:
            try:
                text, found = raw.decode("utf-8"), "utf-8"
            except UnicodeDecodeError:
                cands = []
                for enc in ("big5", "gb18030", "shift_jis"):
                    try:
                        t = raw.decode(enc)
                        cands.append((sum(ch in COMMON for ch in t) / max(len(t), 1), enc, t))
                    except UnicodeDecodeError:
                        pass
                if cands:
                    _, found, text = max(cands)
        if text is None:
            best = from_bytes(raw).best()
            if best is None:
                raise UserError(f"「{f.name}」看不出是什麼編碼")
            found, text = best.encoding, str(best)
        dst = out_name(c.outdir, f.stem + "_已修復", f.suffix.lstrip(".") or "txt")
        try:
            dst.write_text(text, encoding=c.o("target", "utf-8-sig"), errors="strict")
        except UnicodeEncodeError:
            dst.write_text(text, encoding=c.o("target", "utf-8-sig"), errors="replace")
            c.note(f"{f.name}：有些字 Big5 沒有，已用 ? 代替；建議存成 UTF-8")
        c.note(f"{f.name}：原本是 {found}")
        res.append(dst)
    return res


# ---------------------------------------------------------------- Excel 合併／拆分

def load_rows(f: Path):
    """讀 Excel／CSV → [(工作表名, rows)]。"""
    ext = f.suffix.lower()
    if ext in (".xls", ".ods", ".numbers"):
        from .doc import soffice_convert
        f = soffice_convert(f, tmpdir(), "xlsx")
        ext = ".xlsx"
    if ext == ".csv":
        from .doc import read_text_any
        import csv
        import io
        return [(f.stem, list(csv.reader(io.StringIO(read_text_any(f)))))]
    from openpyxl import load_workbook
    wb = load_workbook(f, data_only=True)
    return [(ws.title, [list(r) for r in ws.iter_rows(values_only=True)]) for ws in wb.worksheets]


@tool(id="excel_merge_split", cat="doc", sub="辦公工具", icon="🧮", name="Excel 合併／拆分", new=True,
      accept=["xlsx", "xls", "csv", "ods"], multi=True,
      desc="很多個 Excel 合成一個；或一個 Excel 依工作表、依某一欄拆成很多個",
      opts=[sel("mode", "要做什麼", [("stack", "合併：所有資料接在同一張表（推薦）"), ("sheets", "合併：每個檔變一個工作表"),
                                    ("split_sheet", "拆分：每個工作表一個檔"), ("split_col", "拆分：依某一欄的內容分檔")]),
            chk("header", "第一列是標題（合併時只留一次）", True, show=None),
            txt("col", "依哪一欄拆（填欄名，例如「團號」，或欄位字母 B）", show="mode=split_col"),
            txt("name", "合併後檔名", placeholder="合併")])
def excel_merge_split(c: Ctx):
    from openpyxl import Workbook
    mode = c.o("mode", "stack")
    hdr = c.ob("header")
    if mode in ("stack", "sheets"):
        wb = Workbook()
        wb.remove(wb.active)
        if mode == "stack":
            ws = wb.create_sheet("合併")
            head_done = False
            for f in c.files:
                for sname, rows in load_rows(f):
                    if not rows:
                        continue
                    if hdr:
                        if not head_done:
                            ws.append(["來源"] + list(rows[0]))
                            head_done = True
                        rows = rows[1:]
                    for r in rows:
                        if any(v not in (None, "") for v in r):
                            ws.append([f"{f.stem}/{sname}"] + list(r))
            c.note(f"共 {ws.max_row - (1 if hdr else 0)} 列資料，第一欄標示來源")
        else:
            used = set()
            for f in c.files:
                for sname, rows in load_rows(f):
                    title = f"{f.stem}_{sname}"[:31]
                    k = 1
                    while title in used:
                        title = f"{f.stem[:25]}_{k}"
                        k += 1
                    used.add(title)
                    ws = wb.create_sheet(title)
                    for r in rows:
                        ws.append(list(r))
        dst = out_name(c.outdir, c.o("name", "合併"), "xlsx")
        wb.save(dst)
        return [dst]
    res = []
    for f in c.files:
        sheets = load_rows(f)
        folder = out_folder(c.outdir, f"{f.stem}_拆分")
        if mode == "split_sheet":
            for sname, rows in sheets:
                wb = Workbook()
                ws = wb.active
                ws.title = sname[:31]
                for r in rows:
                    ws.append(list(r))
                wb.save(folder / f"{sname}.xlsx")
        else:
            sname, rows = sheets[0]
            if not rows:
                raise UserError("這個檔案沒有資料")
            key = (c.o("col") or "").strip()
            head = rows[0]
            if key in [str(h) for h in head]:
                ci = [str(h) for h in head].index(key)
            elif re.fullmatch(r"[A-Za-z]{1,2}", key):
                from openpyxl.utils import column_index_from_string
                ci = column_index_from_string(key.upper()) - 1
            else:
                raise UserError(f"找不到欄位「{key}」，請填第一列的欄名或欄位字母")
            groups: dict[str, list] = {}
            for r in rows[1:]:
                v = r[ci] if ci < len(r) else None
                groups.setdefault(str(v if v not in (None, "") else "（空白）"), []).append(r)
            for v, rs in groups.items():
                wb = Workbook()
                ws = wb.active
                ws.append(list(head))
                for r in rs:
                    ws.append(list(r))
                safe = re.sub(r'[<>:"/\\|?*]', "_", v)[:60]
                wb.save(folder / f"{safe}.xlsx")
            c.note(f"依「{head[ci]}」拆成 {len(groups)} 個檔")
        res.append(folder)
    return res


# ---------------------------------------------------------------- Word 批次取代

def parse_pairs(s: str):
    pairs = []
    for line in (s or "").splitlines():
        line = line.strip()
        if not line:
            continue
        for sep in ("=>", "→", "=", "\t"):
            if sep in line:
                a, b = line.split(sep, 1)
                pairs.append((a.strip(), b.strip()))
                break
        else:
            raise UserError(f"「{line}」看不懂，請寫成「舊字=新字」")
    if not pairs:
        raise UserError("請填要取代的內容，一行一組，例如：2026=2027")
    return pairs


def replace_in_paragraph(p, pairs) -> int:
    n = 0
    for old, new in pairs:
        if old not in p.text:
            continue
        hit = False
        for r in p.runs:  # 先在同一段格式內換，保留粗體、顏色
            if old in r.text:
                n += r.text.count(old)
                r.text = r.text.replace(old, new)
                hit = True
        if not hit and p.runs:  # 字被拆在不同格式裡：合成第一段格式再換
            full = p.text
            n += full.count(old)
            p.runs[0].text = full.replace(old, new)
            for r in p.runs[1:]:
                r.text = ""
    return n


@tool(id="word_replace", cat="doc", sub="辦公工具", icon="🔁", name="Word 批次取代", new=True, accept=["docx", "doc"],
      desc="很多份 Word 裡的字一次換掉，例如改公司名稱、改年份",
      opts=[dict(key="pairs", label="要取代的內容（一行一組：舊字=新字）", type="textarea",
                 placeholder="2026=2027\n舊公司名稱=新公司名稱", default="")])
def word_replace(c: Ctx):
    import docx
    pairs = parse_pairs(c.o("pairs"))
    res = []
    for f in c.files:
        if f.suffix.lower() == ".doc":
            from .doc import soffice_convert
            f = soffice_convert(f, tmpdir(), "docx")
        d = docx.Document(f)
        n = 0

        def walk(container):
            nonlocal n
            for p in container.paragraphs:
                n += replace_in_paragraph(p, pairs)
            for t in container.tables:
                for row in t.rows:
                    for cell in row.cells:
                        walk(cell)
        walk(d)
        for s in d.sections:
            for part in (s.header, s.footer):
                walk(part)
        dst = out_name(c.outdir, f.stem + "_已取代", "docx")
        d.save(dst)
        c.note(f"{f.name}：換了 {n} 處")
        res.append(dst)
    return res


# ---------------------------------------------------------------- 小冊子

@tool(id="pdf_booklet", cat="pdf", sub="頁面", icon="📖", name="小冊子排版", new=True, accept=PDF,
      desc="自動排成對摺的小冊子，雙面印出來對摺就是一本",
      opts=[sel("paper", "紙張", [("a4", "A4（摺成 A5 小冊）"), ("a3", "A3（摺成 A4 冊子）")])])
def pdf_booklet(c: Ctx):
    import pymupdf
    from .pdf import open_pdf, save_pdf
    W, H = pymupdf.paper_size(c.o("paper", "a4"))
    W, H = H, W  # 橫放
    res = []
    for f in c.files:
        src = open_pdf(f, c)
        n = len(src)
        total = (n + 3) // 4 * 4
        out = pymupdf.open()
        half = pymupdf.Rect(0, 0, W / 2, H)
        for s in range(total // 4):
            for left, right in ((total - 1 - 2 * s, 2 * s), (2 * s + 1, total - 2 - 2 * s)):
                page = out.new_page(width=W, height=H)
                for idx, rect in ((left, half), (right, half + (W / 2, 0, W / 2, 0))):
                    if idx < n:
                        page.show_pdf_page(rect + (12, 12, -12, -12), src, idx, keep_proportion=True)
        dst = out_name(c.outdir, f.stem + "_小冊子", "pdf")
        save_pdf(out, dst)
        c.note(f"{n} 頁排成 {total // 4} 張紙；列印時選「雙面列印、短邊翻頁」，印好對摺就是一本")
        res.append(dst)
    return res


# ---------------------------------------------------------------- 網頁存 PDF

@tool(id="web_to_pdf", cat="doc", sub="PDF 轉換", icon="🌐", name="網頁存成 PDF", new=True, accept=[], nofiles=True, needs="soffice",
      desc="貼網址，把網頁內容存成 PDF（簡易版，需要登入的網頁存不了）",
      opts=[txt("url", "網址", placeholder="https://…"), txt("name", "檔名", placeholder="網頁")])
def web_to_pdf(c: Ctx):
    from .doc import soffice_convert
    url = (c.o("url") or "").strip()
    if not re.match(r"https?://", url):
        raise UserError("請貼完整網址（https:// 開頭）")
    c.progress(0.1, "下載網頁")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) FormatFactory"})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            charset = r.headers.get_content_charset() or "utf-8"
    except Exception as e:
        raise UserError(f"網頁打不開：{e}")
    html = raw.decode(charset, errors="replace")
    html = re.sub(r"(?is)<script.*?</script>", "", html)
    if "<base" not in html.lower():
        html = re.sub(r"(?i)<head[^>]*>", lambda m: m.group(0) + f'<base href="{url}">', html, count=1)
    t = tmpdir() / "page.html"
    t.write_text(html, encoding="utf-8")
    c.progress(0.4, "轉成 PDF")
    name = c.o("name") or (re.search(r"(?is)<title>(.*?)</title>", html).group(1).strip()[:40]
                           if re.search(r"(?is)<title>(.*?)</title>", html) else "網頁")
    name = re.sub(r'[<>:"/\\|?*\s]+', "_", name) or "網頁"
    return [soffice_convert(t, c.outdir, "pdf", name)]


# ---------------------------------------------------------------- 收據、名片

def ocr_text_lines(f: Path, c: Ctx) -> list[str]:
    import pymupdf
    from .doc import ocr_image
    from .img import open_image
    import io
    if f.suffix.lower() == ".pdf":
        from .pdf import open_pdf
        doc = open_pdf(f, c)
        txt_ = doc[0].get_text().strip()
        if len(txt_) > 20:
            return [l for l in txt_.splitlines() if l.strip()]
        img = doc[0].get_pixmap(dpi=200).tobytes("png")
    else:
        buf = io.BytesIO()
        im = open_image(f).convert("RGB")
        if max(im.size) > 2400:
            im.thumbnail((2400, 2400))
        im.save(buf, "PNG")
        img = buf.getvalue()
    items = ocr_image(img)
    items.sort(key=lambda it: (round(min(p[1] for p in it[0]) / 15), min(p[0] for p in it[0])))
    from .doc import converter
    trad = converter("s2t", False)  # 辨識常把繁體字認成簡體，轉回繁體
    return [trad(t) for _, t, _ in items]


DATE_RE = [r"(20\d{2})[./\-年](\d{1,2})[./\-月](\d{1,2})", r"(\d{1,2})[./\-](\d{1,2})[./\-](20\d{2})"]
AMOUNT_KEYS = ["合計", "總計", "總額", "小計", "金額", "實收", "應收", "TOTAL", "Total", "Tổng", "TỔNG", "Thành tiền", "Amount"]


def parse_receipt(lines):
    text = "\n".join(lines)
    date = ""
    for rx in DATE_RE:
        m = re.search(rx, text)
        if m:
            g = m.groups()
            y, mo, d = (g[0], g[1], g[2]) if len(g[0]) == 4 else (g[2], g[1], g[0])
            date = f"{y}-{int(mo):02d}-{int(d):02d}"
            break
    cur = "VND" if re.search(r"VND|vnđ|đ\b|đồng", text, re.I) else "USD" if "$" in text or "USD" in text else \
          "TWD" if re.search(r"NT\$|TWD|元", text) else "CNY" if re.search(r"¥|RMB|CNY", text) else ""

    def nums(s):
        out = []
        for m in re.finditer(r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?", s):
            v = m.group(0)
            if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", v):
                v = re.sub(r"[.,]", "", v)
            else:
                v = v.replace(",", "")
            try:
                out.append(float(v))
            except ValueError:
                pass
        return out
    amount = None
    for i, l in enumerate(lines):
        if any(k in l for k in AMOUNT_KEYS):
            cand = nums(l) or (nums(lines[i + 1]) if i + 1 < len(lines) else [])
            if cand:
                amount = max(cand)
    if amount is None:
        allv = [v for v in nums(text) if v < 1e10 and not (1900 < v < 2100)]
        amount = max(allv) if allv else ""
    vendor = next((l for l in lines[:4] if len(l) >= 2 and not re.fullmatch(r"[\d\s:/.\-]+", l)), "")
    return date, vendor, amount, cur


@tool(id="receipt_excel", cat="doc", sub="辨識與語音", icon="🧾", name="收據拍照轉 Excel", new=True, accept=IMG_IN + PDF,
      desc="收據、發票照片自動抓出日期、店家、金額，整理成一張報帳表")
def receipt_excel(c: Ctx):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = "報帳"
    ws.append(["檔名", "日期", "店家", "金額", "幣別", "辨識出的全部文字"])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f"辨識 {f.name}")
        lines = ocr_text_lines(f, c)
        d, v, a, cur = parse_receipt(lines)
        ws.append([f.name, d, v, a, cur, "\n".join(lines)])
    for col, w in zip("ABCDEF", (22, 12, 24, 14, 8, 60)):
        ws.column_dimensions[col].width = w
    dst = out_name(c.outdir, "收據報帳表", "xlsx")
    wb.save(dst)
    c.note("自動抓的日期、金額請核對一次；抓錯的可以看最後一欄的原文")
    return [dst]


def parse_card(lines):
    text = "\n".join(lines)
    emails = re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    phones = re.findall(r"(?:\+?\d[\d\s\-().]{7,}\d)", text)
    phones = [re.sub(r"\s+", " ", p).strip() for p in phones if len(re.sub(r"\D", "", p)) >= 8]
    web = re.findall(r"(?:https?://)?(?:www\.)[\w.-]+\.\w+[\w/.-]*", text)
    company = next((l for l in lines if re.search(r"公司|集團|旅行社|飯店|酒店|餐廳|Co\.|Ltd|LTD|Company|Công ty|CÔNG TY|Hotel|Resort|Travel", l)), "")
    address = next((l for l in lines if re.search(r"路|街|號|巷|樓|Đường|đường|Phường|Quận|Street|St\.|Road|District|Tỉnh|TP\.", l)), "")
    title = next((l for l in lines if re.search(r"經理|總監|主任|專員|董事|老闆|業務|Manager|Director|Sales|CEO|Giám đốc|Trưởng|Nhân viên", l)), "")
    used = set(emails) | set(phones) | {company, address, title}
    name = next((l for l in lines if l not in used and 2 <= len(l) <= 20 and not re.search(r"[@\d]|www|http", l)
                 and l not in (company, address, title)), "")
    return {"name": name, "title": title, "company": company, "phone": "、".join(dict.fromkeys(phones)),
            "email": "、".join(dict.fromkeys(emails)), "web": "、".join(dict.fromkeys(web)), "address": address}


@tool(id="business_card", cat="doc", sub="辨識與語音", icon="📇", name="名片辨識", new=True, accept=IMG_IN + PDF,
      desc="拍供應商名片，自動整理成通訊錄（Excel＋手機聯絡人檔）")
def business_card(c: Ctx):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = "名片"
    cols = [("name", "姓名"), ("title", "職稱"), ("company", "公司"), ("phone", "電話"), ("email", "Email"),
            ("web", "網站"), ("address", "地址")]
    ws.append(["檔名"] + [c2 for _, c2 in cols] + ["辨識出的全部文字"])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    vcf = []
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f"辨識 {f.name}")
        lines = ocr_text_lines(f, c)
        d = parse_card(lines)
        ws.append([f.name] + [d[k] for k, _ in cols] + ["\n".join(lines)])
        card = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{d['name'] or d['company'] or f.stem}", f"N:{d['name']};;;;"]
        if d["company"]:
            card.append(f"ORG:{d['company']}")
        if d["title"]:
            card.append(f"TITLE:{d['title']}")
        for p in filter(None, d["phone"].split("、")):
            card.append(f"TEL;TYPE=WORK:{p}")
        for e in filter(None, d["email"].split("、")):
            card.append(f"EMAIL:{e}")
        if d["address"]:
            card.append(f"ADR;TYPE=WORK:;;{d['address']};;;;")
        card.append("NOTE:轉檔工廠名片辨識")
        card.append("END:VCARD")
        vcf.append("\r\n".join(card))
    for col, w in zip("ABCDEFGHI", (18, 12, 14, 24, 22, 26, 22, 30, 50)):
        ws.column_dimensions[col].width = w
    x = out_name(c.outdir, "名片通訊錄", "xlsx")
    wb.save(x)
    v = out_name(c.outdir, "名片通訊錄_手機聯絡人", "vcf")
    v.write_text("\r\n".join(vcf) + "\r\n", encoding="utf-8")
    c.note("Excel 請核對一次；.vcf 檔傳到手機打開，就能一次加入聯絡人")
    return [x, v]


# ---------------------------------------------------------------- PDF 真正遮蔽

REDACT_PRESETS = {
    "passport": (r"\b[A-Z]{1,2}\d{6,8}\b", "護照號碼"),
    "twid": (r"\b[A-Z][12]\d{8}\b", "台灣身分證字號"),
    "phone": (r"(?:\+?\d{1,3}[\s\-‐‑–—\u00a0]?)?(?:\(?\d{2,4}\)?[\s\-‐‑–—\u00a0]?)?\d{3,4}[\s\-‐‑–—\u00a0]?\d{3,4}", "電話號碼"),
    "email": (r"[\w.+-]+@[\w-]+\.[\w.-]+", "Email"),
}


@tool(id="pdf_redact", cat="pdf", sub="安全", icon="⬛", name="PDF 真正遮蔽", new=True, accept=PDF,
      desc="遮掉敏感資料，連底下的文字也一起刪掉（不是只蓋黑框）",
      opts=[dict(key="words", label="要遮掉的字（一行一個）", type="textarea", placeholder="王小明\n0912-345-678", default=""),
            chk("p_passport", "自動找：護照號碼", False), chk("p_twid", "自動找：台灣身分證字號", False),
            chk("p_phone", "自動找：電話號碼", False), chk("p_email", "自動找：Email", False),
            sel("style", "遮蓋樣式", [("black", "黑色方塊"), ("white", "白色（看起來像沒寫）")], adv=True)])
def pdf_redact(c: Ctx):
    from .pdf import open_pdf, save_pdf
    words = [w.strip() for w in (c.o("words") or "").splitlines() if w.strip()]
    pats = [REDACT_PRESETS[k][0] for k in REDACT_PRESETS if c.ob(f"p_{k}")]
    if not words and not pats:
        raise UserError("請填要遮掉的字，或勾選要自動找的資料")
    fill = (0, 0, 0) if c.o("style", "black") == "black" else (1, 1, 1)
    res = []
    for f in c.files:
        doc = open_pdf(f, c)
        n = 0
        empty_pages = 0
        for page in doc:
            text = page.get_text()
            if not text.strip():
                empty_pages += 1
            targets = set(words)
            for p in pats:
                targets |= {m.group(0) for m in re.finditer(p, text)}
            for t in targets:
                for r in page.search_for(t):
                    page.add_redact_annot(r, fill=fill)
                    n += 1
            page.apply_redactions()
        doc.set_metadata({})
        dst = out_name(c.outdir, f.stem + "_已遮蔽", "pdf")
        save_pdf(doc, dst)
        c.note(f"{f.name}：遮掉 {n} 處，底下的文字已刪除")
        if empty_pages:
            c.note(f"有 {empty_pages} 頁讀不到文字（可能是掃描檔），請先用「掃描檔辨識文字」再遮蔽")
        res.append(dst)
    return res


# ---------------------------------------------------------------- 壓縮檔

ARCH_IN = ["zip", "7z", "rar", "tar", "gz", "tgz"]


@tool(id="archive", cat="auto", icon="🗜️", name="壓縮檔（加密／解壓）", new=True, accept=["*"], multi=True,
      desc="做成有密碼的 ZIP、7z；或解開 ZIP、7z、RAR",
      opts=[sel("mode", "要做什麼", [("zip", "壓縮成 ZIP"), ("7z", "壓縮成 7z（檔案更小）"), ("extract", "解壓縮")]),
            txt("password", "密碼（不加密就留空；解壓有密碼也填這裡）"),
            txt("name", "壓縮檔檔名", placeholder="壓縮檔", show="mode=zip")])
def archive(c: Ctx):
    mode = c.o("mode", "zip")
    pw = c.o("password", "")
    if mode == "extract":
        res = []
        for f in c.files:
            ext = f.suffix.lower()
            folder = out_folder(c.outdir, f.stem)
            try:
                if ext == ".zip":
                    import pyzipper
                    with pyzipper.AESZipFile(f) as z:
                        if pw:
                            z.setpassword(pw.encode())
                        for info in z.infolist():  # 中文檔名修正（舊版 Windows 壓的會亂碼）
                            name = info.filename
                            if not info.flag_bits & 0x800:
                                try:
                                    name = name.encode("cp437").decode("gbk")
                                except Exception:
                                    pass
                            target = (folder / name).resolve()
                            if not str(target).startswith(str(folder.resolve())):
                                continue
                            if info.is_dir():
                                target.mkdir(parents=True, exist_ok=True)
                            else:
                                target.parent.mkdir(parents=True, exist_ok=True)
                                target.write_bytes(z.read(info))
                elif ext == ".7z":
                    import py7zr
                    with py7zr.SevenZipFile(f, "r", password=pw or None) as z:
                        z.extractall(folder)
                else:  # RAR、tar：用系統內建的 tar（Mac、Windows 10 以上都有）
                    r = subprocess.run(["tar", "-xf", str(f), "-C", str(folder)] + (["--passphrase", pw] if pw else []),
                                       capture_output=True, text=True, creationflags=NO_WINDOW)
                    if r.returncode != 0:
                        raise UserError(f"「{f.name}」解不開" + ("（RAR 有密碼的目前不支援）" if ext == ".rar" else ""))
            except UserError:
                raise
            except RuntimeError as e:
                if "password" in str(e).lower() or "Bad password" in str(e):
                    raise UserError(f"「{f.name}」需要密碼，或密碼不對")
                raise
            except Exception as e:
                if "password" in str(e).lower():
                    raise UserError(f"「{f.name}」需要密碼，或密碼不對")
                raise UserError(f"「{f.name}」解不開：{e}")
            res.append(folder)
        return res
    name = c.o("name") or (c.files[0].stem if len(c.files) == 1 else "壓縮檔")
    if mode == "zip":
        import pyzipper
        dst = out_name(c.outdir, name, "zip")
        kw = dict(compression=pyzipper.ZIP_DEFLATED)
        if pw:
            kw["encryption"] = pyzipper.WZ_AES
        with pyzipper.AESZipFile(dst, "w", **kw) as z:
            if pw:
                z.setpassword(pw.encode())
            for f in c.files:
                z.write(f, f.name)
    else:
        import py7zr
        dst = out_name(c.outdir, name, "7z")
        with py7zr.SevenZipFile(dst, "w", password=pw or None, header_encryption=bool(pw)) as z:
            for f in c.files:
                z.write(f, f.name)
    if pw:
        c.note("已加密（AES-256）。Windows、Mac 內建的解壓縮打不開這種加密，對方請用 7-Zip、The Unarchiver 或轉檔工廠解開")
    return [dst]

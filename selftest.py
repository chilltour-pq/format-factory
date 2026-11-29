"""自我測試：打包後在 GitHub 上跑，確認每台電腦都會用到的元件都有包進去。
用法：轉檔工廠 --selftest   （加 --models 會先下載模型再測語音、去背）"""
from __future__ import annotations

import shutil
import sys
import tempfile
import traceback
from pathlib import Path


def samples(d: Path) -> dict:
    import subprocess
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont
    from core.common import FONT_REG, ffmpeg_path
    f = ImageFont.truetype(str(FONT_REG), 40)
    im = Image.new("RGB", (1000, 700), "white")
    ImageDraw.Draw(im).text((60, 80), "供應商報價 1,800,000 VND\n测试简体文字", font=f, fill="black")
    im.save(d / "a.jpg", quality=92)
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_image(p.rect, filename=str(d / "a.jpg"))
    doc.save(d / "a.pdf")
    import docx
    w = docx.Document()
    w.add_paragraph("芽庄机场接机，入住酒店")
    w.save(d / "a.docx")
    ff = ffmpeg_path()
    subprocess.run([ff, "-y", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25", "-f", "lavfi", "-i", "sine=frequency=440",
                    "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(d / "a.mp4")],
                   capture_output=True)
    (d / "a.csv").write_bytes("團號,人數\nPQ1,4\n".encode("big5"))
    m = Image.new("L", (1000, 700), 0)
    ImageDraw.Draw(m).rectangle((100, 100, 300, 200), fill=255)
    m.save(d / "mask.png")
    from docx import Document
    from openpyxl import Workbook
    doc = Document()
    doc.add_paragraph("貴賓 {{姓名}}，團號 {{團號}}")
    doc.save(d / "tpl.docx")
    wb = Workbook()
    wb.active.append(["團號", "姓名"])
    wb.active.append(["PQ1", "王小明"])
    wb.save(d / "list.xlsx")
    return {"dir": d, "tpl": d / "tpl.docx", "list": d / "list.xlsx", "jpg": d / "a.jpg", "pdf": d / "a.pdf", "docx": d / "a.docx", "mp4": d / "a.mp4", "csv": d / "a.csv",
            "mask": d / "mask.png"}


def run() -> int:
    import os
    log = os.environ.get("FF_SELFTEST_LOG")
    if log:  # Windows 視窗程式看不到輸出，寫到檔案
        sys.stdout = sys.stderr = open(log, "w", encoding="utf-8", buffering=1)
    import tools
    from core import models
    from core.common import ffmpeg_path, soffice_path
    from tools.base import Ctx
    if "--models" in sys.argv or "--download-only" in sys.argv:
        for m in models.REGISTRY:
            print("下載模型", m, flush=True)
            models._download(m)
            if not models.is_ready(m):
                print("模型下載失敗：", m, models._progress.get(m), flush=True)
                return 1
        if "--download-only" in sys.argv:
            return 0
    d = Path(tempfile.mkdtemp())
    out = d / "out"
    out.mkdir()
    s = samples(d)
    print("ffmpeg:", ffmpeg_path())
    print("soffice:", soffice_path())
    cases = [
        ("office_to_pdf", [s["docx"]], {}),
        ("chinese_convert", [s["docx"]], {"mode": "s2twp", "travel": True}),
        ("ocr", [s["pdf"]], {"txt": True}),
        ("pdf_compress_lossless", [s["pdf"]], {"strip_meta": True}),
        ("pdf_watermark", [s["pdf"]], {"mode": "text", "text": "內部資料", "layout": "tile", "opacity": "20", "size": "40"}),
        ("image_convert", [s["jpg"]], {"target": "png"}),
        ("social_crop", [s["jpg"]], {"r_4x5": True, "mode": "smart"}),
        ("video_compress", [s["mp4"]], {"height": "360", "quality": "small"}),
        ("video_cover", [s["mp4"]], {"title": "測試封面", "time": "1", "ratio": "9x16", "pos": "bottom"}),
        ("ppt_to_video", [s["pdf"]], {"secs": "1", "size": "1280x720"}),
        ("qr_code", [], {"content": "https://example.com"}),
        ("auto_mosaic", [s["jpg"]], {"who": "all", "style": "mosaic"}),
        ("voice_denoise", [s["mp4"]], {"level": "normal", "loud": True}),
        ("video_stabilize", [s["mp4"]], {"level": "10"}),
        ("best_photos", [s["jpg"]], {"top": "3", "dedupe": True}),
        ("encoding_fix", [s["csv"]], {"target": "utf-8-sig"}),
        ("archive", [s["jpg"], s["pdf"]], {"mode": "7z", "password": "1234"}),
        ("mail_merge", [s["tpl"], s["list"]], {"out": "pdf1"}),
        ("big_files", [], {"folder": str(s["dir"]), "min_mb": "0", "top": "20"}),
        ("dup_files", [], {"folder": str(s["dir"]), "min_kb": "0", "action": "report"}),
        ("recipe_run", [s["jpg"]], {"recipe": "手機照片 → JPG → 縮小到 2000px"}),
    ]
    if models.is_ready("mdx"):
        cases.append(("vocal_separate", [s["mp4"]], {"want": "both", "fmt": "mp3"}))
    if models.is_ready("lama"):
        cases.append(("inpaint", [s["jpg"]], {"quality": "lama", "_mask": True}))
    if models.is_ready("whisper"):
        cases += [("speech_to_text", [s["mp4"]], {"lang": "zh", "script": "tw"}),
                  ("video_subtitle", [s["mp4"]], {"lang": "zh", "script": "tw", "burn": True})]
    if models.is_ready("rembg"):
        cases.append(("remove_bg", [s["jpg"]], {"bg": "white"}))
    if models.is_ready("superres"):
        cases.append(("upscale", [s["jpg"]], {"scale": "2"}))
    fails = 0
    import os
    import threading
    import time as _t
    for tid, files, opts in cases:
        print("開始", tid, flush=True)
        t0 = _t.time()
        done_evt = threading.Event()

        def watchdog(name=tid, ev=done_evt):  # 卡住超過 5 分鐘就判定失敗並結束，才看得到是哪一項
            if not ev.wait(300):
                print("TIMEOUT 卡住超過 5 分鐘：", name, flush=True)
                os._exit(3)
        threading.Thread(target=watchdog, daemon=True).start()
        t = tools.TOOL_MAP[tid]
        c = Ctx(files=list(files), outdir=out, opts=dict(opts), progress=lambda *_: None,
                extra={"mask": s["mask"]} if opts.get("_mask") else {})
        try:
            res = t["fn"](c)
            ok = all(Path(r).exists() for r in res)
            print(("OK  " if ok else "FAIL"), tid, [Path(r).name for r in res], c.notes, f"{_t.time() - t0:.0f}秒", flush=True)
            fails += 0 if ok else 1
        except Exception as e:
            # 沒有說話聲的測試影片，語音功能回報「聽不到」也算正常
            if tid in ("speech_to_text", "video_subtitle") and "聽不到" in str(e):
                print("OK  ", tid, "（測試影片沒有人聲，回報正確）", flush=True)
                continue
            fails += 1
            print("FAIL", tid, e, flush=True)
            traceback.print_exc()
        finally:
            done_evt.set()
    shutil.rmtree(d, ignore_errors=True)
    print("失敗數：", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(run())

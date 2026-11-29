"""圖片工具。"""
from __future__ import annotations

import io
import os
import shutil
from pathlib import Path

from core.common import UserError, human, out_folder, out_name, tmpdir
from core import models
from .base import IMG_IN, Ctx, chk, color, num, sel, tool, txt


def open_image(path: Path):
    from PIL import Image, ImageOps
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except Exception:
        pass
    try:
        im = Image.open(path)
        im.load()
    except Exception:
        raise UserError(f"「{path.name}」打不開，可能不是圖片或檔案損壞")
    return ImageOps.exif_transpose(im)


def to_rgb(im, bg=(255, 255, 255)):
    from PIL import Image
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        base = Image.new("RGB", im.size, bg)
        base.paste(im, mask=im.getchannel("A"))
        return base
    return im.convert("RGB") if im.mode != "RGB" else im


def save_image(im, dst: Path, fmt: str, quality: int = 90):
    fmt = fmt.lower().replace("jpeg", "jpg")
    if fmt in ("jpg", "bmp", "pdf"):
        im = to_rgb(im)
    elif im.mode not in ("RGB", "RGBA", "L", "LA") and fmt != "gif":
        im = im.convert("RGBA")
    kw, pil = {}, fmt.upper()
    if fmt == "jpg":
        kw, pil = dict(quality=quality, optimize=True, progressive=True), "JPEG"
    elif fmt == "webp":
        kw = dict(quality=quality, method=6)
    elif fmt == "png":
        kw = dict(optimize=True)
    elif fmt == "ico":
        kw = dict(sizes=[(s, s) for s in (16, 32, 48, 64, 128, 256) if s <= max(im.size)] or [(16, 16)])
    elif fmt in ("tif", "tiff"):
        kw, pil = dict(compression="tiff_lzw"), "TIFF"
    elif fmt == "pdf":
        kw = dict(resolution=150)
    elif fmt == "avif":
        kw = dict(quality=quality)
    im.save(dst, format=pil, **kw)


def img_to_pdf_bytes(path: Path) -> bytes:
    import pymupdf
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg", ".png"):
        from PIL import Image
        if Image.open(path).getexif().get(0x0112, 1) == 1:
            return pymupdf.open(path).convert_to_pdf()
    im = open_image(path)
    buf = io.BytesIO()
    (im if im.mode in ("RGB", "L", "RGBA") else im.convert("RGB")).save(buf, "PNG")
    return pymupdf.open("png", buf.getvalue()).convert_to_pdf()


def jpeg_under(im, max_kb: int, max_side: int = 0) -> bytes:
    """壓到 max_kb 以內：先調品質，不夠再縮小。"""
    from PIL import Image
    im = to_rgb(im)
    if max_side and max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    while True:
        lo, hi, best = 30, 95, None
        while lo <= hi:
            q = (lo + hi) // 2
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=q, optimize=True)
            if buf.tell() <= max_kb * 1024:
                best, lo = buf.getvalue(), q + 1
            else:
                hi = q - 1
        if best or min(im.size) < 200:
            if best:
                return best
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=30, optimize=True)
            return buf.getvalue()
        im = im.resize((round(im.width * 0.85), round(im.height * 0.85)), Image.LANCZOS)


def remove_white(im, hi=205, lo=150):
    """白色背景變透明（簽名、印章用）。"""
    import numpy as np
    from PIL import Image
    a = np.array(im.convert("RGBA")).astype(np.float32)
    lum = a[..., :3].mean(axis=2)
    alpha = np.clip((hi - lum) / (hi - lo), 0, 1) * a[..., 3]
    a[..., 3] = alpha
    out = Image.fromarray(a.astype(np.uint8), "RGBA")
    box = out.getbbox()
    return out.crop(box) if box else out


# ---------------------------------------------------------------- I1 I2

@tool(id="image_convert", cat="img", icon="🎨", name="圖片格式轉換", accept=IMG_IN,
      desc="HEIC（iPhone 照片）、WebP、PNG、JPG、BMP、TIFF、ICO、AVIF 互轉",
      opts=[sel("target", "轉成", [("jpg", "JPG"), ("png", "PNG"), ("webp", "WebP"), ("bmp", "BMP"), ("tiff", "TIFF"),
                                  ("gif", "GIF"), ("ico", "ICO（網站小圖示）"), ("avif", "AVIF"), ("pdf", "PDF")]),
            num("quality", "品質（JPG/WebP，1-100）", 92, 1, 100, adv=True)])
def image_convert(c: Ctx):
    fmt = c.o("target", "jpg")
    res = []
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f.name)
        dst = out_name(c.outdir, f.stem, fmt)
        save_image(open_image(f), dst, fmt, c.oi("quality", 92))
        res.append(dst)
    return res


@tool(id="image_resize", cat="img", icon="📐", name="圖片縮小／壓縮", accept=IMG_IN,
      desc="批次縮尺寸、壓檔案大小",
      opts=[num("max_side", "最長邊不超過（像素，0＝不縮）", 1920, 0),
            num("max_kb", "檔案不超過（KB，0＝不限）", 0, 0),
            sel("target", "存成", [("keep", "保持原格式"), ("jpg", "JPG"), ("webp", "WebP"), ("png", "PNG")]),
            num("quality", "品質（1-100，越低越小）", 82, 1, 100, adv=True)])
def image_resize(c: Ctx):
    from PIL import Image
    res = []
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f.name)
        im = open_image(f)
        ms, max_kb = c.oi("max_side", 0), c.oi("max_kb", 0)
        ext = f.suffix.lower().lstrip(".") if c.o("target") == "keep" else c.o("target")
        if ext in ("heic", "heif", "jpeg", "avif"):
            ext = "jpg"
        if max_kb:
            dst = out_name(c.outdir, f.stem + "_小", "jpg")
            dst.write_bytes(jpeg_under(im, max_kb, ms))
        else:
            if ms and max(im.size) > ms:
                s = ms / max(im.size)
                im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
            dst = out_name(c.outdir, f.stem + "_小", ext)
            save_image(im, dst, ext, c.oi("quality", 82))
        res.append(dst)
    total_b = sum(f.stat().st_size for f in c.files)
    total_a = sum(p.stat().st_size for p in res)
    c.note(f"合計 {human(total_b)} → {human(total_a)}")
    return res


# ---------------------------------------------------------------- I3 證件照

def find_document(im):
    """找出照片中的證件（最大的四邊形），轉正裁切；找不到回傳 None。"""
    import cv2
    import numpy as np
    rgb = np.array(to_rgb(im))
    h, w = rgb.shape[:2]
    scale = 1000 / max(h, w)
    small = cv2.resize(rgb, (int(w * scale), int(h * scale)))
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    best = None
    for lo, hi in ((30, 100), (50, 150), (75, 200)):
        edges = cv2.dilate(cv2.Canny(gray, lo, hi), np.ones((5, 5), np.uint8), iterations=2)
        cnts, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in sorted(cnts, key=cv2.contourArea, reverse=True)[:5]:
            area = cv2.contourArea(cnt)
            if area < 0.15 * small.shape[0] * small.shape[1]:
                break
            approx = cv2.approxPolyDP(cnt, 0.02 * cv2.arcLength(cnt, True), True)
            if len(approx) == 4 and (best is None or area > best[0]):
                best = (area, approx.reshape(4, 2) / scale)
        if best:
            break
    if not best:
        return None
    pts = best[1].astype("float32")
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    tl, br, tr, bl = pts[s.argmin()], pts[s.argmax()], pts[d.argmin()], pts[d.argmax()]
    W = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    H = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    M = cv2.getPerspectiveTransform(np.array([tl, tr, br, bl], dtype="float32"),
                                    np.array([[0, 0], [W - 1, 0], [W - 1, H - 1], [0, H - 1]], dtype="float32"))
    from PIL import Image
    return Image.fromarray(cv2.warpPerspective(rgb, M, (W, H)))


@tool(id="id_photo", cat="img", icon="🛂", name="證件照批次處理", new=True, accept=IMG_IN,
      desc="護照、證件照片自動裁邊轉正，壓到指定大小，依團號＋序號命名",
      opts=[num("max_kb", "每張不超過（KB）", 200, 20),
            txt("prefix", "檔名開頭（例如團號，留空＝用原檔名）", placeholder="例：PQ0215A"),
            sel("orient", "方向", [("auto", "自動"), ("landscape", "一律橫式（護照資料頁）"), ("portrait", "一律直式")]),
            chk("crop", "自動裁掉桌面背景", True),
            num("max_side", "最長邊不超過（像素）", 1600, 400, adv=True),
            num("start", "序號從幾號開始", 1, 0, adv=True)])
def id_photo(c: Ctx):
    folder = out_folder(c.outdir, (c.o("prefix") or "證件照") + "_已處理")
    n_crop = 0
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f.name)
        im = open_image(f)
        if c.ob("crop"):
            doc = find_document(im)
            if doc is not None:
                im, n_crop = doc, n_crop + 1
        o = c.o("orient", "auto")
        if (o == "landscape" and im.height > im.width) or (o == "portrait" and im.width > im.height):
            im = im.rotate(90, expand=True)
        name = f"{c.o('prefix')}_{c.oi('start', 1) + i:03d}" if c.o("prefix") else f.stem
        (folder / f"{name}.jpg").write_bytes(jpeg_under(im, c.oi("max_kb", 200), c.oi("max_side", 1600)))
    c.note(f"共 {len(c.files)} 張，其中 {n_crop} 張自動裁切轉正" + ("；沒裁到的請檢查是否拍得太斜或背景太花" if n_crop < len(c.files) and c.ob("crop") else ""))
    return [folder]


# ---------------------------------------------------------------- I4 清除位置

@tool(id="strip_gps", cat="img", icon="📍", name="清除照片位置資訊", new=True, accept=IMG_IN,
      desc="清掉 GPS 拍攝地點等隱藏資訊，JPG 畫質完全不變",
      opts=[sel("mode", "清除範圍", [("gps", "只清位置（保留拍攝時間）"), ("all", "全部清除（位置、時間、手機型號）")])])
def strip_gps(c: Ctx):
    import piexif
    res = []
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f.name)
        ext = f.suffix.lower()
        if ext in (".jpg", ".jpeg"):
            dst = out_name(c.outdir, f.stem, "jpg")
            try:
                ex = piexif.load(str(f))
                if c.o("mode") == "all":
                    orient = ex["0th"].get(piexif.ImageIFD.Orientation)
                    ex = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}
                    if orient:
                        ex["0th"][piexif.ImageIFD.Orientation] = orient
                else:
                    ex["GPS"] = {}
                piexif.insert(piexif.dump(ex), str(f), str(dst))  # 不重新壓縮
            except Exception:
                shutil.copy(f, dst)
                piexif.remove(str(dst))
        else:
            im = open_image(f)
            fmt = "png" if ext == ".png" else "jpg"
            dst = out_name(c.outdir, f.stem, fmt)
            save_image(im, dst, fmt, 95)
        res.append(dst)
    return res


# ---------------------------------------------------------------- I5 去背

@tool(id="remove_bg", cat="img", icon="✂️", name="一鍵去背", new=True, accept=IMG_IN, model="rembg",
      desc="人物、商品去掉背景；也能把證件照背景換成白色",
      opts=[sel("bg", "背景", [("transparent", "透明（PNG）"), ("white", "白色"), ("custom", "自訂顏色")]),
            color("color", "背景顏色", "#dfe8f0", adv=False)])
def remove_bg(c: Ctx):
    import numpy as np
    import onnxruntime as ort
    from PIL import Image
    d = models.require("rembg")
    sess = ort.InferenceSession(str(d / "isnet-general-use.onnx"), providers=["CPUExecutionProvider"])
    inp = sess.get_inputs()[0].name
    res = []
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f"去背 {f.name}")
        img = to_rgb(open_image(f))
        a = np.array(img.resize((1024, 1024), Image.LANCZOS)).astype(np.float32)
        a = a / max(a.max(), 1e-6) - 0.5
        pred = sess.run(None, {inp: a.transpose(2, 0, 1)[None]})[0][0, 0]
        pred = (pred - pred.min()) / max(pred.max() - pred.min(), 1e-6)
        mask = Image.fromarray((pred * 255).astype("uint8"), "L").resize(img.size, Image.LANCZOS)
        out = img.convert("RGBA")
        out.putalpha(mask)
        bg = c.o("bg", "transparent")
        if bg == "transparent":
            dst = out_name(c.outdir, f.stem + "_去背", "png")
            out.save(dst)
        else:
            col = "#ffffff" if bg == "white" else c.o("color", "#ffffff")
            base = Image.new("RGB", out.size, col)
            base.paste(out, mask=mask)
            dst = out_name(c.outdir, f.stem + "_換背景", "jpg")
            base.save(dst, quality=95)
        res.append(dst)
    return res


# ---------------------------------------------------------------- I6 放大

@tool(id="upscale", cat="img", icon="🔎", name="照片放大變清晰", new=True, accept=IMG_IN, model="superres",
      desc="小圖、模糊截圖放大 2 倍或 4 倍，細節更清楚",
      opts=[sel("scale", "放大倍數", [("2", "2 倍"), ("4", "4 倍")])])
def upscale(c: Ctx):
    import cv2
    import numpy as np
    from PIL import Image
    d = models.require("superres")
    k = c.oi("scale", 2)
    sr = cv2.dnn_superres.DnnSuperResImpl_create()
    from core.common import ascii_path
    sr.readModel(ascii_path(d / f"FSRCNN_x{k}.pb"))
    sr.setModel("fsrcnn", k)
    res = []
    for fi, f in enumerate(c.files):
        im = to_rgb(open_image(f))
        if max(im.size) * k > 8000:
            raise UserError(f"「{f.name}」太大了，放大後會超過 8000 像素，請先縮小或改用 2 倍")
        a = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
        h, w = a.shape[:2]
        T, P = 400, 8  # 分塊處理，避免記憶體不足
        out = np.zeros((h * k, w * k, 3), np.uint8)
        tiles = [(y, x) for y in range(0, h, T) for x in range(0, w, T)]
        for ti, (y, x) in enumerate(tiles):
            c.progress((fi + ti / len(tiles)) / len(c.files), f"放大 {f.name}")
            y0, x0, y1, x1 = max(0, y - P), max(0, x - P), min(h, y + T + P), min(w, x + T + P)
            up = sr.upsample(a[y0:y1, x0:x1])
            ty, tx = (y - y0) * k, (x - x0) * k
            th, tw = (min(h, y + T) - y) * k, (min(w, x + T) - x) * k
            out[y * k:y * k + th, x * k:x * k + tw] = up[ty:ty + th, tx:tx + tw]
        dst = out_name(c.outdir, f.stem + f"_放大{k}倍", "png" if f.suffix.lower() == ".png" else "jpg")
        Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB)).save(dst, quality=95)
        res.append(dst)
    return res

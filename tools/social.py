"""社群素材。"""
from __future__ import annotations

import io
import math
from pathlib import Path

from core.common import FONT_BOLD, FONT_REG, UserError, human, out_folder, out_name, tmpdir, tsec
from .base import IMG_IN, PDF, VID_IN, Ctx, asset_opt, chk, color, num, sel, tool, txt
from .img import jpeg_under, open_image, save_image, to_rgb

POS9 = [("br", "右下"), ("bl", "左下"), ("tr", "右上"), ("tl", "左上"), ("bc", "下方置中"), ("tc", "上方置中"), ("cc", "正中間")]


def place(W, H, w, h, pos, m):
    x = {"l": m, "c": (W - w) // 2, "r": W - w - m}[pos[1]]
    y = {"t": m, "c": (H - h) // 2, "b": H - h - m}[pos[0]]
    return int(x), int(y)


# ---------------------------------------------------------------- S1 Logo

@tool(id="add_logo", cat="social", icon="🏷️", name="照片批次加 Logo", new=True, accept=IMG_IN,
      desc="一次幫很多張照片加上自己的 Logo，或做成滿版防盜浮水印",
      opts=[asset_opt("logo", "Logo", "logo", ["png", "jpg", "jpeg", "webp", "svg"]),
            sel("position", "位置", POS9 + [("tile", "滿版重複（防盜）")]),
            num("size", "Logo 寬度（照片寬的 %）", 18, 3, 80),
            num("opacity", "不透明度 %", 90, 5, 100),
            num("margin", "離邊緣（照片寬的 %）", 3, 0, 20, adv=True),
            chk("remove_white", "Logo 去白底", False, adv=True)])
def add_logo(c: Ctx):
    from PIL import Image
    from .img import remove_white
    logo = open_image(c.asset("logo")).convert("RGBA")
    if c.ob("remove_white"):
        logo = remove_white(logo)
    op = c.of("opacity", 90) / 100
    logo.putalpha(logo.getchannel("A").point(lambda v: int(v * op)))
    folder = out_folder(c.outdir, "加Logo")
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f.name)
        im = open_image(f).convert("RGBA")
        W, H = im.size
        w = max(8, int(W * c.of("size", 18) / 100))
        lg = logo.resize((w, max(1, int(logo.height * w / logo.width))), Image.LANCZOS)
        m = int(W * c.of("margin", 3) / 100)
        if c.o("position") == "tile":
            layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
            rot = lg.rotate(30, expand=True)
            for y in range(0, H, int(rot.height * 1.8) or 1):
                for x in range((y // max(rot.height, 1)) % 2 * rot.width // 2 - rot.width, W, int(rot.width * 1.6) or 1):
                    layer.alpha_composite(rot, (max(x, 0), y)) if x >= 0 else layer.alpha_composite(rot.crop((-x, 0, rot.width, rot.height)), (0, y))
            im.alpha_composite(layer)
        else:
            im.alpha_composite(lg, place(W, H, lg.width, lg.height, c.o("position", "br"), m))
        ext = "png" if f.suffix.lower() == ".png" else "jpg"
        save_image(im, folder / f"{f.stem}.{ext}", ext, 92)
    return [folder]


# ---------------------------------------------------------------- S2 社群尺寸

RATIOS = {"1x1": (1080, 1080, "IG 方形 1:1"), "4x5": (1080, 1350, "IG 直式 4:5"), "9x16": (1080, 1920, "限動／短影音 9:16"),
          "16x9": (1920, 1080, "橫式 16:9"), "fbcover": (1640, 624, "FB 封面")}


def focus_point(im):
    """找人臉中心，沒有人臉就用中間。"""
    try:
        import cv2
        import numpy as np
        g = cv2.cvtColor(np.array(to_rgb(im)), cv2.COLOR_RGB2GRAY)
        s = 800 / max(g.shape)
        g2 = cv2.resize(g, None, fx=s, fy=s) if s < 1 else g
        s = min(s, 1)
        from pathlib import Path as _P
        from core.common import ascii_path
        cas = cv2.CascadeClassifier(ascii_path(_P(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        faces = cas.detectMultiScale(g2, 1.1, 5, minSize=(30, 30))
        if len(faces):
            xs = [(x + w / 2) / s for x, y, w, h in faces]
            ys = [(y + h / 2) / s for x, y, w, h in faces]
            return sum(xs) / len(xs), sum(ys) / len(ys)
    except Exception:
        pass
    return im.width / 2, im.height / 2


def smart_crop(im, tw, th, mode="smart"):
    from PIL import Image, ImageFilter
    if mode == "blur":
        s = max(tw / im.width, th / im.height)
        bg = im.convert("RGB").resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
        bg = bg.crop(((bg.width - tw) // 2, (bg.height - th) // 2, (bg.width - tw) // 2 + tw, (bg.height - th) // 2 + th))
        bg = bg.filter(ImageFilter.GaussianBlur(40))
        s2 = min(tw / im.width, th / im.height)
        fg = im.convert("RGB").resize((round(im.width * s2), round(im.height * s2)), Image.LANCZOS)
        bg.paste(fg, ((tw - fg.width) // 2, (th - fg.height) // 2))
        return bg
    s = max(tw / im.width, th / im.height)
    cw, ch = tw / s, th / s
    fx, fy = focus_point(im) if mode == "smart" else (im.width / 2, im.height / 2)
    x0 = min(max(fx - cw / 2, 0), im.width - cw)
    y0 = min(max(fy - ch / 2, 0), im.height - ch)
    return im.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch))).resize((tw, th), Image.LANCZOS)


@tool(id="social_crop", cat="social", icon="📱", name="社群尺寸一鍵裁切", new=True, star=True, accept=IMG_IN + VID_IN,
      desc="照片裁成 IG、限動、FB 尺寸；橫的影片轉直式 9:16",
      opts=[chk("r_4x5", "IG 直式 4:5", True), chk("r_1x1", "IG 方形 1:1", False), chk("r_9x16", "限動／短影音 9:16", False),
            chk("r_16x9", "橫式 16:9", False), chk("r_fbcover", "FB 封面", False),
            sel("mode", "裁切方式", [("smart", "自動對準人臉／重點"), ("center", "取中間"), ("blur", "不裁切，空白處用模糊背景填滿")])])
def social_crop(c: Ctx):
    from .video import ffrun, probe
    keys = [k for k in RATIOS if c.ob(f"r_{k}")]
    if not keys:
        raise UserError("請至少勾一種尺寸")
    folder = out_folder(c.outdir, "社群尺寸")
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f.name)
        for k in keys:
            tw, th, label = RATIOS[k]
            if f.suffix.lower().lstrip(".") in VID_IN:
                if c.o("mode") == "blur":
                    vf = (f"split[a][b];[a]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},boxblur=30:3[bg];"
                          f"[b]scale={tw}:{th}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p")
                else:
                    vf = f"scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},format=yuv420p"
                ffrun(["-i", str(f), "-filter_complex", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                       "-c:a", "aac", "-movflags", "+faststart", str(folder / f"{f.stem}_{label.split()[0]}_{k}.mp4")],
                      c.progress, f"{f.name} → {label}", probe(f)["duration"])
            else:
                im = smart_crop(open_image(f), tw, th, c.o("mode", "smart"))
                save_image(im, folder / f"{f.stem}_{k}.jpg", "jpg", 92)
    return [folder]


# ---------------------------------------------------------------- S3 長圖

@tool(id="long_image", cat="social", icon="🧻", name="長圖拼接／切割", new=True, accept=IMG_IN, multi=True,
      desc="多張圖上下接成 LINE、微信長圖；或把一張長圖切成 IG 輪播",
      opts=[sel("mode", "要做什麼", [("stitch", "多張接成一張長圖"), ("split", "長圖切成好幾張")]),
            num("width", "統一寬度（像素）", 1080, 300, 3000, show="mode=stitch"),
            num("gap", "圖片之間的間距（像素）", 0, 0, 200, show="mode=stitch"),
            color("bg", "間距顏色", "#ffffff"),
            sel("ratio", "每張的比例", [("4x5", "IG 4:5"), ("1x1", "1:1"), ("9x16", "9:16")], show="mode=split")])
def long_image(c: Ctx):
    from PIL import Image
    if c.o("mode", "stitch") == "stitch":
        W = c.oi("width", 1080)
        ims = []
        for f in c.files:
            im = to_rgb(open_image(f))
            ims.append(im.resize((W, round(im.height * W / im.width)), Image.LANCZOS))
        gap = c.oi("gap", 0)
        H = sum(i.height for i in ims) + gap * (len(ims) - 1)
        if H > 60000:
            raise UserError("接起來太長了（超過 60000 像素），請分兩批")
        out = Image.new("RGB", (W, H), c.o("bg", "#ffffff"))
        y = 0
        for im in ims:
            out.paste(im, (0, y))
            y += im.height + gap
        dst = out_name(c.outdir, "長圖", "jpg")
        out.save(dst, quality=90, optimize=True)
        c.note(f"長圖 {W}×{H} 像素，{human(dst.stat().st_size)}")
        return [dst]
    res = []
    for f in c.files:
        im = to_rgb(open_image(f))
        rw, rh = {"4x5": (4, 5), "1x1": (1, 1), "9x16": (9, 16)}[c.o("ratio", "4x5")]
        ph = round(im.width * rh / rw)
        n = math.ceil(im.height / ph)
        folder = out_folder(c.outdir, f"{f.stem}_切割")
        for k in range(n):
            piece = Image.new("RGB", (im.width, ph), c.o("bg", "#ffffff"))
            piece.paste(im.crop((0, k * ph, im.width, min((k + 1) * ph, im.height))), (0, 0))
            piece.save(folder / f"{f.stem}_{k + 1:02d}.jpg", quality=92)
        res.append(folder)
    return res


# ---------------------------------------------------------------- S4 九宮格／拼貼

@tool(id="grid_collage", cat="social", icon="🔲", name="九宮格／多圖拼貼", new=True, accept=IMG_IN, multi=True,
      desc="一張圖切成 IG 九宮格；或多張照片拼成一張",
      opts=[sel("mode", "要做什麼", [("collage", "多張拼成一張"), ("grid", "一張切成九宮格")]),
            sel("layout", "拼貼版型", [("auto", "自動（依張數）"), ("2h", "2 張左右"), ("2v", "2 張上下"), ("4", "2×2"),
                                       ("9", "3×3"), ("1+2", "1 大 2 小"), ("1+3", "1 大 3 小")], show="mode=collage"),
            sel("canvas", "成品尺寸", [("1080x1350", "IG 直式 4:5"), ("1080x1080", "方形 1:1"), ("1080x1920", "9:16")], show="mode=collage"),
            num("gap", "間距（像素）", 12, 0, 80, show="mode=collage"), color("bg", "背景／間距顏色", "#ffffff"),
            sel("rows", "切幾排", [("3", "3 排（九宮格）"), ("2", "2 排（六宮格）"), ("1", "1 排（三連圖）")], show="mode=grid")])
def grid_collage(c: Ctx):
    from PIL import Image
    if c.o("mode", "collage") == "grid":
        res = []
        for f in c.files:
            rows = c.oi("rows", 3)
            im = to_rgb(open_image(f))
            side = 1080
            im = smart_crop(im, side * 3, side * rows, "center")
            folder = out_folder(c.outdir, f"{f.stem}_宮格")
            k = rows * 3
            for r in range(rows):
                for col in range(3):
                    im.crop((col * side, r * side, (col + 1) * side, (r + 1) * side)).save(folder / f"第{k:02d}張.jpg", quality=92)
                    k -= 1
            c.note("檔名「第01張」是要最先發的那張（IG 是倒著排的）")
            res.append(folder)
        return res
    W, H = map(int, c.o("canvas", "1080x1350").split("x"))
    g = c.oi("gap", 12)
    n = len(c.files)
    lay = c.o("layout", "auto")
    if lay == "auto":
        lay = {1: "1", 2: "2v", 3: "1+2", 4: "4", 5: "1+3"}.get(n, "9")
    # 每格 (x, y, w, h) 以 0~1 比例
    L = {"1": [(0, 0, 1, 1)], "2h": [(0, 0, .5, 1), (.5, 0, .5, 1)], "2v": [(0, 0, 1, .5), (0, .5, 1, .5)],
         "4": [(x, y, .5, .5) for y in (0, .5) for x in (0, .5)],
         "9": [(x / 3, y / 3, 1 / 3, 1 / 3) for y in range(3) for x in range(3)],
         "1+2": [(0, 0, 1, .6), (0, .6, .5, .4), (.5, .6, .5, .4)],
         "1+3": [(0, 0, 1, .6), (0, .6, 1 / 3, .4), (1 / 3, .6, 1 / 3, .4), (2 / 3, .6, 1 / 3, .4)]}[lay]
    out = Image.new("RGB", (W, H), c.o("bg", "#ffffff"))
    for (x, y, w, h), f in zip(L, c.files):
        x0, y0 = round(x * W + g / 2), round(y * H + g / 2)
        cw, ch = round(w * W - g), round(h * H - g)
        if x == 0:
            x0, cw = g, cw - g / 2
        if y == 0:
            y0, ch = g, ch - g / 2
        if x + w >= .999:
            cw = W - g - x0
        if y + h >= .999:
            ch = H - g - y0
        out.paste(smart_crop(open_image(f), int(cw), int(ch)), (int(x0), int(y0)))
    if n > len(L):
        c.note(f"這個版型放 {len(L)} 張，多的 {n - len(L)} 張沒放進去")
    dst = out_name(c.outdir, "拼貼", "jpg")
    out.save(dst, quality=92)
    return [dst]


# ---------------------------------------------------------------- S5 濾鏡

FILTERS = [("warm", "暖陽"), ("cool", "清透藍"), ("film", "復古底片"), ("vivid", "鮮豔"), ("morandi", "莫蘭迪柔和"),
           ("bw", "黑白"), ("contrast", "高對比")]


def apply_filter(im, name, k):
    from PIL import Image, ImageEnhance, ImageOps
    im = to_rgb(im)
    src = im

    def tint(img, r, g, b):
        R, G, B = img.split()
        return Image.merge("RGB", (R.point(lambda v: min(255, v * r)), G.point(lambda v: min(255, v * g)),
                                   B.point(lambda v: min(255, v * b))))
    if name == "warm":
        im = ImageEnhance.Color(tint(im, 1.08, 1.02, 0.9)).enhance(1.1)
    elif name == "cool":
        im = ImageEnhance.Brightness(tint(im, 0.94, 1.0, 1.08)).enhance(1.04)
    elif name == "film":
        im = ImageEnhance.Contrast(tint(ImageEnhance.Color(im).enhance(0.8), 1.06, 1.0, 0.92)).enhance(0.9)
        im = im.point(lambda v: int(18 + v * 0.9))
    elif name == "vivid":
        im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.35)).enhance(1.08)
    elif name == "morandi":
        im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(0.65)).enhance(0.85)
        im = Image.blend(im, Image.new("RGB", im.size, (196, 180, 170)), 0.12)
    elif name == "bw":
        im = ImageOps.grayscale(im).convert("RGB")
        im = ImageEnhance.Contrast(im).enhance(1.1)
    elif name == "contrast":
        im = ImageEnhance.Contrast(im).enhance(1.3)
    return Image.blend(src, im, k)


@tool(id="photo_filter", cat="social", icon="🌅", name="統一濾鏡色調", new=True, accept=IMG_IN,
      desc="一批照片套同一個色調，版面整齊有質感",
      opts=[sel("filter", "濾鏡", FILTERS), num("strength", "強度 %", 80, 10, 100)])
def photo_filter(c: Ctx):
    folder = out_folder(c.outdir, "濾鏡_" + dict(FILTERS)[c.o("filter", "warm")])
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f.name)
        apply_filter(open_image(f), c.o("filter", "warm"), c.of("strength", 80) / 100).save(folder / f"{f.stem}.jpg", quality=92)
    return [folder]


# ---------------------------------------------------------------- S6 封面

def draw_title(im, title, sub, pos, size_pct):
    from PIL import Image, ImageDraw, ImageFont
    im = im.convert("RGBA")
    W, H = im.size
    fs = max(16, int(W * size_pct / 100))
    f1 = ImageFont.truetype(str(FONT_BOLD), fs)
    f2 = ImageFont.truetype(str(FONT_REG), int(fs * 0.5))

    def wrap(text, font, maxw):
        lines, cur = [], ""
        for ch in text:
            if font.getlength(cur + ch) > maxw and cur:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        return lines + ([cur] if cur else [])
    L1 = wrap(title, f1, W * 0.86)
    L2 = wrap(sub, f2, W * 0.86) if sub else []
    lh1, lh2 = fs * 1.25, fs * 0.5 * 1.4
    block = len(L1) * lh1 + (len(L2) * lh2 + fs * 0.3 if L2 else 0)
    y0 = {"bottom": H - block - H * 0.08, "center": (H - block) / 2, "top": H * 0.08}[pos]
    shade = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(shade)
    band_top, band_bot = y0 - H * 0.06, y0 + block + H * 0.06
    for yy in range(int(max(band_top, 0)), int(min(band_bot, H))):
        t = min((yy - band_top) / (H * 0.06), (band_bot - yy) / (H * 0.06), 1)
        d.line([(0, yy), (W, yy)], fill=(0, 0, 0, int(110 * t)))
    im.alpha_composite(shade)
    d = ImageDraw.Draw(im)
    y = y0
    for ln in L1:
        d.text((W / 2, y), ln, font=f1, fill="white", anchor="ma")
        y += lh1
    y += fs * 0.3
    for ln in L2:
        d.text((W / 2, y), ln, font=f2, fill=(240, 236, 230), anchor="ma")
        y += lh2
    return im.convert("RGB")


@tool(id="video_cover", cat="social", icon="🖼️", name="影片封面產生器", new=True, accept=VID_IN + IMG_IN,
      desc="從影片挑一個畫面，加上標題字，做成封面",
      opts=[txt("title", "標題", placeholder="例：富國島跳島一日遊"), txt("subtitle", "副標（可空白）"),
            txt("time", "取第幾秒的畫面", "1"),
            sel("ratio", "封面比例", [("9x16", "9:16（短影音）"), ("4x5", "4:5"), ("1x1", "1:1"), ("16x9", "16:9（YouTube）"), ("orig", "跟影片一樣")]),
            sel("pos", "標題位置", [("bottom", "下方"), ("center", "中間"), ("top", "上方")]),
            num("size", "標題大小（畫面寬的 %）", 8, 3, 20, adv=True)])
def video_cover(c: Ctx):
    from .video import ff
    import subprocess
    from core.common import NO_WINDOW
    if not c.o("title"):
        raise UserError("請填標題")
    res = []
    for f in c.files:
        if f.suffix.lower().lstrip(".") in VID_IN:
            fr = tmpdir() / "frame.png"
            subprocess.run([ff(), "-y", "-ss", str(tsec(c.o("time")) or 0), "-i", str(f), "-frames:v", "1", str(fr)],
                           capture_output=True, creationflags=NO_WINDOW)
            if not fr.exists():
                raise UserError(f"「{f.name}」在第 {c.o('time')} 秒取不到畫面，請改一個時間")
            im = open_image(fr)
        else:
            im = open_image(f)
        r = c.o("ratio", "9x16")
        if r != "orig":
            tw, th = RATIOS[r][:2]
            im = smart_crop(im, tw, th)
        im = draw_title(im, c.o("title"), c.o("subtitle", ""), c.o("pos", "bottom"), c.of("size", 8))
        dst = out_name(c.outdir, f.stem + "_封面", "jpg")
        im.save(dst, quality=92)
        res.append(dst)
    return res


# ---------------------------------------------------------------- S7 QR

@tool(id="qr_code", cat="social", icon="🔳", name="QR Code 產生器", new=True, accept=[], nofiles=True,
      desc="網址、LINE 帳號、問卷的 QR Code，中間可以放 Logo",
      opts=[txt("content", "內容（網址或文字）", placeholder="https://…"),
            txt("name", "檔名", placeholder="QRCode"),
            asset_opt("logo", "中間放 Logo（可不選）", "logo", ["png", "jpg", "jpeg", "webp"]),
            color("fg", "顏色", "#222222"), color("bg", "背景", "#ffffff", adv=True),
            num("px", "尺寸（像素）", 1000, 200, 4000, adv=True), txt("caption", "下方說明文字（可空白）", adv=True)])
def qr_code(c: Ctx):
    import qrcode
    from PIL import Image, ImageDraw, ImageFont
    data = (c.o("content") or "").strip()
    if not data:
        raise UserError("請填 QR Code 的內容")
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, border=3, box_size=20)
    q.add_data(data)
    q.make(fit=True)
    im = q.make_image(fill_color=c.o("fg", "#222222"), back_color=c.o("bg", "#ffffff")).convert("RGB")
    px = c.oi("px", 1000)
    im = im.resize((px, px), Image.NEAREST)
    logo = None
    try:
        logo = c.asset("logo")
    except UserError:
        pass
    if logo:
        lg = open_image(logo).convert("RGBA")
        w = int(px * 0.22)
        lg = lg.resize((w, int(lg.height * w / lg.width)), Image.LANCZOS)
        pad = int(px * 0.015)
        box = Image.new("RGBA", (lg.width + pad * 2, lg.height + pad * 2), c.o("bg", "#ffffff"))
        box.alpha_composite(lg, (pad, pad))
        im.paste(box.convert("RGB"), ((px - box.width) // 2, (px - box.height) // 2))
    if c.o("caption"):
        f = ImageFont.truetype(str(FONT_BOLD), int(px * 0.055))
        can = Image.new("RGB", (px, int(px * 1.1)), c.o("bg", "#ffffff"))
        can.paste(im, (0, 0))
        ImageDraw.Draw(can).text((px / 2, px * 1.02), c.o("caption"), font=f, fill=c.o("fg", "#222222"), anchor="mm")
        im = can
    dst = out_name(c.outdir, c.o("name", "QRCode"), "png")
    im.save(dst)
    return [dst]


# ---------------------------------------------------------------- S8 一鍵壓縮

@tool(id="msg_compress", cat="social", icon="📨", name="傳 LINE／微信一鍵壓縮", new=True, star=True, accept=IMG_IN + VID_IN + PDF,
      desc="照片、影片、PDF 直接壓成適合傳訊息的大小，不用懂設定",
      opts=[sel("level", "壓縮程度", [("normal", "一般（畫質好）"), ("small", "小一點"), ("tiny", "越小越好")]),
            num("video_mb", "影片不超過幾 MB", 25, 1, 500, adv=True)])
def msg_compress(c: Ctx):
    from .pdf import strong_compress
    from .video import compress_video
    lv = c.o("level", "normal")
    img_side, img_kb = {"normal": (2048, 900), "small": (1600, 500), "tiny": (1280, 250)}[lv]
    v_h = {"normal": "1080", "small": "720", "tiny": "480"}[lv]
    pdf_dpi = {"normal": 150, "small": 120, "tiny": 96}[lv]
    folder = out_folder(c.outdir, "傳訊息用")
    before = after = 0
    for i, f in enumerate(c.files):
        c.progress(i / len(c.files), f.name)
        ext = f.suffix.lower().lstrip(".")
        before += f.stat().st_size
        if ext in VID_IN:
            dst = folder / f"{f.stem}.mp4"
            compress_video(f, dst, v_h, "small", c.of("video_mb", 25), c.progress, f"壓縮 {f.name}")
        elif ext == "pdf":
            dst = folder / f.name
            strong_compress(f, dst, pdf_dpi, 70, False, c)
        else:
            dst = folder / f"{f.stem}.jpg"
            dst.write_bytes(jpeg_under(open_image(f), img_kb, img_side))
        after += dst.stat().st_size
    c.note(f"合計 {human(before)} → {human(after)}")
    return [folder]

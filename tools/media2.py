"""1.5 階段 B 批：圖片影音進階。"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np

from core.common import ASSETS, NO_WINDOW, UserError, ascii_path, out_folder, out_name, tmpdir
from core import models
from .base import AUD_IN, IMG_IN, VID_IN, Ctx, chk, num, sel, tool, txt
from .img import open_image, to_rgb
from .video import ff, ffrun, probe

FACE_MODEL = ASSETS / "models" / "face_yunet.onnx"
DENOISE_MODEL = ASSETS / "models" / "voice_denoise.rnnn"


# ---------------------------------------------------------------- 人臉偵測

_det = {}


def detect_faces(bgr) -> list[tuple[int, int, int, int]]:
    import cv2
    h, w = bgr.shape[:2]
    key = (w, h)
    if key not in _det:
        _det[key] = cv2.FaceDetectorYN.create(ascii_path(FACE_MODEL), "", (w, h), 0.6, 0.3, 5000)
    _, faces = _det[key].detect(bgr)
    out = []
    if faces is not None:
        for f in faces:
            x, y, fw, fh = [int(v) for v in f[:4]]
            out.append((max(x, 0), max(y, 0), fw, fh))
    return out


def blur_regions(bgr, boxes, style="mosaic", pad=0.25):
    import cv2
    h, w = bgr.shape[:2]
    for x, y, bw, bh in boxes:
        px, py = int(bw * pad), int(bh * pad)
        x0, y0, x1, y1 = max(x - px, 0), max(y - py, 0), min(x + bw + px, w), min(y + bh + py, h)
        roi = bgr[y0:y1, x0:x1]
        if roi.size == 0:
            continue
        if style == "mosaic":
            k = max(6, min(roi.shape[:2]) // 10)
            small = cv2.resize(roi, (max(1, roi.shape[1] // k), max(1, roi.shape[0] // k)), interpolation=cv2.INTER_LINEAR)
            bgr[y0:y1, x0:x1] = cv2.resize(small, (roi.shape[1], roi.shape[0]), interpolation=cv2.INTER_NEAREST)
        else:
            k = max(15, (min(roi.shape[:2]) // 3) | 1)
            bgr[y0:y1, x0:x1] = cv2.GaussianBlur(roi, (k, k), 0)
    return bgr


def pick_faces(faces, who):
    if who == "all" or len(faces) <= 1:
        return faces if who == "all" else ([] if who == "others" else faces)
    big = max(faces, key=lambda f: f[2] * f[3])
    return [f for f in faces if f is not big]


@tool(id="auto_mosaic", cat="img", icon="🫥", name="自動打馬賽克", new=True, accept=IMG_IN + VID_IN,
      desc="照片、影片裡的人臉自動打馬賽克或模糊（可保留主角）",
      opts=[sel("who", "要遮誰", [("all", "所有人臉"), ("others", "除了最大的那張臉（保留主角，遮路人）")]),
            sel("style", "樣式", [("mosaic", "馬賽克"), ("blur", "模糊")])])
def auto_mosaic(c: Ctx):
    import cv2
    res = []
    for f in c.files:
        if f.suffix.lower().lstrip(".") in VID_IN:
            info = probe(f)
            cap = cv2.VideoCapture(ascii_path(f))
            fps = cap.get(cv2.CAP_PROP_FPS) or 30
            W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
            dst = out_name(c.outdir, f.stem + "_馬賽克", "mp4")
            cmd = [ff(), "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", f"{fps}", "-i", "-",
                   "-i", str(f), "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                   "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(dst)]
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=NO_WINDOW)
            i, last = 0, []
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                if i % 2 == 0:  # 每兩格偵測一次，中間沿用，速度快一倍
                    last = pick_faces(detect_faces(frame), c.o("who", "all"))
                p.stdin.write(blur_regions(frame, last, c.o("style", "mosaic")).tobytes())
                i += 1
                if i % 30 == 0:
                    c.progress(i / total, f"處理 {f.name}")
            cap.release()
            p.stdin.close()
            p.wait()
            if p.returncode != 0 or i == 0:
                raise UserError(f"「{f.name}」處理失敗，可能是影片格式不支援，請先轉成 MP4")
        else:
            im = to_rgb(open_image(f))
            bgr = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
            faces = pick_faces(detect_faces(bgr), c.o("who", "all"))
            out = blur_regions(bgr, faces, c.o("style", "mosaic"))
            dst = out_name(c.outdir, f.stem + "_馬賽克", "jpg")
            from PIL import Image
            Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB)).save(dst, quality=93)
            c.note(f"{f.name}：遮了 {len(faces)} 張臉")
        res.append(dst)
    return res


# ---------------------------------------------------------------- 消除路人／雜物

@tool(id="inpaint", cat="img", icon="🪄", name="消除路人／雜物", new=True, accept=["jpg", "jpeg", "png", "webp"],
      desc="塗掉照片裡的路人、垃圾桶、電線，自動補上背景",
      opts=[dict(key="mask", label="要消除的地方", type="mask"),
            sel("quality", "品質", [("lama", "高品質（第一次要下載約 200 MB）"), ("fast", "快速（適合小東西）")])])
def inpaint(c: Ctx):
    import cv2
    from PIL import Image
    if len(c.files) != 1:
        raise UserError("消除路人一次處理一張照片")
    if not c.extra.get("mask"):
        raise UserError("請先按「塗抹要消除的地方」，把要消除的東西塗起來")
    f = c.files[0]
    img = to_rgb(open_image(f))
    mask = Image.open(c.extra["mask"]).convert("L").resize(img.size)
    m = (np.array(mask) > 127).astype(np.uint8)
    if m.sum() == 0:
        raise UserError("沒有塗到任何地方")
    a = np.array(img)
    if c.o("quality", "lama") == "fast":
        out = cv2.inpaint(cv2.cvtColor(a, cv2.COLOR_RGB2BGR), m * 255, 7, cv2.INPAINT_TELEA)
        out = cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
    else:
        d = models.require("lama")
        import onnxruntime as ort
        c.progress(0.2, "載入模型")
        sess = ort.InferenceSession(str(d / "lama_fp32.onnx"), providers=["CPUExecutionProvider"])
        ys, xs = np.where(m > 0)
        H, W = m.shape
        bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        side = int(max(bw, bh) * 2.2) + 32  # 取塗抹區周圍一塊來補，細節比整張縮小好
        side = min(max(side, 256), max(W, H))
        cx, cy = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2
        x0 = int(min(max(cx - side // 2, 0), max(W - side, 0)))
        y0 = int(min(max(cy - side // 2, 0), max(H - side, 0)))
        x1, y1 = min(x0 + side, W), min(y0 + side, H)
        crop, mc = a[y0:y1, x0:x1], m[y0:y1, x0:x1]
        mc = cv2.dilate(mc, np.ones((9, 9), np.uint8))
        ci = cv2.resize(crop, (512, 512), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        mi = (cv2.resize(mc, (512, 512), interpolation=cv2.INTER_NEAREST) > 0).astype(np.float32)
        c.progress(0.5, "補背景中")
        names = [i.name for i in sess.get_inputs()]
        o = sess.run(None, {names[0]: ci.transpose(2, 0, 1)[None], names[1]: mi[None, None]})[0][0].transpose(1, 2, 0)
        if o.max() <= 1.5:
            o = o * 255
        o = cv2.resize(np.clip(o, 0, 255).astype(np.uint8), (x1 - x0, y1 - y0), interpolation=cv2.INTER_CUBIC)
        soft = cv2.GaussianBlur(mc.astype(np.float32), (15, 15), 0)[..., None]
        blended = (o * soft + crop * (1 - soft)).astype(np.uint8)
        out = a.copy()
        out[y0:y1, x0:x1] = blended
    dst = out_name(c.outdir, f.stem + "_已消除", "jpg")
    Image.fromarray(out).save(dst, quality=95)
    return [dst]


# ---------------------------------------------------------------- 人聲降噪

@tool(id="voice_denoise", cat="vid", sub="音訊", icon="🎙️", name="人聲降噪", new=True, accept=VID_IN + AUD_IN,
      desc="海邊、車上錄的影片，風聲、引擎聲壓下去，人聲變清楚",
      opts=[sel("level", "降噪程度", [("normal", "一般（推薦）"), ("strong", "強（雜音很大時）")]),
            chk("loud", "順便把音量調到適中", True)])
def voice_denoise(c: Ctx):
    tmp = tmpdir()
    shutil.copy(DENOISE_MODEL, tmp / "dn.rnnn")  # 路徑放進工作資料夾，避開中文路徑問題
    chain = ["highpass=f=80", "arnndn=m=dn.rnnn:mix=" + ("0.85" if c.o("level") == "normal" else "1")]
    if c.o("level") == "strong":
        chain.append("afftdn=nf=-25")
    if c.ob("loud"):
        chain.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    res = []
    for f in c.files:
        info = probe(f)
        if not info["audio"]:
            raise UserError(f"「{f.name}」沒有聲音")
        is_vid = f.suffix.lower().lstrip(".") in VID_IN and info["video"]
        ext = "mp4" if is_vid else (f.suffix.lstrip(".").lower() if f.suffix.lower().lstrip(".") in ("mp3", "m4a", "wav", "flac") else "mp3")
        dst = out_name(c.outdir, f.stem + "_降噪", ext)
        args = ["-i", str(f), "-af", ",".join(chain)]
        args += (["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"] if is_vid else
                 {"mp3": ["-c:a", "libmp3lame", "-b:a", "192k"], "m4a": ["-c:a", "aac", "-b:a", "192k"],
                  "wav": ["-c:a", "pcm_s16le"], "flac": ["-c:a", "flac"]}[ext])
        ffrun(args + [str(dst)], c.progress, f"降噪 {f.name}", info["duration"], cwd=str(tmp))
        res.append(dst)
    return res


# ---------------------------------------------------------------- 人聲／音樂分離（MDX）

N_FFT, HOP, DIM_F, DIM_T, COMP = 6144, 1024, 3072, 256, 1.022


def _stft(x):  # x: [2, L] → [4, DIM_F, frames]
    win = np.hanning(N_FFT + 1)[:-1].astype(np.float32)
    pad = N_FFT // 2
    x = np.pad(x, ((0, 0), (pad, pad)), mode="reflect")
    n = 1 + (x.shape[1] - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(n)[:, None]
    frames = x[:, idx] * win  # [2, n, N_FFT]
    spec = np.fft.rfft(frames, axis=-1).transpose(0, 2, 1)  # [2, bins, n]
    out = np.stack([spec.real, spec.imag], axis=1).reshape(4, spec.shape[1], n)  # 同 UVR：每聲道 實部、虛部
    return out[:, :DIM_F].astype(np.float32)


def _istft(s, length):  # s: [4, DIM_F, frames] → [2, length]
    win = np.hanning(N_FFT + 1)[:-1].astype(np.float32)
    bins = N_FFT // 2 + 1
    full = np.zeros((4, bins, s.shape[2]), np.float32)
    full[:, :DIM_F] = s
    full = full.reshape(2, 2, bins, -1)
    spec = (full[:, 0] + 1j * full[:, 1]).transpose(0, 2, 1)  # [2, n, bins]
    frames = np.fft.irfft(spec, n=N_FFT, axis=-1) * win
    n = frames.shape[1]
    total = N_FFT + HOP * (n - 1)
    out = np.zeros((2, total), np.float32)
    norm = np.zeros(total, np.float32)
    for i in range(n):
        out[:, i * HOP:i * HOP + N_FFT] += frames[:, i]
        norm[i * HOP:i * HOP + N_FFT] += win ** 2
    out /= np.maximum(norm, 1e-8)
    pad = N_FFT // 2
    return out[:, pad:pad + length]


def separate(mix: np.ndarray, sess, progress) -> np.ndarray:
    """回傳伴奏（instrumental）；人聲 = 原音 − 伴奏×補償。"""
    chunk = HOP * (DIM_T - 1)
    trim = N_FFT // 2
    gen = chunk - 2 * trim
    n = mix.shape[1]
    pad = gen - n % gen
    mp = np.concatenate([np.zeros((2, trim), np.float32), mix, np.zeros((2, pad + trim), np.float32)], axis=1)
    outs = []
    steps = list(range(0, n + pad, gen))
    name = sess.get_inputs()[0].name
    for k, i in enumerate(steps):
        progress(0.1 + 0.85 * k / len(steps), f"分離中 {k + 1}/{len(steps)}")
        spec = _stft(mp[:, i:i + chunk])[None]
        o = sess.run(None, {name: spec})[0][0]
        outs.append(_istft(o, chunk)[:, trim:-trim])
    return np.concatenate(outs, axis=1)[:, :n]


@tool(id="vocal_separate", cat="vid", sub="音訊", icon="🎤", name="人聲／音樂分離", new=True, accept=VID_IN + AUD_IN, model="mdx",
      desc="把歌曲或影片的人聲和背景音樂分開（做卡拉 OK、換配樂）",
      opts=[sel("want", "要輸出", [("both", "人聲＋伴奏兩個檔"), ("inst", "只要伴奏（去人聲）"), ("vocal", "只要人聲")]),
            sel("fmt", "存成", [("mp3", "MP3"), ("wav", "WAV（無損）")])])
def vocal_separate(c: Ctx):
    import onnxruntime as ort
    d = models.require("mdx")
    sess = ort.InferenceSession(str(d / "UVR-MDX-NET-Inst_HQ_3.onnx"), providers=["CPUExecutionProvider"])
    res = []
    for f in c.files:
        c.progress(0.02, f"讀取 {f.name}")
        r = subprocess.run([ff(), "-i", str(f), "-vn", "-f", "f32le", "-ac", "2", "-ar", "44100", "-"],
                           capture_output=True, creationflags=NO_WINDOW)
        if r.returncode != 0 or not r.stdout:
            raise UserError(f"「{f.name}」讀不到聲音")
        mix = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).T.copy()
        inst = separate(mix, sess, c.progress)
        vocal = mix - inst * COMP
        folder = out_folder(c.outdir, f"{f.stem}_分離")
        fmt = c.o("fmt", "mp3")
        enc = ["-c:a", "libmp3lame", "-b:a", "256k"] if fmt == "mp3" else ["-c:a", "pcm_s16le"]
        want = c.o("want", "both")
        for label, data, flag in (("伴奏", inst, want in ("both", "inst")), ("人聲", vocal, want in ("both", "vocal"))):
            if not flag:
                continue
            subprocess.run([ff(), "-y", "-f", "f32le", "-ac", "2", "-ar", "44100", "-i", "-"] + enc +
                           [str(folder / f"{f.stem}_{label}.{fmt}")],
                           input=np.clip(data.T, -1, 1).astype(np.float32).tobytes(), capture_output=True,
                           creationflags=NO_WINDOW)
        res.append(folder)
    return res


# ---------------------------------------------------------------- 影片防手震

def has_filter(name: str) -> bool:
    r = subprocess.run([ff(), "-hide_banner", "-filters"], capture_output=True, text=True, creationflags=NO_WINDOW)
    return f" {name} " in r.stdout


@tool(id="video_stabilize", cat="vid", sub="剪輯", icon="🫨", name="影片防手震", new=True, accept=VID_IN,
      desc="手持拍攝的晃動變穩（畫面邊緣會稍微放大裁掉）",
      opts=[sel("level", "穩定程度", [("10", "一般（推薦）"), ("20", "強（晃很大時）"), ("5", "輕微")])])
def video_stabilize(c: Ctx):
    res = []
    lv = c.oi("level", 10)
    for f in c.files:
        d = probe(f)["duration"]
        dst = out_name(c.outdir, f.stem + "_防手震", "mp4")
        enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart"]
        if has_filter("vidstabdetect"):
            tmp = tmpdir()
            ffrun(["-i", str(f), "-vf", f"vidstabdetect=shakiness=8:accuracy=15:result=t.trf", "-f", "null", "-"],
                  lambda fr, m: c.progress(fr * 0.4, m), f"分析晃動 {f.name}", d, cwd=str(tmp))
            ffrun(["-i", str(f), "-vf", f"vidstabtransform=input=t.trf:smoothing={lv * 2}:zoom=3,unsharp=5:5:0.6"] + enc + [str(dst)],
                  lambda fr, m: c.progress(0.4 + fr * 0.6, m), f"穩定畫面 {f.name}", d, cwd=str(tmp))
        else:
            ffrun(["-i", str(f), "-vf", "deshake=rx=32:ry=32"] + enc + [str(dst)], c.progress, f"穩定畫面 {f.name}", d)
        res.append(dst)
    return res


# ---------------------------------------------------------------- 挑最佳照片

def photo_score(p: Path) -> dict:
    import cv2
    im = to_rgb(open_image(p))
    im.thumbnail((1200, 1200))
    a = np.array(im)
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    sharp = cv2.Laplacian(g, cv2.CV_64F).var()
    mean = g.mean()
    expo = 1 - min(abs(mean - 125) / 125, 1)
    clip = ((g < 8).mean() + (g > 247).mean())
    faces = detect_faces(cv2.cvtColor(a, cv2.COLOR_RGB2BGR))
    s = min(sharp / 300, 1) * 55 + expo * 30 + (1 - min(clip * 4, 1)) * 15 + min(len(faces), 3) * 3
    return {"score": round(s, 1), "sharp": sharp, "faces": len(faces)}


@tool(id="best_photos", cat="auto", icon="🏅", name="挑最佳照片", new=True, accept=IMG_IN,
      desc="一大堆照片自動評分，挑出最清楚、曝光最好的幾張",
      opts=[num("top", "挑幾張", 10, 1, 500), chk("dedupe", "相似的照片只留一張", True)])
def best_photos(c: Ctx):
    from openpyxl import Workbook
    from .auto import dhash
    scored = []
    for i, f in enumerate(c.files):
        c.progress(0.9 * i / len(c.files), f"評分 {f.name}")
        try:
            scored.append((photo_score(f), f, dhash(f) if c.ob("dedupe") else None))
        except Exception:
            pass
    scored.sort(key=lambda x: -x[0]["score"])
    picked, hashes = [], []
    for s, f, h in scored:
        if h is not None and any(bin(h ^ x).count("1") <= 12 for x in hashes):
            continue
        picked.append((s, f))
        if h is not None:
            hashes.append(h)
        if len(picked) >= c.oi("top", 10):
            break
    folder = out_folder(c.outdir, "精選照片")
    for k, (s, f) in enumerate(picked, 1):
        shutil.copy2(f, folder / f"{k:02d}_{f.name}")
    wb = Workbook()
    ws = wb.active
    ws.append(["排名", "檔名", "分數", "清晰度", "人臉數"])
    for k, (s, f, _) in enumerate(scored, 1):
        ws.append([k, f.name, s["score"], round(s["sharp"]), s["faces"]])
    wb.save(folder / "全部照片評分.xlsx")
    c.note(f"從 {len(c.files)} 張挑出 {len(picked)} 張；檔名前面的數字是名次，原本的照片沒有動")
    return [folder]


# ---------------------------------------------------------------- 截圖標註（介面裡的編輯器，這裡只登記）

from .base import TOOLS
TOOLS.append(dict(id="annotate", cat="img", icon="✏️", name="截圖標註", new=True, page="annotate", accept=[], opts=[],
                  desc="截圖加箭頭、框框、文字、編號、馬賽克，做教學 SOP", fn=None))

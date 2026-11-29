"""影片／音訊工具。"""
from __future__ import annotations

import re
import shutil
import subprocess
import threading
from pathlib import Path

from core.common import (FONT_REG, NO_WINDOW, UserError, ffmpeg_path, out_folder, out_name, tmpdir, tsec)
from core import models
from .base import AUD_IN, VID_IN, IMG_IN, Ctx, asset_opt, chk, num, sel, tool, txt


def ff() -> str:
    p = ffmpeg_path()
    if not p:
        raise UserError("找不到影片引擎（ffmpeg），請重新安裝轉檔工廠")
    return p


def probe(src: Path) -> dict:
    r = subprocess.run([ff(), "-hide_banner", "-i", str(src)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    e = r.stderr
    info = {"duration": 0.0, "w": 0, "h": 0, "audio": "Audio:" in e, "video": "Video:" in e, "rotate": 0}
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", e)
    if m:
        info["duration"] = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", e)
    if m:
        info["w"], info["h"] = int(m[1]), int(m[2])
    m = re.search(r"rotation of (-?[\d.]+)|rotate\s*:\s*(-?\d+)", e)
    if m:
        rot = abs(int(float(m[1] or m[2]))) % 180
        if rot == 90:
            info["w"], info["h"] = info["h"], info["w"]
    return info


def ffrun(args: list[str], progress, label: str, total: float = 0, cwd=None):
    cmd = [ff(), "-hide_banner", "-y", "-nostdin", "-progress", "pipe:1", "-nostats"] + args
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                         errors="replace", creationflags=NO_WINDOW, cwd=cwd)
    err: list[str] = []
    t = threading.Thread(target=lambda: err.extend(p.stderr), daemon=True)
    t.start()
    for line in p.stdout:
        if line.startswith("out_time_us=") and total:
            try:
                progress(min(int(line.split("=")[1]) / 1e6 / total, 0.99), label)
            except ValueError:
                pass
    p.wait()
    t.join(timeout=2)
    if p.returncode != 0:
        tail = "".join(err).strip().splitlines()[-4:]
        raise RuntimeError("影片處理失敗：\n" + "\n".join(tail))


CRF = {"high": 20, "medium": 24, "small": 28, "tiny": 32}


def vcodec(target="mp4", quality="high", height="") -> list[str]:
    crf = CRF.get(quality, 23)
    vf = ["-vf", f"scale=-2:'min({height},ih)'"] if height and height != "original" else []
    if target == "webm":
        return vf + ["-c:v", "libvpx-vp9", "-crf", str(crf + 8), "-b:v", "0", "-row-mt", "1", "-deadline", "good",
                     "-cpu-used", "4", "-c:a", "libopus", "-b:a", "128k"]
    if target == "avi":
        return vf + ["-c:v", "mpeg4", "-q:v", str(max(2, (crf - 16) // 2)), "-c:a", "libmp3lame", "-b:a", "192k"]
    a = vf + ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k"]
    if target in ("mp4", "mov"):
        a += ["-movflags", "+faststart"]
    return a


def audio_input(src: Path) -> Path:
    """微信語音（silk）先解成 wav，其他格式直接用。"""
    head = src.read_bytes()[:12]
    if b"SILK_V3" in head or src.suffix.lower() in (".silk", ".slk"):
        import pilk
        tmp = tmpdir()
        pcm = tmp / "a.pcm"
        try:
            pilk.decode(str(src), str(pcm), pcm_rate=24000)
        except Exception:
            raise UserError(f"「{src.name}」這個微信語音檔解不開")
        wav = tmp / (src.stem + ".wav")
        subprocess.run([ff(), "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(pcm), str(wav)],
                       capture_output=True, creationflags=NO_WINDOW)
        return wav
    return src


# ---------------------------------------------------------------- V1-V8

@tool(id="video_convert", cat="vid", sub="轉檔", icon="🎬", name="影片格式轉換", accept=VID_IN,
      desc="MOV、MKV、AVI、WMV… 轉 MP4 等常用格式",
      opts=[sel("target", "轉成", [("mp4", "MP4（最通用）"), ("mov", "MOV"), ("mkv", "MKV"), ("webm", "WebM（網頁）"), ("avi", "AVI")]),
            sel("quality", "畫質", [("high", "高"), ("medium", "中"), ("small", "省空間")])])
def video_convert(c: Ctx):
    res = []
    for f in c.files:
        dst = out_name(c.outdir, f.stem, c.o("target", "mp4"))
        ffrun(["-i", str(f)] + vcodec(c.o("target", "mp4"), c.o("quality", "high")) + [str(dst)],
              c.progress, f"轉換 {f.name}", probe(f)["duration"])
        res.append(dst)
    return res


def compress_video(src: Path, dst: Path, height="1080", quality="small", max_mb=0, progress=None, label=""):
    info = probe(src)
    if max_mb and info["duration"]:
        kbps = max(int(max_mb * 8192 * 0.93 / info["duration"]) - 128, 150)
        vf = ["-vf", f"scale=-2:'min({height},ih)'"] if height != "original" else []
        ffrun(["-i", str(src)] + vf + ["-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{kbps}k",
                                       "-maxrate", f"{int(kbps * 1.2)}k", "-bufsize", f"{kbps * 2}k",
                                       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(dst)],
              progress, label, info["duration"])
    else:
        ffrun(["-i", str(src)] + vcodec("mp4", quality, height) + [str(dst)], progress, label, info["duration"])


@tool(id="video_compress", cat="vid", sub="轉檔", icon="🗜️", name="影片壓縮", accept=VID_IN,
      desc="把影片變小，輸出 MP4",
      opts=[sel("height", "解析度", [("original", "維持原本"), ("1080", "1080p"), ("720", "720p"), ("480", "480p")], "1080"),
            sel("quality", "壓縮程度", [("medium", "輕度（畫質好）"), ("small", "中度（推薦）"), ("tiny", "重度（最小）")], "small"),
            num("max_mb", "指定不超過幾 MB（0＝不指定）", 0, 0, adv=True)])
def video_compress(c: Ctx):
    res = []
    for f in c.files:
        dst = out_name(c.outdir, f.stem + "_壓縮", "mp4")
        compress_video(f, dst, c.o("height", "1080"), c.o("quality", "small"), c.of("max_mb", 0), c.progress, f"壓縮 {f.name}")
        res.append(dst)
    return res


@tool(id="video_trim", cat="vid", sub="剪輯", icon="✂️", name="影片剪輯", accept=VID_IN + AUD_IN,
      desc="只留某一段（開頭到結尾時間）",
      opts=[txt("start", "開始時間", placeholder="例 0:15 或 1:02:30"), txt("end", "結束時間（留空＝到最後）", placeholder="例 1:30"),
            chk("fast", "快速無損剪（不重新編碼，切點可能差 1-2 秒）", True, adv=True)])
def video_trim(c: Ctx):
    start, end = tsec(c.o("start")) or 0, tsec(c.o("end"))
    res = []
    for f in c.files:
        ext = f.suffix.lstrip(".").lower() or "mp4"
        dst = out_name(c.outdir, f.stem + "_剪", ext)
        args = ["-ss", str(start), "-i", str(f)]
        if end:
            if end <= start:
                raise UserError("結束時間要比開始時間晚")
            args += ["-t", str(end - start)]
        if c.ob("fast"):
            args += ["-c", "copy", "-avoid_negative_ts", "make_zero"]
        elif ext in [x for x in AUD_IN]:
            pass
        else:
            args += vcodec(ext if ext in ("mp4", "mov", "mkv", "webm", "avi") else "mp4", "high")
        ffrun(args + [str(dst)], c.progress, f"剪輯 {f.name}", (end - start) if end else probe(f)["duration"] - start)
        res.append(dst)
    return res


@tool(id="video_gif", cat="vid", sub="剪輯", icon="🎞️", name="影片轉 GIF", accept=VID_IN, desc="截一段做成會動的 GIF",
      opts=[txt("start", "從第幾秒開始", "0"), num("duration", "長度（秒）", 5, 1, 60), num("width", "寬度（像素）", 480, 100, 1200, adv=True),
            num("fps", "每秒張數", 12, 5, 30, adv=True)])
def video_gif(c: Ctx):
    res = []
    for f in c.files:
        dst = out_name(c.outdir, f.stem, "gif")
        vf = (f"fps={c.oi('fps', 12)},scale={c.oi('width', 480)}:-1:flags=lanczos,split[a][b];"
              "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4")
        d = c.of("duration", 5)
        ffrun(["-ss", str(tsec(c.o("start")) or 0), "-t", str(d), "-i", str(f), "-filter_complex", vf, "-loop", "0", str(dst)],
              c.progress, f"做 GIF {f.name}", d)
        res.append(dst)
    return res


AUDIO = {"mp3": ["-c:a", "libmp3lame"], "m4a": ["-c:a", "aac"], "aac": ["-c:a", "aac"], "wav": ["-c:a", "pcm_s16le"],
         "flac": ["-c:a", "flac"], "ogg": ["-c:a", "libvorbis"]}
BITRATES = [("320k", "最高 320k"), ("192k", "標準 192k"), ("128k", "省空間 128k")]


def _audio_out(c: Ctx, suffix=""):
    t = c.o("target", "mp3")
    a = list(AUDIO[t])
    if t not in ("wav", "flac"):
        a += ["-b:a", c.o("bitrate", "192k")]
    res = []
    for f in c.files:
        src = audio_input(f)
        dst = out_name(c.outdir, f.stem + suffix, t)
        ffrun(["-i", str(src), "-vn"] + a + [str(dst)], c.progress, f"處理 {f.name}", probe(src)["duration"])
        res.append(dst)
    return res


@tool(id="extract_audio", cat="vid", sub="音訊", icon="🎵", name="影片抽出音樂", accept=VID_IN, desc="把影片的聲音存成 MP3 等",
      opts=[sel("target", "存成", [("mp3", "MP3"), ("m4a", "M4A"), ("wav", "WAV（無損）"), ("flac", "FLAC（無損）")]),
            sel("bitrate", "音質", BITRATES, "192k", adv=True)])
def extract_audio(c: Ctx):
    return _audio_out(c)


@tool(id="audio_convert", cat="vid", sub="音訊", icon="🎧", name="音訊格式轉換", accept=AUD_IN,
      desc="MP3、M4A、WAV、FLAC、OGG、AMR、微信語音互轉",
      opts=[sel("target", "轉成", [("mp3", "MP3"), ("m4a", "M4A"), ("wav", "WAV"), ("flac", "FLAC"), ("ogg", "OGG"), ("aac", "AAC")]),
            sel("bitrate", "音質", BITRATES, "192k", adv=True)])
def audio_convert(c: Ctx):
    return _audio_out(c)


@tool(id="video_mute", cat="vid", sub="剪輯", icon="🔇", name="影片去除聲音", accept=VID_IN, desc="拿掉影片的聲音（畫質不變）")
def video_mute(c: Ctx):
    res = []
    for f in c.files:
        dst = out_name(c.outdir, f.stem + "_無聲", f.suffix.lstrip(".") or "mp4")
        ffrun(["-i", str(f), "-an", "-c:v", "copy", str(dst)], c.progress, f"去聲音 {f.name}", probe(f)["duration"])
        res.append(dst)
    return res


@tool(id="video_frames", cat="vid", sub="剪輯", icon="📸", name="影片截圖", accept=VID_IN, desc="每隔幾秒截一張圖",
      opts=[num("every", "每幾秒截一張", 2, 0.1, step=0.5)])
def video_frames(c: Ctx):
    res = []
    for f in c.files:
        folder = out_folder(c.outdir, f"{f.stem}_截圖")
        ffrun(["-i", str(f), "-vf", f"fps=1/{c.of('every', 2)}", "-q:v", "2", str(folder / "截圖_%04d.jpg")],
              c.progress, f"截圖 {f.name}", probe(f)["duration"])
        res.append(folder)
    return res


# ---------------------------------------------------------------- V9 合併、V11 片頭片尾

def normalize(src: Path, dst: Path, w: int, h: int, progress, label, still_secs=3.0):
    """統一尺寸、畫格、聲音，方便接起來。圖片會變成幾秒的畫面。"""
    is_img = src.suffix.lower().lstrip(".") in IMG_IN
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,"
          "setsar=1,fps=30,format=yuv420p")
    if is_img:
        from .img import open_image
        tmp = tmpdir() / "still.png"
        open_image(src).convert("RGB").save(tmp)
        args = ["-loop", "1", "-t", str(still_secs), "-i", str(tmp), "-f", "lavfi", "-t", str(still_secs),
                "-i", "anullsrc=r=48000:cl=stereo", "-vf", vf, "-map", "0:v", "-map", "1:a"]
        dur = still_secs
    else:
        info = probe(src)
        dur = info["duration"]
        if info["audio"]:
            args = ["-i", str(src), "-vf", vf, "-map", "0:v:0", "-map", "0:a:0"]
        else:
            args = ["-i", str(src), "-f", "lavfi", "-t", str(dur), "-i", "anullsrc=r=48000:cl=stereo",
                    "-vf", vf, "-map", "0:v:0", "-map", "1:a"]
    ffrun(args + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-ar", "48000", "-ac", "2",
                  "-b:a", "160k", "-shortest", str(dst)], progress, label, dur)


def concat(parts: list[Path], dst: Path, progress, label):
    lst = parts[0].parent / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    ffrun(["-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "-movflags", "+faststart", str(dst)],
          progress, label, 0, cwd=str(parts[0].parent))


SIZES = [("first", "跟第一支影片一樣"), ("1920x1080", "橫式 1080p"), ("1080x1920", "直式 1080×1920"), ("1080x1080", "方形 1080")]


def pick_size(opt, first: Path):
    if opt == "first":
        i = probe(first)
        w, h = i["w"] or 1920, i["h"] or 1080
        return w - w % 2, h - h % 2
    w, h = opt.split("x")
    return int(w), int(h)


@tool(id="video_merge", cat="vid", sub="剪輯", icon="🔗", name="影片合併", new=True, accept=VID_IN + IMG_IN, multi=True,
      desc="多段影片依順序接成一支，可拖拉排序；尺寸不同會自動統一",
      opts=[sel("size", "輸出尺寸", SIZES), txt("name", "檔名", placeholder="合併影片"),
            num("still", "放圖片時每張停幾秒", 3, 1, 30, adv=True)])
def video_merge(c: Ctx):
    if len(c.files) < 2:
        raise UserError("合併至少要放 2 個檔案")
    w, h = pick_size(c.o("size", "first"), c.files[0])
    tmp = tmpdir()
    parts = []
    for i, f in enumerate(c.files):
        p = tmp / f"p{i:03d}.mp4"
        normalize(f, p, w, h, lambda fr, m: c.progress((i + fr) / (len(c.files) + 1), m), f"整理第 {i + 1} 段", c.of("still", 3))
        parts.append(p)
    dst = out_name(c.outdir, c.o("name", "合併影片"), "mp4")
    concat(parts, dst, c.progress, "接起來")
    shutil.rmtree(tmp, ignore_errors=True)
    return [dst]


@tool(id="video_intro_outro", cat="vid", sub="剪輯", icon="🎬", name="加片頭片尾", new=True, accept=VID_IN,
      desc="每支影片自動接上你設定的片頭、片尾（影片或圖片都可以）",
      opts=[asset_opt("intro", "片頭（可不選）", "intro", VID_IN + IMG_IN),
            asset_opt("outro", "片尾（可不選）", "outro", VID_IN + IMG_IN),
            num("still", "片頭片尾是圖片時停幾秒", 3, 1, 15, adv=True)])
def video_intro_outro(c: Ctx):
    intro = outro = None
    try:
        intro = c.asset("intro")
    except UserError:
        pass
    try:
        outro = c.asset("outro")
    except UserError:
        pass
    if not intro and not outro:
        raise UserError("請至少選一個片頭或片尾")
    res = []
    for f in c.files:
        w, h = pick_size("first", f)
        tmp = tmpdir()
        seq = [x for x in (intro, f, outro) if x]
        parts = []
        for i, s in enumerate(seq):
            p = tmp / f"p{i}.mp4"
            normalize(s, p, w, h, c.progress, f"整理 {f.name}", c.of("still", 3))
            parts.append(p)
        dst = out_name(c.outdir, f.stem + "_含片頭片尾", "mp4")
        concat(parts, dst, c.progress, "接起來")
        shutil.rmtree(tmp, ignore_errors=True)
        res.append(dst)
    return res


# ---------------------------------------------------------------- V12 配樂、V13 變速

@tool(id="video_music", cat="vid", sub="音訊", icon="🎼", name="影片配樂", new=True, accept=VID_IN,
      desc="加背景音樂；有人說話時音樂自動變小聲",
      opts=[asset_opt("music", "背景音樂", "music", AUD_IN),
            num("volume", "音樂音量 %", 35, 5, 200),
            sel("mode", "原本的聲音", [("duck", "保留，說話時音樂自動變小（推薦）"), ("mix", "保留，直接混在一起"), ("replace", "拿掉，只留音樂")]),
            num("fade", "結尾淡出（秒）", 2, 0, 10, adv=True)])
def video_music(c: Ctx):
    music = audio_input(c.asset("music"))
    vol = c.of("volume", 35) / 100
    res = []
    for f in c.files:
        info = probe(f)
        d = info["duration"]
        fade = c.of("fade", 2)
        mus = f"[1:a]volume={vol},afade=t=out:st={max(d - fade, 0)}:d={fade}[m]"
        mode = c.o("mode", "duck")
        if mode == "replace" or not info["audio"]:
            fc, amap = mus, "[m]"
        elif mode == "mix":
            fc, amap = mus + ";[0:a][m]amix=inputs=2:duration=first:normalize=0[a]", "[a]"
        else:
            fc = (mus + ";[0:a]asplit=2[v1][v2];[m][v1]sidechaincompress=threshold=0.03:ratio=10:attack=20:release=400[d];"
                  "[v2][d]amix=inputs=2:duration=first:normalize=0[a]")
            amap = "[a]"
        dst = out_name(c.outdir, f.stem + "_配樂", "mp4")
        ffrun(["-i", str(f), "-stream_loop", "-1", "-i", str(music), "-filter_complex", fc, "-map", "0:v:0", "-map", amap,
               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", str(d), "-movflags", "+faststart", str(dst)],
              c.progress, f"配樂 {f.name}", d)
        res.append(dst)
    return res


@tool(id="video_speed", cat="vid", sub="剪輯", icon="⏩", name="影片變速", new=True, accept=VID_IN,
      desc="縮時（加快）或慢動作",
      opts=[sel("speed", "速度", [("2", "2 倍快"), ("4", "4 倍快（縮時）"), ("8", "8 倍快"), ("1.5", "1.5 倍快"),
                                 ("0.5", "0.5 倍（慢動作）"), ("0.25", "0.25 倍（超慢）")], "2"),
            chk("mute", "拿掉聲音（快轉時聲音通常不好聽）", True)])
def video_speed(c: Ctx):
    s = c.of("speed", 2)
    res = []
    for f in c.files:
        info = probe(f)
        args = ["-i", str(f), "-filter:v", f"setpts=PTS/{s}"]
        if c.ob("mute") or not info["audio"]:
            args += ["-an"]
        else:
            chain, r = [], s
            while r > 2:
                chain.append("atempo=2.0")
                r /= 2
            while r < 0.5:
                chain.append("atempo=0.5")
                r /= 0.5
            chain.append(f"atempo={r}")
            args += ["-filter:a", ",".join(chain)]
        dst = out_name(c.outdir, f.stem + f"_{s:g}倍速", "mp4")
        ffrun(args + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac",
                      "-movflags", "+faststart", str(dst)], c.progress, f"變速 {f.name}", info["duration"] / s)
        res.append(dst)
    return res


# ---------------------------------------------------------------- V10 字幕、D15 語音轉文字

def transcribe(src: Path, c: Ctx, lang="zh"):
    d = models.require("whisper")
    from faster_whisper import WhisperModel
    c.progress(0.02, "載入語音模型")
    model = WhisperModel(str(d), device="cpu", compute_type="int8")
    total = probe(src)["duration"] or 1
    segs, _ = model.transcribe(str(src), language=None if lang == "auto" else lang, vad_filter=True, beam_size=5,
                               initial_prompt="以下是普通話的句子，請加上標點符號。" if lang == "zh" else None)
    out = []
    for s in segs:
        out.append((s.start, s.end, s.text.strip()))
        c.progress(min(s.end / total, 0.98) * 0.9, f"聽寫中 {int(s.end)} / {int(total)} 秒")
    return out


def to_trad(segs, how):
    if how == "none":
        return segs
    import opencc
    cv = opencc.OpenCC({"tw": "s2twp", "t": "s2t", "s": "t2s"}[how])
    return [(a, b, cv.convert(t)) for a, b, t in segs]


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(segs, path: Path):
    path.write_text("".join(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(segs, 1)),
                    encoding="utf-8")


LANGS = [("zh", "中文"), ("auto", "自動偵測"), ("en", "英文"), ("vi", "越南文"), ("yue", "粵語")]
SCRIPT = [("tw", "繁體（台灣用語）"), ("t", "繁體"), ("s", "簡體"), ("none", "不轉換")]


@tool(id="video_subtitle", cat="vid", sub="字幕", icon="💬", name="影片自動上字幕", new=True, accept=VID_IN, model="whisper",
      desc="自動聽寫影片裡說的話，產生字幕檔（可修改），也能直接燒進影片",
      opts=[sel("lang", "影片說的語言", LANGS), sel("script", "字幕文字", SCRIPT),
            chk("burn", "把字幕燒進影片（任何播放器都看得到）", True),
            num("fontsize", "字幕大小", 18, 8, 60, adv=True)])
def video_subtitle(c: Ctx):
    res = []
    for f in c.files:
        segs = to_trad(transcribe(f, c, c.o("lang", "zh")), c.o("script", "tw"))
        if not segs:
            raise UserError(f"「{f.name}」聽不到說話的聲音")
        srt = out_name(c.outdir, f.stem, "srt")
        write_srt(segs, srt)
        res.append(srt)
        if c.ob("burn"):
            tmp = tmpdir()
            shutil.copy(srt, tmp / "subs.srt")
            (tmp / "fonts").mkdir()
            shutil.copy(FONT_REG, tmp / "fonts" / FONT_REG.name)
            style = f"FontName=Noto Sans CJK TC,FontSize={c.oi('fontsize', 18)},Outline=1.5,Shadow=0,MarginV=24"
            dst = out_name(c.outdir, f.stem + "_字幕", "mp4")
            ffrun(["-i", str(f), "-vf", f"subtitles=subs.srt:fontsdir=fonts:force_style='{style}'",
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "copy",
                   "-movflags", "+faststart", str(dst)], c.progress, "燒字幕", probe(f)["duration"], cwd=str(tmp))
            res.append(dst)
    c.note("字幕檔（.srt）可以用記事本打開修改")
    return res

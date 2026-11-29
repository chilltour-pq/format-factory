"""CI 用：確認新模型的下載網址和推論都正常（不打包、不發版）。"""
import sys
import tempfile
from pathlib import Path

from core import models
from tools import TOOL_MAP
from tools.base import Ctx
from PIL import Image, ImageDraw

names = sys.argv[1:] or ["lama", "mdx"]
d = Path(tempfile.mkdtemp())
img = Image.new("RGB", (800, 600), (120, 170, 210))
dr = ImageDraw.Draw(img)
dr.rectangle((0, 380, 800, 600), fill=(90, 140, 70))
dr.rectangle((350, 250, 420, 450), fill=(200, 30, 30))
img.save(d / "a.jpg")
m = Image.new("L", (800, 600), 0)
ImageDraw.Draw(m).rectangle((340, 240, 430, 460), fill=255)
m.save(d / "mask.png")
fail = 0
for n in names:
    print("下載", n, flush=True)
    models._download(n)
    if not models.is_ready(n):
        print("下載失敗", n, models._progress.get(n))
        fail += 1
        continue
    out = d / ("out_" + n)
    out.mkdir()
    if n == "lama":
        c = Ctx(files=[d / "a.jpg"], outdir=out, opts={"quality": "lama"}, progress=lambda *a: None, extra={"mask": d / "mask.png"})
        r = TOOL_MAP["inpaint"]["fn"](c)
        px = Image.open(r[0]).convert("RGB").getpixel((385, 330))
        print("lama 補完的顏色", px, "（原本紅色 200,30,30，應該變成天空或草地色）")
        if px[0] > 170 and px[1] < 80:
            fail += 1
    if n == "mdx":
        import subprocess
        from core.common import ffmpeg_path
        subprocess.run([ffmpeg_path(), "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=8", "-ac", "2", str(d / "a.wav")],
                       capture_output=True)
        c = Ctx(files=[d / "a.wav"], outdir=out, opts={"want": "both", "fmt": "wav"}, progress=lambda *a: None)
        r = TOOL_MAP["vocal_separate"]["fn"](c)
        print("mdx 輸出", sorted(p.name for p in Path(r[0]).iterdir()))
print("失敗數", fail)
sys.exit(1 if fail else 0)

"""第一次使用才下載的模型（下載一次，之後離線可用）。離線安裝包會預先放在程式資料夾的 models/ 裡。"""
from __future__ import annotations

import shutil
import threading
import urllib.request
from pathlib import Path

from .common import EXTRA_DIRS, MODELS, UserError

HF = ["https://huggingface.co", "https://hf-mirror.com"]
RAW = "https://raw.githubusercontent.com"

REGISTRY = {
    "whisper": {
        "label": "語音辨識模型",
        "size_mb": 480,
        "used_by": "語音轉文字、影片自動字幕",
        "files": {
            name: [f"{h}/Systran/faster-whisper-small/resolve/main/{name}" for h in HF]
            for name in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")
        },
    },
    "rembg": {
        "label": "去背模型",
        "size_mb": 170,
        "used_by": "一鍵去背",
        "files": {"isnet-general-use.onnx": [
            "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"]},
    },
    "superres": {
        "label": "放大模型",
        "size_mb": 1,
        "used_by": "照片放大變清晰",
        "files": {
            "FSRCNN_x2.pb": [f"{RAW}/Saafke/FSRCNN_Tensorflow/master/models/FSRCNN_x2.pb"],
            "FSRCNN_x4.pb": [f"{RAW}/Saafke/FSRCNN_Tensorflow/master/models/FSRCNN_x4.pb"],
        },
    },
    "lama": {
        "label": "消除路人模型",
        "size_mb": 210,
        "used_by": "消除路人／雜物（高品質）",
        "files": {"lama_fp32.onnx": [f"{h}/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx" for h in HF]},
    },
    "mdx": {
        "label": "人聲分離模型",
        "size_mb": 65,
        "used_by": "人聲／音樂分離",
        "files": {"UVR-MDX-NET-Inst_HQ_3.onnx": [
            "https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/UVR-MDX-NET-Inst_HQ_3.onnx"]},
    },
}

_progress: dict[str, dict] = {}
_lock = threading.Lock()


def model_dir(name: str) -> Path:
    for base in EXTRA_DIRS:  # 離線安裝包會把模型放在程式裡
        bundled = base / "models" / name
        if bundled.is_dir() and all((bundled / f).exists() for f in REGISTRY[name]["files"]):
            return bundled
    return MODELS / name


def is_ready(name: str) -> bool:
    d = model_dir(name)
    return all((d / f).exists() for f in REGISTRY[name]["files"])


def status() -> dict:
    return {k: {"label": v["label"], "size_mb": v["size_mb"], "used_by": v["used_by"],
                "ready": is_ready(k), "progress": _progress.get(k)} for k, v in REGISTRY.items()}


def require(name: str):
    if not is_ready(name):
        m = REGISTRY[name]
        raise UserError(f"這個功能需要先下載「{m['label']}」（約 {m['size_mb']} MB）", code=f"need_model:{name}")
    return model_dir(name)


def _download(name: str):
    spec = REGISTRY[name]
    dest = MODELS / name
    dest.mkdir(parents=True, exist_ok=True)
    total_est = spec["size_mb"] * 1024 * 1024
    done = 0
    try:
        for fname, urls in spec["files"].items():
            target = dest / fname
            if target.exists():
                done += target.stat().st_size
                continue
            last_err = None
            for url in urls:
                try:
                    tmp = target.with_suffix(target.suffix + ".part")
                    req = urllib.request.Request(url, headers={"User-Agent": "FormatFactory/1.0"})
                    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                        while True:
                            chunk = r.read(1 << 20)
                            if not chunk:
                                break
                            f.write(chunk)
                            done += len(chunk)
                            _progress[name] = {"state": "downloading", "frac": min(done / total_est, 0.99)}
                    shutil.move(tmp, target)
                    last_err = None
                    break
                except Exception as e:  # 換下一個來源
                    last_err = e
            if last_err:
                raise last_err
        _progress[name] = {"state": "done", "frac": 1}
    except Exception as e:
        _progress[name] = {"state": "error", "frac": 0, "msg": f"下載失敗，請確認網路後再試一次（{e}）"}


def start_download(name: str):
    if name not in REGISTRY:
        raise UserError("沒有這個模型")
    with _lock:
        if _progress.get(name, {}).get("state") == "downloading":
            return
        _progress[name] = {"state": "downloading", "frac": 0}
    threading.Thread(target=_download, args=(name,), daemon=True).start()

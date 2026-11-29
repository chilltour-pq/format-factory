"""轉檔工廠：本機伺服器（介面在瀏覽器／程式視窗裡）。檔案只在這台電腦上處理。"""
from __future__ import annotations

import hashlib
import io
import json
import secrets
import shutil
import socket
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from flask import Flask, jsonify, make_response, request, send_file, send_from_directory

from core import license as lic
from core import models
from core.common import (ASSET_KINDS, BASE, DATA, MY_ASSETS, VERSION, UserError, ffmpeg_path, list_assets,
                         load_settings, output_dir, save_settings, soffice_path)
import tools
from tools.base import Ctx
from tools.batchc import all_recipes
from core import desktop, updater

PORT, PHONE_PORT = 8765, 8766
UPDATE_URL = "https://api.github.com/repos/chilltour-pq/format-factory/releases/latest"
BATCH = {"recipe_run", "best_photos", "add_logo", "social_crop", "id_photo", "photo_filter", "msg_compress", "photo_organize", "dup_photos",
         "batch_rename", "long_image", "grid_collage", "strip_gps", "image_resize"}

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 ** 3
POOL = ThreadPoolExecutor(max_workers=2)
JOBS: dict[str, dict] = {}
WORK: dict[str, dict] = {}  # 需要密碼／模型時暫存檔案，等使用者補資料後重跑


def clean_name(n: str) -> str:
    n = Path((n or "").replace("\\", "/")).name
    for ch in '<>:"|?*\x00':
        n = n.replace(ch, "_")
    return n or "檔案"


# ---------------------------------------------------------------- 存取控制（手機連線）

PAIR = {"pin": "", "token": ""}


def is_local() -> bool:
    return request.remote_addr in ("127.0.0.1", "::1")


@app.before_request
def gate():
    p = request.path
    if not is_local():
        if not load_settings().get("phone_enabled"):
            return "手機連線未開啟", 403
        if p in ("/pair", "/") or p.startswith("/static"):
            pass
        elif request.cookies.get("ff_pair") != PAIR["token"] or not PAIR["token"]:
            return jsonify(error="請先輸入配對碼", code="need_pair"), 401
    if p.startswith("/api/") and not p.startswith(("/api/env", "/api/license")) and not lic.is_activated() \
            and not (lic.is_admin() and is_local()):
        return jsonify(error="尚未開通，請輸入激活碼", code="need_activation"), 403


@app.post("/pair")
def pair():
    if (request.json or {}).get("pin") == PAIR["pin"] and PAIR["pin"]:
        r = make_response(jsonify(ok=True))
        r.set_cookie("ff_pair", PAIR["token"], max_age=60 * 60 * 24 * 30, httponly=True, samesite="Lax")
        return r
    return jsonify(error="配對碼不對"), 401


# ---------------------------------------------------------------- 頁面與環境

@app.get("/")
def index():
    return send_from_directory(BASE / "static", "index.html")


@app.get("/static/<path:p>")
def static_files(p):
    return send_from_directory(BASE / "static", p)


@app.get("/api/env")
def env():
    s = load_settings()
    return jsonify(tools=tools.public_tools(), ffmpeg=bool(ffmpeg_path()), soffice=bool(soffice_path()),
                   settings=s, recipes=all_recipes(), version=VERSION, models=models.status(), activated=lic.is_activated(),
                   machine=lic.machine_code(), admin=lic.is_admin() and is_local(), local=is_local(),
                   asset_kinds=ASSET_KINDS, platform=sys.platform, need_pair=not is_local() and request.cookies.get("ff_pair") != PAIR["token"])


# ---------------------------------------------------------------- 工作

def run_job(jid: str):
    job, w = JOBS[jid], WORK[jid]
    tool = tools.TOOL_MAP[w["tool"]]

    def progress(frac: float, msg: str = ""):
        job["progress"] = round(max(0.0, min(frac, 1.0)), 3)
        if msg:
            job["msg"] = msg

    job.update(status="running", msg="處理中", progress=0)
    t0 = time.time()
    keep = False
    try:
        ctx = Ctx(files=w["files"], outdir=w.get("outdir") or output_dir(), opts=dict(w["opts"]), progress=progress, extra=w["extra"])
        outs = [Path(p) for p in (tool["fn"](ctx) or [])]
        job["outputs"] = [{"name": p.name, "path": str(p), "dir": p.is_dir(),
                           "size": (sum(x.stat().st_size for x in p.rglob("*") if x.is_file()) if p.is_dir() else p.stat().st_size)}
                          for p in outs]
        job.update(status="done", progress=1, notes=ctx.notes, msg=f"完成（{time.time() - t0:.0f} 秒）")
    except UserError as e:
        code = e.code or ""
        if code == "need_password":
            job.update(status="need_password", msg=str(e))
            keep = True
        elif code.startswith("need_model:"):
            job.update(status="need_model", model=code.split(":", 1)[1], msg=str(e))
            keep = True
        else:
            job.update(status="error", msg=str(e))
    except Exception as e:  # noqa
        traceback.print_exc()
        job.update(status="error", msg=f"出了點問題：{e}")
    finally:
        if not keep:
            shutil.rmtree(w["dir"], ignore_errors=True)
            WORK.pop(jid, None)
        if w.get("done_cb"):
            w["done_cb"](job)


def submit(tool_id, files, opts, extra, workdir, outdir=None, done_cb=None, label_files=None):
    jid = uuid.uuid4().hex[:10]
    t = tools.TOOL_MAP[tool_id]
    JOBS[jid] = dict(id=jid, tool=t["name"], tool_id=tool_id, files=label_files or [f.name for f in files], status="queued",
                     progress=0, msg="排隊中", outputs=[], notes=[], created=time.time())
    WORK[jid] = dict(tool=tool_id, files=files, opts=opts, extra=extra, dir=workdir, outdir=outdir, done_cb=done_cb)
    POOL.submit(run_job, jid)
    return jid


@app.post("/api/jobs")
def create_job():
    tid = request.form.get("tool")
    t = tools.TOOL_MAP.get(tid)
    if not t or not t.get("fn"):
        return jsonify(error="沒有這個功能"), 400
    up = request.files.getlist("files")
    local_paths = [Path(x) for x in request.form.getlist("paths") if x] if is_local() else []
    local_paths = [x for x in local_paths if x.is_file()]
    if not up and not local_paths and not t.get("nofiles"):
        return jsonify(error="請先放入檔案"), 400
    opts = {k[4:]: v for k, v in request.form.items() if k.startswith("opt_")}
    for o in t["opts"]:
        if o["type"] == "checkbox":
            opts[o["key"]] = opts.get(o["key"]) in ("1", "true", "on")
    base = Path(tempfile.mkdtemp(prefix="ffu_"))
    extra = {}
    for k in request.files:
        if k.startswith("extra_"):
            f = request.files[k]
            p = base / "_extra" / clean_name(f.filename)
            p.parent.mkdir(exist_ok=True)
            f.save(p)
            extra[k[6:]] = p
    saved = []
    for i, f in enumerate(up):
        p = base / f"{i:03d}" / clean_name(f.filename)
        p.parent.mkdir()
        f.save(p)
        saved.append(p)
    for i, x in enumerate(local_paths, len(up)):  # 右鍵選單送來的檔案：複製一份來處理，原檔不動
        p = base / f"{i:03d}" / x.name
        p.parent.mkdir()
        shutil.copy2(x, p)
        saved.append(p)
    groups = [saved] if (t.get("multi") or t.get("nofiles") or tid in BATCH) else [[f] for f in saved]
    ids = []
    for g in groups:
        wd = Path(tempfile.mkdtemp(prefix="ffj_"))
        moved = []
        for f in g:
            shutil.move(str(f.parent), wd / f.parent.name)
            moved.append(wd / f.parent.name / f.name)
        ex = {}
        for k, p in extra.items():  # 每個工作各自一份額外檔
            q = wd / "_extra" / p.name
            q.parent.mkdir(exist_ok=True)
            shutil.copy(p, q)
            ex[k] = q
        ids.append(submit(tid, moved, opts, ex, wd))
    shutil.rmtree(base, ignore_errors=True)
    return jsonify(ids=ids)


@app.post("/api/jobs/<jid>/retry")
def retry(jid):
    if jid not in WORK:
        return jsonify(error="這個工作已經結束，請重新放檔案"), 400
    pw = (request.json or {}).get("password")
    if pw is not None:
        WORK[jid]["opts"]["_password"] = pw
    POOL.submit(run_job, jid)
    JOBS[jid].update(status="queued", msg="排隊中")
    return jsonify(ok=True)


@app.get("/api/jobs")
def list_jobs():
    return jsonify(sorted(JOBS.values(), key=lambda j: -j["created"]))


@app.post("/api/clear")
def clear_jobs():
    for k in [k for k, v in JOBS.items() if v["status"] in ("done", "error", "need_password", "need_model")]:
        JOBS.pop(k)
        w = WORK.pop(k, None)
        if w:
            shutil.rmtree(w["dir"], ignore_errors=True)
    return jsonify(ok=True)


@app.get("/api/download/<jid>/<int:idx>")
def download(jid, idx):
    job = JOBS.get(jid)
    if not job or idx >= len(job["outputs"]):
        return "找不到檔案", 404
    o = job["outputs"][idx]
    p = Path(o["path"])
    if o["dir"]:
        z = Path(tempfile.mkdtemp()) / f"{p.name}.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for x in sorted(p.rglob("*")):
                if x.is_file():
                    zf.write(x, x.relative_to(p.parent))
        return send_file(z, as_attachment=True, download_name=z.name)
    return send_file(p, as_attachment=True, download_name=p.name)


# ---------------------------------------------------------------- 設計室

def designs_dir() -> Path:
    from core.common import data_dir
    d = data_dir() / "designs"
    (d / "media").mkdir(parents=True, exist_ok=True)
    return d


def _did(i: str) -> str:
    return "".join(ch for ch in (i or "") if ch.isalnum() or ch in "-_")[:40]


@app.get("/api/designs")
def designs_list():
    out = []
    for f in sorted(designs_dir().glob("*.json"), key=lambda x: -x.stat().st_mtime):
        try:
            d = json.loads(f.read_text("utf-8"))
            out.append({"id": f.stem, "name": d.get("name", ""), "w": d.get("w"), "h": d.get("h"),
                        "pages": len(d.get("pages", [])), "updated": f.stat().st_mtime,
                        "thumb": f"/api/designs/{f.stem}/thumb?t={int(f.stat().st_mtime)}"})
        except Exception:
            pass
    return jsonify(out)


@app.get("/api/designs/<did>")
def design_get(did):
    f = designs_dir() / f"{_did(did)}.json"
    if not f.exists():
        return jsonify(error="找不到這個作品"), 404
    return send_file(f, mimetype="application/json")


@app.put("/api/designs/<did>")
def design_put(did):
    import base64
    j = request.json or {}
    did = _did(did)
    if not did:
        return jsonify(error="id 不對"), 400
    thumb = j.pop("thumb", None)
    (designs_dir() / f"{did}.json").write_text(json.dumps(j, ensure_ascii=False), "utf-8")
    if thumb and thumb.startswith("data:image"):
        (designs_dir() / f"{did}.thumb.jpg").write_bytes(base64.b64decode(thumb.split(",", 1)[1]))
    return jsonify(ok=True)


@app.get("/api/designs/<did>/thumb")
def design_thumb(did):
    f = designs_dir() / f"{_did(did)}.thumb.jpg"
    if not f.exists():
        return "", 404
    return send_file(f, mimetype="image/jpeg")


@app.delete("/api/designs/<did>")
def design_del(did):
    for f in designs_dir().glob(f"{_did(did)}.*"):
        f.unlink(missing_ok=True)
    return jsonify(ok=True)


@app.post("/api/design-media")
def design_media_up():
    f = request.files.get("file")
    if not f:
        return jsonify(error="沒有檔案"), 400
    raw = f.read()
    ext = Path(f.filename or "").suffix.lower()
    if ext in (".heic", ".heif", ".tif", ".tiff", ".bmp", ".avif") or not ext:
        from PIL import Image
        from tools.img import open_image
        tmp = Path(tempfile.mkdtemp()) / ("x" + (ext or ".img"))
        tmp.write_bytes(raw)
        im = open_image(tmp)
        buf = io.BytesIO()
        (im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")).save(buf, "PNG" if im.mode in ("RGBA", "LA", "P") else "JPEG", quality=92)
        raw, ext = buf.getvalue(), (".png" if im.mode in ("RGBA", "LA", "P") else ".jpg")
    name = hashlib.sha1(raw).hexdigest()[:20] + ext
    (designs_dir() / "media" / name).write_bytes(raw)
    return jsonify(url=f"/api/design-media/{name}", name=name)


@app.get("/api/design-media-list")
def design_media_list():
    fs = sorted((f for f in (designs_dir() / "media").iterdir() if f.is_file()), key=lambda f: -f.stat().st_mtime)[:60]
    return jsonify([{"url": f"/api/design-media/{f.name}", "name": f.name} for f in fs])


@app.get("/api/design-media/<name>")
def design_media_get(name):
    return send_from_directory(designs_dir() / "media", Path(name).name)


@app.post("/api/design-media/<name>/removebg")
def design_media_removebg(name):
    """照片去背：結果另存一張 PNG。"""
    src = designs_dir() / "media" / Path(name).name
    if not src.exists():
        return jsonify(error="找不到照片"), 404
    try:
        tool = tools.TOOL_MAP["remove_bg"]
        out = Path(tempfile.mkdtemp())
        opts = {o["key"]: o.get("default") for o in tool["opts"]}
        opts.update({"bg": "transparent", "mode": "transparent"})
        ctx = Ctx(files=[src], outdir=out, opts=opts, progress=lambda *a: None)
        res = [Path(p) for p in tool["fn"](ctx)]
        png = next((p for p in res if p.suffix.lower() == ".png"), res[0])
        raw = png.read_bytes()
        nm = hashlib.sha1(raw).hexdigest()[:20] + ".png"
        (designs_dir() / "media" / nm).write_bytes(raw)
        return jsonify(url=f"/api/design-media/{nm}", name=nm)
    except UserError as e:
        code = e.code or ""
        return jsonify(error=str(e), model=code.split(":", 1)[1] if code.startswith("need_model:") else None), 400


@app.post("/api/design-export")
def design_export():
    """收畫好的每一頁 PNG，存成 PNG／JPG／PDF 到輸出資料夾。"""
    import base64
    from PIL import Image
    from core.common import out_folder, out_name
    j = request.json or {}
    fmt = j.get("format", "png")
    name = "".join(ch for ch in (j.get("name") or "設計") if ch not in '\\/:*?"<>|')[:50] or "設計"
    imgs = []
    for d in j.get("pages", []):
        imgs.append(Image.open(io.BytesIO(base64.b64decode(d.split(",", 1)[1]))))
    if not imgs:
        return jsonify(error="沒有頁面"), 400
    od = output_dir()
    if fmt == "pdf":
        dst = out_name(od, name, "pdf")
        rgb = [im.convert("RGB") for im in imgs]
        rgb[0].save(dst, "PDF", save_all=True, append_images=rgb[1:], resolution=float(j.get("dpi") or 150))
        return jsonify(path=str(dst), name=dst.name)
    ext = "jpg" if fmt == "jpg" else "png"
    if len(imgs) == 1:
        dst = out_name(od, name, ext)
        targets = [dst]
    else:
        folder = out_folder(od, name)
        targets = [folder / f"{name}_{i + 1:02d}.{ext}" for i in range(len(imgs))]
        dst = folder
    for im, t in zip(imgs, targets):
        if ext == "jpg":
            im.convert("RGB").save(t, quality=95)
        else:
            im.save(t)
    return jsonify(path=str(dst), name=dst.name)


@app.get("/api/fonts/<name>")
def font_file(name):
    from core.common import ASSETS
    return send_from_directory(ASSETS / "fonts", Path(name).name)


@app.get("/api/recipes")
def recipes_get():
    return jsonify(all_recipes())


@app.post("/api/recipes")
def recipes_save():
    rs = (request.json or {}).get("recipes") or []
    clean = []
    for r in rs:
        name = str(r.get("name") or "").strip()[:60]
        steps = [{"tool": st["tool"], "opts": dict(st.get("opts") or {})} for st in r.get("steps") or []
                 if st.get("tool") in tools.TOOL_MAP]
        if name and steps:
            clean.append({"name": name, "steps": steps})
    s = load_settings()
    s["recipes"] = clean
    save_settings(s)
    return jsonify(all_recipes())


@app.post("/api/pick-folder")
def pick_folder():
    if not is_local():
        return jsonify(ok=False)
    return jsonify(path=desktop.pick_folder())


INBOX: list[str] = []


@app.post("/api/inbox")
def inbox_put():
    if not is_local():
        return jsonify(ok=False), 403
    INBOX.extend(str(x) for x in (request.json or {}).get("paths", []) if Path(str(x)).exists())
    return jsonify(ok=True, focused=desktop.focus_window())


@app.get("/api/inbox")
def inbox_get():
    out = []
    for x in INBOX:
        p = Path(x)
        if p.is_dir():
            out += [{"path": str(f), "name": f.name, "size": f.stat().st_size} for f in sorted(p.rglob("*"))
                    if f.is_file() and not f.name.startswith(".")][:500]
        elif p.is_file():
            out.append({"path": str(p), "name": p.name, "size": p.stat().st_size})
    INBOX.clear()
    return jsonify(out)


@app.get("/api/context-menu")
def ctxmenu_get():
    return jsonify(desktop.context_menu_status())


@app.post("/api/context-menu")
def ctxmenu_set():
    try:
        return jsonify(desktop.context_menu_set(bool((request.json or {}).get("on"))))
    except Exception as e:  # noqa
        return jsonify(error=f"設定失敗：{e}"), 400


@app.get("/api/record")
def record_status():
    return jsonify(desktop.REC.status())


@app.post("/api/record")
def record_ctl():
    j = request.json or {}
    try:
        if j.get("action") == "start":
            return jsonify(desktop.REC.start(output_dir(), mic=bool(j.get("mic")), fps=int(j.get("fps") or 30)))
        if j.get("action") == "devices":
            return jsonify(desktop.REC.devices())
        return jsonify(desktop.REC.stop())
    except UserError as e:
        return jsonify(error=str(e)), 400


@app.post("/api/save-image")
def save_image_api():
    from core.common import out_name
    f = request.files.get("file")
    if not f:
        return jsonify(ok=False, error="沒有圖片"), 400
    stem = Path(request.form.get("name") or "標註").stem[:60] or "標註"
    dst = out_name(output_dir(), stem + "_標註", "png")
    f.save(dst)
    return jsonify(ok=True, path=str(dst), name=dst.name)


@app.post("/api/open")
def open_folder():
    if not is_local():
        return jsonify(ok=False)
    import subprocess
    target = (request.json or {}).get("path")
    out = output_dir()
    p = Path(target) if target else out
    allowed = [out.resolve(), MY_ASSETS.resolve()] + [Path(r["folder"]).resolve() for r in load_settings().get("watch_rules", []) if r.get("folder")]
    if not any(str(p.resolve()).startswith(str(a)) for a in allowed):
        p = out
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(p)] if p.is_file() else ["open", str(p)])
    elif sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", str(p)] if p.is_file() else ["explorer", str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p if p.is_dir() else p.parent)])
    return jsonify(ok=True)


# ---------------------------------------------------------------- 設定、模型

@app.post("/api/settings")
def settings():
    patch = {k: v for k, v in (request.json or {}).items() if k in ("theme", "output_dir", "shared_assets_dir", "watch_rules")}
    if "output_dir" in patch:
        try:
            Path(patch["output_dir"]).expanduser().mkdir(parents=True, exist_ok=True)
        except Exception:
            return jsonify(error="這個資料夾不能用"), 400
    return jsonify(save_settings(patch))


@app.get("/api/models")
def models_status():
    return jsonify(models.status())


@app.post("/api/models/<name>/download")
def model_download(name):
    models.start_download(name)
    return jsonify(ok=True)


# ---------------------------------------------------------------- 我的素材

@app.get("/api/assets")
def assets_list():
    return jsonify(list_assets(request.args.get("kind")))


@app.post("/api/assets")
def assets_upload():
    kind = request.form.get("kind")
    if kind not in ASSET_KINDS:
        return jsonify(error="素材類別不對"), 400
    d = MY_ASSETS / kind
    d.mkdir(exist_ok=True)
    names = []
    for f in request.files.getlist("files"):
        p = d / clean_name(f.filename)
        f.save(p)
        names.append(p.name)
    return jsonify(ok=True, names=names)


@app.post("/api/assets/delete")
def assets_delete():
    aid = (request.json or {}).get("id", "")
    if not aid.startswith("my/"):
        return jsonify(error="共用資料夾的素材請到共用資料夾刪除"), 400
    _, kind, name = aid.split("/", 2)
    p = (MY_ASSETS / kind / name).resolve()
    if str(p).startswith(str(MY_ASSETS.resolve())) and p.exists():
        p.unlink()
    return jsonify(ok=True)


@app.get("/api/assets/file")
def assets_file():
    from core.common import asset_path
    return send_file(asset_path(request.args.get("id", "")))


@app.get("/api/assets/export")
def assets_export():
    z = Path(tempfile.mkdtemp()) / "轉檔工廠素材包.ffpack"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in MY_ASSETS.rglob("*"):
            if f.is_file() and f.parent.name in ASSET_KINDS:
                zf.write(f, f.relative_to(MY_ASSETS))
    return send_file(z, as_attachment=True, download_name=z.name)


@app.post("/api/assets/import")
def assets_import():
    f = request.files.get("file")
    if not f:
        return jsonify(error="請選素材包"), 400
    n = 0
    with zipfile.ZipFile(f.stream) as zf:
        for info in zf.infolist():
            parts = Path(info.filename).parts
            if len(parts) == 2 and parts[0] in ASSET_KINDS and not info.is_dir():
                dst = MY_ASSETS / parts[0] / clean_name(parts[1])
                dst.parent.mkdir(exist_ok=True)
                dst.write_bytes(zf.read(info))
                n += 1
    return jsonify(ok=True, count=n)


# ---------------------------------------------------------------- 授權

@app.post("/api/license")
def license_activate():
    code = (request.json or {}).get("code", "")
    if lic.activate(code):
        return jsonify(ok=True)
    return jsonify(error="激活碼不對，請確認是不是這台電腦的碼"), 400


@app.post("/api/admin/issue")
def admin_issue():
    if not (lic.is_admin() and is_local()):
        return jsonify(error="沒有權限"), 403
    d = request.json or {}
    try:
        code = lic.make_code(d.get("machine", ""))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    rows = lic.log_issue(d.get("name", ""), d.get("machine", "").strip().upper(), code)
    return jsonify(code=code, issued=rows)


@app.get("/api/admin/issued")
def admin_issued():
    if not (lic.is_admin() and is_local()):
        return jsonify([])
    return jsonify(lic.issued())


# ---------------------------------------------------------------- 更新

_UPD = {"t": 0, "data": None}


def _ver(v):
    return tuple(int(x) for x in str(v).lstrip("vV").split(".") if x.isdigit())


@app.get("/api/update-check")
def update_check():
    if time.time() - _UPD["t"] > 3600:
        _UPD["t"] = time.time()
        try:
            req = urllib.request.Request(UPDATE_URL, headers={"User-Agent": "FormatFactory", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=6) as r:
                d = json.loads(r.read())
            _UPD["data"] = {"latest": d.get("tag_name", ""), "url": d.get("html_url", ""), "notes": (d.get("body") or "")[:600],
                            "assets": [{"name": a["name"], "size": a.get("size"), "url": a["browser_download_url"]}
                                       for a in d.get("assets", [])]}
        except Exception:
            _UPD["data"] = None
    d = _UPD["data"]
    if d and _ver(d["latest"]) > _ver(VERSION):
        a = updater.pick_asset(d.get("assets", []))
        info = {k: v for k, v in d.items() if k != "assets"}
        return jsonify(update=True, current=VERSION, auto=bool(a and updater.can_auto() and is_local()),
                       size_mb=round((a or {}).get("size", 0) / 1048576), **info)
    return jsonify(update=False, current=VERSION)


@app.post("/api/update/start")
def update_start():
    d = _UPD["data"]
    a = updater.pick_asset((d or {}).get("assets", []))
    if not is_local() or not a or not updater.can_auto():
        return jsonify(error="這台電腦不能自動更新，請到下載頁下載"), 400
    updater.start(a)
    return jsonify(updater.STATE)


@app.get("/api/update/status")
def update_status():
    return jsonify(updater.STATE)


@app.post("/api/update/install")
def update_install():
    if not is_local():
        return jsonify(error="只能在電腦上更新"), 403
    try:
        updater.install()
    except UserError as e:
        return jsonify(error=str(e)), 400
    return jsonify(updater.STATE)


# ---------------------------------------------------------------- 手機連線

_phone = {"server": None}


def lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def phone_start():
    from werkzeug.serving import make_server
    if _phone["server"]:
        return
    PAIR["pin"] = f"{secrets.randbelow(10 ** 6):06d}"
    PAIR["token"] = secrets.token_hex(16)
    srv = make_server("0.0.0.0", PHONE_PORT, app, threaded=True)
    _phone["server"] = srv
    threading.Thread(target=srv.serve_forever, daemon=True).start()


def phone_stop():
    if _phone["server"]:
        _phone["server"].shutdown()
        _phone["server"] = None
    PAIR.update(pin="", token="")


@app.route("/api/phone", methods=["GET", "POST"])
def phone():
    if not is_local():
        return jsonify(error="只能在電腦上設定"), 403
    if request.method == "POST":
        on = bool((request.json or {}).get("enabled"))
        save_settings({"phone_enabled": on})
        try:
            phone_start() if on else phone_stop()
        except OSError:
            save_settings({"phone_enabled": False})
            return jsonify(error="連接埠被占用，請稍後再試"), 400
    url = f"http://{lan_ip()}:{PHONE_PORT}"
    return jsonify(enabled=bool(_phone["server"]), url=url, pin=PAIR["pin"])


@app.get("/api/phone/qr")
def phone_qr():
    import qrcode
    img = qrcode.make(f"http://{lan_ip()}:{PHONE_PORT}")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


# ---------------------------------------------------------------- 自動轉檔資料夾

def watch_loop():
    seen: dict[str, tuple] = {}
    busy: set[str] = set()
    while True:
        time.sleep(4)
        if not lic.is_activated():
            continue
        for rule in load_settings().get("watch_rules", []):
            if not rule.get("enabled") or not rule.get("folder") or rule.get("tool") not in tools.TOOL_MAP:
                continue
            folder = Path(rule["folder"]).expanduser()
            if not folder.is_dir():
                continue
            t = tools.TOOL_MAP[rule["tool"]]
            acc = t.get("accept", [])
            for f in folder.iterdir():
                if not f.is_file() or f.name.startswith(".") or str(f) in busy:
                    continue
                if acc and "*" not in acc and f.suffix.lower().lstrip(".") not in acc:
                    continue
                st = (f.stat().st_size, f.stat().st_mtime)
                if seen.get(str(f)) != st:  # 等檔案複製完（大小不再變）
                    seen[str(f)] = st
                    continue
                busy.add(str(f))
                wd = Path(tempfile.mkdtemp(prefix="ffw_"))
                (wd / "000").mkdir()
                tmpf = wd / "000" / f.name
                shutil.copy2(f, tmpf)
                outd = folder / "轉好的"
                outd.mkdir(exist_ok=True)

                def done(job, src=f):
                    busy.discard(str(src))
                    if job["status"] == "done":
                        arch = src.parent / "_原始檔"
                        arch.mkdir(exist_ok=True)
                        try:
                            shutil.move(str(src), arch / src.name)
                        except Exception:
                            pass
                submit(rule["tool"], [tmpf], dict(rule.get("opts") or {}), {}, wd, outdir=outd, done_cb=done,
                       label_files=[f"（自動）{f.name}"])


threading.Thread(target=watch_loop, daemon=True).start()


def already_running() -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def serve():
    if load_settings().get("phone_enabled"):
        try:
            phone_start()
        except OSError:
            pass
    from werkzeug.serving import make_server
    make_server("127.0.0.1", PORT, app, threaded=True).serve_forever()


if __name__ == "__main__":
    serve()

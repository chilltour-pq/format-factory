"""跟電腦桌面打交道的功能：選資料夾、右鍵選單、螢幕錄影。"""
from __future__ import annotations

import os
import plistlib
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from .common import NO_WINDOW, UserError, ffmpeg_path, out_name

MENU_TEXT = "用轉檔工廠開啟"


# ---------------------------------------------------------------- 視窗

def _win():
    try:
        import webview
        return webview.windows[0] if webview.windows else None
    except Exception:
        return None


def pick_folder() -> str | None:
    w = _win()
    if not w:
        return None
    try:
        import webview
        kind = getattr(getattr(webview, "FileDialog", None), "FOLDER", None) or webview.FOLDER_DIALOG
        r = w.create_file_dialog(kind)
        return (r[0] if isinstance(r, (list, tuple)) else r) if r else None
    except Exception:
        return None


def focus_window() -> bool:
    w = _win()
    if not w:
        return False
    for m in ("restore", "show"):
        try:
            getattr(w, m)()
        except Exception:
            pass
    return True


# ---------------------------------------------------------------- 右鍵選單

def launch_command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, str(Path(__file__).resolve().parents[1] / "launcher.py")]


def _mac_workflow() -> Path:
    return Path.home() / "Library" / "Services" / f"{MENU_TEXT}.workflow"


def context_menu_status() -> dict:
    if sys.platform == "darwin":
        return {"supported": True, "on": _mac_workflow().exists(),
                "where": "在 Finder 檔案上按右鍵 →「快速動作」→「用轉檔工廠開啟」（舊版 macOS 在「服務」裡）"}
    if sys.platform == "win32":
        import winreg
        try:
            winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\*\shell\FormatFactory").Close()
            on = True
        except OSError:
            on = False
        return {"supported": True, "on": on,
                "where": "在檔案上按右鍵 →「用轉檔工廠開啟」（Windows 11 要先按「顯示其他選項」）"}
    return {"supported": False, "on": False, "where": ""}


def context_menu_set(on: bool) -> dict:
    if sys.platform == "darwin":
        wf = _mac_workflow()
        if wf.exists():
            shutil.rmtree(wf)
        if on:
            _write_mac_workflow(wf)
        subprocess.run(["/System/Library/CoreServices/pbs", "-update"], capture_output=True)
    elif sys.platform == "win32":
        import winreg
        base = r"Software\Classes\*\shell\FormatFactory"
        if on:
            exe = launch_command()
            cmd = " ".join(f'"{x}"' for x in exe) + ' --open "%1"'
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base) as k:
                winreg.SetValueEx(k, "MUIVerb", 0, winreg.REG_SZ, MENU_TEXT)
                winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, exe[0])
                winreg.SetValueEx(k, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + r"\command") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
        else:
            for sub in (base + r"\command", base):
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
                except OSError:
                    pass
    else:
        raise UserError("這台電腦不支援")
    return context_menu_status()


def _write_mac_workflow(wf: Path):
    cmd = " ".join(f'"{x}"' for x in launch_command())
    script = f'{cmd} --open "$@" >/dev/null 2>&1 &\n'
    (wf / "Contents").mkdir(parents=True)
    info = {"NSServices": [{
        "NSBackgroundColorName": "background",
        "NSIconName": "NSActionTemplate",
        "NSMenuItem": {"default": MENU_TEXT},
        "NSMessage": "runWorkflowAsService",
        "NSRequiredContext": {"NSApplicationIdentifier": "com.apple.finder"},
        "NSSendFileTypes": ["public.item"],
    }]}
    (wf / "Contents" / "Info.plist").write_bytes(plistlib.dumps(info))
    u = lambda: str(uuid.uuid4()).upper()
    action = {
        "AMAccepts": {"Container": "List", "Optional": True, "Types": ["com.apple.cocoa.string"]},
        "AMActionVersion": "2.0.3",
        "AMApplication": ["Automator"],
        "AMParameterProperties": {"COMMAND_STRING": {}, "CheckedForUserDefaultShell": {}, "inputMethod": {},
                                  "shell": {}, "source": {}},
        "AMProvides": {"Container": "List", "Types": ["com.apple.cocoa.string"]},
        "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action",
        "ActionName": "Run Shell Script",
        "ActionParameters": {"COMMAND_STRING": script, "CheckedForUserDefaultShell": True, "inputMethod": 1,
                             "shell": "/bin/zsh", "source": ""},
        "BundleIdentifier": "com.apple.RunShellScript",
        "CFBundleVersion": "2.0.3",
        "CanShowSelectedItemsWhenRun": False,
        "CanShowWhenRun": True,
        "Category": ["AMCategoryUtilities"],
        "Class Name": "RunShellScriptAction",
        "InputUUID": u(), "OutputUUID": u(), "UUID": u(),
        "Keywords": ["Shell", "Script", "Command", "Run", "Unix"],
        "UnlocalizedApplications": ["Automator"],
        "arguments": {},
        "isViewVisible": 1,
        "location": "309.000000:305.000000",
    }
    doc = {
        "AMApplicationBuild": "523",
        "AMApplicationVersion": "2.10",
        "AMDocumentVersion": "2",
        "actions": [{"action": action, "isViewVisible": 1}],
        "connectors": {},
        "workflowMetaData": {
            "applicationBundleIDsByPath": {},
            "applicationPaths": [],
            "inputTypeIdentifier": "com.apple.Automator.fileSystemObject",
            "outputTypeIdentifier": "com.apple.Automator.nothing",
            "presentationMode": 15,
            "processesInput": 0,
            "serviceInputTypeIdentifier": "com.apple.Automator.fileSystemObject",
            "serviceOutputTypeIdentifier": "com.apple.Automator.nothing",
            "serviceProcessesInput": 0,
            "systemImageName": "NSActionTemplate",
            "useAutomaticInputType": 0,
            "workflowTypeIdentifier": "com.apple.Automator.servicesMenu",
        },
    }
    (wf / "Contents" / "document.wflow").write_bytes(plistlib.dumps(doc))


# ---------------------------------------------------------------- 螢幕錄影

class Recorder:
    def __init__(self):
        self.p = None
        self.tmp = None
        self.dst = None
        self.t0 = 0.0
        self.err = ""
        self.lock = threading.Lock()

    def status(self) -> dict:
        on = self.p is not None and self.p.poll() is None
        if self.p is not None and not on and not self.err:
            self.err = self._why()
        return {"recording": on, "seconds": int(time.time() - self.t0) if on else 0, "error": self.err,
                "platform": sys.platform}

    def _list(self) -> str:
        ff = ffmpeg_path()
        if sys.platform == "darwin":
            args = [ff, "-hide_banner", "-f", "avfoundation", "-list_devices", "true", "-i", ""]
        elif sys.platform == "win32":
            args = [ff, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"]
        else:
            return ""
        r = subprocess.run(args, capture_output=True, creationflags=NO_WINDOW)
        return r.stderr.decode("utf-8", "replace")

    def devices(self) -> dict:
        out = self._list()
        mics, screen = [], None
        if sys.platform == "darwin":
            part = "video"
            for ln in out.splitlines():
                if "AVFoundation audio devices" in ln:
                    part = "audio"
                m = re.search(r"\[(\d+)\] (.+)$", ln)
                if not m:
                    continue
                if part == "video" and "Capture screen" in m.group(2) and screen is None:
                    screen = m.group(1)
                elif part == "audio":
                    mics.append({"id": m.group(1), "name": m.group(2).strip()})
        elif sys.platform == "win32":
            for ln in out.splitlines():
                m = re.search(r'"([^"]+)"\s*\(audio\)', ln)
                if m:
                    mics.append({"id": m.group(1), "name": m.group(1)})
            screen = "desktop"
        return {"screen": screen, "mics": mics}

    def start(self, outdir: Path, mic: bool = False, fps: int = 30) -> dict:
        with self.lock:
            if self.p is not None and self.p.poll() is None:
                raise UserError("已經在錄了")
            ff = ffmpeg_path()
            if not ff:
                raise UserError("找不到影片引擎")
            d = self.devices()
            import tempfile
            self.tmp = Path(tempfile.mkdtemp()) / "rec.mkv"
            self.dst = out_name(outdir, time.strftime("螢幕錄影_%m%d_%H%M"), "mp4")
            even = ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]
            if sys.platform == "darwin":
                if d["screen"] is None:
                    raise UserError("抓不到螢幕。請到「系統設定 → 隱私權與安全性 → 螢幕與系統錄音」打開「轉檔工廠」，然後把轉檔工廠關掉重開")
                src = f'{d["screen"]}:{d["mics"][0]["id"] if (mic and d["mics"]) else "none"}'
                args = [ff, "-y", "-f", "avfoundation", "-capture_cursor", "1", "-framerate", str(fps), "-i", src]
                args += even + ["-c:v", "h264_videotoolbox", "-b:v", "8M", "-pix_fmt", "yuv420p"]
            elif sys.platform == "win32":
                args = [ff, "-y", "-f", "gdigrab", "-framerate", str(fps), "-draw_mouse", "1", "-i", "desktop"]
                if mic and d["mics"]:
                    args += ["-f", "dshow", "-i", f'audio={d["mics"][0]["id"]}']
                args += even + ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p"]
            else:
                disp = os.environ.get("DISPLAY")
                if not disp:
                    raise UserError("這台電腦不支援螢幕錄影")
                args = [ff, "-y", "-f", "x11grab", "-framerate", str(fps), "-i", disp] + even + \
                       ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]
            if mic and d["mics"]:
                args += ["-c:a", "aac", "-b:a", "160k"]
            args.append(str(self.tmp))
            self.err = ""
            self.log = self.tmp.with_suffix(".log").open("wb")
            self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self.log,
                                      creationflags=NO_WINDOW)
            self.t0 = time.time()
            time.sleep(1.5)
            if self.p.poll() is not None:
                why = self._why()
                self.p = None
                raise UserError(why)
            return {"ok": True, "mic": bool(mic and d["mics"]), "mic_name": d["mics"][0]["name"] if (mic and d["mics"]) else ""}

    def _why(self) -> str:
        try:
            log = self.tmp.with_suffix(".log").read_text("utf-8", "replace")[-1500:]
        except Exception:
            log = ""
        if sys.platform == "darwin":
            return ("錄影沒有開始。請到「系統設定 → 隱私權與安全性 → 螢幕與系統錄音」打開「轉檔工廠」"
                    "（要錄麥克風也要開「麥克風」），然後把轉檔工廠完全關掉再重開。")
        return "錄影沒有開始：" + (log.strip().splitlines()[-1] if log.strip() else "原因不明")

    def stop(self) -> dict:
        with self.lock:
            if self.p is None:
                raise UserError("目前沒有在錄影")
            try:
                self.p.stdin.write(b"q")
                self.p.stdin.flush()
                self.p.wait(timeout=15)
            except Exception:
                self.p.terminate()
                try:
                    self.p.wait(timeout=5)
                except Exception:
                    self.p.kill()
            self.p = None
            try:
                self.log.close()
            except Exception:
                pass
            secs = int(time.time() - self.t0)
            if not self.tmp.exists() or self.tmp.stat().st_size < 1000:
                raise UserError(self._why())
            r = subprocess.run([ffmpeg_path(), "-y", "-i", str(self.tmp), "-c", "copy", "-movflags", "+faststart", str(self.dst)],
                               capture_output=True, creationflags=NO_WINDOW)
            if r.returncode != 0:
                shutil.copy(self.tmp, self.dst.with_suffix(".mkv"))
                self.dst = self.dst.with_suffix(".mkv")
            shutil.rmtree(self.tmp.parent, ignore_errors=True)
            return {"ok": True, "path": str(self.dst), "name": self.dst.name, "seconds": secs}


REC = Recorder()

"""轉檔工廠啟動程式：開一個程式視窗（沒有就用瀏覽器）。打包成 .app／.exe 時的入口。"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

# 語音（ctranslate2）和辨識（onnxruntime）在 Mac 上可能各帶一份 OpenMP，避免互相卡住
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

PORT = 8765
URL = f"http://127.0.0.1:{PORT}"


def port_open() -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def unquarantine():
    """Mac：第一次「強制打開」後，把整個 App（含裡面的 LibreOffice）的隔離標記拿掉，避免裡面的程式被擋。"""
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        return
    try:
        app = Path(sys.executable).resolve().parents[2]  # …/轉檔工廠.app
        if app.suffix == ".app":
            import subprocess
            subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(app)], capture_output=True, timeout=60)
    except Exception:
        pass


def start_server():
    import app as server
    threading.Thread(target=server.serve, daemon=True).start()
    for _ in range(100):
        if port_open():
            return
        time.sleep(0.1)


def main():
    # 打包後，語音辨識等元件會開子程序；沒有這行，子程序會再打開一個轉檔工廠視窗（Mac 打包測試時卡住就是這個原因）
    import multiprocessing
    multiprocessing.freeze_support()
    if "--selftest" in sys.argv:
        import selftest
        sys.exit(selftest.run())
    if port_open():  # 已經開著：再打開一個視窗就好
        webbrowser.open(URL)
        return
    threading.Thread(target=unquarantine, daemon=True).start()
    start_server()
    try:
        import webview
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.create_window("轉檔工廠", URL, width=1320, height=880, min_size=(900, 620))
        webview.start()
    except Exception:
        webbrowser.open(URL)
        while True:
            time.sleep(3600)


if __name__ == "__main__":
    main()

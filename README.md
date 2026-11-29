# 轉檔工廠

公司內部用的本機轉檔工具：文檔、圖片、社群素材、影片音訊、PDF 工具箱、自動化，共 66 個功能。
檔案只在自己的電腦上處理，不會上傳。Mac（Apple 晶片，macOS 14 以上）和 Windows 都能用。

## 給同事
到 Releases 下載最新版：Mac 用 `.dmg`，Windows 用 `.exe`。安裝說明在 `packaging/安裝說明_*.txt`。

## 給維護的人
- 程式入口：`launcher.py`（開視窗）→ `app.py`（本機伺服器）→ `tools/`（每個功能一個函式）
- 推上 main：GitHub 自動產生安裝檔（Actions 頁面下載測試）
- 打版本標籤（例如 `v1.0.1`）：另外產生離線完整版並發布到 Releases，同事的程式會跳更新提醒
- 版本號在 `core/common.py` 的 `VERSION`
- 本機測試：`pip install -r requirements.txt` 後執行 `python launcher.py`，或 `python launcher.py --selftest`

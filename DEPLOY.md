# 雲端 24 小時固定公開網址部署指南 (`DEPLOY.md`)

本專案已完成雲端部署準備（純 Python 標準函式庫、無需安裝第三方套件、支援自動監聽 `$PORT`、`/api/health` 健康檢查，並於啟動時自動背景同步美國官方 CSL 名單）。

上傳至您的 GitHub 儲存庫後，即可免費或低成本取得一個 **24 小時永久公開的 HTTPS 連結**（如 `https://ear-ccl-compliance-agent.onrender.com`），傳給任何人點開即可直接操作，**不需保持個人電腦開機**。

---

## 步驟 0：先將本資料夾上傳至 GitHub（只需做一次）

1. 在您的 GitHub 帳號建立一個新的儲存庫（可設為 Private 或 Public），例如 `ear-ccl-compliance-agent`。
2. 在本專案根目錄執行：
   ```bash
   git init
   git add .
   git commit -m "Initial tri-jurisdiction export control compliance agent"
   git branch -M main
   git remote add origin https://github.com/<您的帳號>/ear-ccl-compliance-agent.git
   git push -u origin main
   ```
   > **隱私安全提醒**：`.gitignore` 已預設排除本機 `reports/20*/` 歷史報告與自訂名單，不會把您本機的機密審查紀錄推上 GitHub。

---

## 方案一：Render.com（推薦，有免費方案＋支援 Blueprint 一鍵部署）

1. 登入 [Render.com](https://render.com/)（可直接用 GitHub 帳號登入）。
2. 點選右上角 **New +** → **Blueprint**（或 **Web Service**）。
3. 選擇您剛剛推送的 GitHub 儲存庫；系統會自動讀取根目錄的 `render.yaml`。
4. 點擊 **Apply / Create Web Service**，約 1～2 分鐘後即可獲得永久 HTTPS 網址，例如：
   `https://ear-ccl-compliance-agent.onrender.com`

> **Render 免費方案說明**：免費方案在 15 分鐘無流量後會進入休眠，下次開啟連結時約需等待 20～40 秒喚醒；若需隨時秒開且永久保存硬碟檔案，可升級為付費方案或選用方案二。

---

## 方案二：Zeabur 或 Railway（亞太連線速度快、支援 Docker / Procfile）

1. 登入 [Zeabur](https://zeabur.com/) 或 [Railway](https://railway.app/)。
2. 選擇 **Deploy from GitHub**，指定您的儲存庫。
3. 平台會自動偵測 `Dockerfile` 或 `Procfile`（`AUTO_SYNC_US_CSL=1` 已內建於 `Dockerfile`），部署完成後於 **Networking / Domain** 產生公開 HTTPS 網域即可分享給團隊或客戶使用。

---

## 方案三：Google Cloud Run（按量計費、無休眠冷啟動極快）

若您已安裝 `gcloud` CLI 並有 GCP 專案，在本專案目錄直接執行一行指令即可上線：
```bash
gcloud run deploy ear-ccl-compliance-agent \
  --source . \
  --region asia-east1 \
  --allow-unauthenticated
```
部署完成後終端機即會印出 `https://ear-ccl-compliance-agent-xxxxx-de.a.run.app` 永久連結。

---

## 營運與資安調整說明

1. **目前預設「免密碼直接存取」**：符合快速展示與團隊直接點開使用的需求。
2. **未來若想加上登入密碼保護**：不需修改任何程式碼！只要在雲端平台後台的 **Environment Variables（環境變數）** 新增以下兩個變數並重啟即可啟用 HTTP Basic Auth 密碼登入框：
   - `AUTH_USER`：例如 `compliance`
   - `AUTH_PASS`：您設定的密碼
3. **啟用伺服器端預設 Gemini AI 深度分析**（選用）：於環境變數設定 `GEMINI_API_KEY`，使用者不需各自填寫 Key 即可直接使用 AI 補充分析按鈕。
4. **5 年合規報告保存提醒**：免費雲端容器重啟後，容器內暫存的 `reports/` 檔案可能會重置；重要審查報告建議在網頁按下 **「下載 Markdown」** 或 **「列印 / 另存 PDF」** 存回公司檔案伺服器保存至少 5 年。

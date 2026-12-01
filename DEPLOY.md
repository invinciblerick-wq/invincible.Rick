# 雲端 24 小時固定公開網址部署指南 (`DEPLOY.md`)

本專案已完成雲端部署準備（純 Python 標準函式庫、無需安裝第三方套件），可免費部署為 **24 小時永久公開的 HTTPS 連結**，傳給任何人點開即可直接操作，**不需保持個人電腦開機**。

---

## 方案一：Vercel（強烈推薦 — 完全免信用卡、免費 24 小時在線不休眠）

本專案已內建 `vercel.json`、`public/` 靜態網頁與 `api/index.py` Serverless 入口：

1. 前往 [vercel.com/new](https://vercel.com/new) 並點選 **Continue with GitHub**（選擇免費 **Hobby** 方案，**免填信用卡**）。
2. 在儲存庫列表找到您的 **`invinciblerick-wq/invincible.Rick`**，點擊 **Import**。
3. 保持預設設定，點擊 **Deploy**。
4. 約 30 秒後即完成部署並取得永久公開網址，例如：
   `https://invincible-rick.vercel.app`

> **可選環境變數**：若想讓所有使用者免填 Key 直接使用 Gemini AI 補充分析，可在 Vercel Project Settings → Environment Variables 新增 `GEMINI_API_KEY`；若日後想加上密碼保護，可新增 `AUTH_USER` 與 `AUTH_PASS`。

---

## 方案二：Zeabur / Railway（亞太連線速度快、支援 Docker / Procfile）

1. 登入 [Zeabur](https://zeabur.com/) 或 [Railway](https://railway.app/)（用 GitHub 登入）。
2. 選擇 **Deploy from GitHub**，指定您的 `invinciblerick-wq/invincible.Rick`。
3. 平台會自動偵測 `Dockerfile` 或 `Procfile`，部署完成後於 **Networking / Domain** 產生公開 HTTPS 網域。

---

## 方案三：Render.com（需留意新帳號可能要求信用卡身分授權）

1. 登入 [Render.com](https://render.com/) → **New +** → **Blueprint** → 選擇 `invinciblerick-wq/invincible.Rick`。
2. Render 會自動讀取 `render.yaml` 並於 1～2 分鐘內產生 `https://<service>.onrender.com` 網址。

---

## 方案四：Google Cloud Run（按量計費、企業正式上線用）

```bash
gcloud run deploy ear-ccl-compliance-agent \
  --source . \
  --region asia-east1 \
  --allow-unauthenticated
```

---

## 5 年合規報告保存提醒
在無伺服器 (Serverless) 或免費雲端容器環境中，暫存硬碟於閒置或重新部署後可能會重置；重要審查報告建議在網頁按下 **「下載 Markdown」** 或 **「列印 / 另存 PDF」** 存回公司檔案伺服器保存至少 5 年。

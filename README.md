# 台／中／美 電子零件與商務模式進出口管制合規審查 Agent

本專案整合 **Antigravity 專案專屬 Agent** 與 **零相依本機網頁介面 (Web UI)**，協助企業與法遵人員審查電子零組件、半導體設備／技術及跨境交易商務模式是否符合**美國、台灣與中國大陸**進出口管制法規，並自動產出 **5 年內控留存報告**。

---

## 一、核心架構

- **`AGENTS.md` + `.agents/skills/`**：Antigravity 原生合規審查大腦與五大模組化專業知識庫：
  - `export-control-review`：三地綜合審查主流程
  - `us-ear-compliance`：美國 EAR / BIS / OFAC / ITAR / UFLPA / CFIUS、決策樹、2024.12.5 FDPR、50% 關聯公司規則（預計 2027.1.11 重新生效）、Red Flag 29 與 BIS/DOJ 實務違規案例
  - `taiwan-trade-compliance`：台灣《貿易法》、SHTC 戰略性高科技貨品（含輸大陸 12 類晶圓製造設備、美日免證條件）、《商品檢驗法》(BSMI) 與《兩岸貿易許可辦法》(MW0/MP1)
  - `china-export-control`：中國《出口管制法》、《兩用物項出口管制條例》(2024.12.1)、管控／關注／不可靠實體清單、《反外國制裁法》與中美合規兩難預警
  - `party-kyc-screening`：交易對象、上層股東與物流業者盡職調查 (KYC) 手冊
- **`tools/`**（純 Python 3.10 標準函式庫，免安裝額外套件）：
  - `tools/screening.py`：支援線上同步美國官方整合篩選清單 (`us_csl.csv`)，並比對台灣 SHTC、中國管制／不可靠實體清單與自訂匯入清單
  - `tools/rule_engine.py`：確定性三地規則與紅旗判定引擎
  - `tools/report_generator.py`：標準化合規審查報告產出器與 `reports/` 5 年歸檔管理
- **`webapp/` + `start_webapp.sh`**：本機獨立 Web UI（審查表單、批次名單比對、三地編碼與知識庫、5 年歸檔庫，可選填 Gemini API Key 執行 AI 深度分析）。

---

## 二、快速開始

### 方式 1：在 Antigravity 中直接對話審查
直接於對話框描述您的電子零件料號／規格、BOM 結構、交易路線、客戶／物流商或商務模式（或貼上規格書／報價單），Agent 將自動調用知識庫、規則引擎與名單比對工具，並將審查報告歸檔於 `reports/`。

### 方式 2：啟動獨立網頁介面 (Web UI)
```bash
chmod +x start_webapp.sh
./start_webapp.sh
```
開啟瀏覽器前往：`http://127.0.0.1:8765`

### 同步美國官方整合篩選清單 (U.S. Consolidated Screening List)
涵蓋 BIS Entity List、Denied Persons List、Unverified List、MEU List、OFAC SDN 與 ITAR Debarred：
```bash
python3 tools/screening.py --sync-us-csl
```
（亦可於 Web UI 第 2 頁籤點擊「線上同步美國官方 CSL 名單」。）

---

## 三、法遵免責聲明
本系統依公開法規與實務教育訓練架構設計，僅供企業內部合規初篩、紅旗預警與 5 年內控舉證留存輔助之用，不構成正式法律意見。重大交易或疑似違規自主揭露 (VSD) 評估，請務必諮詢專業進出口管制律師。

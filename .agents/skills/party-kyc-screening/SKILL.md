---
name: party-kyc-screening
description: >-
  Counterparty, beneficial ownership (50% rule / Red Flag 29), and logistics provider
  due diligence (KYC) procedure. Combines automated screening via tools/screening.py with
  open-source intelligence (Google/Baidu/Yandex, Street View, Wayback Machine) and 5-year archival.
---

# 交易相對方與物流商盡職調查 (KYC) 操作手冊

本指引依循 Deloitte Legal 簡報第 14–16 頁及第 50–51 頁建置。

## 盡職調查五步驟

### 步驟 1：自動化三地官方名單比對（必檢含物流商！）
將**買方、收貨人、最終使用者、代理商、關鍵供應商及物流／報關／轉運業者**全部納入比對：
```bash
python3 tools/screening.py --query "<公司英文名>" --role buyer --json
python3 tools/screening.py --query "<物流商名稱>" --role logistics --json
```
- **物流商特別規則（簡報第 14 頁）**：應避免使用列入實體清單之物流業者辦理收貨或轉運，以免即使買方未列管，仍因物流業者涉入而產生出口管制違規。
- **未經核實名單 (UVL)**：若命中 UVL，必須於交易前取得該對象簽署之 **UVL Statement**。

### 步驟 2：上層股權穿透（50% 關聯公司規則與 Red Flag 29）
- **50% 關聯公司規則（簡報第 15 頁）**：查核客戶上層直接／間接股東中，是否包含「實體清單」、「軍事最終使用者名單」或「特定 OFAC 制裁名單」實體，且**單獨或合計持股 >= 50%**（例如：實體清單股東 A 持 35% + 軍事最終使用者股東 B 持 15% = 50% → 合資公司 C 自動受管制！）。*註：DPL 與 UVL 不適用 50% 規則；本規則於 2026.11.9 宣布延長暫停至 2027.1.10，預計 **2027.1.11 重新生效**。*
- **第 29 條紅旗規則 Red Flag 29（簡報第 16 頁）**：若已知股東含實體清單或 MEU 實體，但無法確認是否達 50% 時，**必須暫停交易並釐清持股比例**；否則日後查明達 50% 時將被推定為「明知 (Constructive Knowledge)」違法出口。
- **少數股權警示**：即使持股未達 50%，若具重大少數股權、董事席次重疊或實質控制力，仍須進行額外盡職調查防範轉運。

### 步驟 3：搜尋引擎與數位足跡查核（簡報第 50 頁）
可使用 `search_web` 執行公開情資檢核，並引導使用者於本地紀錄下列佐證截圖：
1. **當地搜尋引擎查詢**：除 Google 外，針對大陸／俄語區對象輔以 **Baidu / Yandex** 查詢公司名稱與實控人。
2. **官網與社群交叉比對**：檢視官網、新聞稿、LinkedIn、Facebook 及**學術期刊論文**（確認有無國防／軍工機構合作背景）。
3. **Google 街景實地核實**：以 Google Street View 確認收貨地址是否真實存在（防範空殼公司或假機房地址，參見台灣 AI 伺服器轉運案）。
4. **The Wayback Machine 歷史追查**：追蹤交易相對方官網是否有異常改名、突然刪除軍工／敏感業務介紹之變化。

### 步驟 4：取得書面聲明與警訊處置
- 取得客戶簽署之**最終用途與最終使用者聲明書 (EUS)** 及**上層股權結構聲明書**。
- **暫停交易門檻**：涉及受限制對象、可疑轉運安排、文件疑似造假（如拼音變形、合併訂單、要求更換標籤）或最終用途無法確認時，**應立即暫停交易並通報內部權責單位**。

### 步驟 5：內控紀錄留存至少 5 年
將上述所有比對結果、網頁截圖、EUS 與報告存檔於 `reports/` 並保存至少 **5 年**，作為未來萬一貨品遭不當轉運時「已善盡查核義務」之關鍵免責或減輕處罰證明。

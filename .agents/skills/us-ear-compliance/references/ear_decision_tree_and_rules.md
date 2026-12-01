# 美國 EAR 出口管制決策樹與核心規則參考 (`references/ear_decision_tree_and_rules.md`)

## 1. BIS 出口管制決策樹 (15 CFR Part 732, Supplement No. 1)

1. **Q1: Subject to the EAR? (§ 734.2–5)**
   - No → **Exit the EAR**（不受 EAR 管轄）。
   - Yes → 進入 Q2。
2. **Q2: Is your item classified under an ECCN on the CCL? (§ 736.2(b)(1-3), Supp. No. 1 to Part 774)**
   - **Yes (具 5 碼 ECCN，如 `3A090`)**：
     - Q3a: Do General Prohibitions 4–10 apply? (§ 736.2(b)(4-10)) → Yes → **Submit an application for license** (Part 748)。
     - No → Q4: Using Commerce Country Chart (Supp. No. 1 to Part 738) and CCL, is there an **"X"** in the box?
       - No → **"No License Required" (NLR)** (§ 732.5(a) & 758.1)。
       - Yes → Q5: Is a License Exception Available? (Part 740, incl. § 740.2)
         - Yes → **Use License Exception** (Part 740)。
         - No → **Submit an application for license** (Part 748)。
   - **No (歸類為 `EAR99`)**：
     - Q3b: Do General Prohibitions 4–10 apply? (§ 736.2(b)(4-10))
       - Yes（如輸往禁運國、實體清單、MEU 或 WMD 用途）→ **Submit an application for license** (Part 748)。
       - No → **"No License Required" (NLR)**。

## 2. ECCN 五碼編碼結構（以 `3A090` 為例）
- 第 1 碼（主類別 0–9）：`3` = 電子 (Electronics)；`4` = 計算機；`5` = 電信與資訊安全。
- 第 2 碼（次類別 A–E）：`A` = 設備、配件、零組件；`B` = 測試、檢驗與生產設備；`C` = 材料；`D` = 軟體；`E` = 技術。
- 後 3 碼（管制屬性）：`000–099` = 瓦聖那協議 / 國家安全／先進運算等特定管制（如 `3A090` 先進運算半導體晶片）。

## 3. 國家群組分類 (Country Groups)
- **A 組**：四大國際多邊管制體制（NSG、MTCR、瓦聖那協議、澳洲集團）成員，多為美國戰略合作夥伴。
- **B 組**：未對美國造成國安威脅之多數貿易夥伴（包含：**臺灣**）。
- **C 組**：預留群組、尚未啟用。
- **D 組**：因國安、核能、生化武器、導彈及武器禁運裁定（包含：**中國大陸、俄羅斯、尼加拉瓜**等）。
- **E 組**：支持恐怖主義或多邊禁運國家（包含：**伊朗、北韓、敘利亞、古巴**）。
- *註：單一國家可能同時列於多組，例如臺灣同時列於 A、B 及 D 組，依貨品不同適用不同許可豁免條件。*

## 4. 法律風險與處罰標準 (50 U.S.C. 4801–4852)
- **刑事罰金（故意違反）**：
  - 自然人：每次違反最高美金 **100 萬元**罰金及／或 **20 年有期徒刑**。
  - 法人：每次違反最高美金 **100 萬元**罰金。
- **行政罰鍰**：每次違反最高美金 **374,474 元**罰鍰，或違法出口交易價金之 **2 倍**，以較高者計算。
- **禁止出口權利 (Denial Orders)**：
  - 暫時出口拒絕令 (15 CFR 766.24)：至多 180 天（可更新），無法自美出口亦無法接收或參與自美出口貨品。
  - 第 1760(e) 條拒絕令 (50 U.S.C. 4819)：由商務部部長簽發，有效期可達 **10 年以上**，並撤銷現有許可。

## 5. CFIUS 外人投資審查門檻
- **受監管交易**：(1) 控制權交易（>50% 或實質控制力）；(2) 特定非控制性投資 TID 公司（Technology 關鍵技術 / Infrastructure 關鍵基礎設施 / Data 美國公民個資）；(3) 敏感區域不動產交易。
- **應強制申報**：外國政府持有 >= 49% 表決權投資人擬取得 TID 公司 >= 25% 表決權；或投資標的涉及關鍵技術之生產、設計、測試、製造、組裝或開發並符合美國監管授權測試。
- **審查期間**：簡易申報約 30–45 日；正式申報約 3–4.5 個月（享安全港保護）。
- **罰則**：禁止交易、撤資、罰鍰（美金 **500 萬元**或交易價金總額，以較高者計算）。

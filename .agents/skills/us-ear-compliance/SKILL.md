---
name: us-ear-compliance
description: >-
  Detailed US Export Administration Regulations (EAR), BIS, OFAC, ITAR, UFLPA, and CFIUS
  compliance knowledge base and decision tree. Use when evaluating US-origin parts, De Minimis,
  Foreign Direct Product Rule (FDPR), ECCN/EAR99, Deemed Exports, 50% Affiliate Rule, Red Flag 29,
  Substantial Transformation traps, or US enforcement precedents.
---

# 美國進出口管制法規審查指引 (EAR / BIS / OFAC / UFLPA / CFIUS)

本指引依美國出口管制改革法案 (ECRA, 50 U.S.C. 4801–4852) 及 Deloitte Legal 實務框架建置。詳細規則與執法案例請參閱：
- [EAR 決策樹與詳細規則](./references/ear_decision_tree_and_rules.md)
- [BIS / DOJ 重大違規執法案例彙編](./references/enforcement_cases.md)

## 快速審查六步法

1. **排除管轄與機關區分**：
   - 國防規格／軍事武器貨品 → 國務院 DDTC《國際武器貿易條例 (ITAR)》，非 EAR。
   - 經濟貿易制裁名單 (SDN) → 財政部外國資產控制辦公室 (OFAC)。
   - 可公開獲得資訊（網路任意下載軟體、印刷書籍、已公開專利）→ 原則不受 EAR 管轄。
2. **判定是否受 EAR 域外管轄 (Subject to the EAR)**：
   - **源自美國**：美國原產貨品／美國研發技術，或位於美國境內（含 FTZ）／經美國轉口。
   - **微量原則 (De Minimis)**：一般國家 `>= 25%`；特定受管制國家（古巴、北韓、伊朗、敘利亞）`>= 10%`；**特定尖端技術／先進運算／超級電腦產品不適用微量原則（> 0% 即受管轄）**。
   - **外國直接產品原則 (FDPR)**：受管制美國技術／軟體直接製造之外國貨品，或 **2024.12.5 BIS 新規**：任何外國產品只要嵌入先進運算及半導體製造之美國直接產品，即受 EAR 管轄。
   - **實質轉型陷阱**：海關法「實質轉型 (Substantial Transformation)」**不是** EAR 判斷標準，不得以此主張第三國組裝後免受 EAR 管制。
3. **檢視受管制行為**：出口 (Export)、再出口 (Re-export)、境內轉運 (Transfer In-Country)、**視為出口 (Deemed Export)**、**視為再出口 (Deemed Re-export)**（含電郵傳送設計圖、外國伺服器備份、外籍人員技術指導）。
4. **核對分類與國家表**：確認 ECCN（如 `3A090`, `3A001`, `3B001`, `4A090`, `5A001`）或 `EAR99`；交叉比對 Commerce Country Chart (`Supplement No. 1 to Part 738`) 與國家群組 A/B/D/E（注意台灣同時出現於 A、B、D 組；中國大陸、香港、澳門、俄羅斯、尼加拉瓜屬 D 組；伊朗、北韓、敘利亞、古巴屬 E 組）。
5. **對象、物流與 50% 關聯公司規則**：
   - 查核 **DPL、實體清單 (EL)、UVL（須取得 UVL Statement）、MEU**，並嚴查**物流／轉運業者**。
   - **50% 關聯公司規則**（EL + MEU + 特定 OFAC 合計持股 >= 50%；DPL/UVL 不適用；原定 2025.9.30 生效，2025.11.10 暫停、2026.11.9 延長暫停至 2027.1.10，**預計 2027.1.11 重新生效**）與 **Red Flag 29**（已知有受管制股東但持股比例不明時應暫停交易釐清，否則構成 Constructive Knowledge）。
   - **白名單**：VEU (General / Data Center) 與半導體白名單 (Approved OSAT / IC Designers，**申請期限至 2026.12.31**)，仍需個案審查。
6. **延伸美國貿易／投資限制**：
   - **UFLPA (2022.6.21 生效)**：涉新疆或 UFLPA 實體清單產品原則禁止輸入美國。
   - **CFIUS**：TID 公司投資案須評估強制申報（罰則美金 500 萬元或交易總價取其高）或自願申報安全港保護。

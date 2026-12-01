---
name: export-control-review
description: >-
  Master workflow for reviewing electronic components, BOMs, software/technology transfers,
  and cross-border trading business models against US (EAR/OFAC/UFLPA/CFIUS), Taiwan
  (Trade Act/SHTC/BSMI/Cross-Strait), and China (Export Control Law/Dual-Use/UEL/AFSL) laws.
  Use whenever a user asks to evaluate export/import compliance, transshipment models, or part classifications.
---

# 台／中／美進出口管制綜合審查主流程

本 Skill 為進出口合規審查的總控執行手冊，串聯三地法規知識庫與 `tools/` 下的自動化檢核工具。

## 審查執行步驟

### 步驟 1：拆解交易要素與資料盤點
將使用者的零件、BOM、合約或商務模式描述拆解為下列 4 個維度（若有關鍵缺漏，應先詢問使用者，或在報告中明確標註「待確認假設」）：
1. **貨品／技術屬性 (`item`)**：品名、料號、物項類型（商品 Commodity / 軟體 Software / 技術 Technology）、ECCN / EAR99、台灣 CCC Code、中國兩用物項編碼、原產地、美國受管制成分占比、是否使用美國技術／軟體製造或嵌入美國直接產品（2024.12.5 FDPR）。
2. **跨境路線與商務模式 (`route`)**：起運地、加工／組裝／轉口地、目的地、最終使用地；行為類型（實體出口、再出口、境內轉運、Email／雲端技術傳輸、視為出口／再出口、台灣進口、代採購／代墊款項、CFIUS 投資）。
3. **所有參與方 (`parties`)**：原廠、供應商、買方、中間商、最終使用者，以及**物流／報關／轉運業者**；已知上層股東結構與持股比例。
4. **延伸合規指標 (`compliance_controls`)**：是否涉疆／UFLPA、中國關鍵原料（鎵/鍺/銻/石墨/稀土）、台灣大陸輸入規定（MW0/MP1）、BSMI 應施檢驗、是否具 VEU / Approved OSAT / IC Designer / 台灣 ICP 資格。

### 步驟 2：依情境讀取專項法規 Skill
- 涉及美國原產、美國成分、FDPR、ECCN、UFLPA、CFIUS → 讀取 [us-ear-compliance](../us-ear-compliance/SKILL.md)
- 涉及台灣進出口、過境轉口、SHTC、MW0/MP1、BSMI → 讀取 [taiwan-trade-compliance](../taiwan-trade-compliance/SKILL.md)
- 涉及中國出口、兩用物項、管控／關注名單、不可靠實體清單、反外國制裁法 → 讀取 [china-export-control](../china-export-control/SKILL.md)
- 涉及交易對象、股東穿透或物流商盡職調查 → 讀取 [party-kyc-screening](../party-kyc-screening/SKILL.md)

### 步驟 3：執行本機自動化檢核與名單比對
1. 先檢查名單同步狀態並篩選所有對象（包含物流商）：
   ```bash
   python3 tools/screening.py --status
   python3 tools/screening.py --query "<對象名稱>" --role <buyer|end_user|logistics|shareholder> --json
   ```
   *(若美國 CSL 尚未同步且網路允許，詢問或執行 `python3 tools/screening.py --sync-us-csl`)*
2. 將交易要素整理為暫存 JSON（放於 `<appDataDir>/brain/<conversation-id>/scratch/` 或專案外暫存路徑，審查後不污染專案結構），執行規則引擎：
   ```bash
   python3 tools/rule_engine.py --input /path/to/payload.json
   ```
3. 視需要以 `search_web` 執行公開背景調查（官方網站、Google/Baidu/Yandex、新聞、最新 BIS/MOEA/MOFCOM 公告）。

### 步驟 4：產出報告並寫入 5 年合規歸檔庫
執行報告產生器將本案審查結果與你的深度分析存檔於 `reports/YYYY/`：
```bash
python3 tools/report_generator.py --input /path/to/payload.json --ai-notes "補充分析內容..."
```
確認 `reports/index.json` 已記錄案件編號 (`ECR-...`) 及 **5 年保存期限日期**，並於回覆中提供報告檔案的 `file://` 連結與重點行動清單。

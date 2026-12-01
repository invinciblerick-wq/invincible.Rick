# 官方管制名單資料夾 (`data/lists/`)

本目錄存放供 `tools/screening.py` 及本地網頁系統進行進出口管制對象比對的名單與編碼資料庫。

## 1. 美國整合篩選清單 (U.S. Consolidated Screening List, CSL)

美國商務部國際貿易署 (ITA) 免費提供官方公開整合名單（涵蓋 **BIS Entity List、Denied Persons List、Unverified List、Military End User List**，以及 **OFAC SDN**、國務院 **ITAR Debarred** 等 11+ 份名單）。

- 官方頁面：https://www.trade.gov/consolidated-screening-list
- 直接下載端點：`https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.csv`

### 如何同步更新本機快取
執行以下指令（或在 Web UI 點擊「同步美國官方 CSL 名單」）：
```bash
python3 tools/screening.py --sync-us-csl
```
下載後的檔案會儲存為 `data/lists/us_csl.csv`，並於 `data/lists/sync_meta.json` 記錄最後更新時間。
> **注意**：若尚未執行同步，篩選工具會明確標示「美國官方 CSL 尚未同步」，不會誤判為「完全無風險」。

## 2. 台灣與中國官方名單維護與匯入

本資料夾已內建結構化參考庫：
- `tw_shtc_entities.json`：台灣經濟部國際貿易署「戰略性高科技貨品出口實體管理名單」參考架構
- `cn_restricted_entities.json`：中國商務部「出口管制管控名單」、「關注名單」及「不可靠實體清單」參考架構
- `key_eccn_catalog.json`：電子零件與半導體核心 ECCN / SHTC / 中國兩用物項對照表

若您從經濟部國貿署或中國商務部下載最新 CSV 或 JSON 名單，可使用以下指令匯入（或於 Web UI 上傳）：
```bash
python3 tools/screening.py --import-file path/to/list.csv --jurisdiction TW
python3 tools/screening.py --import-file path/to/cn_list.json --jurisdiction CN
```
支援欄位包含：`name`（或 `名稱`、`公司名稱`、`entity_name`）、`alt_names`（分號或逗號分隔）、`country`、`list_type`、`remarks`。

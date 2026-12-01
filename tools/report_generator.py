#!/usr/bin/env python3
"""Standardized Markdown compliance report generator and 5-year audit archive manager.

Uses Python 3.10 standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from tools import rule_engine

REPORTS_DIR = BASE_DIR / "reports"


def _slugify(text: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", (text or "case").strip())
    cleaned = re.sub(r"-+", "-", cleaned).strip("-")
    return cleaned[:48] or "case"


def render_markdown_report(
    evaluation: dict[str, Any],
    payload: dict[str, Any],
    case_id: str,
    ai_analysis: str = "",
) -> str:
    """Render an audit-ready Traditional Chinese compliance report in Markdown."""
    item = payload.get("item") or {}
    route = payload.get("route") or {}
    parties = payload.get("parties") or []
    jur = evaluation.get("jurisdictions") or {}
    screening_data = evaluation.get("screening") or {}
    sync_status = screening_data.get("sync_status") or {}

    lines: list[str] = [
        f"# 進出口管制合規審查報告 — {evaluation.get('case_title', case_id)}",
        "",
        "| 項目 | 內容 |",
        "| :--- | :--- |",
        f"| **案件編號 (Case ID)** | `{case_id}` |",
        f"| **審查時間** | {evaluation.get('evaluated_at', '')} |",
        f"| **內控建議保存期限（5 年）** | **{evaluation.get('retention_until', '')}** |",
        f"| **綜合風險等級** | **{evaluation.get('overall_risk', '')}** |",
        f"| **合規判定建議** | **{evaluation.get('decision', '')}** |",
        f"| **審查類型** | {evaluation.get('review_type', 'full_transaction')} |",
        "",
        f"> **{evaluation.get('disclaimer', '')}**",
        "",
        "---",
        "",
        "## 一、貨品／技術規格與商務模式摘要",
        "",
        f"- **貨品／技術名稱**：{item.get('name') or '未填寫'} (`{item.get('part_number') or 'N/A'}`)",
        f"- **物項類型**：{item.get('item_type') or 'commodity'}",
        f"- **美國 ECCN**：`{item.get('eccn') or 'UNKNOWN'}` ｜ **台灣 CCC Code**：`{item.get('ccc_code') or '未填寫'}` ｜ **中國兩用編碼**：`{item.get('cn_dual_use_code') or '未填寫'}`",
        f"- **貨品原產地**：{item.get('origin_country') or route.get('origin_country') or '未填寫'} ｜ **美國受管制成分比例**：{item.get('us_controlled_content_pct', 0)}%",
        f"- **交易路線**：起運國 `{route.get('export_from_country') or item.get('origin_country') or '?'}` → 中轉／組裝 `{', '.join(route.get('transit_or_assembly_countries') or []) or '無'}` → 目的國 `{route.get('destination_country') or '?'}` → 最終使用國 `{route.get('end_user_country') or route.get('destination_country') or '?'}`",
        f"- **涉及行為**：{', '.join(route.get('activities') or []) or '未指定'}",
        "",
    ]

    # Red flags
    red_flags = evaluation.get("red_flags") or []
    lines.extend(["## 二、紅旗警示 (Red Flags)", ""])
    if red_flags:
        lines.extend(["| 代碼 | 嚴重度 | 警示標題 | 說明與風險 | 建議立即措施 |", "| :--- | :--- | :--- | :--- | :--- |"])
        for rf in red_flags:
            lines.append(
                f"| `{rf['code']}` | **{rf['severity']}** | {rf['title']} | {rf['description']} | {rf['action']} |"
            )
    else:
        lines.append("- 未觸發高風險紅旗規避態樣（仍須完成下列三地法規檢核與 KYC 留存）。")
    lines.append("")

    # 3 Jurisdictions
    jur_titles = {
        "US": "三、美國進出口管制評估 (EAR / OFAC / UFLPA / CFIUS)",
        "TW": "四、台灣進出口管制評估 (貿易法 / SHTC / 商品檢驗法 / 兩岸貿易許可辦法)",
        "CN": "五、中國進出口管制評估 (出口管制法 / 兩用物項條例 / 不可靠實體 / 反外國制裁法)",
    }
    for key in ("US", "TW", "CN"):
        jdata = jur.get(key) or {}
        lines.extend([f"## {jur_titles[key]}", "", f"- **法域風險評級**：**{jdata.get('risk', 'LOW')}**", ""])
        for f in jdata.get("findings") or []:
            basis = f" *(依據：{f['legal_basis']})*" if f.get("legal_basis") else ""
            lines.append(f"### [{f['level']}] {f['title']}")
            lines.append(f"{f['detail']}{basis}")
            lines.append("")

    # Taiwan Customs Act & Tariff Reference
    tariff = evaluation.get("tw_customs_tariff") or {}
    if tariff:
        te = tariff.get("tax_estimate") or {}
        lines.extend(
            [
                "## 台灣海關《關稅法》認定與進口稅率試算參考",
                "",
                f"- **推估／對應稅則前綴**：`{tariff.get('hs_prefix', '')}` — {tariff.get('category_title', '')}（{tariff.get('match_method', '')}）",
                f"- **適用稅則欄別**：{tariff.get('tariff_column', '')}",
                f"- **第一欄參考關稅稅率**：**{tariff.get('column1_display', '')}**",
                f"- **其他標準進口稅費**：營業稅 **5%**（基數＝完稅價格＋關稅＋貨物稅）｜推廣貿易服務費 **0.04%**（完稅價格 × 0.04%，未逾 NT\\$100 免徵）｜{tariff.get('commodity_tax_note', '')}",
                f"- **通關提示**：{tariff.get('import_reg_hint', '')}",
                "",
            ]
        )
        if te.get("has_value"):
            tpf_note = "（未逾 NT\\$100 免徵）" if te.get("tpf_exempt") else ""
            lines.extend(
                [
                    "| 試算項目 | 計算基礎 / 稅率 | 預估金額 (新台幣) |",
                    "| :--- | :--- | ---: |",
                    f"| 完稅價格基準 (DPV) | {te.get('dpv_basis_note', '')} | NT\\$ {te.get('dpv_twd', 0):,} |",
                    f"| 進口關稅 | 第一欄參考稅率 {tariff.get('column1_duty_pct', 0)}% | NT\\$ {te.get('estimated_duty_twd', 0):,} |",
                    f"| 進口營業稅 | (完稅價格 + 關稅) × 5% | NT\\$ {te.get('estimated_vat_twd', 0):,} |",
                    f"| 推廣貿易服務費 | 完稅價格 × 0.04% {tpf_note} | NT\\$ {te.get('estimated_tpf_twd', 0):,} |",
                    f"| **預估進口總稅費** | **關稅 + 營業稅 + 推貿費** | **NT\\$ {te.get('estimated_total_tax_twd', 0):,}** |",
                    "",
                ]
            )
        lines.append("### 《關稅法》認定與事前合規要點")
        for pt in tariff.get("customs_law_points") or []:
            lines.append(f"- {pt}")
        lines.append(f"- {te.get('de_minimis_note', '')}")
        lines.append("")

    # Party KYC log
    lines.extend(["## 六、交易對象與物流商名單比對紀錄 (KYC Log)", ""])
    lines.append(
        f"- **美國官方 CSL 同步狀態**：{'已同步' if sync_status.get('us_csl_synced') else '尚未同步（僅比對內建台／中參考庫及自訂名單）'}（更新時間：{sync_status.get('us_csl_last_sync') or 'N/A'}，筆數：{sync_status.get('us_csl_count', 0)}）"
    )
    for w in screening_data.get("warnings") or []:
        lines.append(f"- **比對提醒**：{w}")
    lines.append("")
    if parties:
        lines.extend(["| 對象名稱 | 角色 | 國別 | 名單比對結果 | 命中清單與處置建議 |", "| :--- | :--- | :--- | :--- | :--- |"])
        res_map = {r["query_name"]: r for r in (screening_data.get("results") or [])}
        for p in parties:
            pname = p.get("name", "")
            r = res_map.get(pname) or {}
            if r.get("is_hit"):
                m = r["matches"][0]
                detail = f"[{m['jurisdiction']} / {m['list_type']}] {m['entry_name']} (相似度 {m['score']}) — {m['guidance']}"
            else:
                detail = "本機清單未命中（仍應輔以公開搜尋引擎與 50% 股權穿透查核）"
            lines.append(
                f"| {pname} | {p.get('role', '')} | {p.get('country', '')} | **{r.get('highest_severity', 'CLEAR_LOCAL')}** | {detail} |"
            )
    else:
        lines.append("- 本次審查未輸入具體交易對象名稱。")
    lines.append("")

    # Action checklist
    lines.extend(["## 七、具體行動建議與 5 年內控檢核表", ""])
    for idx, act in enumerate(evaluation.get("action_checklist") or [], 1):
        lines.append(f"{idx}. [ ] {act}")
    lines.append("")

    lines.extend(["## 八、近期重大法規生效時程提醒", ""])
    for dl in evaluation.get("deadlines_alert") or []:
        lines.append(f"- {dl}")
    lines.append("")

    if ai_analysis and ai_analysis.strip():
        lines.extend(["---", "", "## 九、AI 深度補充合規分析", "", ai_analysis.strip(), ""])

    return "\n".join(lines)


def save_compliance_report(
    evaluation: dict[str, Any],
    payload: dict[str, Any],
    ai_analysis: str = "",
    reports_dir: Path | None = None,
) -> dict[str, Any]:
    """Save report Markdown to reports/YYYY/ and update reports/index.json."""
    reports_dir = reports_dir or REPORTS_DIR
    reports_dir.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).astimezone()
    year_dir = reports_dir / now.strftime("%Y")
    year_dir.mkdir(parents=True, exist_ok=True)

    index_path = reports_dir / "index.json"
    if index_path.exists():
        try:
            index_data = json.loads(index_path.read_text(encoding="utf-8"))
            if not isinstance(index_data, list):
                index_data = []
        except json.JSONDecodeError:
            index_data = []
    else:
        index_data = []

    case_id = f"ECR-{now.strftime('%Y%m%d-%H%M%S')}-{len(index_data) + 1:03d}"
    slug = _slugify(evaluation.get("case_title") or "review")
    filename = f"{now.strftime('%Y-%m-%d')}_{case_id}_{slug}.md"
    report_path = year_dir / filename

    md_content = render_markdown_report(evaluation, payload, case_id=case_id, ai_analysis=ai_analysis)
    report_path.write_text(md_content, encoding="utf-8")

    rel_path = str(report_path.relative_to(reports_dir))
    entry = {
        "case_id": case_id,
        "case_title": evaluation.get("case_title", case_id),
        "review_type": evaluation.get("review_type", "full_transaction"),
        "overall_risk": evaluation.get("overall_risk", "LOW"),
        "decision": evaluation.get("decision", ""),
        "evaluated_at": evaluation.get("evaluated_at", now.isoformat(timespec="seconds")),
        "retention_until": evaluation.get("retention_until", ""),
        "eccn": (payload.get("item") or {}).get("eccn", ""),
        "destination": (payload.get("route") or {}).get("destination_country", ""),
        "rel_path": rel_path,
        "abs_path": str(report_path),
    }
    index_data.insert(0, entry)
    index_path.write_text(json.dumps(index_data, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "case_id": case_id,
        "report_path": str(report_path),
        "rel_path": rel_path,
        "markdown": md_content,
        "entry": entry,
    }


def list_reports(reports_dir: Path | None = None) -> list[dict[str, Any]]:
    reports_dir = reports_dir or REPORTS_DIR
    index_path = reports_dir / "index.json"
    if not index_path.exists():
        return []
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def get_report_content(case_id: str, reports_dir: Path | None = None) -> dict[str, Any] | None:
    reports_dir = reports_dir or REPORTS_DIR
    for entry in list_reports(reports_dir=reports_dir):
        if entry.get("case_id") == case_id:
            p = reports_dir / entry["rel_path"]
            if p.exists():
                return {"entry": entry, "markdown": p.read_text(encoding="utf-8")}
    return None


def _main() -> int:
    parser = argparse.ArgumentParser(description="產出並歸檔 5 年合規審查報告")
    parser.add_argument("--input", required=True, help="輸入交易/貨品 JSON 檔案")
    parser.add_argument("--ai-notes", default="", help="選填：AI 深度補充分析文字")
    args = parser.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    evaluation = rule_engine.evaluate_compliance(payload)
    saved = save_compliance_report(evaluation, payload, ai_analysis=args.ai_notes)
    print(json.dumps({"case_id": saved["case_id"], "report_path": saved["report_path"], "overall_risk": evaluation["overall_risk"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_main())

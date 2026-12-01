#!/usr/bin/env python3
"""Deterministic tri-jurisdiction (US, Taiwan, China) export/import compliance engine.

Encodes the Deloitte Legal (2026.11.19) EAR/Taiwan SHTC/Trade framework together with
PRC Export Control Law, 2024 Dual-Use Regulations, Unreliable Entity List, and Anti-Foreign
Sanctions Law conflict checks. Uses Python 3.10 standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from tools import screening

KEY_ECCN_PATH = BASE_DIR / "data" / "lists" / "key_eccn_catalog.json"
TW_TARIFF_PATH = BASE_DIR / "data" / "lists" / "tw_tariff_reference.json"

WTO_COLUMN1_COUNTRIES = {
    "CN", "HK", "MO", "US", "TW", "JP", "KR", "SG", "DE", "NL", "GB", "FR",
    "CA", "AU", "NZ", "IN", "IL", "MY", "TH", "VN", "PH", "ID", "RU",
}

RISK_ORDER = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}

# BIS Country Groups (simplified operational mapping based on 15 CFR Part 740 Supp. 1 & Deloitte Slide 13)
COUNTRY_GROUP_E = {"IR", "KP", "SY", "CU"}  # Terrorist supporting / embargoed (Slide 13)
COUNTRY_GROUP_D = {"CN", "HK", "MO", "RU", "BY", "NI", "VE", "MM", "KH", "AF", "IQ", "LY", "SO", "SD", "YE", "ZW"}
COUNTRY_GROUP_A_B = {"US", "TW", "JP", "KR", "SG", "DE", "NL", "GB", "FR", "CA", "AU", "NZ", "IN", "IL", "MY", "TH", "VN", "PH", "ID"}

# Taiwan SHTC Restricted Destinations (Deloitte Slide 39)
TW_TOTAL_BAN = {"KP"}
TW_STRICT_RESTRICTED = {"RU", "BY", "IR", "IQ", "SD", "SY"}
TW_US_JP_EXEMPT_DEST = {"US", "JP"}

# High-control ECCN prefixes for electronic components & semiconductor supply chain
SHTC_CONTROLLED_PREFIXES = ("3A001", "3A002", "3A090", "3B001", "3B002", "3B090", "3C001", "3D001", "3E001", "4A003", "4A090", "5A001", "5A002", "5D002", "5E002")
TW_CN_12_FAB_EQUIP_PREFIXES = ("3B001", "3B002", "3B090")
ADVANCED_COMPUTING_OR_SME_ECCNS = ("3A090", "3B001", "3B002", "3B090", "4A090", "3D001", "3E001")

COUNTRY_ALIASES = {
    "TAIWAN": "TW", "台灣": "TW", "臺灣": "TW", "R.O.C.": "TW", "TW": "TW",
    "CHINA": "CN", "PRC": "CN", "大陸": "CN", "中國": "CN", "中國大陸": "CN", "CN": "CN",
    "HONG KONG": "HK", "香港": "HK", "HK": "HK",
    "MACAU": "MO", "MACAO": "MO", "澳門": "MO", "MO": "MO",
    "USA": "US", "U.S.": "US", "UNITED STATES": "US", "美國": "US", "US": "US",
    "JAPAN": "JP", "日本": "JP", "JP": "JP",
    "KOREA": "KR", "SOUTH KOREA": "KR", "韓國": "KR", "KR": "KR",
    "SINGAPORE": "SG", "新加坡": "SG", "SG": "SG",
    "VIETNAM": "VN", "越南": "VN", "VN": "VN",
    "MALAYSIA": "MY", "馬來西亞": "MY", "MY": "MY",
    "THAILAND": "TH", "泰國": "TH", "TH": "TH",
    "INDONESIA": "ID", "印尼": "ID", "ID": "ID",
    "INDIA": "IN", "印度": "IN", "IN": "IN",
    "RUSSIA": "RU", "俄羅斯": "RU", "RU": "RU",
    "BELARUS": "BY", "白俄羅斯": "BY", "BY": "BY",
    "IRAN": "IR", "伊朗": "IR", "IR": "IR",
    "NORTH KOREA": "KP", "DPRK": "KP", "北韓": "KP", "KP": "KP",
    "SYRIA": "SY", "敘利亞": "SY", "SY": "SY",
    "CUBA": "CU", "古巴": "CU", "CU": "CU",
    "IRAQ": "IQ", "伊拉克": "IQ", "IQ": "IQ",
    "SUDAN": "SD", "蘇丹": "SD", "SD": "SD",
    "NICARAGUA": "NI", "尼加拉瓜": "NI", "NI": "NI",
    "VENEZUELA": "VE", "委內瑞拉": "VE", "VE": "VE",
    "AUSTRALIA": "AU", "澳洲": "AU", "AU": "AU",
    "CANADA": "CA", "加拿大": "CA", "CA": "CA",
    "UK": "GB", "UNITED KINGDOM": "GB", "英國": "GB", "GB": "GB",
    "NEW ZEALAND": "NZ", "紐西蘭": "NZ", "NZ": "NZ",
    "GERMANY": "DE", "德國": "DE", "DE": "DE",
    "NETHERLANDS": "NL", "荷蘭": "NL", "NL": "NL",
}


def norm_country(val: Any) -> str:
    if not val:
        return ""
    s = str(val).strip().upper()
    return COUNTRY_ALIASES.get(s, s[:2] if len(s) == 2 else s)


def _max_risk(a: str, b: str) -> str:
    return a if RISK_ORDER.get(a, 0) >= RISK_ORDER.get(b, 0) else b


def _add_finding(
    findings: list[dict[str, str]],
    level: str,
    title: str,
    detail: str,
    legal_basis: str = "",
) -> None:
    findings.append(
        {
            "level": level,
            "title": title,
            "detail": detail,
            "legal_basis": legal_basis,
        }
    )


def _add_red_flag(
    red_flags: list[dict[str, str]],
    code: str,
    severity: str,
    title: str,
    description: str,
    action: str,
) -> None:
    if any(rf["code"] == code for rf in red_flags):
        return
    red_flags.append(
        {
            "code": code,
            "severity": severity,
            "title": title,
            "description": description,
            "action": action,
        }
    )


def _evaluate_us_compliance(
    item: dict[str, Any],
    route: dict[str, Any],
    parties: list[dict[str, Any]],
    controls: dict[str, Any],
    screen_res: dict[str, Any],
    red_flags: list[dict[str, str]],
    actions: list[str],
) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    risk = "LOW"

    eccn = str(item.get("eccn") or "UNKNOWN").strip().upper()
    origin = norm_country(item.get("origin_country") or route.get("origin_country"))
    dest = norm_country(route.get("destination_country"))
    end_user_country = norm_country(route.get("end_user_country") or dest)
    transit_countries = [norm_country(c) for c in (route.get("transit_or_assembly_countries") or []) if c]
    activities = {str(a).strip().lower() for a in (route.get("activities") or [])}

    us_pct = float(item.get("us_controlled_content_pct") or 0.0)
    uses_us_tech = bool(item.get("uses_us_tech_or_software"))
    incorp_us_dp = bool(item.get("incorporates_us_direct_product"))
    is_adv = bool(item.get("is_advanced_computing_or_sme")) or any(
        eccn.startswith(p) for p in ADVANCED_COMPUTING_OR_SME_ECCNS
    )
    subst_trans = bool(item.get("substantial_transformation_claimed"))
    is_public = bool(item.get("is_publicly_available"))
    is_itar = bool(item.get("is_itar_defense"))
    in_us_or_transit_us = "US" in transit_countries or norm_country(route.get("export_from_country")) == "US"

    # 1. Exclusion check (ITAR / Publicly available)
    if is_itar:
        risk = _max_risk(risk, "CRITICAL")
        _add_finding(
            findings,
            "CRITICAL",
            "屬軍用/國防貨品，排除 EAR 並應適用 ITAR",
            "本貨品涉及國防規格或軍事用途，不受商務部 EAR 管轄，應改依國務院 DDTC《國際武器貿易條例 (ITAR)》辦理出口許可與註冊。",
            "22 CFR Parts 120-130 (ITAR) / Deloitte 簡報第 6, 8 頁",
        )
        actions.append("立即停止依一般商業模式出口，改請專業顧問確認 ITAR 管轄與 DDTC 許可。")
        return {"risk": risk, "subject_to_ear": False, "applicable_regime": "ITAR (DDTC)", "findings": findings}

    # 2. Subject to EAR determination
    subject_reasons: list[str] = []
    if origin == "US":
        subject_reasons.append("原產於美國之貨品或美國研發之技術")
    if in_us_or_transit_us:
        subject_reasons.append("貨品位於美國境內（含自由貿易區）或經美國轉口")
    if us_pct > 0:
        if is_adv:
            subject_reasons.append(f"屬特定尖端技術/先進運算/半導體製造產品，不適用微量原則（源自美國受管制成分 {us_pct}% > 0% 即受管轄）")
        elif end_user_country in COUNTRY_GROUP_E or dest in COUNTRY_GROUP_E:
            if us_pct >= 10.0:
                subject_reasons.append(f"輸往 E 組受管制國家且美國受管制成分達 {us_pct}% (>= 10% De Minimis 門檻)")
        elif us_pct >= 25.0:
            subject_reasons.append(f"輸往一般國家且美國受管制成分達 {us_pct}% (>= 25% De Minimis 門檻)")
    if uses_us_tech:
        subject_reasons.append("依外國直接產品原則 (FDPR)：由受管制之特定美國技術或軟體所製造（或工廠主要零件涉及美國特定技術）")
    if incorp_us_dp:
        subject_reasons.append("依 2024 年 12 月 5 日 BIS 擴大外國直接產品原則：外國產品嵌入先進運算或半導體製造之美國直接產品，即受 EAR 管轄")

    if is_public and not subject_reasons:
        _add_finding(
            findings,
            "LOW",
            "可能屬可公開獲得之資訊而排除 EAR 管轄",
            "依 EAR 排除管轄原則，網路上可任意下載之軟體、印刷書籍、專利公開資訊原則不受 EAR 管轄（惟仍須確認未含未公開加密或軍事專有技術）。",
            "15 CFR § 734.7 / Deloitte 簡報第 8 頁",
        )
        return {"risk": "LOW", "subject_to_ear": False, "applicable_regime": "Excluded (Publicly Available)", "findings": findings}

    subject_to_ear = len(subject_reasons) > 0
    if subject_to_ear:
        _add_finding(
            findings,
            "MEDIUM",
            "判定受美國出口管制規則 (EAR) 域外管轄",
            "符合受 EAR 管轄要件：" + "；".join(subject_reasons) + "。",
            "15 CFR § 734.3-734.9 / Deloitte 簡報第 8 頁",
        )
    else:
        _add_finding(
            findings,
            "LOW",
            "依目前申報條件，初步未觸及 EAR 管轄門檻（Exit the EAR）",
            "貨品非美國原產、未經美國轉口、未達 De Minimis 門檻（一般 25% / E組 10%）且未觸發 FDPR。仍請保存 BOM 成本結構與供應商原產地聲明至少 5 年。",
            "EAR Decision Tree Step 1 / Deloitte 簡報第 22 頁",
        )

    # Substantial Transformation Trap (Deloitte Case #4)
    if subst_trans:
        risk = _max_risk(risk, "HIGH")
        _add_finding(
            findings,
            "HIGH",
            "警訊：不得以「實質轉型 (Substantial Transformation)」抗辯排除 EAR",
            "實質轉型僅為美國海關原產地認定概念，並非 EAR 判斷是否受管制之標準。若關鍵零組件源自美國或觸發 FDPR／微量原則，即使在第三國組裝測試仍受 EAR 管轄（BIS 2026年2月類似案例和解罰款 2.52 億美元）。",
            "Deloitte 簡報第 30-31 頁案例 #4",
        )
        _add_red_flag(
            red_flags,
            "RF-CASE4",
            "HIGH",
            "錯誤援引「實質轉型」排除 EAR 風險",
            "交易主張在第三國加工／組裝後已實質轉型而不受美國管制，與 BIS 執法見解衝突。",
            "重新依 BOM 美國受管制成分比例與 FDPR（含 2024.12.5 先進運算規則）判定是否受 EAR 管轄。",
        )

    # Deemed Export / Email / Cloud transfer (Deloitte Case #1)
    if activities & {"deemed_export", "deemed_re_export", "email_or_cloud_tech_transfer"}:
        risk = _max_risk(risk, "HIGH")
        _add_finding(
            findings,
            "HIGH",
            "涉及無形技術移轉：視為出口 / 視為再出口 / 電郵與雲端傳輸風險",
            "以電子郵件傳送受管制設計圖／原始碼予境外子公司或客戶、將郵件備份至外國伺服器、或工程師對不同國籍人員進行技術指導，皆構成出口或再出口行為，未取得許可即屬違法（Deloitte 案例 #1 罰款數千萬美元）。",
            "15 CFR § 734.13-734.14 / Deloitte 簡報第 11, 27 頁",
        )
        _add_red_flag(
            red_flags,
            "RF-CASE1",
            "HIGH",
            "無形技術／設計圖／原始碼跨境或跨國籍傳輸",
            "涉及 Email 寄送設計圖、跨國伺服器備份或人員現場技術指導。",
            "實施技術資料權限分級與伺服器區域隔離 (Access Control)，對受管制 ECCN 技術申請許可或確認許可例外。",
        )
        actions.append("針對設計圖、原始碼與製程參數建立加密傳輸與伺服器存取控制（禁止備份至未授權境外伺服器）。")

    # Country Group & ECCN Risk Assessment
    effective_dest = end_user_country or dest
    if subject_to_ear:
        if effective_dest in COUNTRY_GROUP_E:
            risk = _max_risk(risk, "CRITICAL")
            _add_finding(
                findings,
                "CRITICAL",
                f"目的國/最終使用地屬 BIS E 組禁運國家 ({effective_dest})",
                "伊朗、北韓、敘利亞、古巴屬支持恐怖主義或多邊禁運國家，原則上連 EAR99 貨品皆禁止出口或需極嚴格個案許可。",
                "15 CFR Part 746 / Deloitte 簡報第 9, 13 頁",
            )
            actions.append(f"立即終止輸往 E 組國家 ({effective_dest}) 之交易。")
        elif effective_dest in COUNTRY_GROUP_D or any(c in COUNTRY_GROUP_D for c in transit_countries):
            target_d = effective_dest if effective_dest in COUNTRY_GROUP_D else ",".join(c for c in transit_countries if c in COUNTRY_GROUP_D)
            if any(eccn.startswith(p) for p in SHTC_CONTROLLED_PREFIXES) or eccn in ("UNKNOWN", "CCL"):
                risk = _max_risk(risk, "CRITICAL")
                _add_finding(
                    findings,
                    "CRITICAL",
                    f"受 CCL 管制電子貨品輸往／經由 BIS D 組管制地區 ({target_d})，原則須申請 BIS 許可證",
                    f"貨品分類為 {eccn}，輸往 {target_d}（如中國大陸、港澳、俄羅斯等）涉及國家安全 (NS)／區域穩定 (RS) 等管制原因，於未確認許可例外或取得 BIS 許可證前不得出口或再出口。",
                    "15 CFR Part 738 & 742 / Deloitte 簡報第 9, 12-13 頁",
                )
                actions.append("若對 ECCN 分類存疑，向 BIS 申請分類認定並取得 CCATS 編號；確認是否符合許可例外，否則應申請 BIS 出口／再出口許可證。")
            elif eccn == "EAR99":
                risk = _max_risk(risk, "MEDIUM")
                _add_finding(
                    findings,
                    "MEDIUM",
                    f"EAR99 貨品輸往 D 組地區 ({target_d})：須排除 General Prohibitions 4-10",
                    "EAR99 原則適用 NLR (No License Required)，但若流向實體清單、軍事最終使用者 (MEU) 或武器研發，仍屬重大違規（Deloitte 案例 #2 多次出口 EAR99 電子零組件至中國軍工關聯實體遭罰數百萬美元）。",
                    "15 CFR § 736.2(b)(4)-(10) / Deloitte 簡報第 9, 22, 28 頁",
                )

    # Party Screening, Logistics, 50% Affiliate Rule & Red Flag 29
    for res in screen_res.get("results", []):
        if res["is_hit"]:
            top = res["matches"][0]
            if res["role"] == "logistics":
                risk = _max_risk(risk, "CRITICAL")
                _add_red_flag(
                    red_flags,
                    "RF-LOGISTICS",
                    "CRITICAL",
                    f"物流/報關/轉運業者命中制裁清單：{res['query_name']}",
                    top["guidance"],
                    "立即更換未列於任何制裁名單之合格物流業者。",
                )
                _add_finding(findings, "CRITICAL", f"物流業者風險 ({res['query_name']})", top["guidance"], "Deloitte 簡報第 14 頁")
            elif "unverified" in top["list_type"].lower() and not controls.get("has_uvl_statement"):
                risk = _max_risk(risk, "HIGH")
                _add_finding(
                    findings,
                    "HIGH",
                    f"對象 {res['query_name']} 列於未經核實名單 (UVL) 且尚未取得 UVL 聲明",
                    "交易前必須取得該外國對象簽署之 UVL Statement，並確認不得使用部分許可例外。",
                    "15 CFR § 744.15 / Deloitte 簡報第 14 頁",
                )
                actions.append(f"向 {res['query_name']} 索取完整簽署之 UVL Statement。")
            elif top["jurisdiction"] == "US":
                risk = _max_risk(risk, "CRITICAL")
                _add_finding(findings, "CRITICAL", f"交易對象命中美國名單 ({res['query_name']})", top["guidance"], "Deloitte 簡報第 14 頁")

    for p in parties:
        pname = p.get("name") or "未命名對象"
        pct = float(p.get("ownership_by_listed_pct") or 0.0)
        if pct >= 50.0:
            risk = _max_risk(risk, "CRITICAL")
            _add_finding(
                findings,
                "CRITICAL",
                f"觸發 BIS 50% 關聯公司規則 (Affiliate Rule)：{pname} 受管制實體合計持股 {pct}%",
                "由實體清單、軍事最終使用者名單或特定 OFAC 制裁實體直接／間接／單獨／合計持股達 50% 以上之外國公司，自動適用相同出口管制限制（DPL 與 UVL 不適用本規則）。法規時間軸註記：原定 2025.9.30 生效，BIS 於 2025.11.10 宣布暫停實施 1 年、2026.11.9 延長暫停至 2027.1.10，預計於 2027.1.11 重新生效。",
                "BIS 50% Affiliate Rule / Deloitte 簡報第 15 頁",
            )
            _add_red_flag(
                red_flags,
                "RF-AFFILIATE50",
                "CRITICAL",
                f"50% 關聯公司持股規則觸發 ({pname})",
                f"上層實體清單/MEU/OFAC 股東合計持股達 {pct}% (>=50%)。",
                "比照實體清單/MEU 規格暫停出貨並評估是否申請 BIS 許可證，特別留意 2027.1.11 重新生效時點。",
            )
        if p.get("has_unknown_listed_shareholder"):
            risk = _max_risk(risk, "HIGH")
            _add_finding(
                findings,
                "HIGH",
                f"觸發 BIS 第 29 條紅旗規則 (Red Flag 29)：{pname} 上層受管制股東持股比例不明",
                "已知客戶股東包含實體清單或軍事最終使用者名單實體但無法判斷是否達 50% 時，應立即暫停交易並釐清股權結構；若未釐清即繼續出貨而日後查明達 50%，將被推定為「明知 (Constructive Knowledge)」違法出口。",
                "Red Flag 29 / Deloitte 簡報第 16 頁",
            )
            _add_red_flag(
                red_flags,
                "RF-29",
                "HIGH",
                f"Red Flag 29：上層管制股東持股比例未釐清 ({pname})",
                "存在受管制股東但持股比例未確認，繼續交易將承受 Constructive Knowledge 法律責任。",
                "暫停交易，透過公開資料、第三方資料庫查詢並要求客戶簽署股權結構聲明書。",
            )
            actions.append(f"執行深化 KYC：取得 {pname} 完整股權穿透圖與最終受益人 (UBO) 聲明書。")
        if p.get("has_listed_minority_control"):
            risk = _max_risk(risk, "HIGH")
            _add_finding(
                findings,
                "HIGH",
                f"少數股權與控制力警示：{pname} 雖未達 50%，但有重大少數股權或董事席次重疊",
                "依 Red Flag 29 延伸警示，重大少數股權、董事席次重疊或其他實質控制力情形構成潛在轉運風險，應進行額外盡職調查。",
                "Deloitte 簡報第 16 頁",
            )
        if p.get("is_military_or_wmd_related"):
            risk = _max_risk(risk, "CRITICAL")
            _add_finding(
                findings,
                "CRITICAL",
                f"涉及軍事最終用途或武器擴散風險：{pname}",
                "任何受 EAR 管轄貨品（含 EAR99）不得用於大規模殺傷性武器 (WMD) 或違規軍事最終用途。",
                "15 CFR Part 744 / Deloitte 簡報第 14, 28 頁",
            )
        if p.get("is_veu") or p.get("is_approved_osat_or_ic_designer"):
            _add_finding(
                findings,
                "LOW",
                f"白名單資格提醒 ({pname})",
                "該對象具 VEU 或半導體白名單（Approved OSAT / IC Designer）資格，可適用較寬鬆規定；但列入白名單並非全面豁免，仍須就產品、最終使用者與最終用途進行個案審查。提醒：半導體產業白名單申請期限至 2026 年 12 月 31 日。",
                "Deloitte 簡報第 17 頁",
            )

    # UFLPA
    if item.get("contains_xinjiang_or_uflpa_input") and ("US" in {dest, end_user_country} or "export_to_us" in activities):
        risk = _max_risk(risk, "CRITICAL")
        _add_finding(
            findings,
            "CRITICAL",
            "觸及《維吾爾強迫勞動預防法 (UFLPA)》輸入美國禁止推定",
            "產品全部或部分於新疆生產，或供應鏈含 UFLPA 實體清單業者之原物料/零組件，原則上禁止輸入美國，除非進口商提出明確且具說服力之供應鏈溯源證據推翻推定。",
            "Uyghur Forced Labor Prevention Act (2022.6.21) / Deloitte 簡報第 18 頁",
        )
        actions.append("建立完整 BOM 溯源稽核文件（自原料至成品），或排除涉疆／UFLPA 實體清單供應商。")

    # CFIUS
    if "cfius_investment" in activities or controls.get("cfius_tid_company"):
        gov_pct = float(controls.get("cfius_foreign_gov_pct") or 0.0)
        vote_pct = float(controls.get("cfius_voting_pct") or 0.0)
        if controls.get("cfius_tid_company") and ((gov_pct >= 49.0 and vote_pct >= 25.0) or any(eccn.startswith(p) for p in SHTC_CONTROLLED_PREFIXES)):
            risk = _max_risk(risk, "HIGH")
            _add_finding(
                findings,
                "HIGH",
                "交易可能觸及美國 CFIUS 外人投資強制申報",
                "標的涉及美國 TID 公司（關鍵技術/關鍵基礎設施/敏感個資），且涉及關鍵技術（如半導體/AI 晶片/EAR 管制清單技術）生產設計開發或外國政府持股門檻，應評估進行 CFIUS 強制申報或自願申報以取得安全港保護（未申報罰鍰最高美金 500 萬元或交易總價，取其高）。",
                "CFIUS (31 CFR Part 800) / Deloitte 簡報第 19-20 頁",
            )
            actions.append("由美國投資合規律師評估 CFIUS 簡易申報 (30-45 日) 或正式申報 (3-4.5 個月)，並於交割條件中明確約定。")

    return {
        "risk": risk,
        "subject_to_ear": subject_to_ear,
        "applicable_regime": "U.S. EAR / BIS / OFAC / UFLPA / CFIUS",
        "findings": findings,
    }


def _evaluate_taiwan_compliance(
    item: dict[str, Any],
    route: dict[str, Any],
    parties: list[dict[str, Any]],
    controls: dict[str, Any],
    screen_res: dict[str, Any],
    actions: list[str],
) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    risk = "LOW"

    eccn = str(item.get("eccn") or "UNKNOWN").strip().upper()
    ccc_code = str(item.get("ccc_code") or "").strip()
    origin = norm_country(item.get("origin_country") or route.get("origin_country"))
    export_from = norm_country(route.get("export_from_country") or origin)
    dest = norm_country(route.get("destination_country"))
    end_user_country = norm_country(route.get("end_user_country") or dest)
    transit_countries = [norm_country(c) for c in (route.get("transit_or_assembly_countries") or []) if c]
    activities = {str(a).strip().lower() for a in (route.get("activities") or [])}
    fob_twd = float(item.get("fob_value_twd") or 0.0)
    tw_import_code = str(item.get("tw_import_code") or "NONE").strip().upper()

    tw_involved = (
        origin == "TW"
        or export_from == "TW"
        or dest == "TW"
        or "TW" in transit_countries
        or "import_to_tw" in activities
        or any(norm_country(p.get("country")) == "TW" for p in parties)
    )

    if not tw_involved:
        _add_finding(
            findings,
            "LOW",
            "台灣進出口法規無直接領域連結（台灣無域外效力）",
            "台灣《貿易法》及《戰略性高科技貨品輸出入管理辦法》不具域外效力；本案交易路線與主體未經過或涉及台灣境內輸出入行為。",
            "Deloitte 簡報第 33 頁",
        )
        return {"risk": "LOW", "tw_involved": False, "is_shtc": False, "findings": findings}

    # Determine SHTC status
    is_shtc = any(eccn.startswith(p) for p in SHTC_CONTROLLED_PREFIXES) or any(
        p.get("is_military_or_wmd_related") for p in parties
    )

    tw_export_context = export_from == "TW" or "TW" in transit_countries or (origin == "TW" and dest not in ("", "TW"))
    tw_import_context = dest == "TW" or "import_to_tw" in activities

    # Taiwan Export / Transit SHTC
    if tw_export_context:
        target = end_user_country or dest
        if target in TW_TOTAL_BAN:
            risk = _max_risk(risk, "CRITICAL")
            _add_finding(
                findings,
                "CRITICAL",
                f"台灣全面禁止貿易地區 ({target})",
                "依《戰略性高科技貨品輸出入管理辦法》，北韓屬全面禁止貿易地區，嚴禁輸出、轉口或交易。",
                "貿易法第 13, 27 條 / Deloitte 簡報第 36, 39 頁",
            )
        elif target in TW_STRICT_RESTRICTED:
            risk = _max_risk(risk, "CRITICAL")
            _add_finding(
                findings,
                "CRITICAL",
                f"台灣出口管制地區 ({target})：須事前取得戰略性高科技貨品輸出許可證（從嚴審查）",
                f"輸往 {target}（俄羅斯、白俄羅斯、伊朗、伊拉克、蘇丹、敘利亞）屬台灣嚴格管制地區，且不得未經許可經我國通商口岸過境、轉口或進儲保稅區／自貿港區。違法涉管制地區或軍事武器用途最高處 5 年以下有期徒刑及新台幣 300 萬元罰金。",
                "貿易法第 13, 27 條 / Deloitte 簡報第 36, 39 頁",
            )
        elif target in {"CN", "HK", "MO"} and any(eccn.startswith(p) for p in TW_CN_12_FAB_EQUIP_PREFIXES):
            risk = _max_risk(risk, "CRITICAL")
            _add_finding(
                findings,
                "CRITICAL",
                "台灣輸往大陸地區特別管制：涉及 12 類半導體晶圓製造設備",
                f"貨品 {eccn} 屬台灣對大陸地區限制輸出之 12 類半導體晶圓製造設備範疇，非經經濟部國際貿易署專案許可不得輸出或轉口。",
                "戰略性高科技貨品輸出入管理辦法 / Deloitte 簡報第 39 頁",
            )
        elif is_shtc:
            # Check US/JP exemption
            tw_entity_hit = any(
                r["is_hit"] and any(m["jurisdiction"] == "TW" for m in r["matches"])
                for r in screen_res.get("results", [])
            )
            if target in TW_US_JP_EXEMPT_DEST and not tw_entity_hit and (
                (0 < fob_twd < 300000) or controls.get("is_tw_icp_certified")
            ):
                risk = _max_risk(risk, "LOW")
                reason_ex = "離岸價格低於新台幣 30 萬元" if (0 < fob_twd < 300000) else "經貿易署認定之內部出口管控制度 (ICP) 出口人"
                _add_finding(
                    findings,
                    "LOW",
                    f"可能符合台灣 SHTC 免發輸出許可證條件（輸往 {target}）",
                    f"輸往美國或日本，且交易對象非屬台灣 SHTC 實體管理名單，並符合「{reason_ex}」，依規定得免發輸出許可證；仍應保存出口文件至少 5 年。",
                    "戰略性高科技貨品輸出入管理辦法 / Deloitte 簡報第 39 頁",
                )
            else:
                risk = _max_risk(risk, "HIGH")
                _add_finding(
                    findings,
                    "HIGH",
                    f"台灣 SHTC 輸出須事前向國貿署申請「戰略性高科技貨品輸出許可證」",
                    f"貨品 {eccn} 屬台灣戰略性高科技貨品管制範疇（不限是否為台灣原產）。輸出前須確認 CCC Code、ECCN、申報最終用途與最終使用人，並保存文件 5 年；若無法判斷是否屬 SHTC，可向經濟部 SHTC 鑑定及稽查小組申請鑑定諮詢。",
                    "貿易法第 13 條 / 戰略性高科技貨品輸出入管理辦法 / Deloitte 簡報第 33, 37, 39 頁",
                )
                actions.append("向經濟部國際貿易署申請 SHTC 輸出許可證（如不確定分類，先申請戰略性高科技貨品鑑定諮詢）。")
        else:
            _add_finding(
                findings,
                "LOW",
                "台灣非戰略性高科技貨品出口原則自由，仍須符合產地與商標標示義務",
                "依貿易法第 11 及 17 條，應確認未落入限制輸出貨品表、正確標示產地及來源識別碼，不得以虛偽不實資料申請貿易文件。",
                "貿易法第 11, 17 條 / Deloitte 簡報第 35, 40 頁",
            )

        if "transshipment" in activities or "proxy_payment" in activities:
            risk = _max_risk(risk, "CRITICAL")
            _add_finding(
                findings,
                "CRITICAL",
                "台灣過境／轉運／代墊款項規避審查高風險（Deloitte 台灣案例 #1）",
                "若涉代下單、代墊款項規避原廠金流審查、或以不實用途／最終使用人申請台灣 SHTC 輸出許可證，除觸犯《貿易法》第 27 條刑責與廢止出進口廠商登記外，亦可能涉及《刑法》背信及偽造文書罪（上櫃公司遭罰違約金且多名人員遭起訴）。",
                "貿易法第 13, 17, 27 條 / Deloitte 簡報第 36, 46 頁",
            )

    # Taiwan Import & Cross-Strait Regulations
    if tw_import_context:
        if is_shtc:
            _add_finding(
                findings,
                "MEDIUM",
                "台灣輸入 SHTC 原則無需輸入許可證，惟若曾核發國際進口證明書 (IC) 則受流向管制",
                "若出口國政府要求我國核發《戰略性高科技貨品國際進口證明書 (IC)》，進口後非經國貿署許可不得變更進口人、變更最終用途或轉往第三國家地區。",
                "貿易法第 13 條 / Deloitte 簡報第 33, 39 頁",
            )
        if origin == "CN":
            if tw_import_code == "MW0":
                risk = _max_risk(risk, "CRITICAL")
                _add_finding(
                    findings,
                    "CRITICAL",
                    "違反《臺灣地區與大陸地區貿易許可辦法》：輸入規定 MW0（不准輸入項目）",
                    "大陸地區物品原則上不得輸入台灣，除非符合 13 款例外（如自用研發樣品、保稅工廠／科學園區供加工外銷之原物料零組件、專案核准等）並事前向國貿署取得許可。違規輸入將觸犯《懲治走私條例》（7 年以下徒刑、併科 300 萬元罰金）、《海關緝私條例》（貨價 3 倍以下罰鍰）及停止／廢止廠商登記。",
                    "臺灣地區與大陸地區貿易許可辦法 / Deloitte 簡報第 43-44 頁",
                )
                actions.append("立即確認是否符合 13 項例外（例如保稅區加工外銷或自用研發樣品）並先向國貿署取得許可，否則禁止自大陸進口。")
            elif tw_import_code == "MP1":
                risk = _max_risk(risk, "HIGH")
                _add_finding(
                    findings,
                    "HIGH",
                    "大陸物品有條件准許輸入 (MP1)",
                    f"CCC Code ({ccc_code or '未填寫'}) 標示 MP1，應先至國貿署「貨品分類及輸出入規定查詢系統」核對具體條件並向國貿署申請輸入許可。",
                    "臺灣地區與大陸地區貿易許可辦法 / Deloitte 簡報第 44-45 頁",
                )
                actions.append("查詢國貿署貨品分類及輸出入規定查詢系統，備齊 MP1 規定文件申請許可。")
            else:
                risk = _max_risk(risk, "MEDIUM")
                _add_finding(
                    findings,
                    "MEDIUM",
                    "大陸原產貨品輸入台灣：務必先行查核 CCC Code 是否為 MW0 / MP1",
                    "凡大陸地區生產或含大陸原產地認定之電子零組件輸入台灣，報關前應先確認 11 碼 CCC Code 之輸入規定欄代號。",
                    "Deloitte 簡報第 43-45 頁",
                )
                actions.append("確認台灣 11 碼 CCC Code 並於國貿署系統查核輸入規定（是否為 MW0 或 MP1）。")

    # BSMI Commodity Inspection Act
    if item.get("is_bsmi_it_product") and (tw_import_context or tw_export_context):
        risk = _max_risk(risk, "MEDIUM")
        _add_finding(
            findings,
            "MEDIUM",
            "應施商品檢驗提醒（《商品檢驗法》/ BSMI）",
            "電子資訊成品（如電源供應器、顯示器、UPS、無線充電器、鋰電池、記憶卡、網通設備等）屬標準檢驗局公告應施檢驗項目，未完成逐批檢驗、監視查驗、驗證登錄 (RPC) 或符合性聲明 (DoC) 者，不得運出廠場或輸出入。",
            "商品檢驗法 / Deloitte 簡報第 41-42 頁",
        )
        actions.append("以 CCC Code 查詢經濟部標準檢驗局網站，確認適用之檢驗方式與 BSMI 商品檢驗標識。")

    # Taiwan Entity Hits
    for res in screen_res.get("results", []):
        for m in res.get("matches", []):
            if m["jurisdiction"] == "TW":
                risk = _max_risk(risk, "CRITICAL")
                _add_finding(findings, "CRITICAL", f"對象命中台灣 SHTC 管制名單 ({res['query_name']})", m["guidance"], "貿易法第 13 條")

    tariff_info = _evaluate_tw_customs_tariff(item, route)
    if tw_import_context or dest == "TW":
        _add_finding(
            findings,
            "LOW",
            f"台灣海關《關稅法》認定與稅率參考：{tariff_info['hs_prefix']}（{tariff_info['column1_display']}）",
            f"{tariff_info['tariff_column']}；營業稅 5%、推廣貿易服務費 0.04%（未逾 NT$100 免徵）。{tariff_info['customs_notes']}",
            "關稅法第 21, 29, 36 條之 1 / 海關進口稅則",
        )

    return {
        "risk": risk,
        "tw_involved": True,
        "is_shtc": is_shtc,
        "findings": findings,
    }


def _evaluate_tw_customs_tariff(item: dict[str, Any], route: dict[str, Any]) -> dict[str, Any]:
    """Match Taiwan Customs Tariff reference rate and compute cascading import tax estimate."""
    entries: list[dict[str, Any]] = []
    if TW_TARIFF_PATH.exists():
        try:
            entries = json.loads(TW_TARIFF_PATH.read_text(encoding="utf-8")).get("entries", [])
        except (OSError, json.JSONDecodeError):
            entries = []

    ccc_clean = str(item.get("ccc_code") or "").strip().replace(".", "").replace("-", "").replace(" ", "")
    eccn_up = str(item.get("eccn") or "").strip().upper()
    haystack = f"{item.get('name') or ''} {item.get('description') or ''} {item.get('part_number') or ''}".lower()

    matched: dict[str, Any] | None = None
    match_method = "預設參考（待確認 11 碼 CCC Code）"

    # 1. Match by CCC Code prefix
    if ccc_clean:
        for entry in entries:
            for pfx in str(entry.get("hs_prefix") or "").split("/"):
                pfx_clean = pfx.strip().replace(".", "")
                if pfx_clean and ccc_clean.startswith(pfx_clean):
                    matched = entry
                    match_method = f"依 CCC Code 前綴 `{pfx.strip()}` 比對"
                    break
            if matched:
                break

    # 2. Match by ECCN prefix
    if not matched and eccn_up:
        for entry in entries:
            for ep in entry.get("eccn_prefixes") or []:
                if eccn_up.startswith(ep.upper()):
                    matched = entry
                    match_method = f"依美國 ECCN `{eccn_up}` 對應推估"
                    break
            if matched:
                break

    # 3. Match by product keywords
    if not matched:
        for entry in entries:
            if any(kw.lower() in haystack for kw in (entry.get("keywords") or [])):
                matched = entry
                match_method = f"依品名關鍵字推估（{entry['hs_prefix']}）"
                break

    origin = norm_country(item.get("origin_country") or route.get("origin_country"))
    if origin in WTO_COLUMN1_COUNTRIES or not origin:
        tariff_column = f"第一欄稅率（適用 WTO 會員及互惠國，含 {origin or 'CN/US/JP/KR'}）"
    else:
        tariff_column = f"請確認 {origin} 是否適用第一欄互惠稅率或第三欄（非互惠國一般稅率）"

    hs_prefix = (matched or {}).get("hs_prefix", "8543 / 待核對 11 碼 CCC")
    title = (matched or {}).get("title", "一般電子／電機零組件或設備（未匹配特定稅則，須依實物規格核對 GC411）")
    duty_pct = float((matched or {}).get("column1_duty_pct", 0.0))
    column1_display = (matched or {}).get("column1_display", "0%–5%（依實際 11 碼 CCC Code 認定，暫以 0% 試算）")
    commodity_tax_note = (matched or {}).get("commodity_tax_note", "原則無貨物稅（應稅品項除外）")
    import_reg_hint = (matched or {}).get("import_reg_hint", "請至經濟部國貿署系統及關港貿單一窗口 GC411 確認輸入規定。")
    customs_notes = (matched or {}).get("customs_notes", "實際稅率應以財政部關務署 11 碼 CCC Code 為準。")

    raw_val = float(item.get("cif_value_twd") or item.get("fob_value_twd") or 0.0)
    dpv_twd = round(raw_val) if raw_val > 0 else 0
    estimated_duty_twd = round(dpv_twd * duty_pct / 100.0) if dpv_twd > 0 else 0
    estimated_vat_twd = round((dpv_twd + estimated_duty_twd) * 0.05) if dpv_twd > 0 else 0
    raw_tpf = round(dpv_twd * 0.0004) if dpv_twd > 0 else 0
    tpf_exempt = dpv_twd > 0 and raw_tpf < 100
    estimated_tpf_twd = 0 if tpf_exempt else raw_tpf
    estimated_total_tax_twd = estimated_duty_twd + estimated_vat_twd + estimated_tpf_twd

    return {
        "hs_prefix": hs_prefix,
        "category_title": title,
        "match_method": match_method,
        "origin_country": origin or "未填寫",
        "tariff_column": tariff_column,
        "column1_duty_pct": duty_pct,
        "column1_display": column1_display,
        "vat_pct": 5.0,
        "tpf_pct": 0.04,
        "commodity_tax_note": commodity_tax_note,
        "import_reg_hint": import_reg_hint,
        "customs_notes": customs_notes,
        "tax_estimate": {
            "has_value": dpv_twd > 0,
            "dpv_twd": dpv_twd,
            "dpv_basis_note": "以申報金額為完稅價格 (DPV) 試算基準；實務報關須為 CIF（離岸價 + 國際運費 + 保險費 + 關稅法第 29 條應加計權利金/協助費）。",
            "estimated_duty_twd": estimated_duty_twd,
            "estimated_vat_twd": estimated_vat_twd,
            "estimated_tpf_twd": estimated_tpf_twd,
            "tpf_exempt": tpf_exempt,
            "estimated_total_tax_twd": estimated_total_tax_twd,
            "de_minimis_note": "完稅價格在新台幣 2,000 元以下者原則免徵關稅與營業稅（同收件人半年度限 6 次）。",
        },
        "customs_law_points": [
            "《關稅法》第 29 條（完稅價格與權利金）：完稅價格以交易價格為基礎並採 CIF 計算；買方支付與進口貨物有關之專利/商標/技術權利金及免費提供模具設計協助費，均須加計計稅。",
            "《進口貨物原產地認定標準》：原則以完全生產或「實質轉型」（稅則前 6 碼變更或附加價值率 >= 35%）認定原產地；注意台灣海關「實質轉型」不等於美國 EAR 豁免。",
            "《關稅法》第 21 條及第 36 條之 1（預先審核）：海關有權查核估價與原產地；建議高價值或具爭議貨物於進口前向關務署申請「進口貨物稅則預先審核」與「估價預先審核」，並於關港貿單一窗口 GC411 查核 11 碼 CCC Code。",
        ],
    }


def _evaluate_china_compliance(
    item: dict[str, Any],
    route: dict[str, Any],
    parties: list[dict[str, Any]],
    screen_res: dict[str, Any],
    us_result: dict[str, Any],
    actions: list[str],
) -> dict[str, Any]:
    findings: list[dict[str, str]] = []
    risk = "LOW"

    eccn = str(item.get("eccn") or "UNKNOWN").strip().upper()
    cn_code = str(item.get("cn_dual_use_code") or "").strip().upper()
    origin = norm_country(item.get("origin_country") or route.get("origin_country"))
    export_from = norm_country(route.get("export_from_country") or origin)
    dest = norm_country(route.get("destination_country"))
    end_user_country = norm_country(route.get("end_user_country") or dest)
    transit_countries = [norm_country(c) for c in (route.get("transit_or_assembly_countries") or []) if c]
    has_cn_mat = bool(item.get("contains_cn_controlled_materials"))

    cn_export_nexus = origin == "CN" or export_from == "CN" or "CN" in transit_countries
    cn_dest_nexus = dest == "CN" or end_user_country == "CN" or any(norm_country(p.get("country")) == "CN" for p in parties)

    if not (cn_export_nexus or cn_dest_nexus or has_cn_mat):
        _add_finding(
            findings,
            "LOW",
            "未見中國大陸進出口法規之直接領域連結",
            "本案未自中國大陸出口、轉口、銷售或採用中國受管制關鍵兩用原料，惟若供應鏈上下游涉及中資企業或大陸生產廠，仍應保留原產地證明。",
            "中華人民共和國出口管制法",
        )
        return {"risk": "LOW", "cn_involved": False, "compliance_dilemma": False, "findings": findings}

    # 1. PRC Dual-Use Export Control (exporting from China or Chinese dual-use items)
    if cn_export_nexus or has_cn_mat:
        is_cn_dual_use = bool(cn_code) or has_cn_mat or any(eccn.startswith(p) for p in SHTC_CONTROLLED_PREFIXES)
        if is_cn_dual_use:
            risk = _max_risk(risk, "HIGH")
            _add_finding(
                findings,
                "HIGH",
                "觸及中國《兩用物項出口管制條例》(2024.12.1 施行) 與《出口管制清單》審查",
                "自中國大陸出口、再出口或經中國過境轉運兩用物項（涵蓋第 3 類電子、第 4 類計算機、第 5 類電信資安，以及鎵/鍺/銻/石墨/超硬材料/稀土與 2026.12.29 生效之部分腿式機器人等），須向中國商務部申請兩用物項出口許可證並提交最終用戶與最終用途證明 (EUS)。另須核對商務部與海關總署之階段性暫停／調整公告。",
                "《中華人民共和國出口管制法》/《兩用物項出口管制條例》(2024.12.1)",
            )
            actions.append("向中國供應商或中國商務部確認兩用物項編碼、最新階段性公告狀態及兩用物項出口許可證。")
        else:
            _add_finding(
                findings,
                "LOW",
                "一般電子貨品自中國大陸出口：確認未含受管制兩用原料且最終用途合規",
                "雖未申報為列管兩用物項，依《出口管制法》全面管制 (Catch-all) 條款，若明知或應知將用於危害中國國家安全或軍事用途，仍禁止出口。",
                "《出口管制法》第 12 條",
            )

    # 2. China Watchlists (Control List / Watch List / Unreliable Entity List)
    for res in screen_res.get("results", []):
        for m in res.get("matches", []):
            if m["jurisdiction"] == "CN":
                risk = _max_risk(risk, "CRITICAL")
                _add_finding(
                    findings,
                    "CRITICAL",
                    f"對象命中中國管制／不可靠實體清單 ({res['query_name']})",
                    m["guidance"],
                    "《不可靠實體清單規定》/《出口管制法》管控名單",
                )
                actions.append(f"停止透過中國境內實體向 {res['query_name']} 供貨或傳輸敏感技術數據。")

    # 3. US-China Compliance Dilemma (AFSL & Blocking Rules)
    us_high_or_crit = us_result.get("risk") in ("HIGH", "CRITICAL")
    if (cn_export_nexus or cn_dest_nexus) and us_high_or_crit:
        risk = _max_risk(risk, "HIGH")
        _add_finding(
            findings,
            "HIGH",
            "中美法規衝突預警 (Compliance Dilemma)：《反外國制裁法》與阻斷辦法風險",
            "本案同時存在美國出口管制／制裁限制與中國大陸業務或供應鏈連結。依中國《反外國制裁法》及《阻斷外國法律與措施不當域外適用辦法》，跨國企業若在中國境內單純為配合美國制裁而中止履約或排除中國供應鏈，可能引發中國境內違約求償、行政反制、資產凍結或人員出境限制風險；反之不配合美方則違反 EAR。建議採取實體與系統防火牆隔離，並由具備中美雙邊經驗之專業律師審閱合約不可抗力條款。",
            "中華人民共和國《反外國制裁法》/ 2025-2026 供應鏈安全反制規範",
        )
        actions.append("針對中美法規衝突評估交易架構隔離（Legal Firewall），切勿於外部通訊中直接將拒絕履約歸因於外國制裁法令，請專業律師審核合約條款。")
        dilemma = True
    else:
        dilemma = False

    return {
        "risk": risk,
        "cn_involved": True,
        "compliance_dilemma": dilemma,
        "findings": findings,
    }


def evaluate_compliance(
    payload: dict[str, Any],
    lists_dir: Path | None = None,
) -> dict[str, Any]:
    """Run full tri-jurisdiction compliance assessment and return structured verdict."""
    lists_dir = lists_dir or screening.LISTS_DIR
    item = payload.get("item") or {}
    route = payload.get("route") or {}
    parties = payload.get("parties") or []
    controls = payload.get("compliance_controls") or {}

    red_flags: list[dict[str, str]] = []
    actions: list[str] = []

    # 1. Screen all parties & logistics providers
    screen_queries = [
        {
            "name": p.get("name", ""),
            "role": p.get("role", "other"),
            "country": norm_country(p.get("country")),
        }
        for p in parties
        if p.get("name")
    ]
    screen_res = screening.screen_entities(screen_queries, lists_dir=lists_dir)

    # 2. Business model concealment / transshipment red flags (Deloitte Cases #2, #3, TW #1)
    activities = {str(a).strip().lower() for a in (route.get("activities") or [])}
    if controls.get("order_merged_or_alias_used"):
        _add_red_flag(
            red_flags,
            "RF-CASE2",
            "CRITICAL",
            "隱匿最終用戶紅旗：使用別名／拼音／縮寫或合併訂單（Deloitte 案例 #2）",
            "以其他公司名稱替代、拼音縮寫變形或將受限制客戶訂單與合法訂單合併，屬 BIS 嚴懲之故意規避行為。",
            "立即停止出貨、凍結相關訂單並啟動內部合規調查與自主揭露 (VSD) 評估。",
        )
    if controls.get("false_docs_or_label_swap"):
        _add_red_flag(
            red_flags,
            "RF-CASE3",
            "CRITICAL",
            "違規轉運與偽造文件紅旗：更換標籤／虛報用途（Deloitte 案例 #3 / 台灣案例 #1）",
            "轉移機器標籤、重新包裝經第三地轉運或對稽核單位提供不實終端用途／假機房外觀，將面臨美國 DOJ 刑事起訴及台灣刑法背信、偽造文書追訴。",
            "立即中止交易、完整保存相關郵件與報關單據，並諮詢律師評估是否向 BIS / 國貿署採取自主揭露 (VSD)。",
        )
    if "proxy_payment" in activities:
        _add_red_flag(
            red_flags,
            "RF-TW1",
            "CRITICAL",
            "三角代墊款項／代下單規避原廠審查風險（Deloitte 台灣案例 #1）",
            "委由第三公司代向原廠下單或代墊採購款項以規避原廠 KYC 與金流審查，屬高度違規警示。",
            "禁止未揭露之第三方代墊款項與代採購架構，必須穿透審查真實最終買受人與資金來源。",
        )

    # 3. Evaluate all 3 jurisdictions + Taiwan Customs Act tariff reference
    us_res = _evaluate_us_compliance(item, route, parties, controls, screen_res, red_flags, actions)
    tw_res = _evaluate_taiwan_compliance(item, route, parties, controls, screen_res, actions)
    cn_res = _evaluate_china_compliance(item, route, parties, screen_res, us_res, actions)
    tw_customs_tariff = _evaluate_tw_customs_tariff(item, route)

    # 4. Compute overall risk and decision
    overall_risk = _max_risk(us_res["risk"], _max_risk(tw_res["risk"], cn_res["risk"]))
    for rf in red_flags:
        overall_risk = _max_risk(overall_risk, rf["severity"])

    if overall_risk == "CRITICAL":
        decision = "STOP / 禁止或立即暫停交易（不得出貨）"
    elif overall_risk == "HIGH":
        decision = "HOLD / 須先取得出口許可證或完成深化盡職調查"
    elif overall_risk == "MEDIUM":
        decision = "CONDITIONAL / 須確認分類代碼、商檢或特定許可例外條件"
    else:
        decision = "PASS (NLR) / 低風險放行（仍須留存內控紀錄至少 5 年）"

    # Standard 5-year compliance baseline reminders (Deloitte Slides 50-51)
    actions.extend(
        [
            "使用 Google / Baidu / Yandex 搜尋交易相對方與實際控制人，並以 Google 街景核實收貨地址、以 Wayback Machine 檢視官網異動。",
            "向交易對象取得完整簽署之最終用途與最終使用者聲明書 (EUS) 及上層股權結構聲明。",
            "將本審查報告、報關文件、往來郵件與盡職調查截圖完整歸檔保存至少 5 年（依台灣 SHTC 及美國 EAR 規定）。",
        ]
    )
    # Deduplicate actions preserving order
    dedup_actions = list(dict.fromkeys(actions))

    now = dt.datetime.now(dt.timezone.utc).astimezone()
    retention_until = (now.date().replace(year=now.date().year + 5)).isoformat()

    return {
        "evaluated_at": now.isoformat(timespec="seconds"),
        "retention_until": retention_until,
        "case_title": payload.get("case_title") or item.get("name") or "未命名合規審查案件",
        "review_type": payload.get("review_type") or "full_transaction",
        "overall_risk": overall_risk,
        "decision": decision,
        "red_flags": red_flags,
        "jurisdictions": {
            "US": us_res,
            "TW": tw_res,
            "CN": cn_res,
        },
        "tw_customs_tariff": tw_customs_tariff,
        "screening": screen_res,
        "action_checklist": dedup_actions,
        "deadlines_alert": [
            "2026-12-31：美國 BIS 半導體產業白名單（Approved OSAT / Approved IC Designers）現行公告申請期限。",
            "2027-01-11：美國 BIS 50% 關聯公司規則 (Affiliate Rule) 及第 29 條紅旗規則預計於暫停期屆滿後重新生效。",
            "2026-12-29：中國商務部與海關總署公告部分腿式機器人相關物項納入兩用物項出口管制正式生效。",
        ],
        "disclaimer": "免責聲明：本系統與報告依據公開進出口管制法規與實務教育訓練架構產出，僅供企業內部合規初篩與內控紀錄參考，不構成正式法律意見。重大交易、疑似違規自主揭露 (VSD) 或司法爭議請務必諮詢專業進出口管制律師。",
    }


def _self_test() -> dict[str, Any]:
    sample_payload = {
        "case_title": "自我檢測樣本：3A090 AI 晶片經台灣組裝輸往大陸關聯公司",
        "review_type": "full_transaction",
        "item": {
            "name": "高階 AI 加速卡模組",
            "part_number": "AI-GPU-9000",
            "item_type": "commodity",
            "eccn": "3A090",
            "origin_country": "US",
            "us_controlled_content_pct": 85,
            "uses_us_tech_or_software": True,
            "incorporates_us_direct_product": True,
            "is_advanced_computing_or_sme": True,
        },
        "route": {
            "origin_country": "US",
            "export_from_country": "TW",
            "transit_or_assembly_countries": ["TW"],
            "destination_country": "CN",
            "end_user_country": "CN",
            "activities": ["re_export"],
        },
        "parties": [
            {
                "name": "Example Unlisted AI JV Co., Ltd.",
                "role": "end_user",
                "country": "CN",
                "ownership_by_listed_pct": 50,
            }
        ],
    }
    return evaluate_compliance(sample_payload)


def _main() -> int:
    parser = argparse.ArgumentParser(description="台／中／美進出口管制規則引擎")
    parser.add_argument("--input", help="輸入交易/貨品 JSON 檔案路徑")
    parser.add_argument("--self-test", action="store_true", help="執行內建自我檢測範例")
    args = parser.parse_args()

    if args.self_test:
        res = _self_test()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.input:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        res = evaluate_compliance(payload)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(_main())

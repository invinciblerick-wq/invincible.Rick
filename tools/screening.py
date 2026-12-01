#!/usr/bin/env python3
"""Entity, counterparty, and logistics screening across US CSL, Taiwan SHTC, and China lists.

Uses Python 3.10 standard library only.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import difflib
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
LISTS_DIR = BASE_DIR / "data" / "lists"
US_CSL_CSV_PATH = LISTS_DIR / "us_csl.csv"
SYNC_META_PATH = LISTS_DIR / "sync_meta.json"
TW_SHTC_PATH = LISTS_DIR / "tw_shtc_entities.json"
CN_RESTRICTED_PATH = LISTS_DIR / "cn_restricted_entities.json"

US_CSL_CSV_URL = "https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.csv"

_CORP_SUFFIX_RE = re.compile(
    r"\b(co\.?,?\s*ltd\.?|inc\.?|incorporated|corp\.?|corporation|llc|l\.l\.c\.?|plc|gmbh|limited|ltd\.?|pte\.?\s*ltd\.?|s\.a\.|b\.v\.|k\.k\.)\b",
    re.IGNORECASE,
)
_ZH_SUFFIX_RE = re.compile(r"(股份有限公司|有限公司|責任公司|集團有限公司|集團|公司)")
_PUNCT_RE = re.compile(r"[^\w\u4e00-\u9fff]+", re.UNICODE)


def normalize_name(text: str) -> str:
    """Normalize company or personal name for fuzzy matching."""
    if not text:
        return ""
    cleaned = text.strip().lower()
    cleaned = _CORP_SUFFIX_RE.sub(" ", cleaned)
    cleaned = _ZH_SUFFIX_RE.sub(" ", cleaned)
    cleaned = _PUNCT_RE.sub(" ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _split_alt_names(raw: Any) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    parts = re.split(r"[;|\n]+", str(raw))
    return [p.strip() for p in parts if p.strip()]


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_sync_status(lists_dir: Path | None = None) -> dict[str, Any]:
    """Return current status of local watchlist files."""
    lists_dir = lists_dir or LISTS_DIR
    us_csl_path = lists_dir / "us_csl.csv"
    meta_path = lists_dir / "sync_meta.json"
    tw_path = lists_dir / "tw_shtc_entities.json"
    cn_path = lists_dir / "cn_restricted_entities.json"

    meta = _load_json(meta_path)
    tw_data = _load_json(tw_path)
    cn_data = _load_json(cn_path)

    custom_counts: dict[str, int] = {}
    if lists_dir.exists():
        for custom_file in sorted(lists_dir.glob("custom_*.json")):
            cdata = _load_json(custom_file)
            custom_counts[custom_file.name] = len(cdata.get("entities", []))

    us_count = meta.get("us_csl_count", 0)
    if us_csl_path.exists() and not us_count:
        with us_csl_path.open("r", encoding="utf-8", errors="replace") as f:
            us_count = max(0, sum(1 for _ in f) - 1)

    return {
        "us_csl_synced": us_csl_path.exists(),
        "us_csl_last_sync": meta.get("us_csl_last_sync"),
        "us_csl_count": us_count,
        "tw_shtc_count": len(tw_data.get("entities", [])),
        "cn_restricted_count": len(cn_data.get("entities", [])),
        "custom_lists": custom_counts,
    }


def sync_us_csl(dest_path: Path | None = None, timeout: int = 45) -> dict[str, Any]:
    """Download the official U.S. Consolidated Screening List CSV."""
    dest_path = dest_path or US_CSL_CSV_PATH
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        US_CSL_CSV_URL,
        headers={"User-Agent": "EAR-CCL-Compliance-Agent/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = resp.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {
            "ok": False,
            "error": f"無法連線下載美國官方 CSL 清單 ({exc})。若處於離線環境，請手動自 {US_CSL_CSV_URL} 下載並存為 {dest_path}。",
        }

    tmp_path = dest_path.with_suffix(".csv.tmp")
    tmp_path.write_bytes(content)
    with tmp_path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        if "name" not in [fn.lower() for fn in fieldnames]:
            tmp_path.unlink(missing_ok=True)
            return {
                "ok": False,
                "error": "下載的檔案格式非預期 CSL CSV（缺少 name 欄位），已取消覆蓋。",
            }
        row_count = sum(1 for _ in reader)
    tmp_path.replace(dest_path)

    meta_path = dest_path.parent / "sync_meta.json"
    meta = _load_json(meta_path)
    now_iso = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    meta["us_csl_last_sync"] = now_iso
    meta["us_csl_count"] = row_count
    meta["us_csl_url"] = US_CSL_CSV_URL
    _save_json(meta_path, meta)

    return {
        "ok": True,
        "path": str(dest_path),
        "row_count": row_count,
        "synced_at": now_iso,
    }


def import_custom_list(
    file_path: str | Path,
    jurisdiction: str,
    lists_dir: Path | None = None,
) -> dict[str, Any]:
    """Import a user-supplied CSV or JSON watchlist into data/lists/custom_<jurisdiction>.json."""
    lists_dir = lists_dir or LISTS_DIR
    src = Path(file_path)
    if not src.exists():
        return {"ok": False, "error": f"找不到檔案: {src}"}

    jur = jurisdiction.strip().upper()
    if jur not in {"US", "TW", "CN", "OTHER"}:
        jur = "OTHER"

    records: list[dict[str, Any]] = []
    suffix = src.suffix.lower()
    if suffix == ".json":
        raw = _load_json(src)
        items = raw.get("entities", raw) if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            return {"ok": False, "error": "JSON 結構須為陣列或包含 entities 陣列。"}
        for idx, item in enumerate(items, 1):
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or item.get("名稱") or item.get("entity_name") or "").strip()
            if not name:
                continue
            records.append(
                {
                    "id": str(item.get("id") or f"CUSTOM-{jur}-{idx:04d}"),
                    "name": name,
                    "alt_names": _split_alt_names(item.get("alt_names") or item.get("別名")),
                    "country": str(item.get("country") or item.get("國家") or "").strip(),
                    "list_type": str(item.get("list_type") or item.get("名單類別") or f"{jur} Custom Watchlist").strip(),
                    "programs": item.get("programs") if isinstance(item.get("programs"), list) else [],
                    "remarks": str(item.get("remarks") or item.get("備註") or "").strip(),
                    "source": f"Custom Import ({src.name})",
                }
            )
    elif suffix in {".csv", ".tsv"}:
        delimiter = "\t" if suffix == ".tsv" else ","
        with src.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.DictReader(f, delimiter=delimiter)
            for idx, row in enumerate(reader, 1):
                norm_row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
                name = (
                    norm_row.get("name")
                    or norm_row.get("entity_name")
                    or norm_row.get("名稱")
                    or norm_row.get("公司名稱")
                    or ""
                )
                if not name:
                    continue
                records.append(
                    {
                        "id": norm_row.get("id") or f"CUSTOM-{jur}-{idx:04d}",
                        "name": name,
                        "alt_names": _split_alt_names(norm_row.get("alt_names") or norm_row.get("別名")),
                        "country": norm_row.get("country") or norm_row.get("國家") or "",
                        "list_type": norm_row.get("list_type") or norm_row.get("名單類別") or f"{jur} Custom Watchlist",
                        "programs": _split_alt_names(norm_row.get("programs")),
                        "remarks": norm_row.get("remarks") or norm_row.get("備註") or "",
                        "source": f"Custom Import ({src.name})",
                    }
                )
    else:
        return {"ok": False, "error": "僅支援 .csv、.tsv 或 .json 檔案匯入。"}

    dest = lists_dir / f"custom_{jur.lower()}.json"
    _save_json(
        dest,
        {
            "metadata": {
                "jurisdiction": jur,
                "imported_from": src.name,
                "imported_at": dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds"),
            },
            "entities": records,
        },
    )
    return {"ok": True, "path": str(dest), "imported_count": len(records), "jurisdiction": jur}


def _load_all_entries(lists_dir: Path | None = None) -> list[dict[str, Any]]:
    lists_dir = lists_dir or LISTS_DIR
    entries: list[dict[str, Any]] = []

    us_csl_path = lists_dir / "us_csl.csv"
    if us_csl_path.exists():
        with us_csl_path.open("r", encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = (row.get("name") or "").strip()
                if not name:
                    continue
                alt_names = _split_alt_names(row.get("alt_names"))
                source = (row.get("source") or "US CSL").strip()
                programs = _split_alt_names(row.get("programs"))
                entries.append(
                    {
                        "jurisdiction": "US",
                        "id": (row.get("id") or "").strip(),
                        "name": name,
                        "alt_names": alt_names,
                        "country": (row.get("country") or row.get("addresses") or "").strip(),
                        "list_type": source,
                        "programs": programs,
                        "remarks": (row.get("remarks") or row.get("title") or "").strip(),
                        "source": source,
                        "federal_register_notice": (row.get("federal_register_notice") or "").strip(),
                        "start_date": (row.get("start_date") or "").strip(),
                    }
                )

    for json_path, default_jur in [
        (lists_dir / "tw_shtc_entities.json", "TW"),
        (lists_dir / "cn_restricted_entities.json", "CN"),
    ]:
        data = _load_json(json_path)
        jur = data.get("metadata", {}).get("jurisdiction", default_jur)
        for item in data.get("entities", []):
            entries.append(
                {
                    "jurisdiction": jur,
                    "id": item.get("id", ""),
                    "name": item.get("name", ""),
                    "alt_names": _split_alt_names(item.get("alt_names")),
                    "country": item.get("country", ""),
                    "list_type": item.get("list_type", ""),
                    "programs": item.get("programs", []),
                    "remarks": item.get("remarks", ""),
                    "source": item.get("source", json_path.name),
                }
            )

    if lists_dir.exists():
        for custom_file in sorted(lists_dir.glob("custom_*.json")):
            data = _load_json(custom_file)
            jur = data.get("metadata", {}).get("jurisdiction", "OTHER")
            for item in data.get("entities", []):
                entries.append(
                    {
                        "jurisdiction": jur,
                        "id": item.get("id", ""),
                        "name": item.get("name", ""),
                        "alt_names": _split_alt_names(item.get("alt_names")),
                        "country": item.get("country", ""),
                        "list_type": item.get("list_type", "Custom Watchlist"),
                        "programs": item.get("programs", []),
                        "remarks": item.get("remarks", ""),
                        "source": item.get("source", custom_file.name),
                    }
                )

    return entries


def _compute_match_score(query_raw: str, query_norm: str, candidate_raw: str) -> float:
    if not query_raw or not candidate_raw:
        return 0.0
    if query_raw.strip().lower() == candidate_raw.strip().lower():
        return 1.0
    cand_norm = normalize_name(candidate_raw)
    if not cand_norm or not query_norm:
        return 0.0
    if query_norm == cand_norm:
        return 0.99

    # Token containment (useful when query is "Huawei" and entry is "Huawei Technologies Co., Ltd.")
    q_tokens = set(query_norm.split())
    c_tokens = set(cand_norm.split())
    if len(query_norm) >= 4 and (
        (q_tokens and q_tokens.issubset(c_tokens) and len(q_tokens) >= 1 and len(query_norm) >= 5)
        or (len(cand_norm) >= 5 and cand_norm in query_norm)
        or (len(query_norm) >= 5 and query_norm in cand_norm)
    ):
        overlap = len(q_tokens & c_tokens) / max(len(q_tokens), len(c_tokens))
        return round(max(0.88, 0.85 + 0.12 * overlap), 4)

    ratio = difflib.SequenceMatcher(None, query_norm, cand_norm).ratio()
    return round(ratio, 4)


def _classify_list_severity(entry: dict[str, Any], role: str) -> tuple[str, str]:
    lt = (entry.get("list_type") or "").lower()
    jur = entry.get("jurisdiction", "")

    if role == "logistics" and any(k in lt for k in ("entity", "denied", "sdn", "不可靠", "管控", "shtc")):
        return (
            "CRITICAL",
            "物流業者命中管制名單！依 Deloitte 實務規範（簡報第 14 頁），即使交易相對人未列管，使用受管制物流／報關／轉運業者仍將產生嚴重出口管制違規風險，應立即更換物流商。",
        )
    if "denied persons" in lt:
        return ("CRITICAL", "命中美國 BIS 拒絕人員名單 (DPL)：禁止直接或間接參與任何 EAR 受管制貨品交易。")
    if "entity list" in lt or "military end user" in lt or "meu" in lt:
        return ("CRITICAL", "命中美國 BIS 實體清單或軍事最終使用者清單：原則禁止出口／再出口／轉運受 EAR 管轄貨品，除非取得 BIS 許可。")
    if "unverified list" in lt:
        return ("HIGH", "命中美國 BIS 未經核實名單 (UVL)：交易前必須取得該對象簽署之 UVL Statement，且不適用部分許可例外。")
    if "sdn" in lt or "ofac" in lt or "debarred" in lt:
        return ("CRITICAL", "命中美國 OFAC 制裁或 ITAR 除名清單：涉及全面制裁或國防禁令，應立即凍結交易並諮詢法務。")
    if jur == "TW":
        return ("CRITICAL", "命中台灣 SHTC 實體管理或高風險管制名單：須向經濟部國貿署申請許可，且不適用美日免證優惠。")
    if jur == "CN":
        return ("CRITICAL", "命中中國出口管制管控名單或不可靠實體清單：涉及禁止兩用物項出口、禁止在中國境內進出口或數據傳輸。")
    return ("HIGH", "命中自訂或關注觀察名單，應暫停交易並進行深度 KYC 審查。")


def screen_entities(
    queries: list[dict[str, Any]],
    threshold: float = 0.78,
    lists_dir: Path | None = None,
) -> dict[str, Any]:
    """Screen a list of party dicts [{name, role, country?}] against local watchlists."""
    lists_dir = lists_dir or LISTS_DIR
    status = get_sync_status(lists_dir=lists_dir)
    entries = _load_all_entries(lists_dir=lists_dir)

    warnings: list[str] = []
    if not status["us_csl_synced"]:
        warnings.append(
            "注意：美國官方整合篩選清單 (US CSL) 本機快取尚未下載同步。目前僅比對台灣/中國內建參考庫與自訂名單；請執行 `python3 tools/screening.py --sync-us-csl` 或於 Web UI 點擊同步以啟用完整 BIS/OFAC/State 官方名單比對。"
        )

    results: list[dict[str, Any]] = []
    any_critical = False
    any_high = False

    for q in queries:
        name = str(q.get("name") or "").strip()
        role = str(q.get("role") or "other").strip().lower()
        country = str(q.get("country") or "").strip().upper()
        if not name:
            continue

        q_norm = normalize_name(name)
        matches: list[dict[str, Any]] = []

        for entry in entries:
            candidates = [entry["name"]] + entry.get("alt_names", [])
            best_score = 0.0
            matched_alias = entry["name"]
            for cand in candidates:
                score = _compute_match_score(name, q_norm, cand)
                if score > best_score:
                    best_score = score
                    matched_alias = cand

            if best_score >= threshold:
                severity, guidance = _classify_list_severity(entry, role)
                if severity == "CRITICAL":
                    any_critical = True
                elif severity == "HIGH":
                    any_high = True
                matches.append(
                    {
                        "score": best_score,
                        "matched_on": matched_alias,
                        "jurisdiction": entry["jurisdiction"],
                        "list_type": entry["list_type"],
                        "entry_name": entry["name"],
                        "alt_names": entry.get("alt_names", [])[:8],
                        "country": entry.get("country", ""),
                        "programs": entry.get("programs", []),
                        "remarks": entry.get("remarks", ""),
                        "source": entry.get("source", ""),
                        "severity": severity,
                        "guidance": guidance,
                    }
                )

        matches.sort(key=lambda m: m["score"], reverse=True)
        top_matches = matches[:10]

        results.append(
            {
                "query_name": name,
                "role": role,
                "country": country,
                "hit_count": len(matches),
                "is_hit": len(matches) > 0,
                "highest_severity": (
                    "CRITICAL"
                    if any(m["severity"] == "CRITICAL" for m in top_matches)
                    else ("HIGH" if top_matches else "CLEAR_LOCAL")
                ),
                "matches": top_matches,
            }
        )

    return {
        "screened_at": dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds"),
        "sync_status": status,
        "warnings": warnings,
        "summary": {
            "total_screened": len(results),
            "total_hits": sum(1 for r in results if r["is_hit"]),
            "overall_screening_risk": "CRITICAL" if any_critical else ("HIGH" if any_high else "LOW"),
        },
        "results": results,
    }


def _main() -> int:
    parser = argparse.ArgumentParser(description="台／中／美進出口管制名單篩選工具")
    parser.add_argument("--sync-us-csl", action="store_true", help="下載並同步美國官方 Consolidated Screening List (CSV)")
    parser.add_argument("--import-file", help="匯入自訂 CSV/JSON 名單檔案")
    parser.add_argument("--jurisdiction", default="TW", choices=["US", "TW", "CN", "OTHER"], help="匯入名單所屬法域")
    parser.add_argument("--query", action="append", help="欲篩選的企業、個人或物流商名稱（可重複指定）")
    parser.add_argument("--role", default="buyer", help="對象角色 (buyer/end_user/consignee/logistics/shareholder/supplier)")
    parser.add_argument("--country", default="", help="對象所在國家代碼")
    parser.add_argument("--file", help="包含多筆對象 JSON 陣列之檔案路徑")
    parser.add_argument("--threshold", type=float, default=0.78, help="模糊比對門檻 (0.0-1.0)")
    parser.add_argument("--status", action="store_true", help="顯示目前名單同步狀態")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式輸出")
    args = parser.parse_args()

    if args.sync_us_csl:
        res = sync_us_csl()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.import_file:
        res = import_custom_list(args.import_file, args.jurisdiction)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("ok") else 1

    if args.status and not args.query and not args.file:
        print(json.dumps(get_sync_status(), ensure_ascii=False, indent=2))
        return 0

    queries: list[dict[str, Any]] = []
    if args.file:
        raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
        if isinstance(raw, list):
            queries.extend(raw)
        elif isinstance(raw, dict) and isinstance(raw.get("parties"), list):
            queries.extend(raw["parties"])
    if args.query:
        for q in args.query:
            queries.append({"name": q, "role": args.role, "country": args.country})

    if not queries:
        parser.print_help()
        return 1

    out = screen_entities(queries, threshold=args.threshold)
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"=== 名單比對結果 ({out['screened_at']}) ===")
        for w in out["warnings"]:
            print(f"[警告] {w}")
        for r in out["results"]:
            print(f"\n對象: {r['query_name']} (角色: {r['role']}) -> {r['highest_severity']} (命中 {r['hit_count']} 筆)")
            for m in r["matches"]:
                print(f"  - [{m['jurisdiction']} / {m['list_type']}] {m['entry_name']} (相似度 {m['score']}) -> {m['guidance']}")
    return 0


if __name__ == "__main__":
    sys.exit(_main())

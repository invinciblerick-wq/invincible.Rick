#!/usr/bin/env python3
"""Zero-dependency standalone local Web UI server for Tri-Jurisdiction Export Control Compliance.

Uses Python 3.10 standard library only.
"""

from __future__ import annotations

import argparse
import base64
import hmac
import json
import mimetypes
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from tools import report_generator, rule_engine, screening

STATIC_DIR = Path(__file__).resolve().parent / "static"
SKILLS_DIR = BASE_DIR / ".agents" / "skills"
KB_CATALOG_PATH = BASE_DIR / "data" / "lists" / "key_eccn_catalog.json"


def _call_gemini_ai(
    payload: dict[str, Any],
    evaluation: dict[str, Any],
    api_key: str,
    model: str = "gemini-2.5-flash",
) -> dict[str, Any]:
    if not api_key:
        return {
            "ok": False,
            "error": "尚未設定 Gemini API Key。您仍可使用完整的本機規則引擎與官方名單篩選功能；若需 AI 深度敘事分析，請於右上角設定 API Key 或環境變數 GEMINI_API_KEY。",
        }

    prompt = (
        "你是專精美國 EAR/OFAC/UFLPA/CFIUS、台灣貿易法/SHTC/商品檢驗法/兩岸貿易許可辦法、"
        "以及中國出口管制法/兩用物項出口管制條例/不可靠實體清單/反外國制裁法的資深電子零件進出口合規顧問。\n"
        "請針對以下交易或商務模式審查輸入與規則引擎初篩結果，以繁體中文提供深入實務分析：\n"
        "1. 潛在技術分類與結構盲點（例如：未寫出的 ECCN 衍生零件、De Minimis/FDPR 估算風險、視為出口雲端風險）\n"
        "2. 商務模式與合約架構改善建議（合法合規前提下，如許可證申請路徑、Legal Firewall、EUS 條款、CFIUS/UFLPA 防護）\n"
        "3. 若存在中美雙邊法規衝突，提供實務溝通與隔離策略（嚴禁提供任何規避管制之建議）。\n\n"
        f"【交易輸入 JSON】\n{json.dumps(payload, ensure_ascii=False, indent=2)}\n\n"
        f"【規則引擎初篩結果】\n{json.dumps(evaluation, ensure_ascii=False, indent=2)}\n"
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048},
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            resp_data = json.loads(resp.read().decode("utf-8"))
        candidates = resp_data.get("candidates") or []
        parts = (((candidates[0] or {}).get("content") or {}).get("parts")) or []
        text = "\n".join(p.get("text", "") for p in parts).strip()
        if not text:
            return {"ok": False, "error": "Gemini API 回傳內容為空，請稍後再試。"}
        return {"ok": True, "analysis": text, "model": model}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        return {"ok": False, "error": f"Gemini API 呼叫失敗 (HTTP {exc.code}): {err_body[:300]}"}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": f"Gemini API 連線或解析失敗: {exc}"}


def _load_knowledge_base() -> dict[str, Any]:
    articles = []
    article_specs = [
        ("us-ear-rules", "美國 EAR 決策樹與處罰規則", SKILLS_DIR / "us-ear-compliance" / "references" / "ear_decision_tree_and_rules.md"),
        ("us-cases", "美國 BIS / DOJ 重大違規執法案例", SKILLS_DIR / "us-ear-compliance" / "references" / "enforcement_cases.md"),
        ("tw-regs", "台灣貿易法 / SHTC / 商檢 / 兩岸貿易手冊", SKILLS_DIR / "taiwan-trade-compliance" / "references" / "taiwan_regulations.md"),
        ("cn-regs", "中國出口管制法 / 兩用物項 / 反外國制裁法", SKILLS_DIR / "china-export-control" / "references" / "china_regulations.md"),
        ("kyc-guide", "交易相對方與物流商盡職調查 (KYC) 手冊", SKILLS_DIR / "party-kyc-screening" / "SKILL.md"),
    ]
    for aid, title, path in article_specs:
        if path.exists():
            articles.append({"id": aid, "title": title, "content": path.read_text(encoding="utf-8")})

    eccn_catalog = {}
    if KB_CATALOG_PATH.exists():
        eccn_catalog = json.loads(KB_CATALOG_PATH.read_text(encoding="utf-8"))

    deadlines = [
        {"date": "2026-12-29", "jurisdiction": "CN", "title": "中國部分腿式機器人兩用物項出口管制生效"},
        {"date": "2026-12-31", "jurisdiction": "US", "title": "美國 BIS 半導體產業白名單 (Approved OSAT / IC Designers) 申請期限"},
        {"date": "2027-01-11", "jurisdiction": "US", "title": "美國 BIS 50% 關聯公司規則與 Red Flag 29 預計重新生效"},
    ]
    return {"articles": articles, "eccn_catalog": eccn_catalog, "deadlines": deadlines}


class ComplianceHandler(BaseHTTPRequestHandler):
    server_version = "ExportControlAgentWeb/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy default stderr logging during tests unless DEBUG=1
        if os.environ.get("DEBUG_HTTP") == "1":
            super().log_message(format, *args)

    def _send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _check_auth(self, path: str) -> bool:
        """Optional HTTP Basic Auth; bypassed unless both AUTH_USER and AUTH_PASS are set."""
        if path == "/api/health":
            return True
        auth_user = os.environ.get("AUTH_USER", "").strip()
        auth_pass = os.environ.get("AUTH_PASS", "").strip()
        if not auth_user or not auth_pass:
            return True

        header = self.headers.get("Authorization", "")
        if header.startswith("Basic "):
            try:
                decoded = base64.b64decode(header[6:].strip()).decode("utf-8")
                user, _, password = decoded.partition(":")
                if hmac.compare_digest(user, auth_user) and hmac.compare_digest(password, auth_pass):
                    return True
            except Exception:
                pass

        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header("WWW-Authenticate", 'Basic realm="Export Control Compliance"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def do_HEAD(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if not self._check_auth(path):
            return
        if path == "/api/health":
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        file_path = (STATIC_DIR / rel).resolve()
        if str(file_path).startswith(str(STATIC_DIR.resolve())) and file_path.is_file():
            ctype, _ = mimetypes.guess_type(str(file_path))
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{ctype or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(file_path.stat().st_size))
            self.end_headers()
            return
        self.send_response(HTTPStatus.NOT_FOUND)
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if not self._check_auth(path):
            return

        if path == "/api/health":
            sync_status = screening.get_sync_status()
            reports = report_generator.list_reports()
            self._send_json(
                {
                    "ok": True,
                    "sync_status": sync_status,
                    "report_count": len(reports),
                }
            )
            return

        if path == "/api/reports":
            self._send_json({"ok": True, "reports": report_generator.list_reports()})
            return

        if path.startswith("/api/reports/"):
            case_id = urllib.parse.unquote(path[len("/api/reports/"):]).strip("/")
            report = report_generator.get_report_content(case_id)
            if not report:
                self._send_json({"ok": False, "error": f"找不到案件報告: {case_id}"}, HTTPStatus.NOT_FOUND)
                return
            self._send_json({"ok": True, **report})
            return

        if path == "/api/kb":
            self._send_json({"ok": True, **_load_knowledge_base()})
            return

        # Serve static frontend
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        file_path = (STATIC_DIR / rel).resolve()
        if not str(file_path).startswith(str(STATIC_DIR.resolve())) or not file_path.is_file():
            self._send_json({"ok": False, "error": "Not Found"}, HTTPStatus.NOT_FOUND)
            return

        ctype, _ = mimetypes.guess_type(str(file_path))
        content = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{ctype or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if not self._check_auth(path):
            return

        try:
            body = self._read_json_body()
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json({"ok": False, "error": f"JSON 格式錯誤: {exc}"}, HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/review":
            payload = body.get("payload", body)
            save_flag = bool(body.get("save_report", True))
            ai_notes = str(body.get("ai_analysis") or "")
            evaluation = rule_engine.evaluate_compliance(payload)
            md_preview = report_generator.render_markdown_report(
                evaluation, payload, case_id="PREVIEW", ai_analysis=ai_notes
            )
            saved_info = None
            if save_flag:
                saved_info = report_generator.save_compliance_report(evaluation, payload, ai_analysis=ai_notes)
                md_preview = saved_info["markdown"]
            self._send_json(
                {
                    "ok": True,
                    "evaluation": evaluation,
                    "markdown": md_preview,
                    "saved": (
                        {
                            "case_id": saved_info["case_id"],
                            "report_path": saved_info["report_path"],
                            "rel_path": saved_info["rel_path"],
                        }
                        if saved_info
                        else None
                    ),
                }
            )
            return

        if path == "/api/ai-review":
            payload = body.get("payload") or {}
            evaluation = body.get("evaluation") or rule_engine.evaluate_compliance(payload)
            api_key = str(body.get("api_key") or os.environ.get("GEMINI_API_KEY") or "").strip()
            model = str(body.get("model") or "gemini-2.5-flash").strip()
            res = _call_gemini_ai(payload, evaluation, api_key=api_key, model=model)
            self._send_json(res, HTTPStatus.OK if res.get("ok") else HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/screen":
            queries = body.get("queries") or []
            threshold = float(body.get("threshold") or 0.78)
            res = screening.screen_entities(queries, threshold=threshold)
            self._send_json({"ok": True, **res})
            return

        if path == "/api/lists/sync-us-csl":
            res = screening.sync_us_csl()
            self._send_json(res, HTTPStatus.OK if res.get("ok") else HTTPStatus.BAD_GATEWAY)
            return

        if path == "/api/lists/import":
            filename = str(body.get("filename") or "custom.csv")
            content = str(body.get("content") or "")
            jurisdiction = str(body.get("jurisdiction") or "TW")
            suffix = Path(filename).suffix or ".csv"
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=suffix, delete=False) as tmp:
                tmp.write(content)
                tmp_path = Path(tmp.name)
            try:
                res = screening.import_custom_list(tmp_path, jurisdiction=jurisdiction)
            finally:
                tmp_path.unlink(missing_ok=True)
            self._send_json(res, HTTPStatus.OK if res.get("ok") else HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"ok": False, "error": "Unknown endpoint"}, HTTPStatus.NOT_FOUND)


def _ensure_startup_state() -> None:
    report_generator.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    index_path = report_generator.REPORTS_DIR / "index.json"
    if not index_path.exists():
        index_path.write_text("[]\n", encoding="utf-8")

    if os.environ.get("AUTO_SYNC_US_CSL", "").strip() in ("1", "true", "TRUE", "yes"):
        if not screening.US_CSL_CSV_PATH.exists():
            def _bg_sync() -> None:
                res = screening.sync_us_csl()
                if res.get("ok"):
                    print(f"[startup] Synced US CSL ({res.get('row_count', 0)} records)")
                else:
                    print(f"[startup] US CSL auto-sync skipped/failed: {res.get('error')}")
            threading.Thread(target=_bg_sync, daemon=True).start()


def create_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    _ensure_startup_state()
    return ThreadingHTTPServer((host, port), ComplianceHandler)


def main() -> int:
    default_host = os.environ.get("HOST") or ("0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
    parser = argparse.ArgumentParser(description="啟動台／中／美進出口管制合規審查本地網頁介面")
    parser.add_argument("--host", default=default_host)
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8765")))
    args = parser.parse_args()

    httpd = create_server(args.host, args.port)
    print(f"Export Control Compliance Web UI running at http://{args.host}:{args.port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

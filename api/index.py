"""Vercel Python Serverless entrypoint wrapping webapp.server.ComplianceHandler."""

from __future__ import annotations

import os
import shutil
import sys
import urllib.parse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from tools import report_generator, screening
from webapp.server import ComplianceHandler


def configure_serverless_storage() -> None:
    """Redirect writable watchlist/report directories to /tmp in serverless read-only environments."""
    is_serverless = bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))
    if not is_serverless:
        return

    tmp_lists = Path("/tmp/ear_ccl_lists")
    tmp_lists.mkdir(parents=True, exist_ok=True)
    src_lists = BASE_DIR / "data" / "lists"
    if src_lists.exists():
        for item in src_lists.glob("*.json"):
            dest = tmp_lists / item.name
            if not dest.exists():
                shutil.copy2(item, dest)

    screening.LISTS_DIR = tmp_lists
    screening.US_CSL_CSV_PATH = tmp_lists / "us_csl.csv"
    screening.SYNC_META_PATH = tmp_lists / "sync_meta.json"
    screening.TW_SHTC_PATH = tmp_lists / "tw_shtc_entities.json"
    screening.CN_RESTRICTED_PATH = tmp_lists / "cn_restricted_entities.json"

    tmp_reports = Path("/tmp/ear_ccl_reports")
    tmp_reports.mkdir(parents=True, exist_ok=True)
    idx = tmp_reports / "index.json"
    if not idx.exists():
        idx.write_text("[]\n", encoding="utf-8")
    report_generator.REPORTS_DIR = tmp_reports


configure_serverless_storage()


class handler(ComplianceHandler):
    """Vercel expects an exported `handler` subclass of BaseHTTPRequestHandler."""

    def _restore_vercel_path(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        restored = params.pop("__vercel_path", None)
        if restored and restored[0]:
            remaining_qs = urllib.parse.urlencode(params, doseq=True)
            self.path = f"{restored[0]}?{remaining_qs}" if remaining_qs else restored[0]

    def do_HEAD(self) -> None:
        self._restore_vercel_path()
        super().do_HEAD()

    def do_GET(self) -> None:
        self._restore_vercel_path()
        super().do_GET()

    def do_POST(self) -> None:
        self._restore_vercel_path()
        super().do_POST()

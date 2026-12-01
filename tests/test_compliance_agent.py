#!/usr/bin/env python3
"""Comprehensive test suite for US-Taiwan-China export control compliance agent."""

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from tools import report_generator, rule_engine, screening
from webapp import server as webapp_server


class ComplianceAgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="ecc_test_"))
        self.lists_dir = self.tmpdir / "lists"
        self.lists_dir.mkdir(parents=True, exist_ok=True)
        for fname in ("tw_shtc_entities.json", "cn_restricted_entities.json"):
            src = BASE_DIR / "data" / "lists" / fname
            if src.exists():
                shutil.copy(src, self.lists_dir / fname)

        # Create a small mock US CSL CSV to test US list matching deterministically
        us_csv = self.lists_dir / "us_csl.csv"
        us_csv.write_text(
            "id,source,name,alt_names,country,programs,remarks\n"
            "US-1,Entity List (EL) - Bureau of Industry and Security,Bad Chip Corp,BadChip;Bad Chip HK,CN,,Restricted entity\n"
            "US-2,Denied Persons List (DPL) - Bureau of Industry and Security,Evil Logistics Forwarder Ltd,,HK,,Denied logistics\n"
            "US-3,Unverified List (UVL) - Bureau of Industry and Security,Unverified Foundry Co,,CN,,UVL check\n",
            encoding="utf-8",
        )
        (self.lists_dir / "sync_meta.json").write_text(
            json.dumps({"us_csl_last_sync": "2026-12-01T12:00:00+08:00", "us_csl_count": 3}),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_01_us_3a090_ai_chip_to_china_fdpr_and_tw_shtc(self) -> None:
        payload = {
            "case_title": "3A090 AI Chip via TW to CN",
            "item": {
                "name": "AI GPU Module",
                "eccn": "3A090",
                "origin_country": "TW",
                "us_controlled_content_pct": 12,
                "incorporates_us_direct_product": True,
                "is_advanced_computing_or_sme": True,
            },
            "route": {
                "export_from_country": "TW",
                "destination_country": "CN",
                "end_user_country": "CN",
                "activities": ["re_export"],
            },
            "parties": [{"name": "Clean Tech CN", "role": "end_user", "country": "CN"}],
        }
        res = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        self.assertEqual(res["overall_risk"], "CRITICAL")
        self.assertTrue(res["jurisdictions"]["US"]["subject_to_ear"])
        self.assertTrue(res["jurisdictions"]["TW"]["is_shtc"])
        self.assertTrue(res["jurisdictions"]["CN"]["compliance_dilemma"])

    def test_02_ear99_korea_substantial_transformation_rejected(self) -> None:
        payload = {
            "case_title": "EAR99 Korea Assembly Substantial Transformation",
            "item": {
                "name": "Semiconductor Fab Equipment",
                "eccn": "EAR99",
                "origin_country": "US",
                "us_controlled_content_pct": 90,
                "substantial_transformation_claimed": True,
            },
            "route": {
                "export_from_country": "US",
                "transit_or_assembly_countries": ["KR"],
                "destination_country": "CN",
                "end_user_country": "CN",
                "activities": ["re_export"],
            },
            "parties": [{"name": "Bad Chip Corp", "role": "end_user", "country": "CN"}],
        }
        res = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        self.assertEqual(res["overall_risk"], "CRITICAL")
        rf_codes = {rf["code"] for rf in res["red_flags"]}
        self.assertIn("RF-CASE4", rf_codes)

    def test_03_deemed_export_email_and_foreign_server(self) -> None:
        payload = {
            "case_title": "Email Design Blueprints & Foreign Backup",
            "item": {
                "name": "IC Layout Blueprints",
                "item_type": "technology",
                "eccn": "3E001",
                "origin_country": "US",
                "us_controlled_content_pct": 100,
            },
            "route": {
                "export_from_country": "US",
                "destination_country": "HK",
                "activities": ["email_or_cloud_tech_transfer", "deemed_re_export"],
            },
            "parties": [],
        }
        res = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        rf_codes = {rf["code"] for rf in res["red_flags"]}
        self.assertIn("RF-CASE1", rf_codes)
        self.assertIn(res["overall_risk"], ("HIGH", "CRITICAL"))

    def test_04_affiliate_rule_50_percent(self) -> None:
        payload = {
            "case_title": "Unlisted JV 50% Owned by Listed Entities",
            "item": {"name": "RF Chip", "eccn": "3A001", "origin_country": "US"},
            "route": {"export_from_country": "US", "destination_country": "SG"},
            "parties": [
                {"name": "Unlisted JV C", "role": "buyer", "country": "SG", "ownership_by_listed_pct": 50}
            ],
        }
        res = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        self.assertEqual(res["overall_risk"], "CRITICAL")
        rf_codes = {rf["code"] for rf in res["red_flags"]}
        self.assertIn("RF-AFFILIATE50", rf_codes)
        us_text = json.dumps(res["jurisdictions"]["US"], ensure_ascii=False)
        self.assertIn("2027.1.11", us_text)

    def test_05_red_flag_29_unknown_shareholder_pct(self) -> None:
        payload = {
            "case_title": "Unknown Listed Shareholder Pct",
            "item": {"name": "Controller IC", "eccn": "EAR99", "origin_country": "US"},
            "route": {"export_from_country": "US", "destination_country": "MY"},
            "parties": [
                {
                    "name": "Malaysia Assembly Ltd",
                    "role": "buyer",
                    "country": "MY",
                    "has_unknown_listed_shareholder": True,
                }
            ],
        }
        res = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        self.assertEqual(res["overall_risk"], "HIGH")
        rf_codes = {rf["code"] for rf in res["red_flags"]}
        self.assertIn("RF-29", rf_codes)

    def test_06_clean_buyer_sanctioned_logistics_provider(self) -> None:
        payload = {
            "case_title": "Sanctioned Logistics Forwarder",
            "item": {"name": "Sensor IC", "eccn": "EAR99", "origin_country": "US"},
            "route": {"export_from_country": "US", "destination_country": "TW"},
            "parties": [
                {"name": "Clean Taiwan Buyer Inc", "role": "buyer", "country": "TW"},
                {"name": "Evil Logistics Forwarder", "role": "logistics", "country": "HK"},
            ],
        }
        res = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        self.assertEqual(res["overall_risk"], "CRITICAL")
        rf_codes = {rf["code"] for rf in res["red_flags"]}
        self.assertIn("RF-LOGISTICS", rf_codes)

    def test_07_cross_strait_mw0_and_mp1(self) -> None:
        base_item = {"name": "Power Module", "eccn": "EAR99", "origin_country": "CN", "tw_import_code": "MW0"}
        payload_mw0 = {
            "case_title": "CN to TW MW0",
            "item": base_item,
            "route": {"origin_country": "CN", "export_from_country": "CN", "destination_country": "TW", "activities": ["import_to_tw"]},
            "parties": [],
        }
        res_mw0 = rule_engine.evaluate_compliance(payload_mw0, lists_dir=self.lists_dir)
        self.assertEqual(res_mw0["jurisdictions"]["TW"]["risk"], "CRITICAL")
        self.assertIn("懲治走私條例", json.dumps(res_mw0["jurisdictions"]["TW"], ensure_ascii=False))

        payload_mp1 = {
            "case_title": "CN to TW MP1",
            "item": {**base_item, "tw_import_code": "MP1"},
            "route": payload_mw0["route"],
            "parties": [],
        }
        res_mp1 = rule_engine.evaluate_compliance(payload_mp1, lists_dir=self.lists_dir)
        self.assertEqual(res_mp1["jurisdictions"]["TW"]["risk"], "HIGH")

    def test_08_taiwan_shtc_us_jp_exemption(self) -> None:
        payload = {
            "case_title": "TW SHTC to JP under 300k NTD",
            "item": {
                "name": "High-Spec Telecom Part",
                "eccn": "5A001",
                "origin_country": "TW",
                "fob_value_twd": 180000,
            },
            "route": {"export_from_country": "TW", "destination_country": "JP", "end_user_country": "JP"},
            "parties": [{"name": "Tokyo Telecom Corp", "role": "end_user", "country": "JP"}],
        }
        res = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        self.assertEqual(res["jurisdictions"]["TW"]["risk"], "LOW")
        self.assertIn("免發輸出許可證", json.dumps(res["jurisdictions"]["TW"], ensure_ascii=False))

    def test_09_china_dual_use_materials_and_uel(self) -> None:
        payload = {
            "case_title": "CN Gallium Material to TechInsights",
            "item": {
                "name": "Gallium Nitride Wafer",
                "eccn": "3C001",
                "cn_dual_use_code": "3C001",
                "origin_country": "CN",
                "contains_cn_controlled_materials": True,
            },
            "route": {"origin_country": "CN", "export_from_country": "CN", "destination_country": "CA"},
            "parties": [{"name": "TechInsights Inc.", "role": "end_user", "country": "CA"}],
        }
        res = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        self.assertEqual(res["jurisdictions"]["CN"]["risk"], "CRITICAL")

    def test_10_uflpa_and_cfius(self) -> None:
        payload = {
            "case_title": "UFLPA + CFIUS Check",
            "item": {
                "name": "AI Silicon Module",
                "eccn": "3A090",
                "origin_country": "TW",
                "contains_xinjiang_or_uflpa_input": True,
            },
            "route": {"export_from_country": "TW", "destination_country": "US", "activities": ["export_to_us", "cfius_investment"]},
            "parties": [],
            "compliance_controls": {"cfius_tid_company": True, "cfius_foreign_gov_pct": 50, "cfius_voting_pct": 30},
        }
        res = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        us_txt = json.dumps(res["jurisdictions"]["US"], ensure_ascii=False)
        self.assertIn("UFLPA", us_txt)
        self.assertIn("CFIUS", us_txt)
        self.assertEqual(res["jurisdictions"]["US"]["risk"], "CRITICAL")

    def test_11_report_archival_five_year_retention(self) -> None:
        payload = {
            "case_title": "Archival Retention Verification",
            "item": {"name": "Passive Resistor", "eccn": "EAR99", "origin_country": "TW"},
            "route": {"export_from_country": "TW", "destination_country": "JP"},
            "parties": [{"name": "Osaka Electronics", "role": "buyer", "country": "JP"}],
        }
        ev = rule_engine.evaluate_compliance(payload, lists_dir=self.lists_dir)
        reports_dir = self.tmpdir / "reports"
        saved = report_generator.save_compliance_report(ev, payload, ai_analysis="測試補充分析", reports_dir=reports_dir)
        self.assertTrue(Path(saved["report_path"]).exists())
        expected_year = str(dt.date.today().year + 5)
        self.assertIn(expected_year, saved["entry"]["retention_until"])
        listed = report_generator.list_reports(reports_dir=reports_dir)
        self.assertEqual(len(listed), 1)
        loaded = report_generator.get_report_content(saved["case_id"], reports_dir=reports_dir)
        self.assertIsNotNone(loaded)
        self.assertIn("測試補充分析", loaded["markdown"])

    def test_12_webapp_http_endpoints(self) -> None:
        httpd = webapp_server.create_server("127.0.0.1", 0)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{port}"
        try:
            with urllib.request.urlopen(f"{base_url}/") as r:
                self.assertEqual(r.status, 200)
                html_text = r.read().decode("utf-8")
                self.assertIn("台／中／美 進出口管制合規審查中心", html_text)

            with urllib.request.urlopen(f"{base_url}/api/health") as r:
                health = json.loads(r.read().decode("utf-8"))
                self.assertTrue(health["ok"])

            with urllib.request.urlopen(f"{base_url}/api/kb") as r:
                kb = json.loads(r.read().decode("utf-8"))
                self.assertTrue(kb["ok"])
                self.assertGreaterEqual(len(kb["articles"]), 5)

            req_screen = urllib.request.Request(
                f"{base_url}/api/screen",
                data=json.dumps({"queries": [{"name": "Lockheed Martin", "role": "buyer"}]}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_screen) as r:
                scr = json.loads(r.read().decode("utf-8"))
                self.assertTrue(scr["ok"])
                self.assertEqual(scr["results"][0]["highest_severity"], "CRITICAL")

            req_rev = urllib.request.Request(
                f"{base_url}/api/review",
                data=json.dumps(
                    {
                        "save_report": False,
                        "payload": {
                            "case_title": "HTTP Test Case",
                            "item": {"name": "AI Chip", "eccn": "3A090", "origin_country": "US"},
                            "route": {"export_from_country": "US", "destination_country": "CN"},
                            "parties": [],
                        },
                    }
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_rev) as r:
                rev = json.loads(r.read().decode("utf-8"))
                self.assertTrue(rev["ok"])
                self.assertEqual(rev["evaluation"]["overall_risk"], "CRITICAL")
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_13_cloud_head_and_optional_auth(self) -> None:
        httpd = webapp_server.create_server("127.0.0.1", 0)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{port}"

        orig_user = os.environ.pop("AUTH_USER", None)
        orig_pass = os.environ.pop("AUTH_PASS", None)
        try:
            # 1. HEAD / and HEAD /api/health without auth
            for path in ("/", "/api/health"):
                req_head = urllib.request.Request(f"{base_url}{path}", method="HEAD")
                with urllib.request.urlopen(req_head) as r:
                    self.assertEqual(r.status, 200)

            # 2. Optional Basic Auth enabled via env vars
            os.environ["AUTH_USER"] = "admin"
            os.environ["AUTH_PASS"] = "s3cret"

            # /api/health stays open for cloud probes
            with urllib.request.urlopen(f"{base_url}/api/health") as r:
                self.assertEqual(r.status, 200)

            # Protected route rejects missing credentials with 401
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"{base_url}/")
            self.assertEqual(ctx.exception.code, 401)
            ctx.exception.close()

            # Valid Basic Auth succeeds
            token = base64.b64encode(b"admin:s3cret").decode("ascii")
            req_auth = urllib.request.Request(
                f"{base_url}/",
                headers={"Authorization": f"Basic {token}"},
            )
            with urllib.request.urlopen(req_auth) as r:
                self.assertEqual(r.status, 200)
        finally:
            if orig_user is not None:
                os.environ["AUTH_USER"] = orig_user
            else:
                os.environ.pop("AUTH_USER", None)
            if orig_pass is not None:
                os.environ["AUTH_PASS"] = orig_pass
            else:
                os.environ.pop("AUTH_PASS", None)
            httpd.shutdown()
            httpd.server_close()

    def test_14_vercel_entrypoint_and_runtime_paths(self) -> None:
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from api import index as vercel_index

        self.assertTrue(issubclass(vercel_index.handler, BaseHTTPRequestHandler))

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), vercel_index.handler)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()

        orig_lists = screening.LISTS_DIR
        orig_reports = report_generator.REPORTS_DIR
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/index.py?__vercel_path=/api/health"
            ) as r:
                self.assertEqual(r.status, 200)
                health = json.loads(r.read().decode("utf-8"))
                self.assertTrue(health["ok"])

            screening.LISTS_DIR = self.lists_dir
            reports_tmp = self.tmpdir / "vercel_reports"
            report_generator.REPORTS_DIR = reports_tmp

            status = screening.get_sync_status()
            self.assertTrue(status["us_csl_synced"])

            ev = rule_engine.evaluate_compliance(
                {
                    "case_title": "Runtime Redirect Check",
                    "item": {"name": "IC", "eccn": "EAR99", "origin_country": "TW"},
                    "route": {"export_from_country": "TW", "destination_country": "JP"},
                    "parties": [{"name": "Bad Chip Corp", "role": "buyer", "country": "CN"}],
                }
            )
            self.assertEqual(ev["overall_risk"], "CRITICAL")

            saved = report_generator.save_compliance_report(ev, {"item": {}, "route": {}, "parties": []})
            self.assertTrue(Path(saved["report_path"]).is_relative_to(reports_tmp))
            self.assertEqual(len(report_generator.list_reports()), 1)
        finally:
            screening.LISTS_DIR = orig_lists
            report_generator.REPORTS_DIR = orig_reports
            httpd.shutdown()
            httpd.server_close()

    def test_15_taiwan_customs_tariff_calculation(self) -> None:
        # 1. 20W motor (8501.10 -> 5% duty, FOB 100,000 TWD)
        res_motor = rule_engine.evaluate_compliance(
            {
                "case_title": "20W Motor Tariff Check",
                "item": {
                    "name": "20W 微型馬達",
                    "eccn": "EAR99",
                    "ccc_code": "8501.10.90.00-7",
                    "origin_country": "CN",
                    "fob_value_twd": 100000,
                    "tw_import_code": "MP1",
                },
                "route": {"origin_country": "CN", "export_from_country": "CN", "destination_country": "TW", "activities": ["import_to_tw"]},
                "parties": [],
            },
            lists_dir=self.lists_dir,
        )
        tf_m = res_motor["tw_customs_tariff"]
        self.assertEqual(tf_m["hs_prefix"], "8501.10")
        self.assertEqual(tf_m["column1_duty_pct"], 5.0)
        te_m = tf_m["tax_estimate"]
        self.assertEqual(te_m["estimated_duty_twd"], 5000)
        self.assertEqual(te_m["estimated_vat_twd"], 5250)
        self.assertTrue(te_m["tpf_exempt"])
        self.assertEqual(te_m["estimated_tpf_twd"], 0)

        # 2. Thermal camera (8525.89 -> 0% duty, FOB 1,000,000 TWD)
        res_cam = rule_engine.evaluate_compliance(
            {
                "case_title": "Thermal Camera Tariff Check",
                "item": {
                    "name": "紅外線熱成像儀",
                    "eccn": "6A003",
                    "origin_country": "CN",
                    "fob_value_twd": 1000000,
                },
                "route": {"origin_country": "CN", "export_from_country": "CN", "destination_country": "TW", "activities": ["import_to_tw"]},
                "parties": [],
            },
            lists_dir=self.lists_dir,
        )
        tf_c = res_cam["tw_customs_tariff"]
        self.assertEqual(tf_c["hs_prefix"], "8525.89")
        self.assertEqual(tf_c["column1_duty_pct"], 0.0)
        te_c = tf_c["tax_estimate"]
        self.assertEqual(te_c["estimated_duty_twd"], 0)
        self.assertEqual(te_c["estimated_vat_twd"], 50000)
        self.assertEqual(te_c["estimated_tpf_twd"], 400)

        # 3. AI Chip (3A090 -> 8542, 0% duty) + Markdown report rendering
        res_ic = rule_engine.evaluate_compliance(
            {
                "case_title": "AI Chip Tariff Check",
                "item": {"name": "AI GPU", "eccn": "3A090", "origin_country": "US", "fob_value_twd": 500000},
                "route": {"origin_country": "US", "export_from_country": "US", "destination_country": "TW", "activities": ["import_to_tw"]},
                "parties": [],
            },
            lists_dir=self.lists_dir,
        )
        self.assertEqual(res_ic["tw_customs_tariff"]["hs_prefix"], "8542")
        self.assertEqual(res_ic["tw_customs_tariff"]["column1_duty_pct"], 0.0)
        md = report_generator.render_markdown_report(res_ic, {"item": {}, "route": {}, "parties": []}, case_id="TEST-TARIFF")
        self.assertIn("台灣海關《關稅法》認定與進口稅率試算參考", md)


if __name__ == "__main__":
    unittest.main(verbosity=2)

(() => {
  const state = {
    lastPayload: null,
    lastEvaluation: null,
    lastMarkdown: "",
    kb: null,
    archiveViewingMarkdown: "",
    archiveViewingName: "",
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // Tabs
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      $(`tab-${btn.dataset.tab}`).classList.add("active");
      if (btn.dataset.tab === "archive") loadArchive();
      if (btn.dataset.tab === "kb" && !state.kb) loadKb();
    });
  });

  // Party rows
  function addPartyRow(data = {}) {
    const row = document.createElement("div");
    row.className = "party-row";
    row.innerHTML = `
      <label>對象／公司名稱
        <input type="text" class="p-name" placeholder="例如：ABC Tech Ltd." value="${escapeHtml(data.name || "")}" />
      </label>
      <label>角色
        <select class="p-role">
          <option value="buyer">買方 (Buyer)</option>
          <option value="end_user">最終使用者 (End User)</option>
          <option value="consignee">收貨人 (Consignee)</option>
          <option value="logistics">物流／報關商 (Logistics)</option>
          <option value="shareholder">上層股東 (Shareholder)</option>
          <option value="supplier">上游供應商 (Supplier)</option>
        </select>
      </label>
      <label>國別
        <input type="text" class="p-country" placeholder="CN" value="${escapeHtml(data.country || "")}" />
      </label>
      <label>管制股東持股%
        <input type="number" class="p-pct" min="0" max="100" value="${Number(data.ownership_by_listed_pct || 0)}" />
      </label>
      <button type="button" class="btn btn-sm btn-danger p-del">刪除</button>
      <div class="party-flags">
        <label><input type="checkbox" class="p-unknown-pct" ${data.has_unknown_listed_shareholder ? "checked" : ""} /> 已知有管制股東但持股比例不明 (Red Flag 29)</label>
        <label><input type="checkbox" class="p-minority" ${data.has_listed_minority_control ? "checked" : ""} /> 重大少數股權／董事重疊</label>
        <label><input type="checkbox" class="p-wmd" ${data.is_military_or_wmd_related ? "checked" : ""} /> 涉軍事／WMD用途</label>
        <label><input type="checkbox" class="p-veu" ${data.is_veu || data.is_approved_osat_or_ic_designer ? "checked" : ""} /> 具 VEU／半導體白名單資格</label>
      </div>
    `;
    row.querySelector(".p-role").value = data.role || "end_user";
    row.querySelector(".p-del").addEventListener("click", () => row.remove());
    $("partiesContainer").appendChild(row);
  }

  $("addPartyBtn").addEventListener("click", () => addPartyRow());

  // Presets
  const PRESETS = {
    ai_chip_50pct: {
      caseTitle: "案例 A：3A090 AI 晶片經台灣組裝輸往大陸 50% 關聯公司",
      reviewType: "full_transaction",
      itemName: "高階 AI 算力加速卡",
      partNumber: "AI-ACC-3A090",
      itemType: "commodity",
      eccn: "3A090",
      cccCode: "8542.31.00.00-1",
      originCountry: "US",
      usPct: 80,
      fobTwd: 2500000,
      cnDualUseCode: "",
      twImportCode: "NONE",
      exportFrom: "TW",
      transitCountries: "TW",
      destCountry: "CN",
      endUserCountry: "CN",
      usesUsTech: true,
      incorpUsDp: true,
      isAdvComputing: true,
      substTrans: false,
      actDeemed: false,
      actTransship: false,
      actImportTw: false,
      isBsmiIt: false,
      hasUflpa: false,
      hasCnMat: false,
      isCfiustid: false,
      isItar: false,
      orderAlias: false,
      falseDocs: false,
      parties: [
        { name: "Shenzhen Cloud AI JV Co., Ltd.", role: "end_user", country: "CN", ownership_by_listed_pct: 50 },
        { name: "Pacific Express Logistics", role: "logistics", country: "HK", ownership_by_listed_pct: 0 }
      ]
    },
    ear99_korea_st: {
      caseTitle: "案例 B：EAR99 晶片製造關鍵設備韓國組裝主張實質轉型輸往受管制實體",
      reviewType: "business_model",
      itemName: "晶片製造關鍵設備系統",
      partNumber: "SME-KIT-99",
      itemType: "commodity",
      eccn: "EAR99",
      cccCode: "",
      originCountry: "US",
      usPct: 90,
      fobTwd: 15000000,
      cnDualUseCode: "",
      twImportCode: "NONE",
      exportFrom: "US",
      transitCountries: "KR",
      destCountry: "CN",
      endUserCountry: "CN",
      usesUsTech: true,
      incorpUsDp: true,
      isAdvComputing: true,
      substTrans: true,
      actDeemed: false,
      actTransship: true,
      actImportTw: false,
      isBsmiIt: false,
      hasUflpa: false,
      hasCnMat: false,
      isCfiustid: false,
      isItar: false,
      orderAlias: false,
      falseDocs: false,
      parties: [
        { name: "Semiconductor Manufacturing International Corporation", role: "end_user", country: "CN", ownership_by_listed_pct: 0 }
      ]
    },
    cn_to_tw_mw0: {
      caseTitle: "案例 C：大陸產電源模組與鎵原料零件輸入台灣 (MW0 / BSMI)",
      reviewType: "full_transaction",
      itemName: "GaN 高功率交換式電源供應器",
      partNumber: "GAN-PSU-650",
      itemType: "commodity",
      eccn: "3A001",
      cccCode: "8504.40.99.90-6",
      originCountry: "CN",
      usPct: 5,
      fobTwd: 450000,
      cnDualUseCode: "3A001 / 1C",
      twImportCode: "MW0",
      exportFrom: "CN",
      transitCountries: "",
      destCountry: "TW",
      endUserCountry: "TW",
      usesUsTech: false,
      incorpUsDp: false,
      isAdvComputing: false,
      substTrans: false,
      actDeemed: false,
      actTransship: false,
      actImportTw: true,
      isBsmiIt: true,
      hasUflpa: false,
      hasCnMat: true,
      isCfiustid: false,
      isItar: false,
      orderAlias: false,
      falseDocs: false,
      parties: [
        { name: "Suzhou PowerTech Co., Ltd.", role: "supplier", country: "CN", ownership_by_listed_pct: 0 },
        { name: "Formosa Server OEM Corp.", role: "buyer", country: "TW", ownership_by_listed_pct: 0 }
      ]
    },
    deemed_email: {
      caseTitle: "案例 D：Email 寄送 3E001 設計圖至境外子公司並備份外國伺服器",
      reviewType: "business_model",
      itemName: "先進 IC 佈局設計圖與原始碼",
      partNumber: "GDS-3E001",
      itemType: "technology",
      eccn: "3E001",
      cccCode: "",
      originCountry: "US",
      usPct: 100,
      fobTwd: 0,
      cnDualUseCode: "",
      twImportCode: "NONE",
      exportFrom: "US",
      transitCountries: "HK",
      destCountry: "HK",
      endUserCountry: "HK",
      usesUsTech: true,
      incorpUsDp: false,
      isAdvComputing: true,
      substTrans: false,
      actDeemed: true,
      actTransship: false,
      actImportTw: false,
      isBsmiIt: false,
      hasUflpa: false,
      hasCnMat: false,
      isCfiustid: false,
      isItar: false,
      orderAlias: false,
      falseDocs: false,
      parties: [
        { name: "HK Design Subsidiary Ltd.", role: "end_user", country: "HK", has_unknown_listed_shareholder: true }
      ]
    }
  };

  function loadPreset(key) {
    const p = PRESETS[key];
    if (!p) return;
    Object.entries(p).forEach(([k, v]) => {
      if (k === "parties") return;
      const el = $(k);
      if (!el) return;
      if (el.type === "checkbox") el.checked = Boolean(v);
      else el.value = v;
    });
    $("partiesContainer").innerHTML = "";
    p.parties.forEach((pt) => addPartyRow(pt));
  }

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => loadPreset(btn.dataset.preset));
  });

  function collectPayload() {
    const activities = [];
    if ($("actDeemed").checked) activities.push("deemed_export", "email_or_cloud_tech_transfer");
    if ($("actTransship").checked) activities.push("transshipment");
    if ($("actImportTw").checked) activities.push("import_to_tw");
    if ($("isCfiustid").checked) activities.push("cfius_investment");
    if ($("destCountry").value.trim().toUpperCase() === "US") activities.push("export_to_us");
    activities.push("export", "re_export");

    const parties = [];
    document.querySelectorAll(".party-row").forEach((row) => {
      const name = row.querySelector(".p-name").value.trim();
      if (!name) return;
      parties.push({
        name,
        role: row.querySelector(".p-role").value,
        country: row.querySelector(".p-country").value.trim(),
        ownership_by_listed_pct: Number(row.querySelector(".p-pct").value || 0),
        has_unknown_listed_shareholder: row.querySelector(".p-unknown-pct").checked,
        has_listed_minority_control: row.querySelector(".p-minority").checked,
        is_military_or_wmd_related: row.querySelector(".p-wmd").checked,
        is_veu: row.querySelector(".p-veu").checked,
      });
    });

    const transit = $("transitCountries").value
      .split(/[,，\s]+/)
      .map((s) => s.trim())
      .filter(Boolean);

    return {
      case_title: $("caseTitle").value.trim() || $("itemName").value.trim() || "合規審查案件",
      review_type: $("reviewType").value,
      item: {
        name: $("itemName").value.trim(),
        part_number: $("partNumber").value.trim(),
        item_type: $("itemType").value,
        eccn: $("eccn").value.trim() || "UNKNOWN",
        ccc_code: $("cccCode").value.trim(),
        cn_dual_use_code: $("cnDualUseCode").value.trim(),
        origin_country: $("originCountry").value.trim(),
        us_controlled_content_pct: Number($("usPct").value || 0),
        fob_value_twd: Number($("fobTwd").value || 0),
        tw_import_code: $("twImportCode").value,
        uses_us_tech_or_software: $("usesUsTech").checked,
        incorporates_us_direct_product: $("incorpUsDp").checked,
        is_advanced_computing_or_sme: $("isAdvComputing").checked,
        substantial_transformation_claimed: $("substTrans").checked,
        is_bsmi_it_product: $("isBsmiIt").checked,
        contains_xinjiang_or_uflpa_input: $("hasUflpa").checked,
        contains_cn_controlled_materials: $("hasCnMat").checked,
        is_itar_defense: $("isItar").checked,
      },
      route: {
        origin_country: $("originCountry").value.trim(),
        export_from_country: $("exportFrom").value.trim(),
        transit_or_assembly_countries: transit,
        destination_country: $("destCountry").value.trim(),
        end_user_country: $("endUserCountry").value.trim(),
        activities,
      },
      parties,
      compliance_controls: {
        cfius_tid_company: $("isCfiustid").checked,
        order_merged_or_alias_used: $("orderAlias").checked,
        false_docs_or_label_swap: $("falseDocs").checked,
      },
    };
  }

  function renderReviewResult(data) {
    const ev = data.evaluation;
    state.lastEvaluation = ev;
    state.lastMarkdown = data.markdown || "";

    $("resultEmpty").classList.add("hidden");
    $("resultContent").classList.remove("hidden");
    $("aiAnalyzeBtn").disabled = false;
    $("downloadMdBtn").disabled = false;
    $("printBtn").disabled = false;
    $("aiAnalysisBox").classList.add("hidden");
    $("aiAnalysisBox").innerHTML = "";

    const vb = $("verdictBanner");
    vb.className = `verdict-banner risk-${ev.overall_risk}`;
    vb.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
        <strong>綜合風險等級：${escapeHtml(ev.overall_risk)}</strong>
        <span class="muted">建議保存期限至：${escapeHtml(ev.retention_until)}</span>
      </div>
      <div style="font-size:15px;font-weight:700;margin-top:4px;">${escapeHtml(ev.decision)}</div>
    `;

    if (data.saved) {
      $("savedBanner").classList.remove("hidden");
      $("savedBanner").innerHTML = `已自動歸檔至 5 年內控庫：<strong>${escapeHtml(data.saved.case_id)}</strong> (<code>reports/${escapeHtml(data.saved.rel_path)}</code>)`;
    } else {
      $("savedBanner").classList.add("hidden");
    }

    // Red Flags
    const rfs = ev.red_flags || [];
    $("redFlagsBox").innerHTML = rfs.length
      ? `<h3>紅旗警示 (${rfs.length})</h3>` +
        rfs
          .map(
            (rf) => `<div class="finding-item">
              <span class="badge badge-${escapeHtml(rf.severity)}">${escapeHtml(rf.code)} · ${escapeHtml(rf.severity)}</span>
              <strong>${escapeHtml(rf.title)}</strong>
              <div>${escapeHtml(rf.description)}</div>
              <div class="finding-basis">建議處置：${escapeHtml(rf.action)}</div>
            </div>`
          )
          .join("")
      : `<h3>紅旗警示</h3><div class="muted">未觸發故意規避類紅旗警示，請檢視以下三地法規細節。</div>`;

    // 3 Jurisdictions
    const jNames = { US: "美國 (EAR / OFAC / UFLPA / CFIUS)", TW: "台灣 (貿易法 / SHTC / 商檢 / 兩岸)", CN: "中國 (出口管制 / 兩用 / 不可靠 / 反制裁)" };
    $("jurisdictionsGrid").innerHTML = ["US", "TW", "CN"]
      .map((code) => {
        const j = ev.jurisdictions[code];
        const items = (j.findings || [])
          .map(
            (f) => `<div class="finding-item">
              <span class="badge badge-${escapeHtml(f.level)}">${escapeHtml(f.level)}</span>
              <strong>${escapeHtml(f.title)}</strong>
              <div>${escapeHtml(f.detail)}</div>
              ${f.legal_basis ? `<div class="finding-basis">依據：${escapeHtml(f.legal_basis)}</div>` : ""}
            </div>`
          )
          .join("");
        return `<div class="jur-card">
          <div class="jur-card-head">
            <strong>${jNames[code]}</strong>
            <span class="badge badge-${escapeHtml(j.risk)}">${escapeHtml(j.risk)}</span>
          </div>
          ${items}
        </div>`;
      })
      .join("");

    // Taiwan Customs Act & Tariff Reference
    const tf = ev.tw_customs_tariff;
    if (tf) {
      const te = tf.tax_estimate || {};
      const taxTable = te.has_value
        ? `<div class="table-wrap"><table>
            <thead><tr><th>稅費試算項目</th><th>計算基礎</th><th>預估金額 (TWD)</th></tr></thead>
            <tbody>
              <tr><td>完稅價格基準 (DPV)</td><td class="muted">${escapeHtml(te.dpv_basis_note)}</td><td>NT$ ${Number(te.dpv_twd || 0).toLocaleString()}</td></tr>
              <tr><td>進口關稅</td><td>第一欄參考稅率 ${escapeHtml(tf.column1_duty_pct)}%</td><td>NT$ ${Number(te.estimated_duty_twd || 0).toLocaleString()}</td></tr>
              <tr><td>進口營業稅</td><td>(完稅價格 + 關稅) × 5%</td><td>NT$ ${Number(te.estimated_vat_twd || 0).toLocaleString()}</td></tr>
              <tr><td>推廣貿易服務費</td><td>完稅價格 × 0.04% ${te.tpf_exempt ? "(未逾 NT$100 免徵)" : ""}</td><td>NT$ ${Number(te.estimated_tpf_twd || 0).toLocaleString()}</td></tr>
              <tr><td><strong>預估進口總稅費</strong></td><td><strong>關稅 + 營業稅 + 推貿費</strong></td><td><strong>NT$ ${Number(te.estimated_total_tax_twd || 0).toLocaleString()}</strong></td></tr>
            </tbody>
          </table></div>`
        : `<div class="muted">輸入離岸／完稅價格後可自動試算預估關稅、5% 營業稅與 0.04% 推貿費。</div>`;
      const lawList = (tf.customs_law_points || []).map((pt) => `<li>${escapeHtml(pt)}</li>`).join("");
      $("twTariffBox").innerHTML = `<h3>台灣海關《關稅法》認定與進口稅率試算參考</h3>
        <div class="jur-card">
          <div><strong>推估／對應稅則：</strong><code>${escapeHtml(tf.hs_prefix)}</code> — ${escapeHtml(tf.category_title)} <span class="muted">(${escapeHtml(tf.match_method)})</span></div>
          <div style="margin-top:4px;"><strong>適用欄別與參考稅率：</strong>${escapeHtml(tf.tariff_column)} ｜ <strong>${escapeHtml(tf.column1_display)}</strong></div>
          <div class="finding-basis" style="margin-top:4px;">${escapeHtml(tf.import_reg_hint)}</div>
          ${taxTable}
          <ul style="margin:8px 0 0;padding-left:18px;font-size:12.5px;">${lawList}<li>${escapeHtml(te.de_minimis_note || "")}</li></ul>
        </div>`;
    } else {
      $("twTariffBox").innerHTML = "";
    }

    // Screening summary
    const scr = ev.screening || {};
    const warnHtml = (scr.warnings || []).map((w) => `<div class="pill pill-warn" style="display:block;border-radius:8px;margin-bottom:6px;">${escapeHtml(w)}</div>`).join("");
    const resHtml = (scr.results || [])
      .map((r) => {
        const mHtml = (r.matches || [])
          .slice(0, 3)
          .map((m) => `<div>→ [${escapeHtml(m.jurisdiction)} / ${escapeHtml(m.list_type)}] ${escapeHtml(m.entry_name)} (相似度 ${m.score})：${escapeHtml(m.guidance)}</div>`)
          .join("");
        return `<div class="finding-item">
          <span class="badge badge-${escapeHtml(r.highest_severity)}">${escapeHtml(r.highest_severity)}</span>
          <strong>${escapeHtml(r.query_name)}</strong> (${escapeHtml(r.role)})
          ${mHtml || '<div class="muted">本機資料庫未命中</div>'}
        </div>`;
      })
      .join("");
    $("screeningSummaryBox").innerHTML = `<h3>對象與物流商名單比對摘要</h3>${warnHtml}${resHtml || '<div class="muted">無對象資料</div>'}`;

    // Checklist
    $("checklistBox").innerHTML =
      `<h3>行動建議與 5 年內控檢核清單</h3><ul>` +
      (ev.action_checklist || []).map((a) => `<li>${escapeHtml(a)}</li>`).join("") +
      `</ul><p class="muted">${escapeHtml(ev.disclaimer)}</p>`;
  }

  $("reviewForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = collectPayload();
    state.lastPayload = payload;
    const resp = await fetch("/api/review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ payload, save_report: $("saveReportCheck").checked }),
    });
    const data = await resp.json();
    if (data.ok) {
      renderReviewResult(data);
      refreshHealth();
    } else {
      alert(data.error || "審查失敗");
    }
  });

  $("aiAnalyzeBtn").addEventListener("click", async () => {
    if (!state.lastPayload || !state.lastEvaluation) return;
    const btn = $("aiAnalyzeBtn");
    btn.disabled = true;
    btn.textContent = "AI 分析中...";
    try {
      const resp = await fetch("/api/ai-review", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          payload: state.lastPayload,
          evaluation: state.lastEvaluation,
          api_key: localStorage.getItem("gemini_api_key") || "",
          model: localStorage.getItem("gemini_model") || "gemini-2.5-flash",
        }),
      });
      const data = await resp.json();
      $("aiAnalysisBox").classList.remove("hidden");
      if (data.ok) {
        $("aiAnalysisBox").innerHTML = `<h3>Gemini AI 深度補充分析 (${escapeHtml(data.model)})</h3><div class="md-pre">${escapeHtml(data.analysis)}</div>`;
        state.lastMarkdown += `\n\n---\n\n## AI 深度補充合規分析\n\n${data.analysis}\n`;
      } else {
        $("aiAnalysisBox").innerHTML = `<div class="pill pill-warn" style="display:block;border-radius:8px;">${escapeHtml(data.error)}</div>`;
      }
    } finally {
      btn.disabled = false;
      btn.textContent = "Gemini AI 深度分析";
    }
  });

  function downloadText(filename, text) {
    const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  $("downloadMdBtn").addEventListener("click", () => {
    if (!state.lastMarkdown) return;
    downloadText("compliance-review-report.md", state.lastMarkdown);
  });
  $("printBtn").addEventListener("click", () => window.print());

  // Tab 2: Screening
  $("runScreenBtn").addEventListener("click", async () => {
    const role = $("screenRole").value;
    const names = $("screenInput").value
      .split(/\r?\n/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (!names.length) return;
    const resp = await fetch("/api/screen", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ queries: names.map((name) => ({ name, role })) }),
    });
    const data = await resp.json();
    const warns = (data.warnings || []).map((w) => `<div class="pill pill-warn" style="display:block;border-radius:8px;margin-bottom:8px;">${escapeHtml(w)}</div>`).join("");
    const rows = (data.results || [])
      .map((r) => {
        const matchesHtml = (r.matches || [])
          .map(
            (m) => `<div class="finding-item">
              <span class="badge badge-${escapeHtml(m.severity)}">${escapeHtml(m.jurisdiction)} · ${escapeHtml(m.list_type)}</span>
              <strong>${escapeHtml(m.entry_name)}</strong> (相似度 ${m.score})
              <div>${escapeHtml(m.guidance)}</div>
              ${m.remarks ? `<div class="finding-basis">${escapeHtml(m.remarks)}</div>` : ""}
            </div>`
          )
          .join("");
        return `<div class="jur-card" style="margin-bottom:10px;">
          <div class="jur-card-head">
            <strong>${escapeHtml(r.query_name)} (${escapeHtml(r.role)})</strong>
            <span class="badge badge-${escapeHtml(r.highest_severity)}">${escapeHtml(r.highest_severity)} (命中 ${r.hit_count})</span>
          </div>
          ${matchesHtml || '<div class="muted">本機清單未命中</div>'}
        </div>`;
      })
      .join("");
    $("screenResultsBox").className = "";
    $("screenResultsBox").innerHTML = warns + rows;
  });

  $("syncCslBtn").addEventListener("click", async () => {
    const btn = $("syncCslBtn");
    btn.disabled = true;
    btn.textContent = "下載同步中...";
    try {
      const resp = await fetch("/api/lists/sync-us-csl", { method: "POST", body: "{}" });
      const data = await resp.json();
      $("listMgmtMsg").textContent = data.ok
        ? `同步成功！共載入 ${data.row_count} 筆美國官方 CSL 紀錄 (${data.synced_at})`
        : data.error;
      refreshHealth();
    } finally {
      btn.disabled = false;
      btn.textContent = "線上同步美國官方 CSL 名單";
    }
  });

  $("importListBtn").addEventListener("click", async () => {
    const file = $("importListFile").files[0];
    if (!file) {
      $("listMgmtMsg").textContent = "請先選擇 CSV 或 JSON 檔案。";
      return;
    }
    const content = await file.text();
    const resp = await fetch("/api/lists/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        filename: file.name,
        jurisdiction: $("importJur").value,
        content,
      }),
    });
    const data = await resp.json();
    $("listMgmtMsg").textContent = data.ok
      ? `已匯入 ${data.imported_count} 筆紀錄至 ${data.jurisdiction} 自訂名單！`
      : data.error;
    refreshHealth();
  });

  // Tab 3: KB
  function renderEccnTable(filter = "") {
    const codes = (state.kb?.eccn_catalog?.codes || []).filter((c) => {
      const hay = `${c.code} ${c.category} ${c.summary_zh} ${c.key_specs_note} ${c.cn_dual_use_code}`.toLowerCase();
      return hay.includes(filter.toLowerCase());
    });
    $("eccnTableWrap").innerHTML = `<table>
      <thead><tr><th>編碼</th><th>法域與分類</th><th>管制重點與電子零件說明</th><th>風險</th></tr></thead>
      <tbody>
        ${codes
          .map(
            (c) => `<tr>
              <td><strong>${escapeHtml(c.code)}</strong></td>
              <td>${escapeHtml(c.jurisdiction)}<br/><span class="muted">${escapeHtml(c.category)}</span></td>
              <td>${escapeHtml(c.summary_zh)}<div class="finding-basis">${escapeHtml(c.key_specs_note)}</div></td>
              <td><span class="badge badge-${escapeHtml(c.risk_level)}">${escapeHtml(c.risk_level)}</span></td>
            </tr>`
          )
          .join("")}
      </tbody>
    </table>`;
  }

  async function loadKb() {
    const resp = await fetch("/api/kb");
    state.kb = await resp.json();
    renderEccnTable("");
    const articles = state.kb.articles || [];
    $("kbList").innerHTML = articles
      .map((a, idx) => `<button class="kb-item ${idx === 0 ? "active" : ""}" data-aid="${escapeHtml(a.id)}">${escapeHtml(a.title)}</button>`)
      .join("");
    if (articles.length) $("kbArticleBody").textContent = articles[0].content;
    document.querySelectorAll(".kb-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".kb-item").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        const found = articles.find((a) => a.id === btn.dataset.aid);
        if (found) $("kbArticleBody").textContent = found.content;
      });
    });
  }

  $("eccnSearch").addEventListener("input", (e) => renderEccnTable(e.target.value));

  // Tab 4: Archive
  async function loadArchive() {
    const resp = await fetch("/api/reports");
    const data = await resp.json();
    const reports = data.reports || [];
    if (!reports.length) {
      $("archiveTableWrap").innerHTML = '<div class="empty-state">尚無歸檔報告。完成審查後會自動保存於此處以滿足 5 年內控要求。</div>';
      return;
    }
    $("archiveTableWrap").innerHTML = `<table>
      <thead><tr><th>案件編號</th><th>案件標題</th><th>ECCN / 目的國</th><th>風險等級</th><th>保存期限 (5年)</th><th>操作</th></tr></thead>
      <tbody>
        ${reports
          .map(
            (r) => `<tr>
              <td><code>${escapeHtml(r.case_id)}</code></td>
              <td>${escapeHtml(r.case_title)}</td>
              <td>${escapeHtml(r.eccn || "-")} → ${escapeHtml(r.destination || "-")}</td>
              <td><span class="badge badge-${escapeHtml(r.overall_risk)}">${escapeHtml(r.overall_risk)}</span></td>
              <td>${escapeHtml(r.retention_until)}</td>
              <td><button class="btn btn-sm btn-outline view-report-btn" data-cid="${escapeHtml(r.case_id)}">檢視</button></td>
            </tr>`
          )
          .join("")}
      </tbody>
    </table>`;

    document.querySelectorAll(".view-report-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const resp2 = await fetch(`/api/reports/${encodeURIComponent(btn.dataset.cid)}`);
        const rdata = await resp2.json();
        if (rdata.ok) {
          state.archiveViewingMarkdown = rdata.markdown;
          state.archiveViewingName = `${rdata.entry.case_id}.md`;
          $("archivePreviewTitle").textContent = `${rdata.entry.case_id} — ${rdata.entry.case_title}`;
          $("archivePreviewBody").textContent = rdata.markdown;
          $("archivePreviewCard").classList.remove("hidden");
        }
      });
    });
  }

  $("refreshArchiveBtn").addEventListener("click", loadArchive);
  $("archiveDownloadBtn").addEventListener("click", () => {
    if (state.archiveViewingMarkdown) downloadText(state.archiveViewingName, state.archiveViewingMarkdown);
  });

  // AI Key Modal
  $("openAiKeyBtn").addEventListener("click", () => {
    $("geminiKeyInput").value = localStorage.getItem("gemini_api_key") || "";
    $("geminiModelInput").value = localStorage.getItem("gemini_model") || "gemini-2.5-flash";
    $("aiKeyModal").classList.remove("hidden");
  });
  $("closeAiModalBtn").addEventListener("click", () => $("aiKeyModal").classList.add("hidden"));
  $("saveAiKeyBtn").addEventListener("click", () => {
    localStorage.setItem("gemini_api_key", $("geminiKeyInput").value.trim());
    localStorage.setItem("gemini_model", $("geminiModelInput").value.trim() || "gemini-2.5-flash");
    $("aiKeyModal").classList.add("hidden");
  });

  async function refreshHealth() {
    try {
      const resp = await fetch("/api/health");
      const data = await resp.json();
      const s = data.sync_status || {};
      const pill = $("cslStatusPill");
      if (s.us_csl_synced) {
        pill.className = "pill pill-ok";
        pill.textContent = `美國 CSL：已同步 (${s.us_csl_count} 筆)`;
      } else {
        pill.className = "pill pill-warn";
        pill.textContent = "美國 CSL：尚未同步（點第 2 頁籤同步）";
      }
      $("reportCountPill").textContent = `5 年歸檔：${data.report_count || 0} 件`;
    } catch {
      // ignore
    }
  }

  // Initialize
  addPartyRow({ role: "end_user", country: "CN" });
  addPartyRow({ role: "logistics", country: "TW" });
  refreshHealth();
})();

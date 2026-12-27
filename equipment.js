// ArogyaX Equipment Reliability UI: seller panel, admin safety dashboard,
// technician portal, listing detail summary and public verification page.
// All scores/statuses come from the server; this file never calculates them.
(function () {
  const API = window.ArogyaAPI;
  const TXT = {
    en: {
      title: "Equipment Reliability & Safety Verification",
      sub: "Evidence-based condition and performance checks. A score is not a medical certificate or clinical advice.",
      register: "Register equipment",
      register_sub: "Add manufacturer details, purchase date and accessories. Link it to one of your listings.",
      listing: "Listing",
      standalone: "Standalone (no listing yet)",
      category: "Category",
      name: "Equipment name",
      manufacturer: "Manufacturer",
      model: "Model number",
      serial: "Serial number",
      purchase: "Purchase / manufacturing date",
      accessories: "Accessories included",
      usage: "Previous usage details",
      qr: "QR verification",
      open_verify: "Open verification page",
      request_inspection: "Request technician inspection",
      inspection_open: "Inspection already open",
      maintenance: "Add maintenance / service record",
      maintenance_type: "Record type",
      service_date: "Service date",
      provider: "Service provider",
      description: "Description",
      components: "Components replaced",
      save_maintenance: "Save maintenance record",
      upload: "Upload evidence / corrective action",
      upload_kind: "File kind",
      upload_btn: "Upload file",
      ai_scan: "Run AI visual scan (AI-assisted)",
      ai_result: "AI-assisted visual report",
      refresh: "Refresh",
      loading: "Loading…",
      none: "No equipment registered yet.",
      score: "Reliability score",
      not_scored: "Not scored yet",
      verified_level: "Verification level",
      score_breakdown: "Score breakdown",
      earned: "Earned",
      missing: "Missing evidence",
      warnings: "Safety warnings",
      last_inspection: "Latest verified inspection",
      next_due: "Next inspection due",
      inspections: "Inspections",
      failed_tests: "Failed tests",
      no_score_verified: "Donor-declared / not yet verified",
      unverified_note: "Not verified. Requests may be blocked if inspection is overdue.",
      admin_title: "Equipment Safety & Reliability Dashboard",
      dash: "Dashboard",
      profiles: "Equipment",
      inspections_tab: "Inspections",
      techs: "Technicians",
      alerts: "Safety alerts",
      tools: "Instruments & templates",
      total_eq: "Registered equipment",
      verified_eq: "Verified equipment",
      pending_insp: "Pending inspections",
      failed_insp: "Failed inspections",
      quarantined: "Quarantined",
      due: "Inspections due",
      pending_tech: "Technician requests",
      active_alerts: "Verified alerts",
      score_dist: "Reliability score distribution",
      cat_cond: "Category-wise condition",
      owner: "Owner",
      status: "Status",
      actions: "Actions",
      assign: "Assign",
      approve: "Approve",
      reject: "Reject",
      retest: "Request additional testing",
      reason_ph: "Reason or instruction",
      quarantine_btn: "Quarantine",
      release_btn: "Release quarantine",
      retire_btn: "Retire",
      corrective_ph: "Documented corrective action",
      release_note_ph: "Release note (optional)",
      verify_btn: "Verify",
      suspend_btn: "Suspend",
      reinstate_btn: "Reinstate",
      docs: "Documents",
      new_alert: "Create recall / safety alert",
      alert_title: "Alert title",
      model_pattern: "Model pattern",
      serial_start: "Serial from",
      serial_end: "Serial to",
      alert_desc: "Alert description",
      source_name: "Verified source name",
      source_url: "Source URL",
      publication_date: "Publication date",
      severity: "Severity",
      create_alert: "Save alert draft",
      verify_alert: "Verify & notify",
      archive_alert: "Archive",
      new_instrument: "Add test instrument",
      instrument_type: "Instrument type",
      calibration_due: "Calibration due date",
      add_calibration: "Record calibration",
      templates: "Inspection templates & validity",
      validity_days: "Validity (days)",
      weights: "Scoring weights",
      save_template: "Save template",
      tech_title: "Technician Portal",
      tech_apply: "Apply as technician",
      qualification: "Qualification",
      cert_body: "Certification body",
      license: "License number",
      experience: "Years of experience",
      specializations: "Specializations",
      service_area: "Service area",
      bio: "Short profile",
      apply_btn: "Submit application",
      upload_doc: "Upload credential document",
      doc_type: "Document type",
      my_inspections: "Assigned inspections",
      start: "Start inspection",
      save_results: "Save results",
      submit_inspection: "Submit inspection",
      measured: "Measured value",
      unit: "Unit",
      instrument: "Instrument",
      select_instrument: "Select calibrated instrument",
      remarks: "Remarks",
      evidence: "Evidence (optional)",
      test: "Test",
      expected: "Expected / procedure",
      result: "Result",
      save_profile: "Save profile",
      logout: "Logout",
      sign_in: "Sign in",
      no_inspections: "No inspections assigned yet.",
      status_UNVERIFIED: "Unverified",
      status_INSPECTION_PENDING: "Inspection pending",
      status_VERIFIED: "Verified",
      status_INSPECTION_DUE: "Inspection due",
      status_QUARANTINED: "Quarantined",
      status_REINSPECTION_REQUIRED: "Reinspection required",
      status_RETIRED: "Retired",
      level_UNVERIFIED: "Unverified",
      level_DONOR_DECLARED: "Donor-declared",
      level_AI_ASSISTED: "AI-assisted",
      level_PENDING_ADMIN_REVIEW: "Technician submitted – awaiting admin review",
      level_TECHNICIAN_SUBMITTED: "Technician submitted – awaiting admin review",
      level_ADMIN_REVIEWED: "Technician verified + admin reviewed",
      no_changes: "Done.",
      disclaimer: "AI visual checks are AI-assisted and need human review. Photos never prove operational safety. Reliability scores are evidence-based indicators, not clinical suitability recommendations or medical certification."
    },
    hi: {
      title: "उपकरण विश्वसनीयता और सुरक्षा सत्यापन",
      sub: "प्रमाण-आधारित स्थिति और प्रदर्शन जाँच। स्कोर चिकित्सा प्रमाणपत्र या नैदानिक सलाह नहीं है।",
      register: "उपकरण दर्ज करें",
      register_sub: "निर्माता विवरण, खरीद तिथि और सहायक उपकरण जोड़ें। इसे अपनी एक लिस्टिंग से जोड़ें।",
      listing: "लिस्टिंग",
      standalone: "अलग (अभी कोई लिस्टिंग नहीं)",
      category: "श्रेणी",
      name: "उपकरण का नाम",
      manufacturer: "निर्माता",
      model: "मॉडल नंबर",
      serial: "सीरियल नंबर",
      purchase: "खरीद / निर्माण तिथि",
      accessories: "शामिल सहायक उपकरण",
      usage: "पिछले उपयोग की जानकारी",
      qr: "QR सत्यापन",
      open_verify: "सत्यापन पृष्ठ खोलें",
      request_inspection: "तकनीशियन जाँच का अनुरोध करें",
      inspection_open: "जाँच पहले से खुली है",
      maintenance: "रखरखाव / सर्विस रिकॉर्ड जोड़ें",
      maintenance_type: "रिकॉर्ड प्रकार",
      service_date: "सर्विस तिथि",
      provider: "सर्विस प्रदाता",
      description: "विवरण",
      components: "बदले गए पुर्जे",
      save_maintenance: "रखरखाव रिकॉर्ड सहेजें",
      upload: "प्रमाण / सुधारात्मक कार्रवाई अपलोड करें",
      upload_kind: "फ़ाइल प्रकार",
      upload_btn: "फ़ाइल अपलोड करें",
      ai_scan: "AI दृश्य जाँच चलाएँ (AI-सहायित)",
      ai_result: "AI-सहायित दृश्य रिपोर्ट",
      refresh: "रिफ़्रेश",
      loading: "लोड हो रहा है…",
      none: "अभी कोई उपकरण दर्ज नहीं है।",
      score: "विश्वसनीयता स्कोर",
      not_scored: "अभी स्कोर नहीं",
      verified_level: "सत्यापन स्तर",
      score_breakdown: "स्कोर विवरण",
      earned: "अर्जित",
      missing: "अनुपलब्ध प्रमाण",
      warnings: "सुरक्षा चेतावनियाँ",
      last_inspection: "नवीनतम सत्यापित जाँच",
      next_due: "अगली जाँच की तारीख",
      inspections: "जाँचें",
      failed_tests: "असफल परीक्षण",
      no_score_verified: "दाता-घोषित / अभी सत्यापित नहीं",
      unverified_note: "सत्यापित नहीं। जाँच की समय-सीमा बीतने पर अनुरोध रुक सकते हैं।",
      admin_title: "उपकरण सुरक्षा और विश्वसनीयता डैशबोर्ड",
      dash: "डैशबोर्ड",
      profiles: "उपकरण",
      inspections_tab: "जाँचें",
      techs: "तकनीशियन",
      alerts: "सुरक्षा अलर्ट",
      tools: "उपकरण और टेम्पलेट",
      total_eq: "दर्ज उपकरण",
      verified_eq: "सत्यापित उपकरण",
      pending_insp: "लंबित जाँचें",
      failed_insp: "असफल जाँचें",
      quarantined: "क्वारंटीन",
      due: "जाँच देय",
      pending_tech: "तकनीशियन अनुरोध",
      active_alerts: "सत्यापित अलर्ट",
      score_dist: "स्कोर वितरण",
      cat_cond: "श्रेणीवार स्थिति",
      owner: "मालिक",
      status: "स्थिति",
      actions: "कार्रवाई",
      assign: "सौंपें",
      approve: "स्वीकृत",
      reject: "अस्वीकृत",
      retest: "अतिरिक्त परीक्षण माँगें",
      reason_ph: "कारण या निर्देश",
      quarantine_btn: "क्वारंटीन करें",
      release_btn: "क्वारंटीन हटाएँ",
      retire_btn: "रिटायर करें",
      corrective_ph: "दर्ज सुधारात्मक कार्रवाई",
      release_note_ph: "रिलीज़ नोट (वैकल्पिक)",
      verify_btn: "सत्यापित करें",
      suspend_btn: "निलंबित करें",
      reinstate_btn: "बहाल करें",
      docs: "दस्तावेज़",
      new_alert: "रिकॉल / सुरक्षा अलर्ट बनाएँ",
      alert_title: "अलर्ट शीर्षक",
      model_pattern: "मॉडल पैटर्न",
      serial_start: "सीरियल से",
      serial_end: "सीरियल तक",
      alert_desc: "अलर्ट विवरण",
      source_name: "सत्यापित स्रोत नाम",
      source_url: "स्रोत URL",
      publication_date: "प्रकाशन तिथि",
      severity: "गंभीरता",
      create_alert: "अलर्ट ड्राफ़्ट सहेजें",
      verify_alert: "सत्यापित करें और सूचित करें",
      archive_alert: "संग्रह करें",
      new_instrument: "परीक्षण उपकरण जोड़ें",
      instrument_type: "उपकरण प्रकार",
      calibration_due: "कैलिब्रेशन देय तिथि",
      add_calibration: "कैलिब्रेशन दर्ज करें",
      templates: "जाँच टेम्पलेट और वैधता",
      validity_days: "वैधता (दिन)",
      weights: "स्कोर भार",
      save_template: "टेम्पलेट सहेजें",
      tech_title: "तकनीशियन पोर्टल",
      tech_apply: "तकनीशियन के रूप में आवेदन करें",
      qualification: "योग्यता",
      cert_body: "प्रमाणन संस्था",
      license: "लाइसेंस नंबर",
      experience: "अनुभव (वर्ष)",
      specializations: "विशेषज्ञता",
      service_area: "सेवा क्षेत्र",
      bio: "संक्षिप्त प्रोफ़ाइल",
      apply_btn: "आवेदन भेजें",
      upload_doc: "प्रमाण दस्तावेज़ अपलोड करें",
      doc_type: "दस्तावेज़ प्रकार",
      my_inspections: "सौंपी गई जाँचें",
      start: "जाँच शुरू करें",
      save_results: "परिणाम सहेजें",
      submit_inspection: "जाँच जमा करें",
      measured: "मापा मान",
      unit: "इकाई",
      instrument: "उपकरण",
      select_instrument: "कैलिब्रेटेड उपकरण चुनें",
      remarks: "टिप्पणी",
      evidence: "प्रमाण (वैकल्पिक)",
      test: "परीक्षण",
      expected: "अपेक्षित / प्रक्रिया",
      result: "परिणाम",
      save_profile: "प्रोफ़ाइल सहेजें",
      logout: "लॉगआउट",
      sign_in: "साइन इन",
      no_inspections: "अभी कोई जाँच नहीं सौंपी गई।",
      status_UNVERIFIED: "असत्यापित",
      status_INSPECTION_PENDING: "जाँच लंबित",
      status_VERIFIED: "सत्यापित",
      status_INSPECTION_DUE: "जाँच देय",
      status_QUARANTINED: "क्वारंटीन",
      status_REINSPECTION_REQUIRED: "पुनः जाँच आवश्यक",
      status_RETIRED: "रिटायर",
      level_UNVERIFIED: "असत्यापित",
      level_DONOR_DECLARED: "दाता-घोषित",
      level_AI_ASSISTED: "AI-सहायित",
      level_PENDING_ADMIN_REVIEW: "तकनीशियन ने जमा किया – प्रशासक समीक्षा बाकी",
      level_TECHNICIAN_SUBMITTED: "तकनीशियन ने जमा किया – प्रशासक समीक्षा बाकी",
      level_ADMIN_REVIEWED: "तकनीशियन सत्यापित + प्रशासक समीक्षित",
      no_changes: "हो गया।",
      disclaimer: "AI दृश्य जाँचें AI-सहायित हैं और मानव समीक्षा चाहिए। फ़ोटो परिचालन सुरक्षा का प्रमाण नहीं हैं। स्कोर प्रमाण-आधारित संकेतक हैं, नैदानिक सलाह या चिकित्सा प्रमाणन नहीं।"
    }
  };

  function L(key, vars) {
    const lang = (window.ArogyaI18n && window.ArogyaI18n.getLang && window.ArogyaI18n.getLang()) || "en";
    const table = TXT[lang] || TXT.en;
    let text = table[key] !== undefined ? table[key] : (TXT.en[key] !== undefined ? TXT.en[key] : key);
    if (vars) Object.keys(vars).forEach((k) => { text = text.replace(new RegExp("\\{" + k + "\\}", "g"), String(vars[k])); });
    return text;
  }
  function esc(v) {
    return String(v === null || v === undefined ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function url(path) { return API.base + path; }
  function errText(res) { return (res && res.data && res.data.error) || ("Request failed (HTTP " + (res ? res.status : "?") + ")."); }
  function fmt(iso) { if (!iso) return "—"; const d = new Date(iso); return isNaN(d.getTime()) ? String(iso).slice(0, 10) : d.toLocaleDateString(); }
  function badge(status) {
    const cls = status === "VERIFIED" || status === "APPROVED" ? "badge-green" : status === "QUARANTINED" || status === "RETIRED" || status === "REJECTED" || status === "FAIL" ? "badge-red" : status === "INSPECTION_DUE" || status === "REINSPECTION_REQUIRED" || status === "PENDING" || status === "SUBMITTED" || status === "REQUESTED" ? "badge-amber" : "badge-slate";
    return `<span class="badge ${cls}">${esc(L("status_" + status) !== "status_" + status ? L("status_" + status) : String(status || "").replace(/_/g, " "))}</span>`;
  }
  function levelLabel(level) {
    const key = "level_" + level;
    const val = L(key);
    return val === key ? String(level || "").replace(/_/g, " ") : val;
  }
  function breakdownHtml(bd) {
    if (!bd || !bd.components) return "";
    const rows = Object.keys(bd.components).map((key) => {
      const c = bd.components[key];
      return `<tr><td>${esc(key)}</td><td>${Math.round(c.earned * 10) / 10} / ${c.max}</td><td>${esc(levelLabel(c.evidenceLevel || c.status))}</td></tr>`;
    }).join("");
    const missing = (bd.missingEvidence || []).map((m) => `<li>${esc(m)}</li>`).join("");
    const warnings = (bd.warnings || []).map((w) => `<li>${esc(w)}</li>`).join("");
    const failed = (bd.failedTests || []).map((f) => `<li>${esc(f)}</li>`).join("");
    return `<div class="eq-breakdown">
      <div class="table-wrap"><table><thead><tr><th>Component</th><th>${esc(L("earned"))}</th><th>Evidence level</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${failed ? `<strong>${esc(L("failed_tests"))}</strong><ul class="eq-list">${failed}</ul>` : ""}
      ${missing ? `<strong>${esc(L("missing"))}</strong><ul class="eq-list">${missing}</ul>` : ""}
      ${warnings ? `<strong>${esc(L("warnings"))}</strong><ul class="eq-list">${warnings}</ul>` : ""}
      <p class="muted" style="margin:6px 0 0">${esc(bd.disclaimer || "")}</p>
    </div>`;
  }
  function aiReportHtml(report) {
    if (!report) return "";
    const flags = report.gemini && report.gemini.available
      ? (report.gemini.photos || []).map((p) => `<li>Photo ${esc(p.index)}: ${Object.keys(p).filter((k) => k !== "index" && k !== "notes" && p[k] === true).map((k) => esc(k)).join(", ") || "no visible issue flagged"}${p.notes ? " — " + esc(p.notes) : ""}</li>`).join("")
      : `<li>Gemini vision: ${esc(report.gemini ? report.gemini.status + " — " + report.gemini.reason : "unavailable")}</li>`;
    const yolo = report.yolo && report.yolo.available
      ? (report.yolo.components || []).map((c) => `<li>${esc(c.photo)}: ${(c.detections || []).map((d) => esc(d.label) + " (" + d.confidence + ")").join(", ") || "no trained class detected"}</li>`).join("")
      : `<li>YOLO: ${esc(report.yolo ? report.yolo.status + " — " + report.yolo.reason : "unavailable")}</li>`;
    const comparisons = (report.opencv && report.opencv.comparisons || []).map((c) => `<li>${esc(c.type.replace(/_/g, " "))}: similarity ${c.similarity}${c.changed ? " (change detected)" : ""} — ${esc(c.note || "")}</li>`).join("");
    return `<div class="eq-ai"><span class="badge badge-blue">${esc(report.label || "AI-ASSISTED")}</span>
      <p class="muted" style="margin:6px 0">${esc(report.disclaimer || L("disclaimer"))}</p>
      <ul class="eq-list">${flags}${comparisons}</ul>${yolo ? `<ul class="eq-list">${yolo}</ul>` : ""}</div>`;
  }

  const state = {
    seller: null, sellerOpen: null, sellerMsg: null,
    adminTab: "dashboard", adminData: {}, adminMsg: null, adminLoading: false,
    tech: null, techInspection: null, techChecklist: null, instruments: [], techMsg: null, techLoading: false
  };

  // ---------------- Seller / owner panel ----------------
  async function loadSeller() {
    const res = await API.get("/api/equipment/my");
    if (res.ok) state.seller = res.data;
    else state.seller = { items: [], categories: [], error: errText(res) };
    renderSellerPanel();
  }
  function renderSellerPanel() {
    const root = document.getElementById("equipment-seller-root");
    if (!root) return;
    if (!state.seller) {
      root.innerHTML = `<div class="card card-pad">${esc(L("loading"))}</div>`;
      loadSeller();
      return;
    }
    const s = state.seller;
    const me = window.ArogyaStore ? window.ArogyaStore.getLoggedInUser() : null;
    const myListings = (window.ArogyaStore ? window.ArogyaStore.getState().listings : []).filter((l) => me && l.sellerId === me.id);
    const linked = new Set(s.items.map((x) => x.listingId).filter(Boolean));
    const freeListings = myListings.filter((l) => !linked.has(l.id));
    const cats = s.categories || [];

    const cards = s.items.length ? s.items.map((eq) => {
      const active = (eq.activeInspections || [])[0];
      const bd = eq.scoreBreakdown || {};
      const warnings = (bd.warnings || []).map((w) => `<li>${esc(w)}</li>`).join("");
      return `<div class="card card-pad eq-card">
        <div class="between" style="flex-wrap:wrap;gap:8px">
          <div><h3 style="margin:0">${esc(eq.name)}</h3>
            <div class="muted">${esc(eq.manufacturer || "—")} ${eq.modelNumber ? "· " + esc(eq.modelNumber) : ""} ${eq.serialNumber ? "· S/N " + esc(eq.serialNumber) : ""}</div>
          </div>
          <div class="row">${badge(eq.status)}<span class="badge badge-slate">${esc(levelLabel(eq.verificationLevel))}</span></div>
        </div>
        ${eq.blockReason ? `<div class="banner banner-warning" style="margin:8px 0">${esc(eq.blockReason)}</div>` : ""}
        <div class="eq-grid">
          <div>
            <div class="eq-label">${esc(L("score"))}</div>
            <div class="eq-score">${eq.reliabilityScore != null ? esc(eq.reliabilityScore) + "/100" : esc(L("not_scored"))}</div>
            ${eq.verificationLevel !== "ADMIN_REVIEWED" ? `<div class="muted" style="font-size:0.78rem">${esc(L("no_score_verified"))}</div>` : ""}
            <div class="muted" style="font-size:0.82rem;margin-top:6px">${esc(L("last_inspection"))}: ${fmt(eq.lastVerifiedAt)}<br/>${esc(L("next_due"))}: ${fmt(eq.nextInspectionDueAt)}</div>
            ${warnings ? `<strong style="font-size:0.84rem">${esc(L("warnings"))}</strong><ul class="eq-list">${warnings}</ul>` : ""}
          </div>
          <div>
            <div class="eq-label">${esc(L("qr"))}</div>
            <img class="eq-qr" src="${esc(url(eq.qrImageUrl))}" alt="QR code for ${esc(eq.name)}" />
            <div><a class="btn btn-sm btn-secondary" target="_blank" rel="noopener" href="${esc(eq.verifyUrl)}">${esc(L("open_verify"))}</a></div>
          </div>
        </div>
        <div class="row" style="margin-top:10px;flex-wrap:wrap">
          <button class="btn btn-sm btn-primary" data-eq-request="${esc(eq.id)}" ${active ? "disabled" : ""}>${esc(active ? L("inspection_open") : L("request_inspection"))}</button>
          <button class="btn btn-sm btn-secondary" data-eq-scan="${esc(eq.id)}">${esc(L("ai_scan"))}</button>
          <button class="btn btn-sm btn-secondary" data-eq-refresh="${esc(eq.id)}">${esc(L("refresh"))}</button>
        </div>
        ${active ? `<div class="muted" style="margin-top:6px">Inspection: ${badge(active.status)} ${esc(active.technicianName || "")}</div>` : ""}
        ${(eq.inspections || []).length ? `<details style="margin-top:8px"><summary>${esc(L("inspections"))} (${eq.inspections.length})</summary>
          <div class="table-wrap"><table><thead><tr><th>Status</th><th>Round</th><th>Technician</th><th>Submitted</th><th>Review note</th></tr></thead><tbody>
          ${eq.inspections.map((i) => `<tr><td>${badge(i.status)}</td><td>${i.round}</td><td>${esc(i.technicianName || "—")}</td><td>${fmt(i.submittedAt)}</td><td>${esc(i.adminNotes || "")}</td></tr>`).join("")}
          </tbody></table></div></details>` : ""}
        ${bd.components ? `<details style="margin-top:8px"><summary>${esc(L("score_breakdown"))}</summary>${breakdownHtml(bd)}</details>` : ""}
        <details style="margin-top:8px"><summary>${esc(L("maintenance"))}</summary>
          <form class="eq-form" data-eq-maintenance="${esc(eq.id)}">
            <label>${esc(L("maintenance_type"))}<select name="eventType" class="select"><option value="SERVICE">Service</option><option value="REPAIR">Repair</option><option value="COMPONENT">Component replaced</option><option value="PURCHASE">Purchase</option><option value="OTHER">Other</option></select></label>
            <label>${esc(L("service_date"))}<input class="input" type="date" name="serviceDate" /></label>
            <label>${esc(L("provider"))}<input class="input" name="provider" maxlength="200" /></label>
            <label>${esc(L("description"))}<textarea class="textarea" name="description" required rows="2" maxlength="2000"></textarea></label>
            <label>${esc(L("components"))}<input class="input" name="componentsReplaced" maxlength="1000" /></label>
            <button class="btn btn-sm btn-primary" type="submit">${esc(L("save_maintenance"))}</button>
          </form>
        </details>
        <details style="margin-top:8px"><summary>${esc(L("upload"))}</summary>
          <form class="eq-form" data-eq-upload="${esc(eq.id)}" enctype="multipart/form-data">
            <label>${esc(L("upload_kind"))}<select name="kind" class="select"><option value="EVIDENCE">Evidence</option><option value="CORRECTIVE_ACTION">Corrective action</option><option value="MAINTENANCE_REPORT">Maintenance report</option><option value="OTHER">Other</option></select></label>
            <label>File<input class="input" type="file" name="file" accept="image/jpeg,image/png,image/webp,application/pdf,video/mp4" required /></label>
            <button class="btn btn-sm btn-primary" type="submit">${esc(L("upload_btn"))}</button>
          </form>
          ${(eq.attachments || []).length ? `<ul class="eq-list">${eq.attachments.map((a) => `<li><a href="${esc(url(a.url))}" target="_blank" rel="noopener">${esc(a.originalName || a.kind)}</a> <span class="muted">(${esc(a.kind)})</span></li>`).join("")}</ul>` : ""}
        </details>
        ${(eq.aiScans || []).length ? `<details style="margin-top:8px"><summary>${esc(L("ai_result"))}</summary>${aiReportHtml(eq.aiScans[0].report)}</details>` : ""}
      </div>`;
    }).join("") : `<div class="empty-state">${esc(L("none"))}</div>`;

    root.innerHTML = `<div class="eq-panel">
      <div class="between" style="flex-wrap:wrap;gap:8px">
        <div><h2 style="margin:0">${esc(L("title"))}</h2><p class="muted" style="margin:4px 0 0">${esc(L("sub"))}</p></div>
        <button class="btn btn-sm btn-secondary" id="eq-seller-refresh">${esc(L("refresh"))}</button>
      </div>
      <div class="banner banner-info" style="margin:10px 0">${esc(L("disclaimer"))}</div>
      ${state.sellerMsg ? `<div class="banner banner-info">${esc(state.sellerMsg)}</div>` : ""}
      <details class="card card-pad" style="margin:10px 0" ${s.items.length ? "" : "open"}>
        <summary><strong>${esc(L("register"))}</strong> — ${esc(L("register_sub"))}</summary>
        <form class="eq-form" id="eq-register-form">
          <label>${esc(L("listing"))}<select name="listingId" id="eq-reg-listing" class="select"><option value="">${esc(L("standalone"))}</option>${freeListings.map((l) => `<option value="${esc(l.id)}">${esc(l.title)}</option>`).join("")}</select></label>
          <label>${esc(L("category"))}<select name="categoryId" class="select">${cats.map((c) => `<option value="${esc(c.id)}">${esc(c.name)}</option>`).join("")}</select></label>
          <label>${esc(L("name"))}<input class="input" name="name" maxlength="180" /></label>
          <label>${esc(L("manufacturer"))}<input class="input" name="manufacturer" maxlength="160" /></label>
          <label>${esc(L("model"))}<input class="input" name="modelNumber" maxlength="120" /></label>
          <label>${esc(L("serial"))}<input class="input" name="serialNumber" maxlength="120" /></label>
          <label>${esc(L("purchase"))}<input class="input" type="date" name="purchaseDate" /></label>
          <label>${esc(L("accessories"))}<input class="input" name="accessories" maxlength="1000" /></label>
          <label>${esc(L("usage"))}<textarea class="textarea" name="usageHistory" rows="2" maxlength="2000"></textarea></label>
          <button class="btn btn-primary" type="submit">${esc(L("register"))}</button>
        </form>
      </details>
      <div class="eq-cards">${cards}</div>
    </div>`;
    bindSeller(root);
  }

  function bindSeller(root) {
    const refresh = root.querySelector("#eq-seller-refresh");
    if (refresh) refresh.addEventListener("click", () => loadSeller());
    root.querySelectorAll("[data-eq-request]").forEach((b) => b.addEventListener("click", async () => {
      b.disabled = true;
      const res = await API.post(`/api/equipment/${b.dataset.eqRequest}/inspection-request`, {});
      state.sellerMsg = res.ok ? "Inspection request submitted. An administrator will assign a verified technician." : errText(res);
      await loadSeller();
    }));
    root.querySelectorAll("[data-eq-scan]").forEach((b) => b.addEventListener("click", async () => {
      b.disabled = true; b.textContent = L("loading");
      const res = await API.post(`/api/equipment/${b.dataset.eqScan}/ai-scan`, {});
      state.sellerMsg = res.ok ? "AI-assisted scan saved. It needs human review and did not change the score or status." : errText(res);
      if (res.ok) state.sellerOpen = b.dataset.eqScan;
      await loadSeller();
    }));
    root.querySelectorAll("[data-eq-refresh]").forEach((b) => b.addEventListener("click", () => loadSeller()));
    const regForm = root.querySelector("#eq-register-form");
    if (regForm) {
      const listingSel = regForm.querySelector("[name=listingId]");
      const catSel = regForm.querySelector("[name=categoryId]");
      const nameField = regForm.querySelector("[name=name]");
      listingSel.addEventListener("change", () => {
        const l = window.ArogyaStore ? window.ArogyaStore.findListing(listingSel.value) : null;
        if (l) { catSel.value = l.categoryId; if (!nameField.value) nameField.value = l.title; }
      });
      regForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(regForm);
        const body = {};
        fd.forEach((v, k) => { if (String(v).trim()) body[k] = String(v).trim(); });
        const res = await API.post("/api/equipment", body);
        state.sellerMsg = res.ok ? "Equipment registered. You can now request a technician inspection." : errText(res);
        await loadSeller();
        if (window.ArogyaStore) window.ArogyaStore.init();
      });
    }
    root.querySelectorAll("[data-eq-maintenance]").forEach((form) => form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      const body = {};
      fd.forEach((v, k) => { if (String(v).trim()) body[k] = String(v).trim(); });
      const res = await API.post(`/api/equipment/${form.dataset.eqMaintenance}/maintenance`, body);
      state.sellerMsg = res.ok ? "Maintenance record added." : errText(res);
      await loadSeller();
    }));
    root.querySelectorAll("[data-eq-upload]").forEach((form) => form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      const res = await API.postForm(`/api/equipment/${form.dataset.eqUpload}/attachments`, fd);
      state.sellerMsg = res.ok ? "File uploaded securely." : errText(res);
      await loadSeller();
    }));
  }

  // ---------------- Admin dashboard ----------------
  async function loadAdmin() {
    state.adminLoading = true;
    renderAdminPanel();
    const tab = state.adminTab;
    let results;
    if (tab === "dashboard") results = await Promise.all([API.get("/api/admin/equipment/dashboard")]);
    else if (tab === "profiles") results = await Promise.all([API.get("/api/admin/equipment/profiles")]);
    else if (tab === "inspections") results = await Promise.all([API.get("/api/admin/equipment/inspections?includeResults=1"), API.get("/api/admin/equipment/technicians?status=VERIFIED")]);
    else if (tab === "technicians") results = await Promise.all([API.get("/api/admin/equipment/technicians")]);
    else if (tab === "alerts") results = await Promise.all([API.get("/api/admin/equipment/alerts")]);
    else results = await Promise.all([API.get("/api/admin/equipment/instruments"), API.get("/api/admin/equipment/templates")]);
    state.adminLoading = false;
    const failed = results.find((r) => !r.ok);
    if (failed) { state.adminMsg = errText(failed); renderAdminPanel(); return; }
    if (tab === "dashboard") state.adminData.dashboard = results[0].data;
    if (tab === "profiles") state.adminData.profiles = results[0].data.items || [];
    if (tab === "inspections") { state.adminData.inspections = results[0].data.items || []; state.adminData.verifiedTechs = results[1].data.items || []; }
    if (tab === "technicians") state.adminData.technicians = results[0].data.items || [];
    if (tab === "alerts") state.adminData.alerts = results[0].data.items || [];
    if (tab === "tools") { state.adminData.instruments = results[0].data.items || []; state.adminData.templates = results[1].data.items || []; }
    renderAdminPanel();
  }

  function renderAdminPanel() {
    const root = document.getElementById("equipment-admin-root");
    if (!root) return;
    const d = state.adminData;
    if (state.adminLoading) { root.innerHTML = `<div class="card card-pad">${esc(L("loading"))}</div>`; return; }
    const tabs = [["dashboard", "dash"], ["profiles", "profiles"], ["inspections", "inspections_tab"], ["technicians", "techs"], ["alerts", "alerts"], ["tools", "tools"]];
    let body = "";
    if (state.adminTab === "dashboard") {
      const x = d.dashboard;
      if (!x) { state.adminTab = "dashboard"; loadAdmin(); return; }
      body = `<div class="kpi-grid">
        ${[["total_eq", x.totalEquipment], ["verified_eq", x.verifiedEquipment], ["pending_insp", x.pendingInspections], ["failed_insp", x.failedInspections], ["quarantined", x.quarantinedEquipment], ["due", x.inspectionsDue], ["pending_tech", x.pendingTechnicians], ["active_alerts", x.activeSafetyAlerts]].map(([k, v]) => `<div class="kpi-card"><div class="kpi-label">${esc(L(k))}</div><div class="kpi-value">${esc(v)}</div></div>`).join("")}
      </div>
      <div class="card card-pad" style="margin-top:12px"><h3 style="margin-top:0">${esc(L("score_dist"))}</h3>
        ${(x.reliabilityScoreDistribution || []).map((r) => `<div class="between eq-bar-row"><span>${esc(r.range)}</span><div class="eq-bar"><span style="width:${x.totalEquipment ? Math.round((r.count / Math.max(1, x.totalEquipment)) * 100) : 0}%"></span></div><strong>${r.count}</strong></div>`).join("")}
      </div>
      <div class="card card-pad" style="margin-top:12px"><h3 style="margin-top:0">${esc(L("cat_cond"))}</h3>
        <div class="table-wrap"><table><thead><tr><th>Category</th><th>Total</th><th>${esc(L("verified_eq"))}</th><th>${esc(L("quarantined"))}</th><th>Unverified</th><th>Avg score</th></tr></thead><tbody>
        ${(x.categoryCondition || []).map((c) => `<tr><td>${esc(c.name)}</td><td>${c.total}</td><td>${c.verified}</td><td>${c.quarantined}</td><td>${c.unverified}</td><td>${c.averageScore != null ? c.averageScore : "—"}</td></tr>`).join("")}
        </tbody></table></div>
      </div>`;
    } else if (state.adminTab === "profiles") {
      const list = d.profiles || [];
      body = `<div class="card card-pad"><h3 style="margin-top:0">${esc(L("profiles"))}</h3>
        ${list.length ? `<div class="table-wrap"><table><thead><tr><th>Equipment</th><th>${esc(L("owner"))}</th><th>${esc(L("status"))}</th><th>Score</th><th>${esc(L("actions"))}</th></tr></thead><tbody>
        ${list.map((p) => `<tr><td><strong>${esc(p.name)}</strong><div class="muted">${esc(p.manufacturer || "")} ${esc(p.modelNumber || "")} · ${esc(p.categoryName || "")}</div></td>
          <td>${esc(p.owner ? p.owner.name : "")}<div class="muted">${esc(p.owner ? p.owner.email : "")}</div></td>
          <td>${badge(p.status)}<div class="muted">${esc(levelLabel(p.verificationLevel))}</div>${p.quarantineReason ? `<div class="muted" style="color:var(--danger,#c00)">${esc(p.quarantineReason)}</div>` : ""}</td>
          <td>${p.reliabilityScore != null ? esc(p.reliabilityScore) + "/100" : "—"}</td>
          <td><div class="eq-actions">
            ${p.scoreBreakdown && p.scoreBreakdown.components ? `<details><summary>${esc(L("score_breakdown"))}</summary>${breakdownHtml(p.scoreBreakdown)}</details>` : ""}
            ${p.status !== "QUARANTINED" && p.status !== "RETIRED" ? `<details><summary>${esc(L("quarantine_btn"))}</summary><div class="eq-inline"><input class="input" data-eq-quar-reason="${esc(p.id)}" placeholder="${esc(L("reason_ph"))}" /><button class="btn btn-sm btn-danger-outline" data-eq-quarantine="${esc(p.id)}">${esc(L("quarantine_btn"))}</button></div></details>` : ""}
            ${p.status === "QUARANTINED" ? `<details open><summary>${esc(L("release_btn"))}</summary><div class="eq-inline"><textarea class="textarea" rows="2" data-eq-corrective="${esc(p.id)}" placeholder="${esc(L("corrective_ph"))}"></textarea><input class="input" data-eq-release-note="${esc(p.id)}" placeholder="${esc(L("release_note_ph"))}" /><button class="btn btn-sm btn-primary" data-eq-release="${esc(p.id)}">${esc(L("release_btn"))}</button></div></details>` : ""}
            ${p.status !== "RETIRED" ? `<button class="btn btn-sm btn-secondary" data-eq-retire="${esc(p.id)}">${esc(L("retire_btn"))}</button>` : ""}
          </div></td></tr>`).join("")}
        </tbody></table></div>` : `<div class="empty-state">${esc(L("none"))}</div>`}
      </div>`;
    } else if (state.adminTab === "inspections") {
      const list = d.inspections || [];
      const techs = d.verifiedTechs || [];
      body = `<div class="card card-pad"><h3 style="margin-top:0">${esc(L("inspections_tab"))}</h3>
        ${list.length ? `<div class="table-wrap"><table><thead><tr><th>Equipment</th><th>Technician</th><th>${esc(L("status"))}</th><th>Results</th><th>${esc(L("actions"))}</th></tr></thead><tbody>
        ${list.map((i) => `<tr><td><strong>${esc(i.equipmentName)}</strong><div class="muted">Round ${i.round} · ${fmt(i.createdAt)}</div>${i.adminNotes ? `<div class="muted">${esc(i.adminNotes)}</div>` : ""}</td>
          <td>${esc(i.technicianName || "—")}</td>
          <td>${badge(i.status)}<div class="muted">${esc(i.equipmentStatus || "")}</div></td>
          <td>${(i.results || []).length ? `<details><summary>${i.results.length} results</summary><ul class="eq-list">${i.results.map((r) => `<li>${esc(r.testName)}: <strong>${esc(r.status)}</strong> ${esc(r.actualValue || "")} ${esc(r.unit || "")} ${r.instrumentName ? "· " + esc(r.instrumentName) : ""}</li>`).join("")}</ul></details>` : "—"}</td>
          <td><div class="eq-actions">
            ${i.status === "REQUESTED" || i.status === "ASSIGNED" ? `<div class="eq-inline"><select class="select" data-eq-assign-select="${esc(i.id)}">${techs.map((t) => `<option value="${esc(t.id)}">${esc(t.user ? t.user.name : t.id)}</option>`).join("")}</select><button class="btn btn-sm btn-primary" data-eq-assign="${esc(i.id)}" ${techs.length ? "" : "disabled"}>${esc(L("assign"))}</button></div>` : ""}
            ${i.status === "SUBMITTED" ? `<div class="eq-inline"><input class="input" data-eq-insp-reason="${esc(i.id)}" placeholder="${esc(L("reason_ph"))}" />
              <button class="btn btn-sm btn-success" data-eq-approve="${esc(i.id)}">${esc(L("approve"))}</button>
              <button class="btn btn-sm btn-danger-outline" data-eq-reject="${esc(i.id)}">${esc(L("reject"))}</button>
              <button class="btn btn-sm btn-secondary" data-eq-retest="${esc(i.id)}">${esc(L("retest"))}</button></div>` : ""}
            <a class="btn btn-sm btn-secondary" target="_blank" rel="noopener" href="${esc(url("/api/equipment/inspections/" + i.id + "/report"))}">Report JSON</a>
          </div></td></tr>`).join("")}
        </tbody></table></div>` : `<div class="empty-state">No inspections yet.</div>`}
      </div>`;
    } else if (state.adminTab === "technicians") {
      const list = d.technicians || [];
      body = `<div class="card card-pad"><h3 style="margin-top:0">${esc(L("techs"))}</h3>
        ${list.length ? `<div class="table-wrap"><table><thead><tr><th>Technician</th><th>Qualifications</th><th>${esc(L("status"))}</th><th>${esc(L("docs"))}</th><th>${esc(L("actions"))}</th></tr></thead><tbody>
        ${list.map((t) => `<tr><td><strong>${esc(t.user ? t.user.name : t.userId)}</strong><div class="muted">${esc(t.user ? t.user.email : "")}</div></td>
          <td>${esc(t.qualification)}<div class="muted">${esc(t.certificationBody || "")} ${t.licenseNumber ? "· " + esc(t.licenseNumber) : ""} · ${t.yearsExperience} yrs</div></td>
          <td>${badge(t.status)}${t.adminNotes ? `<div class="muted">${esc(t.adminNotes)}</div>` : ""}</td>
          <td>${(t.documents || []).map((doc) => `<a class="eq-doc" target="_blank" rel="noopener" href="${esc(url(doc.url))}">${esc(doc.docType.replace(/_/g, " "))} (${esc(doc.originalName)})</a>`).join("<br/>") || "—"}</td>
          <td><div class="eq-actions">
            ${t.status === "PENDING" || t.status === "REJECTED" ? `<button class="btn btn-sm btn-success" data-eq-tech-verify="${esc(t.id)}">${esc(L("verify_btn"))}</button>` : ""}
            ${t.status === "PENDING" ? `<div class="eq-inline"><input class="input" data-eq-tech-reason="${esc(t.id)}" placeholder="${esc(L("reason_ph"))}" /><button class="btn btn-sm btn-danger-outline" data-eq-tech-reject="${esc(t.id)}">${esc(L("reject"))}</button></div>` : ""}
            ${t.status === "VERIFIED" ? `<div class="eq-inline"><input class="input" data-eq-tech-reason="${esc(t.id)}" placeholder="${esc(L("reason_ph"))}" /><button class="btn btn-sm btn-danger-outline" data-eq-tech-suspend="${esc(t.id)}">${esc(L("suspend_btn"))}</button></div>` : ""}
            ${t.status === "SUSPENDED" ? `<button class="btn btn-sm btn-primary" data-eq-tech-reinstate="${esc(t.id)}">${esc(L("reinstate_btn"))}</button>` : ""}
          </div></td></tr>`).join("")}
        </tbody></table></div>` : `<div class="empty-state">No technician applications yet.</div>`}
      </div>`;
    } else if (state.adminTab === "alerts") {
      const list = d.alerts || [];
      body = `<div class="card card-pad"><h3 style="margin-top:0">${esc(L("new_alert"))}</h3>
        <form class="eq-form" id="eq-alert-form">
          <label>${esc(L("alert_title"))}<input class="input" name="title" required maxlength="200" /></label>
          <label>${esc(L("manufacturer"))}<input class="input" name="manufacturer" maxlength="160" /></label>
          <label>${esc(L("model_pattern"))}<input class="input" name="modelPattern" maxlength="160" /></label>
          <label>${esc(L("serial_start"))}<input class="input" name="serialStart" maxlength="120" /></label>
          <label>${esc(L("serial_end"))}<input class="input" name="serialEnd" maxlength="120" /></label>
          <label>${esc(L("severity"))}<select class="select" name="severity"><option value="WARNING">Warning</option><option value="CRITICAL">Critical</option><option value="INFO">Info</option></select></label>
          <label>${esc(L("publication_date"))}<input class="input" type="date" name="publicationDate" /></label>
          <label>${esc(L("source_name"))}<input class="input" name="sourceName" maxlength="200" /></label>
          <label>${esc(L("source_url"))}<input class="input" name="sourceUrl" maxlength="400" /></label>
          <label>${esc(L("alert_desc"))}<textarea class="textarea" name="description" rows="2" required maxlength="4000"></textarea></label>
          <button class="btn btn-primary" type="submit">${esc(L("create_alert"))}</button>
        </form>
        <p class="muted">Only enter verified recall information from official sources. Never invent recall data.</p>
      </div>
      <div class="card card-pad" style="margin-top:12px"><h3 style="margin-top:0">${esc(L("alerts"))}</h3>
        ${list.length ? `<div class="table-wrap"><table><thead><tr><th>Alert</th><th>Scope</th><th>Source</th><th>${esc(L("status"))}</th><th>${esc(L("actions"))}</th></tr></thead><tbody>
        ${list.map((a) => `<tr><td><strong>${esc(a.title)}</strong><div class="muted">${esc(a.description)}</div></td>
          <td>${esc(a.manufacturer || "Any maker")} ${a.modelPattern ? "· " + esc(a.modelPattern) : ""}<div class="muted">${a.serialStart || a.serialEnd ? "S/N " + esc(a.serialStart || "…") + " to " + esc(a.serialEnd || "…") : ""}</div></td>
          <td>${esc(a.sourceName || "")}<div class="muted">${esc(a.sourceUrl || "")}</div></td>
          <td>${badge(a.status)}<div class="muted">${esc(a.severity)}</div></td>
          <td><div class="eq-actions">
            ${a.status === "DRAFT" ? `<button class="btn btn-sm btn-success" data-eq-alert-verify="${esc(a.id)}">${esc(L("verify_alert"))}</button>` : ""}
            ${a.status !== "ARCHIVED" ? `<button class="btn btn-sm btn-secondary" data-eq-alert-archive="${esc(a.id)}">${esc(L("archive_alert"))}</button>` : ""}
          </div></td></tr>`).join("")}
        </tbody></table></div>` : `<div class="empty-state">No safety alerts yet.</div>`}
      </div>`;
    } else {
      const instruments = d.instruments || [];
      const templates = d.templates || [];
      body = `<div class="card card-pad"><h3 style="margin-top:0">${esc(L("new_instrument"))}</h3>
        <form class="eq-form" id="eq-instrument-form">
          <label>${esc(L("name"))}<input class="input" name="name" required maxlength="160" /></label>
          <label>${esc(L("instrument_type"))}<input class="input" name="instrumentType" maxlength="120" /></label>
          <label>${esc(L("serial"))}<input class="input" name="serialNumber" maxlength="120" /></label>
          <button class="btn btn-primary" type="submit">${esc(L("new_instrument"))}</button>
        </form>
      </div>
      <div class="card card-pad" style="margin-top:12px"><h3 style="margin-top:0">Instruments</h3>
        ${instruments.length ? instruments.map((inst) => `<div class="eq-card" style="margin-bottom:8px">
          <strong>${esc(inst.name)}</strong> <span class="muted">${esc(inst.instrumentType || "")} · S/N ${esc(inst.serialNumber || "—")}</span>
          ${inst.calibrationValid ? `<span class="badge badge-green">Calibrated until ${fmt(inst.calibrationDueAt)}</span>` : `<span class="badge badge-red">Calibration expired / missing</span>`}
          <form class="eq-form" data-eq-calibrate="${esc(inst.id)}">
            <label>${esc(L("calibration_due"))}<input class="input" type="date" name="calibrationDueAt" required /></label>
            <label>${esc(L("provider"))}<input class="input" name="provider" maxlength="200" /></label>
            <button class="btn btn-sm btn-primary" type="submit">${esc(L("add_calibration"))}</button>
          </form>
        </div>`).join("") : `<div class="empty-state">No instruments registered yet. Technicians need calibrated instruments for measured tests.</div>`}
      </div>
      <div class="card card-pad" style="margin-top:12px"><h3 style="margin-top:0">${esc(L("templates"))}</h3>
        ${templates.map((t) => `<details class="eq-card" style="margin-bottom:8px"><summary><strong>${esc(t.name)}</strong> · ${t.tests.length} tests · ${esc(L("validity_days"))}: ${t.validityDays}</summary>
          <div class="muted" style="margin:6px 0">${t.tests.map((x) => esc(x.name) + (x.critical ? " (critical)" : "")).join(" · ")}</div>
          <form class="eq-form" data-eq-template="${esc(t.categoryId)}">
            <label>${esc(L("validity_days"))}<input class="input" type="number" min="1" max="3650" name="validityDays" value="${esc(t.validityDays)}" /></label>
            ${Object.keys(t.weights).map((k) => `<label>${esc(k)} weight<input class="input" type="number" min="0" max="100" step="1" name="w_${esc(k)}" value="${esc(t.weights[k])}" /></label>`).join("")}
            <button class="btn btn-sm btn-primary" type="submit">${esc(L("save_template"))}</button>
          </form>
        </details>`).join("")}
      </div>`;
    }
    root.innerHTML = `<div class="eq-panel">
      <h2 style="margin:0 0 8px">${esc(L("admin_title"))}</h2>
      <div class="subtabs" style="margin-bottom:10px">${tabs.map(([id, key]) => `<button class="subtab ${state.adminTab === id ? "active" : ""}" data-eq-adm-tab="${id}">${esc(L(key))}</button>`).join("")}</div>
      ${state.adminMsg ? `<div class="banner banner-warning">${esc(state.adminMsg)}</div>` : ""}
      ${body}
    </div>`;
    bindAdmin(root);
  }

  function bindAdmin(root) {
    root.querySelectorAll("[data-eq-adm-tab]").forEach((b) => b.addEventListener("click", () => {
      state.adminTab = b.dataset.eqAdmTab; state.adminMsg = null; state.adminData[b.dataset.eqAdmTab] = state.adminData[b.dataset.eqAdmTab]; loadAdmin();
    }));
    const reload = async (msg) => { state.adminMsg = msg; await loadAdmin(); };
    root.querySelectorAll("[data-eq-assign]").forEach((b) => b.addEventListener("click", async () => {
      const sel = root.querySelector(`[data-eq-assign-select="${b.dataset.eqAssign}"]`);
      const res = await API.put(`/api/admin/equipment/inspections/${b.dataset.eqAssign}/assign`, { technicianId: sel ? sel.value : "" });
      await reload(res.ok ? "Technician assigned." : errText(res));
    }));
    root.querySelectorAll("[data-eq-approve]").forEach((b) => b.addEventListener("click", async () => {
      const res = await API.put(`/api/admin/equipment/inspections/${b.dataset.eqApprove}/approve`);
      await reload(res.ok ? "Inspection approved. Score saved." : errText(res));
    }));
    root.querySelectorAll("[data-eq-reject]").forEach((b) => b.addEventListener("click", async () => {
      const input = root.querySelector(`[data-eq-insp-reason="${b.dataset.eqReject}"]`);
      const res = await API.put(`/api/admin/equipment/inspections/${b.dataset.eqReject}/reject`, { reason: input ? input.value : "" });
      await reload(res.ok ? "Inspection rejected." : errText(res));
    }));
    root.querySelectorAll("[data-eq-retest]").forEach((b) => b.addEventListener("click", async () => {
      const input = root.querySelector(`[data-eq-insp-reason="${b.dataset.eqRetest}"]`);
      const res = await API.put(`/api/admin/equipment/inspections/${b.dataset.eqRetest}/request-retest`, { reason: input ? input.value : "" });
      await reload(res.ok ? "Additional testing requested." : errText(res));
    }));
    root.querySelectorAll("[data-eq-quarantine]").forEach((b) => b.addEventListener("click", async () => {
      const input = root.querySelector(`[data-eq-quar-reason="${b.dataset.eqQuarantine}"]`);
      const res = await API.put(`/api/admin/equipment/profiles/${b.dataset.eqQuarantine}/quarantine`, { reason: input ? input.value : "" });
      await reload(res.ok ? "Equipment quarantined." : errText(res));
    }));
    root.querySelectorAll("[data-eq-release]").forEach((b) => b.addEventListener("click", async () => {
      const id = b.dataset.eqRelease;
      const actionEl = root.querySelector(`[data-eq-corrective="${id}"]`);
      const noteEl = root.querySelector(`[data-eq-release-note="${id}"]`);
      const res = await API.put(`/api/admin/equipment/profiles/${id}/release-quarantine`, { correctiveAction: actionEl ? actionEl.value : "", releaseNote: noteEl ? noteEl.value : "" });
      await reload(res.ok ? "Quarantine released." : errText(res));
    }));
    root.querySelectorAll("[data-eq-retire]").forEach((b) => b.addEventListener("click", async () => {
      const res = await API.put(`/api/admin/equipment/profiles/${b.dataset.eqRetire}/retire`);
      await reload(res.ok ? "Equipment retired." : errText(res));
    }));
    root.querySelectorAll("[data-eq-tech-verify]").forEach((b) => b.addEventListener("click", async () => {
      const res = await API.put(`/api/admin/equipment/technicians/${b.dataset.eqTechVerify}/verify`);
      await reload(res.ok ? "Technician verified." : errText(res));
    }));
    root.querySelectorAll("[data-eq-tech-reject]").forEach((b) => b.addEventListener("click", async () => {
      const input = root.querySelector(`[data-eq-tech-reason="${b.dataset.eqTechReject}"]`);
      const res = await API.put(`/api/admin/equipment/technicians/${b.dataset.eqTechReject}/reject`, { reason: input ? input.value : "" });
      await reload(res.ok ? "Technician rejected." : errText(res));
    }));
    root.querySelectorAll("[data-eq-tech-suspend]").forEach((b) => b.addEventListener("click", async () => {
      const input = root.querySelector(`[data-eq-tech-reason="${b.dataset.eqTechSuspend}"]`);
      const res = await API.put(`/api/admin/equipment/technicians/${b.dataset.eqTechSuspend}/suspend`, { reason: input ? input.value : "" });
      await reload(res.ok ? "Technician suspended." : errText(res));
    }));
    root.querySelectorAll("[data-eq-tech-reinstate]").forEach((b) => b.addEventListener("click", async () => {
      const res = await API.put(`/api/admin/equipment/technicians/${b.dataset.eqTechReinstate}/reinstate`);
      await reload(res.ok ? "Technician reinstated." : errText(res));
    }));
    root.querySelectorAll("[data-eq-alert-verify]").forEach((b) => b.addEventListener("click", async () => {
      const res = await API.put(`/api/admin/equipment/alerts/${b.dataset.eqAlertVerify}/verify`);
      await reload(res.ok ? "Alert verified. Affected owners notified." : errText(res));
    }));
    root.querySelectorAll("[data-eq-alert-archive]").forEach((b) => b.addEventListener("click", async () => {
      const res = await API.put(`/api/admin/equipment/alerts/${b.dataset.eqAlertArchive}/archive`);
      await reload(res.ok ? "Alert archived." : errText(res));
    }));
    const alertForm = root.querySelector("#eq-alert-form");
    if (alertForm) alertForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(alertForm); const body = {};
      fd.forEach((v, k) => { if (String(v).trim()) body[k] = String(v).trim(); });
      const res = await API.post("/api/admin/equipment/alerts", body);
      await reload(res.ok ? "Alert saved as draft." : errText(res));
    });
    const instForm = root.querySelector("#eq-instrument-form");
    if (instForm) instForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(instForm); const body = {};
      fd.forEach((v, k) => { if (String(v).trim()) body[k] = String(v).trim(); });
      const res = await API.post("/api/admin/equipment/instruments", body);
      await reload(res.ok ? "Instrument added." : errText(res));
    });
    root.querySelectorAll("[data-eq-calibrate]").forEach((form) => form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(form); const body = {};
      fd.forEach((v, k) => { if (String(v).trim()) body[k] = String(v).trim(); });
      const res = await API.post(`/api/admin/equipment/instruments/${form.dataset.eqCalibrate}/calibrations`, body);
      await reload(res.ok ? "Calibration recorded." : errText(res));
    }));
    root.querySelectorAll("[data-eq-template]").forEach((form) => form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(form); const weights = {};
      let validityDays;
      fd.forEach((v, k) => {
        if (k === "validityDays") validityDays = Number(v);
        else if (k.indexOf("w_") === 0) weights[k.slice(2)] = Number(v);
      });
      const res = await API.put(`/api/admin/equipment/templates/${form.dataset.eqTemplate}`, { validityDays, weights });
      await reload(res.ok ? "Template updated." : errText(res));
    }));
  }

  // ---------------- Listing detail summary ----------------
  function renderListingSlot() {
    const slot = document.getElementById("equipment-listing-slot");
    if (!slot || !window.ArogyaStore) return;
    const listing = window.ArogyaStore.findListing(slot.dataset.listingId);
    if (!listing) return;
    const eq = listing.equipment;
    if (!eq) {
      slot.innerHTML = `<div class="banner banner-info" style="margin:0"><div><strong>${esc(L("title"))}:</strong> ${esc(L("not_scored"))}. No technician inspection is recorded for this listing.</div></div>`;
      return;
    }
    const verified = eq.scoreIsVerified;
    slot.innerHTML = `<div class="card card-pad eq-public" style="background:var(--surface-alt)">
      <div class="between" style="flex-wrap:wrap;gap:8px">
        <strong>${esc(L("title"))}</strong>
        <div class="row">${badge(eq.safetyStatus)}<span class="badge badge-slate">${esc(levelLabel(eq.verificationLevel))}</span></div>
      </div>
      <div class="eq-grid" style="margin-top:8px">
        <div>
          <div class="eq-score">${eq.reliabilityScore != null ? esc(eq.reliabilityScore) + "/100" : esc(L("not_scored"))}</div>
          <div class="muted" style="font-size:0.8rem">${esc(verified ? levelLabel(eq.verificationLevel) : L("no_score_verified"))}</div>
          <div class="muted" style="font-size:0.82rem;margin-top:6px">
            ${esc(L("last_inspection"))}: ${fmt(eq.lastVerifiedInspectionAt)}<br/>
            Operational tests: ${eq.operationalTestsComplete ? "complete" : "not complete"}<br/>
            ${esc(L("next_due"))}: ${fmt(eq.nextInspectionDueAt)}<br/>
            Maintenance records: ${eq.maintenanceSummary ? eq.maintenanceSummary.records : 0}<br/>
            Equipment age: ${eq.equipmentAgeYears != null ? eq.equipmentAgeYears + " yrs" : "not known"}
          </div>
          ${(eq.warnings || []).length ? `<ul class="eq-list" style="margin-top:6px">${eq.warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul>` : ""}
        </div>
        <div style="text-align:center">
          <img class="eq-qr" src="${esc(url(eq.qrImageUrl))}" alt="QR verification code" />
          <div><a class="btn btn-sm btn-secondary" target="_blank" rel="noopener" href="${esc(eq.verifyUrl)}">${esc(L("open_verify"))}</a></div>
        </div>
      </div>
      <p class="muted" style="margin:8px 0 0;font-size:0.78rem">${esc(eq.disclaimer || L("disclaimer"))}</p>
    </div>`;
  }

  // ---------------- Technician portal ----------------
  async function loadTech() {
    const root = document.getElementById("tech-root");
    if (!root) return;
    state.techLoading = true;
    const me = await API.get("/api/equipment/technician/me");
    if (!me.ok) { state.tech = { unauth: true, error: errText(me) }; state.techLoading = false; return; }
    state.tech = me.data;
    if (me.data.technician && me.data.canSubmit) {
      const ins = await API.get("/api/equipment/technician/inspections");
      state.tech.inspections = ins.ok ? (ins.data.items || []) : [];
      const instruments = await API.get("/api/equipment/instruments");
      state.instruments = instruments.ok ? (instruments.data.items || []) : [];
    }
    state.techLoading = false;
    renderTechPanel();
  }
  async function openTechInspection(id) {
    const res = await API.get(`/api/equipment/inspections/${id}`);
    if (!res.ok) { state.techMsg = errText(res); renderTechPanel(); return; }
    state.techInspection = res.data.inspection;
    state.techChecklist = res.data.inspection.checklist || [];
    state.techMsg = null;
    renderTechPanel();
  }
  function renderTechPanel() {
    const root = document.getElementById("tech-root");
    if (!root) return;
    if (state.techLoading) { root.innerHTML = `<div class="card card-pad">${esc(L("loading"))}</div>`; return; }
    const t = state.tech;
    if (!t || t.unauth) {
      root.innerHTML = `<div class="card card-pad"><h2>${esc(L("tech_title"))}</h2><p>${esc(L("sign_in"))}.</p><a class="btn btn-primary" href="login.html">${esc(L("sign_in"))}</a></div>`;
      return;
    }
    const msg = state.techMsg ? `<div class="banner banner-warning">${esc(state.techMsg)}</div>` : "";
    if (!t.technician) {
      root.innerHTML = `<div class="card card-pad"><h2>${esc(L("tech_title"))}</h2>${msg}
        <p class="muted">${esc(L("sub"))}</p>
        <form class="eq-form" id="eq-tech-apply">
          <label>${esc(L("qualification"))}<input class="input" name="qualification" required maxlength="255" /></label>
          <label>${esc(L("cert_body"))}<input class="input" name="certificationBody" maxlength="200" /></label>
          <label>${esc(L("license"))}<input class="input" name="licenseNumber" maxlength="120" /></label>
          <label>${esc(L("experience"))}<input class="input" type="number" min="0" max="70" name="yearsExperience" /></label>
          <label>${esc(L("specializations"))}<input class="input" name="specializations" maxlength="255" /></label>
          <label>${esc(L("service_area"))}<input class="input" name="serviceArea" maxlength="160" /></label>
          <label>${esc(L("bio"))}<textarea class="textarea" name="bio" rows="2" maxlength="2000"></textarea></label>
          <button class="btn btn-primary" type="submit">${esc(L("apply_btn"))}</button>
        </form></div>`;
      const form = root.querySelector("#eq-tech-apply");
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(form); const body = {};
        fd.forEach((v, k) => { if (String(v).trim()) body[k] = String(v).trim(); });
        const res = await API.post("/api/equipment/technician/register", body);
        state.techMsg = res.ok ? "Application submitted. An administrator will review your credentials." : errText(res);
        await loadTech();
      });
      return;
    }
    const p = t.technician;
    const canDoc = p.status !== "SUSPENDED";
    const docsHtml = (p.documents || []).map((d) => `<li><a target="_blank" rel="noopener" href="${esc(url(d.url))}">${esc(d.docType.replace(/_/g, " "))} (${esc(d.originalName)})</a></li>`).join("");
    if (!t.canSubmit) {
      root.innerHTML = `<div class="card card-pad"><h2>${esc(L("tech_title"))}</h2>${msg}
        <div class="between"><strong>${esc(t.user.name)}</strong> ${badge(p.status)}</div>
        <p class="muted">${esc(p.qualification)} ${p.certificationBody ? "· " + esc(p.certificationBody) : ""}</p>
        ${p.adminNotes ? `<div class="banner banner-warning">${esc(p.adminNotes)}</div>` : ""}
        <p class="muted">You can receive inspections after an administrator verifies your credentials. Seller/NGO verification is separate.</p>
        ${docsHtml ? `<ul class="eq-list">${docsHtml}</ul>` : ""}
        ${canDoc ? `<form class="eq-form" id="eq-tech-doc" enctype="multipart/form-data">
          <label>${esc(L("doc_type"))}<select class="select" name="docType"><option value="QUALIFICATION_CERTIFICATE">Qualification certificate</option><option value="LICENSE">License</option><option value="TRAINING_CERTIFICATE">Training certificate</option><option value="ID_PROOF">ID proof</option><option value="OTHER">Other</option></select></label>
          <label>File<input class="input" type="file" name="document" accept="image/jpeg,image/png,image/webp,application/pdf" required /></label>
          <label>Note<input class="input" name="note" maxlength="500" /></label>
          <button class="btn btn-primary" type="submit">${esc(L("upload_doc"))}</button></form>` : ""}
        <button class="btn btn-secondary" style="margin-top:10px" id="eq-tech-reload">${esc(L("refresh"))}</button></div>`;
      const docForm = root.querySelector("#eq-tech-doc");
      if (docForm) docForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await API.postForm("/api/equipment/technician/documents", new FormData(docForm));
        state.techMsg = res.ok ? "Document uploaded. Waiting for administrator verification." : errText(res);
        await loadTech();
      });
      root.querySelector("#eq-tech-reload").addEventListener("click", () => loadTech());
      return;
    }
    if (state.techInspection) {
      const ins = state.techInspection;
      const tests = ins.checklist || [];
      const canEdit = ["ASSIGNED", "IN_PROGRESS", "CORRECTION_REQUESTED"].indexOf(ins.status) >= 0;
      const attachments = (ins.equipment && ins.equipment.attachments) || [];
      const rows = tests.map((test) => {
        const r = test.latestResult || {};
        const status = r.status || "NOT_TESTED";
        const instOptions = `<option value="">${esc(L("select_instrument"))}</option>` + state.instruments.map((inst) => `<option value="${esc(inst.id)}" ${r.instrumentId === inst.id ? "selected" : ""}>${esc(inst.name)}${inst.calibrationValid ? "" : " (calibration expired)"}</option>`).join("");
        const evOptions = `<option value="">—</option>` + attachments.map((a) => `<option value="${esc(a.id)}" ${r.evidenceAttachmentId === a.id ? "selected" : ""}>${esc(a.originalName || a.kind)}</option>`).join("");
        return `<tr data-eq-test="${esc(test.code)}" data-test-type="${esc(test.testType)}">
          <td><strong>${esc(test.name)}</strong>${test.critical ? ` <span class="badge badge-red">critical</span>` : ""}${test.mandatory ? ` <span class="badge badge-amber">mandatory</span>` : ""}
            <div class="muted" style="font-size:0.78rem">${esc(test.description || "")}</div>
            <div class="muted" style="font-size:0.78rem">${esc(L("expected"))}: ${esc(test.expected || "")}</div>
            ${r.status ? `<div class="muted" style="font-size:0.78rem">Last round ${r.round}: ${esc(r.status)} ${esc(r.actualValue || "")} ${esc(r.unit || "")}</div>` : ""}
          </td>
          <td><select class="select" name="status"><option value="NOT_TESTED" ${status === "NOT_TESTED" ? "selected" : ""}>Not tested</option><option value="PASS" ${status === "PASS" ? "selected" : ""}>Pass</option><option value="FAIL" ${status === "FAIL" ? "selected" : ""}>Fail</option></select></td>
          <td><input class="input" name="actualValue" value="${esc(r.actualValue || "")}" placeholder="${esc(test.requiresMeasurement ? "e.g. 5.0" : "Observation")}" ${canEdit ? "" : "disabled"} /></td>
          <td>${esc(test.unit || "")}${test.requiresInstrument ? `<select class="select" name="instrumentId" style="margin-top:4px">${instOptions}</select>` : `<input type="hidden" name="instrumentId" value="${esc(r.instrumentId || "")}" />`}</td>
          <td><select class="select" name="evidenceAttachmentId">${evOptions}</select><input class="input" name="remarks" value="${esc(r.remarks || "")}" placeholder="${esc(L("remarks"))}" style="margin-top:4px" /></td>
        </tr>`;
      }).join("");
      root.innerHTML = `<div class="card card-pad"><div class="between"><h2 style="margin:0">${esc(ins.equipment.name)}</h2><button class="btn btn-sm btn-secondary" id="eq-tech-back">← ${esc(L("my_inspections"))}</button></div>
        ${msg}
        <div class="muted" style="margin:6px 0">${badge(ins.status)} · Round ${ins.round} · ${esc(ins.equipment.manufacturer || "")} ${esc(ins.equipment.modelNumber || "")} ${esc(ins.notes || "")}</div>
        ${ins.adminNotes ? `<div class="banner banner-warning">Admin note: ${esc(ins.adminNotes)}</div>` : ""}
        ${canEdit ? `<div class="row" style="margin-bottom:8px;flex-wrap:wrap">
          ${ins.status === "ASSIGNED" ? `<button class="btn btn-sm btn-primary" id="eq-tech-start">${esc(L("start"))}</button>` : ""}
          <button class="btn btn-sm btn-primary" id="eq-tech-save">${esc(L("save_results"))}</button>
          <button class="btn btn-sm btn-success" id="eq-tech-submit">${esc(L("submit_inspection"))}</button>
          <button class="btn btn-sm btn-secondary" id="eq-tech-reload-insp">${esc(L("refresh"))}</button>
        </div>` : ""}
        <div class="table-wrap"><table><thead><tr><th>${esc(L("test"))}</th><th>${esc(L("result"))}</th><th>${esc(L("measured"))}</th><th>${esc(L("unit"))} / ${esc(L("instrument"))}</th><th>${esc(L("evidence"))} / ${esc(L("remarks"))}</th></tr></thead><tbody>${rows}</tbody></table></div>
        ${canEdit ? `<details style="margin-top:8px"><summary>Upload photo / video / report evidence</summary>
          <form class="eq-form" id="eq-tech-upload" enctype="multipart/form-data"><input type="file" class="input" name="file" accept="image/jpeg,image/png,image/webp,application/pdf,video/mp4" required /><button class="btn btn-sm btn-secondary" type="submit">Upload</button></form>
          <p class="muted" style="font-size:0.78rem">Oxygen concentration and flow must be measured with a calibrated instrument. Photos never prove operational performance.</p></details>` : ""}
        ${ins.status === "SUBMITTED" || ins.status === "APPROVED" || ins.status === "REJECTED" ? `<p class="muted" style="margin-top:8px">Results are locked after submission. Administrators may request additional testing (new round).</p>` : ""}
      </div>`;
      root.querySelector("#eq-tech-back").addEventListener("click", () => { state.techInspection = null; state.techChecklist = null; renderTechPanel(); });
      const reloadBtn = root.querySelector("#eq-tech-reload-insp");
      if (reloadBtn) reloadBtn.addEventListener("click", () => openTechInspection(ins.id));
      const startBtn = root.querySelector("#eq-tech-start");
      if (startBtn) startBtn.addEventListener("click", async () => { const res = await API.post(`/api/equipment/inspections/${ins.id}/start`, {}); state.techMsg = res.ok ? "Inspection started." : errText(res); await openTechInspection(ins.id); });
      const collect = () => {
        const out = [];
        root.querySelectorAll("tr[data-eq-test]").forEach((tr) => {
          const g = (n) => { const el = tr.querySelector(`[name="${n}"]`); return el ? el.value : ""; };
          out.push({ testCode: tr.dataset.eqTest, status: g("status"), actualValue: g("actualValue").trim(), instrumentId: g("instrumentId") || undefined, evidenceAttachmentId: g("evidenceAttachmentId") || undefined, remarks: g("remarks").trim() });
        });
        return out;
      };
      const saveBtn = root.querySelector("#eq-tech-save");
      if (saveBtn) saveBtn.addEventListener("click", async () => {
        const res = await API.post(`/api/equipment/inspections/${ins.id}/results`, { results: collect() });
        state.techMsg = res.ok ? "Results saved." : errText(res);
        await openTechInspection(ins.id);
      });
      const submitBtn = root.querySelector("#eq-tech-submit");
      if (submitBtn) submitBtn.addEventListener("click", async () => {
        submitBtn.disabled = true;
        const res = await API.post(`/api/equipment/inspections/${ins.id}/submit`, {});
        state.techMsg = res.ok ? `Inspection submitted. Score ${res.data.score.score}/100 (awaiting admin review).` : errText(res);
        await openTechInspection(ins.id);
      });
      const upForm = root.querySelector("#eq-tech-upload");
      if (upForm) upForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(upForm); fd.append("kind", "EVIDENCE"); fd.append("inspectionId", ins.id);
        const res = await API.postForm(`/api/equipment/${ins.equipment.id}/attachments`, fd);
        state.techMsg = res.ok ? "Evidence uploaded." : errText(res);
        await openTechInspection(ins.id);
      });
      return;
    }
    root.innerHTML = `<div class="card card-pad"><div class="between"><h2 style="margin:0">${esc(L("tech_title"))}</h2><button class="btn btn-sm btn-secondary" id="eq-tech-reload">${esc(L("refresh"))}</button></div>
      ${msg}
      <div class="muted">${esc(t.user.name)} · ${badge("VERIFIED")} · ${esc(p.qualification)}</div>
      <h3 style="margin-top:12px">${esc(L("my_inspections"))}</h3>
      ${(t.inspections || []).length ? `<div class="table-wrap"><table><thead><tr><th>Equipment</th><th>${esc(L("status"))}</th><th>Round</th><th>${esc(L("actions"))}</th></tr></thead><tbody>
        ${t.inspections.map((i) => `<tr><td>${esc(i.equipmentName)}<div class="muted">${fmt(i.createdAt)}</div></td><td>${badge(i.status)}</td><td>${i.round}</td><td><button class="btn btn-sm btn-primary" data-eq-open-insp="${esc(i.id)}">Open</button></td></tr>`).join("")}
      </tbody></table></div>` : `<div class="empty-state">${esc(L("no_inspections"))}</div>`}
      <div class="banner banner-info" style="margin-top:10px">${esc(L("disclaimer"))}</div>
    </div>`;
    root.querySelector("#eq-tech-reload").addEventListener("click", () => loadTech());
    root.querySelectorAll("[data-eq-open-insp]").forEach((b) => b.addEventListener("click", () => openTechInspection(b.dataset.eqOpenInsp)));
  }

  function onRender() {
    renderSellerPanel();
    renderAdminPanel();
    renderListingSlot();
    const techRoot = document.getElementById("tech-root");
    if (techRoot && !state.tech && !state.techLoading) loadTech();
    else if (techRoot) renderTechPanel();
  }

  window.ArogyaEquipment = { onRender, reloadTech: loadTech };
})();

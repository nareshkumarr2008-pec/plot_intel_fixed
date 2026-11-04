// ─────────────────────────────────────────────────────────────
// Patta / Chitta, FMB sketch and EC dialogs.
// Talks only to our server (/api/docs/...), which forwards to the document fetcher
// (PlotChoice Document Fetcher: routes/view_patta_routes.py, fmb_routes.py, ec_routes.py).
// The user does the one human step: OTP (Patta, FMB) or captcha (EC).
// ─────────────────────────────────────────────────────────────
const Docs = (() => {
  const EC_YEARS_BACK = 30;
  const enc = encodeURIComponent;
  const $ = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  let getParcel = () => null;
  const hierCache = {};

  async function api(path, body) {
    const r = await fetch(
      path,
      body
        ? {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          }
        : {},
    );
    const j = await r.json().catch(() => ({}));
    if (!r.ok) {
      const d = j.detail;
      const msg =
        typeof d === "string"
          ? d
          : Array.isArray(d)
            ? d
                .map((x) =>
                  `${(x.loc || []).slice(-1)[0] || ""} ${x.msg || ""}`.trim(),
                )
                .join("; ")
            : d
              ? JSON.stringify(d)
              : `HTTP ${r.status}`;
      throw new Error(msg);
    }
    return j;
  }

  // ---- hierarchy -> [{label, value, children}]
  // Fetcher shapes: EC {zone: {label, districts: {code: {label, sros: {code: {label}}}}}}
  //                 eservices {district: {label, taluks: {code: {label}}}}
  const KIDS = ["children", "districts", "sros", "taluks", "items"];
  function toList(x) {
    if (!x) return [];
    if (Array.isArray(x))
      return x.map((it) =>
        typeof it !== "object"
          ? { label: String(it), value: String(it), children: [] }
          : {
              label: String(
                it.label ?? it.name ?? it.text ?? it.value ?? it.code,
              ),
              value: String(it.value ?? it.code ?? it.label),
              children: toList(KIDS.map((k) => it[k]).find(Boolean)),
            },
      );
    if (typeof x === "object")
      return Object.entries(x)
        .map(([code, v]) =>
          v && typeof v === "object"
            ? {
                label: String(v.label ?? v.name ?? code),
                value: String(v.value ?? v.code ?? code),
                children: toList(KIDS.map((k) => v[k]).find(Boolean)),
              }
            : { label: String(v), value: code, children: [] },
        )
        .sort((a, b) => a.label.localeCompare(b.label));
    return [];
  }

  // ---- fuzzy names (Tamil transliteration: Iluppur ~ Illupur, Vilathuppatti ~ Vilathuppatty)
  const key = (s) =>
    String(s || "")
      .toLowerCase()
      .replace(/\(.*?\)/g, "")
      .replace(/[^a-z]/g, "")
      .replace(/y/g, "i")
      .replace(/(.)\1+/g, "$1");
  function sim(a, b) {
    a = key(a);
    b = key(b);
    if (!a || !b) return 0;
    if (a === b) return 1;
    if (a.startsWith(b) || b.startsWith(a)) return 0.9;
    const bg = (s) => {
      const m = new Map();
      for (let i = 0; i < s.length - 1; i++) {
        const g = s.slice(i, i + 2);
        m.set(g, (m.get(g) || 0) + 1);
      }
      return m;
    };
    const A = bg(a),
      B = bg(b);
    let inter = 0;
    A.forEach((n, g) => (inter += Math.min(n, B.get(g) || 0)));
    return (2 * inter) / (a.length + b.length - 2 || 1);
  }
  function bestByName(list, name, min = 0.72) {
    let top = null,
      score = 0;
    list.forEach((o) => {
      const s = sim(o.label, name);
      if (s > score) {
        score = s;
        top = o;
      }
    });
    return score >= min ? top : null;
  }
  // exact code first (TN revenue codes on the parcel = eservices values: "22", "14" -> "14/Y", "036"), then name
  function pick(list, code, name) {
    if (code) {
      const c = String(code).trim();
      const hit =
        list.find((o) => o.value === c) ||
        list.find((o) => o.value.split("/")[0] === c) ||
        list.find(
          (o) =>
            /^\d+$/.test(c) &&
            /^\d+/.test(o.value) &&
            parseInt(o.value, 10) === parseInt(c, 10) &&
            o.value.replace(/^\d+/, "") === "",
        );
      if (hit) return hit;
    }
    return name ? bestByName(list, name) : null;
  }
  function fill(sel, list, chosen) {
    sel.innerHTML =
      `<option value="">— select —</option>` +
      list
        .map((o, i) => `<option value="${i}">${esc(o.label)}</option>`)
        .join("");
    sel._list = list;
    if (chosen && list.includes(chosen)) {
      sel.value = String(list.indexOf(chosen));
      sel.classList.add("auto");
    } else sel.classList.remove("auto");
  }
  const picked = (sel) => (sel._list || [])[sel.value] || null;

  // ---- modal shell
  function open(title, html) {
    $("docTitle").textContent = title;
    $("docBody").innerHTML = html;
    $("docModal").style.display = "flex";
  }
  function close() {
    $("docModal").style.display = "none";
  }
  function closeByUser() {
    reportAfterEC = false;
    close();
  }
  function busy(on, msg) {
    $("docBody")
      .querySelectorAll("button,input,select")
      .forEach((el) => (el.disabled = on));
    $("docStatus").innerHTML = on
      ? `<span class="spin"></span> ${esc(msg || "Working…")}`
      : "";
  }
  const err = (m) => {
    $("docStatus").innerHTML = `<span class="derr">${esc(m)}</span>`;
  };
  const ok = (m) => {
    $("docStatus").innerHTML = `<span class="dok">✓ ${esc(m)}</span>`;
  };
  const parcelLine = (p) =>
    `<div class="dparcel">From map: <b>${esc(p.village)}</b>, ${esc(p.taluk)} taluk, ${esc(p.district)} · Survey <b>${esc(p.survey_no)}</b>${p.subdiv ? "/" + esc(p.subdiv) : ""}</div>`;
  const hierarchy = async (kind) =>
    (hierCache[kind] ??= toList(await api(`/api/docs/${kind}/hierarchy`)));
  async function checkFetcher() {
    const s = await api("/api/docs/status").catch(() => ({ reachable: false }));
    if (!s.reachable)
      throw new Error(
        `Document fetcher not reachable (${s.fetcher_url || "FETCHER_URL"}). Start it — or run tools/mock_fetcher.py for a test.`,
      );
  }

  // =================== Patta / FMB (eservices.tn.gov.in, OTP) ===================
  async function openEservices(kind) {
    const p = getParcel();
    if (!p) return;
    const rc = p.rev_codes || {};
    const isFmb = kind === "fmb";
    open(
      isFmb ? "FMB sketch" : "Patta / Chitta",
      `${parcelLine(p)}
      <div class="xloc"><b>${esc(p.district || "")}</b> › <b>${esc(p.taluk || "")}</b> taluk › <b>${esc(p.village || "")}</b>
        <span class="dhint">${rc.district ? `codes ${esc(rc.district)} / ${esc(rc.taluk)} / ${esc(rc.village)} · ` : ""}the fetcher picks these in eservices' own dropdowns</span></div>
      ${
        isFmb
          ? ""
          : `<div class="drow"><b>Search by</b>
        <label class="inl"><input type="radio" name="xBy" value="survey" checked> Survey number</label>
        <label class="inl"><input type="radio" name="xBy" value="patta"> Patta number</label></div>`
      }
      <div class="dgrid3" id="xSurveyBox">
        <label>Survey no<input id="xS" value="${esc(p.survey_no)}"></label>
        <label>Sub-div<input id="xSub" value="${esc(p.subdiv)}" placeholder="${isFmb ? "- for none" : "if any"}"></label><span></span></div>
      <div class="dgrid3" id="xPattaBox" style="display:none"><label>Patta no<input id="xP"></label><span></span><span></span></div>
      <div class="dgrid3"><label>Mobile no (OTP goes here)<input id="xM" inputmode="numeric" maxlength="10" placeholder="10 digits"></label>
        <span class="dhint" style="grid-column:span 2">Use your own number. eservices.tn.gov.in sends the OTP to it.</span></div>
      <button class="dbtn" id="xGo">Get OTP</button>
      <div id="xOtpBox" style="display:none" class="drow">
        <label>OTP<input id="xOtp" inputmode="numeric" maxlength="6" placeholder="6 digits"></label>
        <button class="dbtn" id="xOtpGo">Submit OTP</button></div>
      <div id="docStatus" class="dstatus"></div><div id="xResult"></div>`,
    );
    const by = () =>
      isFmb
        ? "survey"
        : document.querySelector("input[name=xBy]:checked").value;
    document.querySelectorAll("input[name=xBy]").forEach(
      (r) =>
        (r.onchange = () => {
          $("xSurveyBox").style.display = by() === "survey" ? "" : "none";
          $("xPattaBox").style.display = by() === "survey" ? "none" : "";
        }),
    );
    const body = (mob = "") => {
      const common = {
        district: p.district,
        taluk: p.taluk,
        village: p.village,
        mobile_no: mob,
        district_code: rc.district || "",
        taluk_code: rc.taluk || "",
        village_code: rc.village || "",
      };
      return isFmb
        ? {
            ...common,
            survey_no: $("xS").value.trim(),
            subdiv_no: $("xSub").value.trim() || "-",
          }
        : {
            ...common,
            search_by: by(),
            survey_no: by() === "survey" ? $("xS").value.trim() : "",
            sub_division: by() === "survey" ? $("xSub").value.trim() : "",
            patta_no: by() === "patta" ? $("xP").value.trim() : "",
          };
    };
    let sid = null,
      filled = null; // filled = promise of the background form fill
    const otpAsked = (mob) => {
      busy(false);
      $("xOtpBox").style.display = "";
      $("xGo").disabled = true;
      $("xOtp").focus();
      $("docStatus").innerHTML =
        `OTP requested for ${esc(mob.slice(0, 2))}••••••${esc(mob.slice(-2))}. It can take 1–3 minutes; enter it within 5 minutes.`;
    };

    // Start filling eservices straight away (district, taluk, village, survey). Only Get OTP needs the mobile.
    const startFill = () => {
      if (!p.district || !p.taluk || !p.village) {
        err("This plot has no district/taluk/village on the map.");
        return null;
      }
      if (by() === "survey" && !$("xS").value.trim()) return null;
      sid = null;
      busy(
        true,
        "Opening eservices.tn.gov.in and choosing district / taluk / village… type your mobile number meanwhile",
      );
      return (filled = api(`/api/docs/${kind}/start-search`, body())
        .then((r) => {
          sid = r.session_id;
          busy(false);
          ok(
            "eservices form filled. Enter your mobile number and press Get OTP.",
          );
          return true;
        })
        .catch((e) => {
          busy(false);
          err(e.message);
          filled = null;
          return false;
        }));
    };
    try {
      $("xM").value = localStorage.getItem("lv_mobile") || "";
    } catch (e) {
      /* storage off */
    }
    $("xM").onkeydown = (e) => {
      if (e.key === "Enter") $("xGo").click();
    };
    checkFetcher()
      .then(startFill)
      .catch((e) => err(e.message));
    ["xS", "xSub", "xP"].forEach(
      (id) =>
        $(id) &&
        ($(id).onchange = () => {
          if (
            !$("xOtpBox").style.display ||
            $("xOtpBox").style.display === "none"
          )
            startFill();
        }),
    );
    document.querySelectorAll("input[name=xBy]").forEach((r) =>
      r.addEventListener("change", () => {
        if (by() === "survey") startFill();
      }),
    );

    $("xGo").onclick = async () => {
      const mob = $("xM").value.trim();
      if (!/^\d{10}$/.test(mob)) return err("Enter a 10-digit mobile number.");
      try {
        localStorage.setItem("lv_mobile", mob);
      } catch (e) {
        /* storage off */
      }
      if (by() === "survey" && !$("xS").value.trim())
        return err("Enter the survey number.");
      if (by() === "patta" && !$("xP").value.trim())
        return err("Enter the patta number.");
      $("xGo").disabled = true;
      try {
        if (!filled) startFill();
        if (filled) {
          busy(true, "Waiting for the eservices form to finish filling…");
          await filled;
        }
        if (sid) {
          busy(true, "Requesting OTP…");
          await api(`/api/docs/${kind}/send-otp`, {
            session_id: sid,
            mobile_no: mob,
          });
        } else {
          busy(
            true,
            "Opening eservices.tn.gov.in and requesting OTP… (up to a minute)",
          );
          sid = (await api(`/api/docs/${kind}/start-search`, body(mob)))
            .session_id;
        }
        otpAsked(mob);
      } catch (e) {
        busy(false);
        $("xGo").disabled = false;
        sid = null;
        filled = null;
        err(e.message);
      }
    };
    $("xOtpGo").onclick = async () => {
      const otp = $("xOtp").value.trim();
      if (!/^\d{4,8}$/.test(otp)) return err("Enter the OTP.");
      busy(
        true,
        isFmb
          ? "Submitting OTP and downloading the FMB sketch…"
          : "Submitting OTP and reading the record…",
      );
      try {
        const r = await api(`/api/docs/${kind}/submit-otp`, {
          session_id: sid,
          otp_text: otp,
        });
        busy(false);
        $("xOtpBox").style.display = "none";
        if (r.status !== "success") {
          $("xGo").disabled = false;
          return err(r.message || "No record found. Start again.");
        }
        ok(`Fetched from eservices.tn.gov.in · ${new Date().toLocaleString()}`);
        factsFor(p)[isFmb ? "fmb" : "patta"] = {
          when: new Date().toISOString(),
          ...(isFmb
            ? { pdf_url: r.pdf_url }
            : { fields: r.fields || {}, rows: r.rows || [] }),
        };
        $("xResult").innerHTML = isFmb
          ? `<a class="dbtn link" href="${esc(r.pdf_url)}" target="_blank">Open FMB sketch (PDF)</a>`
          : renderPatta(r, sid);
      } catch (e) {
        busy(false);
        err(e.message);
      }
    };
  }

  function renderPatta(r, sid) {
    const f = r.fields || {},
      rows = r.rows || [];
    let h = "";
    if (Object.keys(f).length)
      h += `<table class="dtab">${Object.entries(f)
        .map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`)
        .join("")}</table>`;
    if (rows.length && Array.isArray(rows[0])) {
      // fetcher returns rows as lists of cells
      const multi = rows.filter((r) => r.length > 2); // 2-cell rows are already in the fields table
      if (multi.length)
        h += `<table class="dtab">${multi.map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</table>`;
    } else if (rows.length) {
      const cols = Object.keys(rows[0]);
      h += `<table class="dtab"><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>${rows.map((rw) => `<tr>${cols.map((c) => `<td>${esc(rw[c])}</td>`).join("")}</tr>`).join("")}</table>`;
    }
    if (r.table_html)
      h += `<details><summary>Portal table as shown</summary><iframe class="dframe" sandbox="" srcdoc="${esc(`<meta charset=utf-8><style>body{font:12px system-ui}td,th{border:1px solid #ccc;padding:3px}</style><table>${r.table_html}</table>`)}"></iframe></details>`;
    if (r.pdf_available)
      h += `<a class="dbtn link" href="/api/docs/patta/download/${enc(sid)}" target="_blank">Download Patta PDF</a>`;
    return (
      h +
      `<div class="dhint">Owner details shown for this request only. Confirm against the official extract before acting.</div>`
    );
  }

  // =================== EC (tnreginet.gov.in, captcha) ===================
  // Results per plot, used by the land report (report.js)
  const FACTS = {};
  const factsFor = (p) => (p ? (FACTS[p.id] = FACTS[p.id] || {}) : {});
  const reportBtn = () =>
    `<button class="dbtn" onclick="LandReport.open({force:true})">Prepare land report</button>`;

  function setLoanTile(cls, text) {
    const t = $("actLoan");
    if (!t) return;
    t.className = `act ready on ${cls}`;
    $("actLoanTxt").textContent = text;
  }

  async function checkLoans(url) {
    const box = $("eLoans");
    if (!box) return;
    try {
      const r = await api(url);
      factsFor(getParcel()).loans = r;
      const open = r.open_loans || 0,
        loans = r.loans || [],
        all = r.entries || [];
      setLoanTile(
        open ? "bad" : "good",
        open ? `${open} open loan${open > 1 ? "s" : ""}` : "No open loans",
      );
      const row = (
        e,
      ) => `<tr><td>${esc(e.doc_no)}</td><td>${esc(e.date)}</td><td>${esc(e.nature)}</td>
        <td>${esc(e.claimant || "")}</td><td>${e.amount ? "₹" + esc(e.amount) : ""}</td>
        <td class="${esc(e.status || "")}">${e.status === "open" ? "OPEN" : e.status === "closed" ? "closed by " + esc(e.closed_by.join(", ")) : ""}</td></tr>`;
      box.innerHTML =
        `<div class="loanbox ${open ? "bad" : "good"}"><b>${esc(r.verdict)}</b>
          <div class="m">Read by ${r.method === "rules" ? "rules on this computer" : esc(r.method)}${r.note ? " · " + esc(r.note) : ""}.
          A loan counts as closed only when a receipt/release in this EC names its document number.
          Loans registered before the EC period, or not registered at all, won't show.</div></div>` +
        (loans.length
          ? `<table class="dtab ltab"><tr><th>Doc no</th><th>Date</th><th>Type</th><th>Lender</th><th>Amount</th><th>Status</th></tr>${loans.map(row).join("")}</table>`
          : "") +
        (r.unmatched_closers?.length
          ? `<div class="dhint">Receipts/releases that name no loan in this EC (they may close an older loan): ${esc(r.unmatched_closers.join(", "))}</div>`
          : "") +
        `<div class="ecbtns">${reportBtn()}</div>` +
        (all.length
          ? `<details><summary>All ${all.length} documents in this EC</summary><table class="dtab"><tr><th>Doc no</th><th>Date</th><th>Type</th><th>Kind</th></tr>${all.map((e) => `<tr><td>${esc(e.doc_no)}</td><td>${esc(e.date)}</td><td>${esc(e.nature)}</td><td>${esc(e.kind)}</td></tr>`).join("")}</table></details>`
          : "");
    } catch (e) {
      box.innerHTML = `<div class="dstatus err">Loan check failed: ${esc(e.message)}</div><div class="ecbtns">${reportBtn()}</div>`;
    }
    finishForReport();
  }

  // "Run fully" mode: when the land report started this EC dialog, open the report by itself
  // as soon as the EC and the loan check are done.
  let reportAfterEC = false;
  const finishForReport = () => {
    if (!reportAfterEC) return;
    reportAfterEC = false;
    const st = $("docStatus");
    if (st) st.textContent = "EC and loans done. Opening the land report…";
    setTimeout(() => {
      close();
      LandReport.open({ force: true });
    }, 900);
  };

  async function openEC(opts = {}) {
    const p = getParcel();
    if (!p) return;
    reportAfterEC = !!opts.forReport;
    const today = new Date(),
      from = new Date(today.getFullYear() - EC_YEARS_BACK, 0, 1);
    const iso = (d) =>
      `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    open(
      "Encumbrance Certificate (EC)",
      `${parcelLine(p)}
      <div class="dgrid4">
        <label>Zone<select id="eZ"></select></label>
        <label>Reg. district<select id="eD"></select></label>
        <label>SRO<select id="eS"></select></label>
        <label>Village<select id="eV"></select></label>
      </div>
      ${
        opts.forReport
          ? `<div class="rprun"><b>Land report · step 1 of 2</b> Type the captcha when it appears. The EC and loan check run, then the report opens by itself.
        <a href="#" id="eSkip">Skip the EC and open the report now</a></div>`
          : ""
      }
      <div class="dhint" id="eHint">SRO = registration office. It is often not the one named after the taluk.</div>
      <div id="eAlt"></div>
      <div class="dgrid4">
        <label>From<input type="date" id="eF" value="${iso(from)}"></label>
        <label>To<input type="date" id="eT" value="${iso(new Date(today.getTime() - 864e5))}"></label>
        <label>Survey no<input id="eSv" value="${esc(p.survey_no)}"></label>
        <label>Sub-div<input id="eSd" value="${esc(p.subdiv)}" placeholder="if any"></label>
      </div>
      <button class="dbtn" id="eGo">Get captcha</button>
      <div id="eCapBox" style="display:none" class="drow">
        <img id="eCap" alt="captcha"><label>Captcha<input id="eCapTxt" autocomplete="off"></label>
        <button class="dbtn" id="eCapGo">Submit</button></div>
      <div id="docStatus" class="dstatus"></div><div id="eResult"></div>`,
    );

    let H = [];
    const loadVillages = async (wantCode, wantName) => {
      const z = picked($("eZ")),
        d = picked($("eD")),
        s = picked($("eS"));
      fill($("eV"), []);
      if (!z || !d || !s) return;
      busy(
        true,
        "Loading villages for this SRO (first time opens the portal, ~30 s)…",
      );
      try {
        const list = toList(
          await api(
            `/api/docs/ec/villages?zone=${enc(z.value)}&district=${enc(d.value)}&sro=${enc(s.value)}`,
          ),
        );
        fill($("eV"), list, pick(list, wantCode, wantName ?? p.village));
        busy(false);
      } catch (e) {
        busy(false);
        err(e.message);
      }
    };
    // select zone/district/SRO/village by fetcher codes (used by the village->SRO lookup)
    const selectCodes = async (m) => {
      const z = H.find((o) => o.value === m.zone_code);
      fill($("eZ"), H, z);
      const D = z?.children || [];
      const d = D.find((o) => o.value === m.district_code);
      fill($("eD"), D, d);
      const S = d?.children || [];
      const s = S.find((o) => o.value === m.sro_code);
      fill($("eS"), S, s);
      await loadVillages(m.village_code, m.village);
    };
    $("eZ").onchange = () => {
      fill($("eD"), picked($("eZ"))?.children || []);
      fill($("eS"), []);
      fill($("eV"), []);
    };
    $("eD").onchange = () => {
      fill($("eS"), picked($("eD"))?.children || []);
      fill($("eV"), []);
    };
    $("eS").onchange = () => loadVillages(null, p.village);
    if ($("eSkip"))
      $("eSkip").onclick = (ev) => {
        ev.preventDefault();
        reportAfterEC = false;
        close();
        LandReport.open({ force: true });
      };
    let found = null;

    try {
      busy(true, "Finding the registration office for this village…");
      await checkFetcher();
      H = await hierarchy("ec");
      fill($("eZ"), H);
      found = null;
      try {
        const r = await api(
          `/api/docs/ec/find-village?name=${enc(p.village)}&district_hint=${enc(p.district)}`,
        );
        const ms = (r.matches || [])
          .filter((m) => m.in_hint_district)
          .sort(
            (a, b) =>
              b.score - a.score ||
              (b.sro_code.endsWith(":1") ? 1 : 0) -
                (a.sro_code.endsWith(":1") ? 1 : 0),
          );
        if (ms.length && ms[0].score >= 0.95) found = ms[0];
        const alts = ms.filter((m) => m !== found).slice(0, 4);
        if (alts.length) {
          $("eAlt").innerHTML =
            `<div class="dhint">Other possible matches: ${alts
              .map(
                (m, i) =>
                  `<a href="#" data-i="${i}" class="ealt">${esc(m.village)} · ${esc(m.sro)} SRO</a>`,
              )
              .join(" · ")}</div>`;
          $("eAlt")
            .querySelectorAll(".ealt")
            .forEach(
              (a) =>
                (a.onclick = (ev) => {
                  ev.preventDefault();
                  selectCodes(alts[+a.dataset.i]);
                }),
            );
        }
      } catch (e) {
        /* older fetcher without /find-village: fall back to name guessing */
      }
      busy(false);
      if (found) {
        $("eHint").innerHTML =
          `Registered at <b>${esc(found.sro)}</b> SRO (${esc(found.district)}) as “${esc(found.village)}”. Check before searching.`;
        await selectCodes(found);
      } else {
        let zone = null,
          dist = null;
        H.forEach((z) => {
          const d = bestByName(z.children, p.district);
          if (
            d &&
            (!dist || sim(d.label, p.district) > sim(dist.label, p.district))
          ) {
            zone = z;
            dist = d;
          }
        });
        fill($("eZ"), H, zone);
        fill($("eD"), zone?.children || [], dist);
        fill(
          $("eS"),
          dist?.children || [],
          bestByName(dist?.children || [], p.taluk),
        );
        $("eHint").innerHTML =
          "Couldn't find this village in the SRO lists. Pick the SRO, then the village.";
        await loadVillages(null, p.village);
      }
    } catch (e) {
      busy(false);
      err(e.message);
    }

    // If we are sure of the SRO and village, start filling TNREGINET right away:
    // the person only has to type the captcha.
    const autoStart = !!found && !!$("eSv").value.trim();
    let sid = null;
    const showCaptcha = (b64) => {
      $("eCap").src = "data:image/png;base64," + b64;
      $("eCapBox").style.display = "";
      $("eCapTxt").value = "";
      $("eCapTxt").focus();
    };
    $("eGo").onclick = async () => {
      const z = picked($("eZ")),
        d = picked($("eD")),
        s = picked($("eS")),
        v = picked($("eV"));
      if (!z || !d || !s || !v)
        return err("Choose zone, district, SRO and village.");
      if (!$("eSv").value.trim()) return err("Enter the survey number.");
      $("eResult").innerHTML = "";
      $("eGo").disabled = true;
      busy(
        true,
        "Opening tnreginet.gov.in and filling the EC form… (up to a minute)",
      );
      try {
        const r = await api("/api/docs/ec/start-search", {
          search_mode: "survey",
          zone: z.label,
          district: d.label,
          sro: s.label,
          village: v.label,
          zone_code: z.value,
          district_code: d.value,
          sro_code: s.value,
          village_code: v.value,
          ec_start_date: $("eF").value,
          ec_end_date: $("eT").value,
          survey_no: $("eSv").value.trim(),
          sub_division: $("eSd").value.trim(),
        });
        sid = r.session_id;
        busy(false);
        $("eGo").disabled = true;
        showCaptcha(r.captcha_image_base64);
        if (r.ec_start_date) $("eF").value = r.ec_start_date;
        if (r.ec_end_date) $("eT").value = r.ec_end_date;
        $("docStatus").textContent = "Type the characters shown in the image.";
      } catch (e) {
        busy(false);
        $("eGo").disabled = false;
        err(e.message);
      }
    };
    $("eCapGo").onclick = async () => {
      const t = $("eCapTxt").value.trim();
      if (!t) return err("Type the captcha.");
      busy(true, "Searching EC on TNREGINET… (up to a minute)");
      try {
        const r = await api("/api/docs/ec/submit-captcha", {
          session_id: sid,
          captcha_text: t,
        });
        busy(false);
        if (r.ec_start_date) $("eF").value = r.ec_start_date;
        if (r.ec_end_date) $("eT").value = r.ec_end_date;
        if (r.status === "retry") {
          showCaptcha(r.captcha_image_base64);
          $("eGo").disabled = true;
          return err(r.message || "Captcha incorrect. Try again.");
        }
        if (r.status !== "success") {
          $("eGo").disabled = false;
          return err(r.message || "EC fetch failed. Start again.");
        }
        $("eGo").disabled = false;
        $("eGo").textContent = "Search again";
        Object.assign(factsFor(getParcel()), {
          ec: {
            when: new Date().toISOString(),
            nil: !!r.nil,
            pdf: !!r.pdf,
            download_url: r.download_url || "",
            message: r.message || "",
            zone: picked($("eZ"))?.label || "",
            reg_district: picked($("eD"))?.label || "",
            sro: picked($("eS"))?.label || "",
            reg_village: picked($("eV"))?.label || "",
            from: $("eF").value,
            to: $("eT").value,
            survey: $("eSv").value.trim(),
            subdiv: $("eSd").value.trim(),
          },
        });
        if (r.nil)
          factsFor(getParcel()).loans = {
            verdict: "No documents registered in the EC period.",
            open_loans: 0,
            loans: [],
            entries: [],
            method: "nil EC",
            unmatched_closers: [],
          };
        $("eCapBox").style.display = "none";
        const when = new Date().toLocaleString();
        if (r.nil) {
          setLoanTile("good", "No loans");
          setTimeout(finishForReport, 1500);
          ok(`EC searched on tnreginet.gov.in · ${when}`);
          $("eResult").innerHTML =
            `<div class="ecnil"><b>Nil EC</b> · TNREGINET: “${esc(r.message)}”</div>
            <div class="dhint">No registered documents (sale, mortgage, lease…) were found for survey
            <b>${esc($("eSv").value)}</b> in <b>${esc($("eV").selectedOptions[0]?.text || "")}</b>
            between <b>${esc($("eF").value)}</b> and <b>${esc($("eT").value)}</b>, so no loans appear in this period.
            Check that the SRO and village are right before relying on it. A nil result can also mean the land is
            registered under a different village or SRO name.</div><div class="ecbtns">${reportBtn()}</div>`;
        } else if (r.pdf && r.download_url) {
          ok(`EC from tnreginet.gov.in · ${when}`);
          const fname = `EC_${($("eV").selectedOptions[0]?.text || "village").replace(/\W+/g, "_")}_S${$("eSv").value.replace(/\W+/g, "-")}.pdf`;
          $("eResult").innerHTML = `<div class="ecbtns">
              <a class="dbtn" href="${esc(r.download_url)}" download="${esc(fname)}">Download EC PDF</a>
              <a class="dbtn link" href="${esc(r.download_url)}" target="_blank">Open in new tab</a></div>
            <div id="eLoans"><div class="dstatus"><span class="spin"></span>Checking this EC for loans…</div></div>
            <iframe class="ecview" src="${esc(r.download_url)}" title="EC"></iframe>`;
          checkLoans(r.download_url.replace("/download/", "/loans/"));
        } else {
          setTimeout(finishForReport, 2500);
          ok(`EC search done on tnreginet.gov.in · ${when}`);
          $("eResult").innerHTML =
            `<div class="dhint">${esc(r.message || "")}</div>` +
            (r.result_image_base64
              ? `<img class="ecshot" src="data:image/png;base64,${r.result_image_base64}" alt="TNREGINET result page">`
              : `<pre class="ectext">${esc(r.result_text || "No result text")}</pre>`);
        }
      } catch (e) {
        busy(false);
        err(e.message);
      }
    };
    $("eCapTxt").onkeydown = (e) => {
      if (e.key === "Enter") $("eCapGo").click();
    };
    if (autoStart) $("eGo").click();
  }

  function init(parcelGetter) {
    getParcel = parcelGetter;
    $("docClose").onclick = closeByUser;
    $("docModal").onclick = (e) => {
      if (e.target.id === "docModal") closeByUser();
    };
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") close();
    });
    $("actPatta").onclick = () => openEservices("patta");
    $("actFMB").onclick = () => openEservices("fmb");
    $("actEC").onclick = openEC;
    if ($("actLoan")) $("actLoan").onclick = openEC;
  }
  return {
    init,
    openEC,
    facts: () => factsFor(getParcel()),
    _sim: sim,
    _toList: toList,
    _pick: pick,
  };
})();

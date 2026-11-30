(() => {
  "use strict";

  const state = {
    universe: null,
    company: null,
    asOf: null,
    periodId: null,
  };

  const els = {
    companyList: document.getElementById("company-list"),
    asOf: document.getElementById("as-of"),
    period: document.getElementById("period"),
    presets: document.getElementById("presets"),
    status: document.getElementById("status"),
    results: document.getElementById("results"),
    resultsKicker: document.getElementById("results-kicker"),
    resultsTitle: document.getElementById("results-title"),
    resultsBlurb: document.getElementById("results-blurb"),
    resultsFlag: document.getElementById("results-flag"),
    factRows: document.getElementById("fact-rows"),
    docketCaption: document.getElementById("docket-caption"),
    docketList: document.getElementById("docket-list"),
  };

  const params = new URLSearchParams(window.location.search);

  function companyByQuery(value) {
    const needle = (value || "").trim().toLowerCase();
    return state.universe.companies.find((c) => {
      if (c.cik === needle.padStart(10, "0")) return true;
      return (c.tickers || []).some((t) => t.toLowerCase() === needle);
    });
  }

  function currentCompany() {
    return state.universe.companies.find((c) => c.cik === state.company);
  }

  function currentPeriod(company) {
    return (company.featured_periods || []).find((p) => p.id === state.periodId)
      || company.featured_periods[0];
  }

  function setStatus(text) {
    if (!text) {
      els.status.hidden = true;
      els.status.textContent = "";
      return;
    }
    els.status.hidden = false;
    els.status.textContent = text;
  }

  function formatUsd(value, unit) {
    if (value == null) return "—";
    const n = Number(value);
    if (!Number.isFinite(n)) return `${value} ${unit || ""}`.trim();
    const abs = Math.abs(n);
    const signed = n < 0 ? "-" : "";
    const formatted = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(abs);
    if (!unit || unit === "USD") return `${signed}$${formatted}`;
    return `${signed}${formatted} ${unit}`;
  }

  const dateFmt = new Intl.DateTimeFormat("en-US", {
    timeZone: "UTC",
    year: "numeric",
    month: "short",
    day: "numeric",
  });

  function prettyDate(iso) {
    if (!iso) return "—";
    const [y, m, d] = iso.split("-").map((x) => Number(x));
    return dateFmt.format(new Date(Date.UTC(y, m - 1, d)));
  }

  function sourceBlock(fact) {
    if (!fact) return `<span class="muted">—</span>`;
    return `<div class="source"><span>${escapeHtml(fact.form)} · ${prettyDate(fact.filed)}</span><span class="accn">${escapeHtml(fact.accn)}</span></div>`;
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function statusBadge(row) {
    const result = row.result;
    if (result.outcome === "conflict") return `<span class="badge conflict">Conflict</span>`;
    if (result.look_ahead) return `<span class="badge look">Look-ahead</span>`;
    if (result.outcome === "missing" && result.available_in_corpus) {
      return `<span class="badge missing">Missing at T</span>`;
    }
    if (!result.available_in_corpus) return `<span class="badge missing">Not in corpus</span>`;
    return `<span class="badge clean">Clean</span>`;
  }

  function writeUrl() {
    const next = new URLSearchParams();
    const company = currentCompany();
    if (company && company.tickers[0]) next.set("company", company.tickers[0]);
    else if (state.company) next.set("company", state.company);
    if (state.asOf) next.set("as_of", state.asOf);
    if (state.periodId) next.set("period", state.periodId);
    const qs = next.toString();
    const url = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    window.history.replaceState({}, "", url);
  }

  function renderCompanies() {
    els.companyList.innerHTML = state.universe.companies
      .map((c) => {
        const ticker = (c.tickers || [])[0] || c.cik;
        const checked = c.cik === state.company ? "checked" : "";
        return `<label class="company-card">
          <input type="radio" name="company" value="${escapeHtml(c.cik)}" ${checked} />
          <span class="card-face">
            <span class="card-ticker">${escapeHtml(ticker)}</span>
            <span class="card-name">${escapeHtml(c.display_name)}</span>
            <span class="card-blurb">${escapeHtml(c.blurb)}</span>
          </span>
        </label>`;
      })
      .join("");
    els.companyList.querySelectorAll("input[name=company]").forEach((input) => {
      input.addEventListener("change", () => {
        state.company = input.value;
        const company = currentCompany();
        state.periodId = company.default_period_id || (company.featured_periods[0] || {}).id;
        const preset = (company.presets || [])[0];
        if (preset) {
          state.asOf = preset.as_of;
          if (preset.period_id) state.periodId = preset.period_id;
        }
        renderPeriods();
        renderPresets();
        els.asOf.value = state.asOf;
        writeUrl();
        loadWorkbook();
      });
    });
  }

  function renderPeriods() {
    const company = currentCompany();
    els.period.innerHTML = (company.featured_periods || [])
      .map((p) => {
        const selected = p.id === state.periodId ? "selected" : "";
        return `<option value="${escapeHtml(p.id)}" ${selected}>${escapeHtml(p.label)}</option>`;
      })
      .join("");
  }

  function renderPresets() {
    const company = currentCompany();
    els.presets.innerHTML = (company.presets || [])
      .map((p) => {
        const pressed = p.as_of === state.asOf && p.period_id === state.periodId;
        return `<button type="button" class="preset" data-id="${escapeHtml(p.id)}" aria-pressed="${pressed}">${escapeHtml(p.label)}</button>`;
      })
      .join("");
    els.presets.querySelectorAll("button").forEach((button) => {
      button.addEventListener("click", () => {
        const companyNow = currentCompany();
        const preset = (companyNow.presets || []).find((p) => p.id === button.dataset.id);
        if (!preset) return;
        state.asOf = preset.as_of;
        state.periodId = preset.period_id || state.periodId;
        els.asOf.value = state.asOf;
        renderPeriods();
        renderPresets();
        writeUrl();
        loadWorkbook();
      });
    });
  }

  function renderWorkbook(data) {
    els.results.hidden = false;
    const periodLabel = data.period.label || data.period.period_end;
    const start = data.period.period_start;
    const range = start
      ? `${prettyDate(start)} – ${prettyDate(data.period.period_end)}`
      : prettyDate(data.period.period_end);
    els.resultsKicker.textContent = `${data.company.display_name} · as of ${prettyDate(data.as_of)}`;
    els.resultsTitle.textContent = periodLabel;
    els.resultsBlurb.textContent = `${range}. ${data.company.blurb || ""}`.trim();

    const anyMissingOnly = data.line_items.every(
      (row) => row.result.outcome === "missing" && !row.result.look_ahead
    );
    if (data.look_ahead) {
      els.resultsFlag.className = "flag look";
      els.resultsFlag.textContent = "Look-ahead";
    } else if (anyMissingOnly && data.line_items.every((row) => !row.result.available_in_corpus || row.result.outcome === "missing")) {
      const allUnfiled = data.line_items.every(
        (row) => row.result.outcome === "missing" && row.result.available_in_corpus
      );
      els.resultsFlag.className = allUnfiled ? "flag missing" : "flag missing";
      els.resultsFlag.textContent = allUnfiled ? "Missing at T" : "See line items";
      if (data.line_items.some((row) => row.result.outcome === "ok" && !row.result.look_ahead)) {
        els.resultsFlag.className = "flag clean";
        els.resultsFlag.textContent = "No look-ahead";
      }
    } else {
      els.resultsFlag.className = "flag clean";
      els.resultsFlag.textContent = "No look-ahead";
    }

    els.factRows.innerHTML = data.line_items
      .map((row) => {
        const result = row.result;
        const asOf = result.as_of;
        const latest = result.latest;
        const cls = result.look_ahead ? "lookahead" : "";
        const asOfValue = asOf
          ? formatUsd(asOf.value, asOf.unit)
          : result.available_in_corpus
            ? `<span class="muted">Not yet filed</span>`
            : `<span class="muted">Not in corpus</span>`;
        const latestValue = latest
          ? formatUsd(latest.value, latest.unit)
          : `<span class="muted">—</span>`;
        return `<tr class="${cls}">
          <td>
            <span class="item-label">${escapeHtml(row.label)}</span>
            <span class="item-concept">${escapeHtml(result.query.concept)}</span>
          </td>
          <td class="money">${asOfValue}</td>
          <td>${sourceBlock(asOf)}</td>
          <td class="money">${latestValue}</td>
          <td>${sourceBlock(latest)}</td>
          <td>${statusBadge(row)}</td>
        </tr>`;
      })
      .join("");

    const trail = data.timeline || { events: [] };
    const concept = (trail.query && trail.query.concept) || "";
    els.docketCaption.textContent = concept
      ? `${concept} for ${periodLabel}. The dashed line is the as-of date.`
      : "";
    const events = trail.events || [];
    if (!events.length) {
      els.docketList.innerHTML = `<li class="docket-item"><div class="muted">No filings in this corpus for the timeline concept.</div></li>`;
      return;
    }

    const parts = [];
    let markInserted = false;
    const asOf = data.as_of;
    for (const event of events) {
      if (!markInserted && event.filed > asOf) {
        parts.push(`<li class="docket-asof-mark" aria-label="As-of date">As of ${prettyDate(asOf)}</li>`);
        markInserted = true;
      }
      const after = event.filed > asOf;
      const classes = ["docket-item"];
      if (event.revised) classes.push("revised");
      if (after) classes.push("after-t");
      const revise = event.revised ? `<span class="pill">Revised</span>` : "";
      const conflict = event.same_date_conflict ? `<span class="pill">Same-date conflict</span>` : "";
      const fact = event.fact;
      parts.push(`<li class="${classes.join(" ")}">
        <div class="docket-when">${prettyDate(fact.filed)}</div>
        <div class="docket-value">${formatUsd(fact.value, fact.unit)}${revise}${conflict}</div>
        <div class="docket-meta">${escapeHtml(fact.form)} · <span class="accn">${escapeHtml(fact.accn)}</span></div>
      </li>`);
    }
    if (!markInserted) {
      parts.push(`<li class="docket-asof-mark" aria-label="As-of date">As of ${prettyDate(asOf)} · end of the knowable record at T</li>`);
    }
    els.docketList.innerHTML = parts.join("");
  }

  async function loadWorkbook() {
    if (!state.company || !state.asOf || !state.periodId) return;
    setStatus("Reading the cabinet…");
    const qs = new URLSearchParams({
      company: state.company,
      as_of: state.asOf,
      period_id: state.periodId,
    });
    try {
      const response = await fetch(`/api/workbook?${qs.toString()}`);
      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));
        throw new Error(detail.detail || response.statusText);
      }
      const data = await response.json();
      setStatus("");
      renderWorkbook(data);
    } catch (err) {
      setStatus(`Could not run the query: ${err.message}`);
      els.results.hidden = true;
    }
  }

  function bindControls() {
    els.asOf.addEventListener("change", () => {
      state.asOf = els.asOf.value;
      renderPresets();
      writeUrl();
      loadWorkbook();
    });
    els.period.addEventListener("change", () => {
      state.periodId = els.period.value;
      renderPresets();
      writeUrl();
      loadWorkbook();
    });
  }

  async function start() {
    const response = await fetch("/api/companies");
    state.universe = await response.json();
    const requested = params.get("company") || params.get("cik") || params.get("ticker");
    const found = requested ? companyByQuery(requested) : null;
    const first = found || state.universe.companies[0];
    state.company = first.cik;
    state.periodId = params.get("period") || first.default_period_id || (first.featured_periods[0] || {}).id;
    const paramDate = params.get("as_of");
    if (paramDate) {
      state.asOf = paramDate;
    } else {
      const preset = (first.presets || [])[0];
      state.asOf = preset ? preset.as_of : "2019-06-06";
      if (preset && preset.period_id && !params.get("period")) state.periodId = preset.period_id;
    }
    els.asOf.value = state.asOf;
    renderCompanies();
    renderPeriods();
    renderPresets();
    bindControls();
    writeUrl();
    await loadWorkbook();
  }

  start().catch((err) => setStatus(`Could not load the fixture universe: ${err.message}`));
})();

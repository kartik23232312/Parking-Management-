/* ==========================================================================
   ParkSmart Web Edition — Client Application
   ========================================================================== */

(function () {
  "use strict";

  const state = {
    meta: null,
    user: null,
    theme: "dark",
    activeView: "dashboard",
    slotsCache: [],
    bugsCache: [],
    recordsCache: [],
    employeesCache: [],
  };

  const NAV_ITEMS = [
    { key: "dashboard", label: "Dashboard", icon: "📊", access: "all", title: "Dashboard Overview" },
    { key: "entry", label: "Vehicle Entry", icon: "🚗", access: "attendantOnly", title: "Vehicle Entry Registration" },
    { key: "exit", label: "Vehicle Exit & Bill", icon: "💳", access: "attendantOnly", title: "Vehicle Exit & Automated Billing" },
    { key: "slots", label: "Floors & Slots", icon: "🏢", access: "all", title: "Multi-Floor Building Slots & Pricing" },
    { key: "records", label: "Records & History", icon: "📋", access: "all", title: "Parking Records & History" },
    { key: "employees", label: "Employees", icon: "👥", access: "adminOnly", title: "Employee Account Management" },
    { key: "billing_rules", label: "Billing Functions", icon: "⚙️", access: "adminOnly", title: "Admin Billing & Pricing Functions" },
    { key: "bug_tracker", label: "Bug Tracker (Q09)", icon: "🐛", access: "all", title: "Q09 Bug Tracker & Quality Assurance" },
    { key: "reports", label: "Reports & Analytics", icon: "📈", access: "adminOnly", title: "Analytical Reports & Export" },
  ];

  // ==========================================================================
  // UTILITIES
  // ==========================================================================

  function escapeHtml(val) {
    if (val === null || val === undefined) return "";
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function currency(val) {
    const sym = (state.meta && state.meta.currency_symbol) || "₹";
    const num = Number(val || 0);
    return `${sym}${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }

  function showToast(message, level = "info") {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = `toast toast-${level}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3600);
  }

  async function apiRequest(url, options = {}) {
    const fetchOpts = {
      method: options.method || "GET",
      credentials: "same-origin",
      headers: {},
    };
    if (options.body !== undefined) {
      fetchOpts.headers["Content-Type"] = "application/json";
      fetchOpts.body = JSON.stringify(options.body);
    }

    const res = await fetch(url, fetchOpts);
    const contentType = res.headers.get("content-type") || "";
    const payload = contentType.includes("application/json") ? await res.json() : null;

    if (!res.ok) {
      if (res.status === 401 && state.user && !url.includes("/api/auth/login")) {
        state.user = null;
        renderAuthScreen(false);
        showToast("Session expired. Please sign in again.", "warning");
      }
      const err = new Error((payload && (payload.detail || payload.error)) || `Request failed (${res.status})`);
      err.status = res.status;
      err.payload = payload;
      throw err;
    }
    return payload;
  }

  function applyTheme(theme) {
    const normalized = theme === "light" ? "light" : "dark";
    state.theme = normalized;
    document.documentElement.setAttribute("data-theme", normalized);
    localStorage.setItem("parksmart_theme", normalized);

    const btnText = normalized === "dark" ? "☀️ Light" : "🌙 Dark";
    const topBtn = document.getElementById("theme-toggle-btn");
    const authBtn = document.getElementById("auth-theme-toggle");
    const homeBtn = document.getElementById("home-theme-toggle");
    if (topBtn) topBtn.textContent = btnText;
    if (authBtn) authBtn.textContent = btnText;
    if (homeBtn) homeBtn.textContent = btnText;
  }

  async function toggleTheme() {
    const next = state.theme === "dark" ? "light" : "dark";
    applyTheme(next);
    if (state.user) {
      try {
        await apiRequest("/api/theme", { method: "POST", body: { theme: next } });
      } catch (_) {
        // Local preference already updated
      }
    }
  }

  // ==========================================================================
  // MODAL HELPERS
  // ==========================================================================

  function openModal(title, htmlContent, onMount) {
    const root = document.getElementById("modal-root");
    document.getElementById("modal-title").textContent = title;
    const body = document.getElementById("modal-body");
    body.innerHTML = htmlContent;
    root.classList.remove("hidden");
    if (typeof onMount === "function") {
      onMount(body);
    }
  }

  function closeModal() {
    document.getElementById("modal-root").classList.add("hidden");
    document.getElementById("modal-body").innerHTML = "";
  }

  // ==========================================================================
  // SVG VECTOR CHARTS
  // ==========================================================================

  function buildDonutSvg(segments, centerLabelTop, centerLabelSub) {
    const total = segments.reduce((acc, s) => acc + Number(s.value || 0), 0);
    const size = 210;
    const cx = 105;
    const cy = 105;
    const radius = 74;
    const strokeWidth = 28;
    const circumference = 2 * Math.PI * radius;

    let offset = 0;
    const circles = total > 0
      ? segments
          .filter((s) => Number(s.value) > 0)
          .map((s) => {
            const frac = Number(s.value) / total;
            const dash = frac * circumference;
            const gap = circumference - dash;
            const el = `<circle cx="${cx}" cy="${cy}" r="${radius}" fill="transparent"
              stroke="${escapeHtml(s.color)}" stroke-width="${strokeWidth}"
              stroke-dasharray="${dash.toFixed(2)} ${gap.toFixed(2)}"
              stroke-dashoffset="${(-offset).toFixed(2)}"
              transform="rotate(-90 ${cx} ${cy})" />`;
            offset += dash;
            return el;
          })
          .join("")
      : `<circle cx="${cx}" cy="${cy}" r="${radius}" fill="transparent" stroke="var(--border)" stroke-width="${strokeWidth}" />`;

    const svg = `
      <svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" role="img" aria-label="Donut chart">
        ${circles}
        <text x="${cx}" y="${cy - 2}" text-anchor="middle" fill="var(--text-primary)" font-size="24" font-weight="800">${escapeHtml(centerLabelTop)}</text>
        <text x="${cx}" y="${cy + 18}" text-anchor="middle" fill="var(--text-secondary)" font-size="11" font-weight="700">${escapeHtml(centerLabelSub)}</text>
      </svg>
    `;

    const legend = segments
      .map(
        (s) => `
        <div class="legend-row">
          <span class="legend-dot" style="background:${escapeHtml(s.color)}"></span>
          <span><strong>${escapeHtml(s.label)}</strong>: ${escapeHtml(s.value)}</span>
        </div>`
      )
      .join("");

    return `<div class="chart-wrap">${svg}<div class="chart-legend">${legend}</div></div>`;
  }

  function buildBarChartSvg(labels, values) {
    const w = 520;
    const h = 230;
    const padLeft = 52;
    const padBottom = 34;
    const padTop = 22;
    const chartW = w - padLeft - 16;
    const chartH = h - padTop - padBottom;
    const maxVal = Math.max(10, ...values);
    const barSlot = chartW / Math.max(1, labels.length);
    const barW = Math.min(42, barSlot * 0.56);

    const bars = labels
      .map((lbl, idx) => {
        const val = Number(values[idx] || 0);
        const bh = (val / maxVal) * chartH;
        const x = padLeft + idx * barSlot + (barSlot - barW) / 2;
        const y = padTop + chartH - bh;
        return `
          <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(2, bh).toFixed(1)}" rx="5" fill="var(--primary)" />
          <text x="${(x + barW / 2).toFixed(1)}" y="${(y - 6).toFixed(1)}" text-anchor="middle" fill="var(--text-secondary)" font-size="10" font-weight="600">${escapeHtml(val.toFixed(0))}</text>
          <text x="${(x + barW / 2).toFixed(1)}" y="${h - 10}" text-anchor="middle" fill="var(--text-secondary)" font-size="11">${escapeHtml(lbl)}</text>
        `;
      })
      .join("");

    return `
      <svg viewBox="0 0 ${w} ${h}" style="width:100%;max-height:240px;" role="img" aria-label="7-day revenue bar chart">
        <line x1="${padLeft}" y1="${padTop}" x2="${padLeft}" y2="${padTop + chartH}" stroke="var(--border)" stroke-width="1" />
        <line x1="${padLeft}" y1="${padTop + chartH}" x2="${w - 10}" y2="${padTop + chartH}" stroke="var(--border)" stroke-width="1" />
        <text x="${padLeft - 6}" y="${padTop + 6}" text-anchor="end" fill="var(--text-secondary)" font-size="10">${escapeHtml(maxVal.toFixed(0))}</text>
        <text x="${padLeft - 6}" y="${padTop + chartH}" text-anchor="end" fill="var(--text-secondary)" font-size="10">0</text>
        ${bars}
      </svg>
    `;
  }

  // ==========================================================================
  // BOOTSTRAP, HOME SCREEN & AUTH FLOW
  // ==========================================================================

  const VEHICLE_ICONS = {
    Car: "🚗",
    Bike: "🏍️",
    Scooter: "🛵",
    Other: "🚐",
  };

  const OFFLINE_PREVIEW_META = {
    app_name: "ParkSmart",
    subtitle: "Smart Parking Management System",
    version: "1.0.0",
    quality_goal: "Q09 — Reduce Bugs",
    currency_symbol: "₹",
    vehicle_types: ["Car", "Bike", "Scooter", "Other"],
    vehicle_rates: { Car: 30, Bike: 15, Scooter: 15, Other: 45 },
    billing_rules: { grace_period_minutes: 15, minimum_charge: 20 },
    public_summary: {
      active_floors: 2,
      total_slots: 20,
      available_slots: 14,
      occupied_slots: 6,
      grace_period_minutes: 15,
      minimum_charge: 20,
      floors: [
        { floor_code: "GF", floor_name: "Ground Floor", floor_number: 0, total_slots: 10, available_slots: 6, occupied_slots: 4 },
        { floor_code: "F1", floor_name: "Floor 1", floor_number: 1, total_slots: 10, available_slots: 8, occupied_slots: 2 },
      ],
    },
    theme: "dark",
    is_first_run: false,
    user: null,
    is_offline_preview: true,
  };

  async function bootstrap() {
    const offlineBanner = document.getElementById("offline-server-banner");
    try {
      if (window.location.protocol === "file:") {
        throw new Error("Opened directly via file:// without Python web server.");
      }
      const data = await apiRequest("/api/bootstrap");
      if (offlineBanner) offlineBanner.classList.add("hidden");
      state.meta = data;
      state.user = data.user;
      const savedLocalTheme = localStorage.getItem("parksmart_theme");
      applyTheme(savedLocalTheme || data.theme || "dark");

      document.getElementById("brand-meta").textContent = `v${data.version} • Q09`;
      document.getElementById("home-brand-sub").textContent = `v${data.version} • Multi-Floor Parking Hub`;
      document.getElementById("auth-subtitle").textContent = `${data.subtitle} • ${data.quality_goal}`;
      document.getElementById("home-footer-meta").textContent = `Web Edition v${data.version} • ${data.quality_goal}`;

      populateHomeScreen(data);

      if (data.user && window.location.hash !== "#home") {
        renderAppShell();
      } else {
        renderHomeScreen(false);
      }
    } catch (err) {
      // Never leave a blank page if opened directly from file:// or while server is offline
      state.meta = OFFLINE_PREVIEW_META;
      state.user = null;
      applyTheme(localStorage.getItem("parksmart_theme") || "dark");
      populateHomeScreen(OFFLINE_PREVIEW_META);
      renderHomeScreen(false);
      if (offlineBanner) offlineBanner.classList.remove("hidden");
    }
  }

  function populateHomeScreen(data) {
    const summary = data?.public_summary || {};
    const rates = data?.vehicle_rates || {};
    const rules = data?.billing_rules || {};

    const totalSlots = Number(summary.total_slots ?? 0);
    const availSlots = Number(summary.available_slots ?? 0);
    const occSlots = Number(summary.occupied_slots ?? 0);
    const otherSlots = Math.max(0, totalSlots - availSlots - occSlots);

    document.getElementById("home-avail-count").textContent = availSlots;
    document.getElementById("home-total-count").textContent = totalSlots;
    document.getElementById("home-floors-count").textContent = summary.active_floors ?? 0;
    document.getElementById("home-occ-count").textContent = occSlots;

    const donutEl = document.getElementById("home-occupancy-donut");
    if (donutEl) {
      donutEl.innerHTML = buildDonutSvg(
        [
          { label: "Available", value: availSlots, color: "#10b981" },
          { label: "Occupied", value: occSlots, color: "#ef4444" },
          ...(otherSlots > 0 ? [{ label: "Other", value: otherSlots, color: "#f59e0b" }] : []),
        ],
        totalSlots,
        "TOTAL"
      );
    }

    const graceMins = rules.grace_period_minutes ?? summary.grace_period_minutes ?? 15;
    const minCharge = rules.minimum_charge ?? summary.minimum_charge ?? 20;
    document.getElementById("home-grace-note").textContent =
      `Grace Period: ${graceMins} min free • Minimum Charge: ${currency(minCharge)} • Ceiling hourly billing`;
    document.getElementById("home-pricing-subtitle").textContent =
      `Uniform bays across all floors — ${graceMins} min free grace period, ${currency(minCharge)} minimum fee.`;

    const floors = Array.isArray(summary.floors) ? summary.floors : [];
    const floorsGrid = document.getElementById("home-floors-grid");
    if (floors.length > 0) {
      floorsGrid.innerHTML = floors
        .map((fl) => {
          const total = Number(fl.total_slots || 0);
          const avail = Number(fl.available_slots || 0);
          const occ = Number(fl.occupied_slots || 0);
          const availPct = total > 0 ? Math.round((avail / total) * 100) : 0;
          return `
            <div class="card home-floor-card">
              <div class="home-floor-top">
                <strong>${escapeHtml(fl.floor_name)}</strong>
                <span class="home-floor-code">${escapeHtml(fl.floor_code)}</span>
              </div>
              <div class="muted">${avail} available of ${total} slots • ${occ} occupied</div>
              <div class="home-progress-track">
                <div class="home-progress-fill" style="width:${availPct}%"></div>
              </div>
              <div class="muted" style="font-size:12px;">${availPct}% Open Capacity</div>
            </div>
          `;
        })
        .join("");
    } else {
      floorsGrid.innerHTML = `<div class="card home-floor-card muted">No active floors configured yet. Sign in as Administrator to add floors.</div>`;
    }

    const vTypes = Array.isArray(data?.vehicle_types) ? data.vehicle_types : Object.keys(rates);
    document.getElementById("home-rates-grid").innerHTML = vTypes
      .map((vt) => {
        const rate = rates[vt] ?? 30;
        const icon = VEHICLE_ICONS[vt] || "🚙";
        return `
          <div class="card home-rate-card">
            <div class="home-rate-icon">${icon}</div>
            <div class="home-rate-type">${escapeHtml(vt)}</div>
            <div class="home-rate-price">${currency(rate)}<span style="font-size:14px;font-weight:500;">/hr</span></div>
            <div class="muted" style="font-size:12px;">Valid across all parking floors</div>
          </div>
        `;
      })
      .join("");

    const topSignIn = document.getElementById("home-signin-btn");
    const heroSignIn = document.getElementById("hero-signin-btn");
    const footerSignIn = document.getElementById("footer-signin-btn");
    if (state.user) {
      topSignIn.textContent = `Open Dashboard (${state.user.username}) →`;
      heroSignIn.textContent = "Go to Dashboard →";
      footerSignIn.textContent = "Open Dashboard";
    } else if (data?.is_first_run) {
      topSignIn.textContent = "Setup Admin →";
      heroSignIn.textContent = "Setup Administrator Account →";
      footerSignIn.textContent = "Setup Admin";
    } else {
      topSignIn.textContent = "Sign In";
      heroSignIn.textContent = "Sign In to System →";
      footerSignIn.textContent = "Sign In";
    }
  }

  async function renderHomeScreen(refresh = true) {
    document.getElementById("auth-screen").classList.add("hidden");
    document.getElementById("app-shell").classList.add("hidden");
    document.getElementById("home-screen").classList.remove("hidden");

    if (state.meta) {
      populateHomeScreen(state.meta);
    }
    if (refresh) {
      try {
        const fresh = await apiRequest("/api/bootstrap");
        state.meta = fresh;
        state.user = fresh.user;
        populateHomeScreen(fresh);
      } catch (_) {
        // Keep cached home state if offline
      }
    }
  }

  function openSignInFromHome(portalHint = null) {
    if (state.meta?.is_offline_preview) {
      showToast("Start the Python server first: python main.py --open (http://127.0.0.1:8000)", "warning");
      return;
    }
    if (state.user) {
      renderAppShell();
      return;
    }
    renderAuthScreen(!!state.meta?.is_first_run, portalHint);
  }

  function renderAuthScreen(isFirstRun, portalHint = null) {
    document.getElementById("home-screen").classList.add("hidden");
    document.getElementById("app-shell").classList.add("hidden");
    document.getElementById("auth-screen").classList.remove("hidden");

    const loginForm = document.getElementById("login-form");
    const setupForm = document.getElementById("setup-form");
    const portalBadge = document.getElementById("auth-portal-badge");
    document.getElementById("login-error").classList.add("hidden");
    document.getElementById("setup-error").classList.add("hidden");

    if (isFirstRun) {
      document.getElementById("auth-title").textContent = "ParkSmart First-Run Setup";
      portalBadge.classList.add("hidden");
      loginForm.classList.add("hidden");
      setupForm.classList.remove("hidden");
    } else {
      document.getElementById("auth-title").textContent = `${state.meta?.app_name || "ParkSmart"} Sign In`;
      if (portalHint === "admin") {
        portalBadge.textContent = "🛡️ Administrator Portal Access";
      } else if (portalHint === "attendant") {
        portalBadge.textContent = "🚗 Parking Staff / User Portal Access";
      } else {
        portalBadge.textContent = "🔐 Administrator & Staff Sign In";
      }
      portalBadge.classList.remove("hidden");
      setupForm.classList.add("hidden");
      loginForm.classList.remove("hidden");
      document.getElementById("login-username").focus();
    }
  }

  function renderAppShell() {
    document.getElementById("home-screen").classList.add("hidden");
    document.getElementById("auth-screen").classList.add("hidden");
    document.getElementById("app-shell").classList.remove("hidden");

    const user = state.user;
    document.getElementById("user-display-name").textContent = user.full_name;
    const roleBadge = document.getElementById("user-role-badge");
    roleBadge.textContent = user.role_name.toUpperCase();
    roleBadge.className = `role-badge ${user.is_admin ? "badge-blue" : "badge-green"}`;

    const navEl = document.getElementById("sidebar-nav");
    navEl.innerHTML = "";
    const allowedItems = NAV_ITEMS.filter((item) => {
      if (item.access === "adminOnly") return user.is_admin;
      if (item.access === "attendantOnly") return !user.is_admin;
      return true;
    });
    allowedItems.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "nav-item";
      btn.dataset.view = item.key;
      btn.innerHTML = `<span>${item.icon}</span><span>${escapeHtml(item.label)}</span>`;
      btn.addEventListener("click", () => {
        closeMobileSidebar();
        navigateTo(item.key);
      });
      navEl.appendChild(btn);
    });

    const hashKey = (window.location.hash || "").replace("#", "");
    const isAllowed = allowedItems.some((i) => i.key === hashKey);
    navigateTo(isAllowed ? hashKey : "dashboard");
  }

  function navigateTo(key) {
    const item = NAV_ITEMS.find((i) => i.key === key);
    const isAdmin = !!state.user?.is_admin;
    if (!item || (item.access === "adminOnly" && !isAdmin) || (item.access === "attendantOnly" && isAdmin)) {
      key = "dashboard";
    }
    state.activeView = key;
    if (window.location.hash !== `#${key}`) {
      history.replaceState(null, "", `#${key}`);
    }

    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === key);
    });

    document.querySelectorAll(".view").forEach((sec) => {
      sec.classList.add("hidden");
    });

    const target = document.getElementById(`view-${key}`);
    if (target) target.classList.remove("hidden");

    const activeMeta = NAV_ITEMS.find((i) => i.key === key);
    document.getElementById("page-title").textContent = activeMeta ? activeMeta.title : "ParkSmart";

    const loaders = {
      dashboard: loadDashboardView,
      entry: loadEntryView,
      exit: loadExitView,
      slots: loadSlotsView,
      records: loadRecordsView,
      employees: loadEmployeesView,
      billing_rules: loadBillingRulesView,
      bug_tracker: loadBugTrackerView,
      reports: loadReportsView,
    };
    if (loaders[key]) {
      loaders[key]();
    }
  }

  // ==========================================================================
  // VIEW 1: DASHBOARD
  // ==========================================================================

  async function loadDashboardView() {
    const container = document.getElementById("view-dashboard");
    container.innerHTML = `<div class="card muted">Loading live metrics...</div>`;
    try {
      const data = await apiRequest("/api/dashboard");
      const donutHtml = buildDonutSvg(
        [
          { label: "Available", value: data.available_slots, color: "#10B981" },
          { label: "Occupied", value: data.occupied_slots, color: "#EF4444" },
          { label: "Reserved", value: data.reserved_slots, color: "#F59E0B" },
          { label: "Maintenance", value: data.maintenance_slots, color: "#6B7280" },
        ],
        `${data.occupancy_percentage}%`,
        `${data.occupied_slots}/${data.total_slots} OCCUPIED`
      );

      const rowsHtml = data.recent_records.length
        ? data.recent_records
            .map((r) => {
              const active = r.is_currently_parked;
              const badge = active
                ? `<span class="badge badge-green">Parked</span>`
                : `<span class="badge badge-gray">Exited</span>`;
              const fee = r.total_amount !== null ? currency(r.total_amount) : "-";
              return `
                <tr>
                  <td><strong>${escapeHtml(r.vehicle_number)}</strong></td>
                  <td>${escapeHtml(r.vehicle_type)}</td>
                  <td>${escapeHtml(r.floor_name || "-")}</td>
                  <td>${escapeHtml(r.slot_id)}</td>
                  <td>${escapeHtml((r.entry_time || "").slice(0, 16))}</td>
                  <td>${badge}</td>
                  <td>${escapeHtml(fee)}</td>
                </tr>`;
            })
            .join("")
        : `<tr><td colspan="7" class="muted">No recent parking transactions yet.</td></tr>`;

      const floorsHtml = (data.floors || []).length
        ? data.floors
            .map(
              (f) => `
              <tr>
                <td><strong>${escapeHtml(f.floor_name)}</strong> <span class="badge badge-gray">${escapeHtml(f.floor_code)}</span></td>
                <td>${f.is_active ? '<span class="badge badge-green">Active</span>' : '<span class="badge badge-red">Inactive</span>'}</td>
                <td>${escapeHtml(f.available_slots)}</td>
                <td>${escapeHtml(f.occupied_slots)}</td>
                <td><strong>${escapeHtml(f.total_slots)}</strong></td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="5" class="muted">No floors configured.</td></tr>`;

      const quickActionsHtml = state.user?.is_admin
        ? `
          <button type="button" class="btn btn-primary" data-nav="slots">🏢 Manage Floors &amp; Add Slots</button>
          <button type="button" class="btn btn-success" data-nav="billing_rules">⚙️ Update Billing Functions</button>
          <button type="button" class="btn btn-secondary" data-nav="employees">👥 Manage Employees</button>
          <button type="button" class="btn btn-secondary" data-nav="reports">📈 Reports &amp; Analytics</button>
        `
        : `
          <button type="button" class="btn btn-success" data-nav="entry">🚗 Register Vehicle Entry</button>
          <button type="button" class="btn btn-primary" data-nav="exit">💳 Vehicle Exit &amp; Checkout</button>
          <button type="button" class="btn btn-secondary" data-nav="slots">🏢 View Building Floors &amp; Slots</button>
        `;

      container.innerHTML = `
        <div class="kpi-grid-5">
          <div class="stat-card">
            <div class="stat-card-top"><span>🅿️ Total Slots</span><span class="badge badge-blue">CAPACITY</span></div>
            <div class="stat-value">${escapeHtml(data.total_slots)}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>🟢 Available</span><span class="badge badge-green">READY</span></div>
            <div class="stat-value">${escapeHtml(data.available_slots)}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>🔴 Occupied</span><span class="badge badge-red">IN USE</span></div>
            <div class="stat-value">${escapeHtml(data.occupied_slots)}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>🚗 Today's Entries</span><span class="badge badge-blue">TODAY</span></div>
            <div class="stat-value">${escapeHtml(data.entries_today)}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>💰 Today's Revenue</span><span class="badge badge-green">EARNED</span></div>
            <div class="stat-value">${escapeHtml(currency(data.revenue_today))}</div>
          </div>
        </div>

        <div class="grid-split">
          <div class="card">
            <h3 class="card-title">Real-Time Parking Occupancy</h3>
            ${donutHtml}
          </div>
          <div class="card form-stack">
            <h3 class="card-title">Quick Operations</h3>
            ${quickActionsHtml}
          </div>
        </div>

        <div class="card" style="margin-bottom:18px;">
          <h3 class="card-title">🏢 Multi-Floor Building Status</h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>Floor</th><th>Status</th><th>Available</th><th>Occupied</th><th>Total Slots</th></tr>
              </thead>
              <tbody>${floorsHtml}</tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h3 class="card-title">Recent Activity Stream</h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Vehicle No</th>
                  <th>Type</th>
                  <th>Floor</th>
                  <th>Slot</th>
                  <th>Entry Time</th>
                  <th>Status</th>
                  <th>Amount</th>
                </tr>
              </thead>
              <tbody>${rowsHtml}</tbody>
            </table>
          </div>
        </div>
      `;

      container.querySelectorAll("[data-nav]").forEach((btn) => {
        btn.addEventListener("click", () => navigateTo(btn.dataset.nav));
      });
    } catch (err) {
      container.innerHTML = `<div class="form-error">${escapeHtml(err.message)}</div>`;
    }
  }

  // ==========================================================================
  // VIEW 2: VEHICLE ENTRY
  // ==========================================================================

  async function loadEntryView() {
    const container = document.getElementById("view-entry");
    container.innerHTML = `<div class="card card-centered muted">Loading building floors &amp; available slots...</div>`;
    try {
      const slotRes = await apiRequest("/api/slots?status=Available");
      const allAvailSlots = (slotRes.slots || []).filter((s) => s.is_enabled);
      const activeFloors = (slotRes.floors || []).filter((f) => f.is_active);
      const activeFloorIds = new Set(activeFloors.map((f) => f.floor_id));
      const availSlots = allAvailSlots.filter((s) => activeFloorIds.has(s.floor_id));
      const vehicleTypes = Object.keys(state.meta?.vehicle_types || { Car: 1.0, Bike: 0.5, Scooter: 0.5, Other: 1.5 });

      const floorOptions = [
        `<option value="All">All Active Floors</option>`,
        ...activeFloors.map(
          (f) => `<option value="${escapeHtml(f.floor_id)}">${escapeHtml(f.floor_name)} [${escapeHtml(f.floor_code)}] (${escapeHtml(f.available_slots)} free)</option>`
        ),
      ].join("");

      const typeOptions = vehicleTypes
        .map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`)
        .join("");

      container.innerHTML = `
        <div class="card card-centered">
          <h3 class="card-title" style="font-size:21px;">🚗 New Vehicle Entry</h3>
          <p class="muted" style="margin-top:0;margin-bottom:18px;font-size:13px;">Select a building floor and available slot to record vehicle entry.</p>

          <form id="entry-form" class="form-stack">
            <div class="form-grid-2">
              <div class="field">
                <label for="entry-reg">Vehicle Registration No. *</label>
                <input id="entry-reg" type="text" placeholder="e.g. MH12AB1234 or DL 01 CD 5678" style="text-transform:uppercase;" required />
                <span class="muted" style="font-size:11px;">Valid plate required (e.g. MH12AB1234, DL 01 CD 5678, 22BH1234AB)</span>
              </div>
              <div class="field">
                <label for="entry-floor">Building Floor</label>
                <select id="entry-floor">${floorOptions}</select>
              </div>
            </div>

            <div class="form-grid-2">
              <div class="field">
                <label for="entry-type">Vehicle Type *</label>
                <select id="entry-type">${typeOptions}</select>
              </div>
              <div class="field">
                <label for="entry-slot">Assign Parking Slot *</label>
                <select id="entry-slot"></select>
              </div>
            </div>

            <div class="form-grid-2">
              <div class="field">
                <label for="entry-cust-name">Customer Name (Optional)</label>
                <input id="entry-cust-name" type="text" placeholder="e.g. Rohan Sharma" />
              </div>
              <div class="field">
                <label for="entry-cust-phone">Phone Number (Optional)</label>
                <input id="entry-cust-phone" type="text" placeholder="e.g. 9876543210" />
              </div>
            </div>

            <div id="entry-preview" class="preview-box">Calculating applicable rate...</div>
            <div id="entry-error" class="form-error hidden"></div>

            <button id="entry-submit-btn" type="submit" class="btn btn-success btn-block">
              Confirm &amp; Register Vehicle Entry
            </button>
          </form>
        </div>
      `;

      const floorSelect = document.getElementById("entry-floor");
      const slotSelect = document.getElementById("entry-slot");
      const typeSelect = document.getElementById("entry-type");
      const submitBtn = document.getElementById("entry-submit-btn");
      const previewEl = document.getElementById("entry-preview");

      function populateSlotsByFloor() {
        const fid = floorSelect.value;
        const filtered = fid === "All" ? availSlots : availSlots.filter((s) => String(s.floor_id) === fid);
        if (filtered.length) {
          slotSelect.innerHTML = filtered
            .map(
              (s) =>
                `<option value="${escapeHtml(s.slot_id)}">${escapeHtml(s.floor_code || "G")} • ${escapeHtml(s.slot_id)}</option>`
            )
            .join("");
          slotSelect.disabled = false;
          submitBtn.disabled = false;
        } else {
          slotSelect.innerHTML = `<option value="">No available slots on selected floor</option>`;
          slotSelect.disabled = true;
          submitBtn.disabled = true;
        }
        updatePreview();
      }

      async function updatePreview() {
        const sid = slotSelect.value;
        const vtype = typeSelect.value;
        if (!sid) {
          previewEl.textContent = "No available parking slots remaining on this floor.";
          return;
        }
        const matched = availSlots.find((s) => s.slot_id === sid);
        const floorText = matched?.floor_name ? `${matched.floor_name} • ` : "";
        try {
          const p = await apiRequest("/api/pricing/preview", {
            method: "POST",
            body: { slot_id: sid, vehicle_type: vtype },
          });
          previewEl.textContent = `Vehicle Type: ${p.vehicle_type}  |  Hourly Tariff: ${currency(p.effective_rate)}/hr  |  Assigned Slot: ${floorText}${p.slot_id}`;
        } catch (e) {
          previewEl.textContent = e.message;
        }
      }

      floorSelect.addEventListener("change", populateSlotsByFloor);
      slotSelect.addEventListener("change", updatePreview);
      typeSelect.addEventListener("change", updatePreview);
      populateSlotsByFloor();

      document.getElementById("entry-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const errBox = document.getElementById("entry-error");
        errBox.classList.add("hidden");
        try {
          const res = await apiRequest("/api/parking/entry", {
            method: "POST",
            body: {
              vehicle_number: document.getElementById("entry-reg").value,
              vehicle_type: typeSelect.value,
              slot_id: slotSelect.value,
              customer_name: document.getElementById("entry-cust-name").value,
              customer_phone: document.getElementById("entry-cust-phone").value,
            },
          });
          showToast(res.message, "success");
          loadEntryView();
        } catch (err) {
          errBox.textContent = err.message;
          errBox.classList.remove("hidden");
        }
      });
    } catch (err) {
      container.innerHTML = `<div class="form-error">${escapeHtml(err.message)}</div>`;
    }
  }

  // ==========================================================================
  // VIEW 3: VEHICLE EXIT & BILLING
  // ==========================================================================

  async function loadExitView() {
    const container = document.getElementById("view-exit");
    container.innerHTML = `
      <div class="card" style="margin-bottom:16px;">
        <h3 class="card-title" style="font-size:20px;">💳 Vehicle Exit &amp; Checkout</h3>
        <p class="muted" style="margin:0 0 12px;font-size:13px;">Search active vehicles by registration number or assigned slot ID.</p>
        <form id="exit-search-form" class="toolbar" style="margin-bottom:0;">
          <input id="exit-query" type="text" style="flex:1;min-width:220px;" placeholder="Enter Registration Number (e.g. MH12AB1234) or Slot (e.g. P005)" />
          <button type="submit" class="btn btn-primary">Search Vehicle</button>
        </form>
        <div id="active-chips" class="chip-row"></div>
      </div>
      <div id="exit-details" class="card">
        <div class="muted" style="text-align:center;padding:34px 12px;">
          🔍 Search for an active vehicle above (or click a parked vehicle chip) to calculate charges and checkout.
        </div>
      </div>
    `;

    try {
      const recData = await apiRequest("/api/records?status=active&limit=12");
      const chipsEl = document.getElementById("active-chips");
      if (recData.records && recData.records.length) {
        chipsEl.innerHTML = recData.records
          .map(
            (r) =>
              `<button type="button" class="chip" data-q="${escapeHtml(r.vehicle_number)}">${escapeHtml(r.slot_id)} • ${escapeHtml(r.vehicle_number)}</button>`
          )
          .join("");
        chipsEl.querySelectorAll(".chip").forEach((chip) => {
          chip.addEventListener("click", () => {
            document.getElementById("exit-query").value = chip.dataset.q;
            performExitSearch(chip.dataset.q);
          });
        });
      }
    } catch (_) {}

    document.getElementById("exit-search-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const q = document.getElementById("exit-query").value.trim();
      if (q) performExitSearch(q);
    });
  }

  async function performExitSearch(query) {
    const detailsEl = document.getElementById("exit-details");
    detailsEl.innerHTML = `<div class="muted">Calculating charges...</div>`;
    try {
      const data = await apiRequest(`/api/parking/active?q=${encodeURIComponent(query)}`);
      if (!data.found) {
        detailsEl.innerHTML = `
          <div class="form-error" style="text-align:center;">
            No active parking session found for '<strong>${escapeHtml(query)}</strong>'. Check the registration number or verify if the vehicle has already exited.
          </div>`;
        return;
      }

      const r = data.record;
      const b = data.bill;
      detailsEl.innerHTML = `
        <div class="grid-split" style="margin-bottom:0;">
          <div class="form-stack">
            <h3 class="card-title">Parking Session Details</h3>
            <div class="preview-box form-stack" style="gap:8px;font-weight:400;">
              <div><strong>Vehicle No:</strong> ${escapeHtml(r.vehicle_number)}</div>
              <div><strong>Vehicle Type:</strong> ${escapeHtml(r.vehicle_type)}</div>
              <div><strong>Building Floor:</strong> ${escapeHtml(r.floor_name || "Building Parking")}</div>
              <div><strong>Assigned Slot:</strong> ${escapeHtml(r.slot_id)}</div>
              <div><strong>Entry Time:</strong> ${escapeHtml(r.entry_time)}</div>
              <div><strong>Duration:</strong> ${escapeHtml(data.duration_formatted)} (${escapeHtml(data.duration_minutes)} mins)</div>
              <div><strong>Customer:</strong> ${escapeHtml(r.customer_name || "Walk-in")} ${r.customer_phone ? `(${escapeHtml(r.customer_phone)})` : ""}</div>
            </div>
          </div>

          <div class="form-stack">
            <h3 class="card-title">Billing Breakdown</h3>
            <div class="preview-box form-stack" style="gap:8px;font-weight:400;">
              <div><strong>${escapeHtml(r.vehicle_type)} Hourly Rate:</strong> ${escapeHtml(currency(b.effective_hourly_rate))}/hr</div>
              <div><strong>Chargeable Hours:</strong> ${escapeHtml(b.chargeable_hours)} hr(s)</div>
              <div><strong>Note:</strong> ${escapeHtml(b.billing_note)}</div>
              <div style="font-size:20px;font-weight:800;color:var(--success);padding-top:6px;border-top:1px solid var(--border);">
                Total Payable: ${escapeHtml(currency(b.total_amount))}
              </div>
            </div>

            <div class="field">
              <label for="exit-payment-status">Payment Status</label>
              <select id="exit-payment-status">
                <option value="Paid">Paid</option>
                <option value="Waived">Waived</option>
              </select>
            </div>
            <button id="confirm-exit-btn" type="button" class="btn btn-success btn-block">
              Confirm Checkout &amp; Generate Receipt
            </button>
          </div>
        </div>
      `;

      document.getElementById("confirm-exit-btn").addEventListener("click", async () => {
        try {
          const res = await apiRequest("/api/parking/exit", {
            method: "POST",
            body: {
              record_id: r.record_id,
              payment_status: document.getElementById("exit-payment-status").value,
            },
          });
          showToast(`Checked out ${res.vehicle_number}. Receipt: ${res.receipt_number}`, "success");
          showReceiptModal(res);
          loadExitView();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    } catch (err) {
      detailsEl.innerHTML = `<div class="form-error">${escapeHtml(err.message)}</div>`;
    }
  }

  function buildBarcodeSvg(code) {
    const str = String(code || "PARKSMART");
    const bars = [];
    let x = 0;
    for (let i = 0; i < str.length; i++) {
      const val = str.charCodeAt(i);
      for (let bit = 0; bit < 4; bit++) {
        const w = ((val >> bit) & 1) || (i % 3 === 0 && bit === 0) ? 3 : 1.5;
        if (bit % 2 === 0) {
          bars.push(`<rect x="${x.toFixed(1)}" y="0" width="${w.toFixed(1)}" height="36" fill="#0F172A"/>`);
        }
        x += w + 1.8;
      }
    }
    const totalW = Math.max(180, x);
    return `<svg viewBox="0 0 ${totalW.toFixed(0)} 36" width="220" height="36" style="display:block;margin:0 auto;" aria-label="Receipt Barcode">${bars.join("")}</svg>`;
  }

  function downloadReceiptPng(res) {
    const scale = 2;
    const width = 420;
    const height = 650;
    const canvas = document.createElement("canvas");
    canvas.width = width * scale;
    canvas.height = height * scale;
    const ctx = canvas.getContext("2d");
    ctx.scale(scale, scale);

    // Background & paper card
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(0, 0, width, height);
    ctx.strokeStyle = "#CBD5E1";
    ctx.lineWidth = 2;
    ctx.strokeRect(10, 10, width - 20, height - 20);

    // Logo badge
    ctx.fillStyle = "#1E3A8A";
    ctx.fillRect(width / 2 - 20, 24, 40, 40);
    ctx.fillStyle = "#FFFFFF";
    ctx.font = "bold 22px Segoe UI, Arial, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("P", width / 2, 51);

    ctx.fillStyle = "#0F172A";
    ctx.font = "bold 18px Segoe UI, Arial, sans-serif";
    ctx.fillText("PARKSMART", width / 2, 84);
    ctx.fillStyle = "#475569";
    ctx.font = "11px Segoe UI, Arial, sans-serif";
    ctx.fillText("Smart Multi-Floor Parking Management", width / 2, 100);
    ctx.fillStyle = "#1E40AF";
    ctx.font = "bold 11px Segoe UI, Arial, sans-serif";
    ctx.fillText("OFFICIAL PARKING RECEIPT", width / 2, 118);

    const drawDash = (y) => {
      ctx.save();
      ctx.setLineDash([4, 4]);
      ctx.strokeStyle = "#CBD5E1";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(26, y);
      ctx.lineTo(width - 26, y);
      ctx.stroke();
      ctx.restore();
    };

    const drawRow = (y, label, value, boldVal = false) => {
      ctx.textAlign = "left";
      ctx.fillStyle = "#475569";
      ctx.font = "12px Segoe UI, Arial, sans-serif";
      ctx.fillText(label, 28, y);
      ctx.textAlign = "right";
      ctx.fillStyle = "#0F172A";
      ctx.font = `${boldVal ? "bold " : "600 "}12px ${boldVal ? "Consolas, monospace" : "Segoe UI, Arial, sans-serif"}`;
      ctx.fillText(String(value || "-"), width - 28, y);
    };

    const sym = res.currency_symbol || (state.meta && state.meta.currency_symbol) || "₹";
    const statusUpper = String(res.payment_status || "Paid").toUpperCase();
    const rateVal = Number(res.hourly_rate ?? 0).toFixed(2);
    const subVal = Number(res.subtotal ?? res.total_amount ?? 0).toFixed(2);
    const totVal = Number(res.total_amount ?? 0).toFixed(2);

    drawDash(132);
    drawRow(152, "Receipt No", res.receipt_number, true);
    drawRow(172, "Issued At", res.exit_time);
    drawRow(192, "Cashier", res.cashier_name || "Cashier");
    drawRow(212, "Status", statusUpper, true);

    drawDash(228);
    drawRow(248, "Vehicle No", res.vehicle_number, true);
    drawRow(268, "Vehicle Type", res.vehicle_type);
    drawRow(288, "Building Floor", res.floor_name || "Building Parking");
    drawRow(308, "Parking Slot", res.slot_id, true);

    drawDash(324);
    drawRow(344, "Check-In", res.entry_time || "-");
    drawRow(364, "Check-Out", res.exit_time || "-");
    drawRow(384, "Duration", `${res.duration_formatted || "-"} (${res.duration_minutes || 0}m)`);

    drawDash(400);
    drawRow(420, `${res.vehicle_type || "Vehicle"} Rate`, `${sym}${rateVal}/hr`);
    drawRow(440, "Hours Billed", `${res.chargeable_hours ?? 0} hr(s)`);
    drawRow(460, "Subtotal", `${sym}${subVal}`);

    // Total box
    ctx.fillStyle = "#F8FAFC";
    ctx.fillRect(26, 476, width - 52, 46);
    ctx.strokeStyle = "#0F172A";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(26, 476, width - 52, 46);
    ctx.textAlign = "left";
    ctx.fillStyle = "#0F172A";
    ctx.font = "bold 13px Segoe UI, Arial, sans-serif";
    ctx.fillText(`TOTAL ${statusUpper}`, 38, 504);
    ctx.textAlign = "right";
    ctx.fillStyle = "#059669";
    ctx.font = "bold 20px Segoe UI, Arial, sans-serif";
    ctx.fillText(`${sym}${totVal}`, width - 38, 506);

    // Barcode
    drawDash(538);
    const code = String(res.receipt_number || "PARKSMART");
    let bx = 95;
    ctx.fillStyle = "#0F172A";
    for (let i = 0; i < code.length; i++) {
      const val = code.charCodeAt(i);
      for (let bit = 0; bit < 4; bit++) {
        const w = ((val >> bit) & 1) || (i % 3 === 0 && bit === 0) ? 3 : 1.5;
        if (bit % 2 === 0 && bx + w < width - 95) {
          ctx.fillRect(bx, 550, w, 30);
        }
        bx += w + 1.8;
      }
    }
    ctx.textAlign = "center";
    ctx.fillStyle = "#475569";
    ctx.font = "11px Consolas, monospace";
    ctx.fillText(code, width / 2, 594);

    ctx.font = "bold 11px Segoe UI, Arial, sans-serif";
    ctx.fillText("Thank you for parking with ParkSmart!", width / 2, 616);
    ctx.font = "10px Segoe UI, Arial, sans-serif";
    ctx.fillText("Drive Safely • Please retain for verification", width / 2, 631);

    const link = document.createElement("a");
    link.download = `${code}.png`;
    link.href = canvas.toDataURL("image/png");
    link.click();
    showToast(`Downloaded ${code}.png`, "success");
  }

  function showReceiptModal(res) {
    const sym = res.currency_symbol || (state.meta && state.meta.currency_symbol) || "₹";
    const statusUpper = String(res.payment_status || "Paid").toUpperCase();
    const stampCls = statusUpper === "PAID" ? "ar-stamp-paid" : "ar-stamp-waived";
    const custRow =
      res.customer_name && res.customer_name !== "Walk-in Customer"
        ? `<div class="ar-row"><span>Customer</span><span>${escapeHtml(res.customer_name)}</span></div>`
        : "";
    const graceRow = res.is_grace_period
      ? `<div class="ar-row"><span>Grace Period</span><span class="badge badge-blue">APPLIED (FREE)</span></div>`
      : "";

    openModal(
      `Official Receipt — ${res.receipt_number}`,
      `
        <div class="actual-receipt" id="printable-receipt">
          <div class="ar-header">
            <div class="ar-logo">P</div>
            <div class="ar-brand">PARKSMART</div>
            <div class="ar-sub">Smart Multi-Floor Parking Management</div>
            <div class="ar-pill">OFFICIAL PARKING RECEIPT</div>
          </div>

          <div class="ar-section">
            <div class="ar-row"><span>Receipt No</span><span class="ar-mono">${escapeHtml(res.receipt_number)}</span></div>
            <div class="ar-row"><span>Issued At</span><span>${escapeHtml(res.exit_time)}</span></div>
            <div class="ar-row"><span>Cashier</span><span>${escapeHtml(res.cashier_name || "Cashier")}</span></div>
            <div class="ar-row"><span>Status</span><span class="ar-stamp ${stampCls}">${escapeHtml(statusUpper)}</span></div>
          </div>

          <div class="ar-section">
            <div class="ar-row"><span>Vehicle No</span><span class="ar-mono">${escapeHtml(res.vehicle_number)}</span></div>
            <div class="ar-row"><span>Vehicle Type</span><span>${escapeHtml(res.vehicle_type)}</span></div>
            <div class="ar-row"><span>Building Floor</span><span>${escapeHtml(res.floor_name || "Building Parking")}</span></div>
            <div class="ar-row"><span>Parking Slot</span><span>${escapeHtml(res.slot_id)}</span></div>
            ${custRow}
          </div>

          <div class="ar-section">
            <div class="ar-row"><span>Check-In</span><span>${escapeHtml(res.entry_time || "-")}</span></div>
            <div class="ar-row"><span>Check-Out</span><span>${escapeHtml(res.exit_time || "-")}</span></div>
            <div class="ar-row"><span>Duration</span><span>${escapeHtml(res.duration_formatted)} (${escapeHtml(res.duration_minutes)} mins)</span></div>
          </div>

          <div class="ar-section" style="border-bottom:none;padding-bottom:0;margin-bottom:0;">
            <div class="ar-row"><span>${escapeHtml(res.vehicle_type || "Vehicle")} Rate</span><span>${escapeHtml(sym)}${escapeHtml(Number(res.hourly_rate ?? 0).toFixed(2))}/hr</span></div>
            <div class="ar-row"><span>Hours Billed</span><span>${escapeHtml(res.chargeable_hours ?? 0)} hr(s)</span></div>
            <div class="ar-row"><span>Subtotal</span><span>${escapeHtml(sym)}${escapeHtml(Number(res.subtotal ?? res.total_amount ?? 0).toFixed(2))}</span></div>
            ${graceRow}
          </div>

          <div class="ar-total-box">
            <span class="ar-total-label">TOTAL ${escapeHtml(statusUpper)}</span>
            <span class="ar-total-val">${escapeHtml(sym)}${escapeHtml(Number(res.total_amount ?? 0).toFixed(2))}</span>
          </div>

          <div class="ar-barcode">
            ${buildBarcodeSvg(res.receipt_number)}
            <div class="ar-barcode-code">${escapeHtml(res.receipt_number)}</div>
          </div>

          <div class="ar-footer">
            <strong>Thank you for parking with ParkSmart!</strong><br/>
            Drive Safely &bull; Please retain receipt for verification
          </div>
        </div>

        <div class="toolbar" style="margin-top:16px;margin-bottom:0;justify-content:center;gap:8px;">
          <button id="print-receipt-btn" type="button" class="btn btn-primary btn-sm">🖨️ Print / Save PDF</button>
          <button id="download-png-btn" type="button" class="btn btn-success btn-sm">📥 Download PNG</button>
          <button id="download-html-btn" type="button" class="btn btn-secondary btn-sm">📄 Download HTML</button>
        </div>
      `,
      () => {
        document.getElementById("print-receipt-btn").addEventListener("click", () => window.print());
        document.getElementById("download-png-btn").addEventListener("click", () => downloadReceiptPng(res));
        document.getElementById("download-html-btn").addEventListener("click", () => {
          window.location.href = `/api/records/${encodeURIComponent(res.record_id)}/receipt/download`;
        });
      }
    );
  }

  // ==========================================================================
  // VIEW 4: SLOTS & PRICING
  // ==========================================================================

  async function loadSlotsView() {
    const container = document.getElementById("view-slots");
    const isAdmin = !!state.user?.is_admin;

    container.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <label for="slot-floor-filter">Floor:</label>
          <select id="slot-floor-filter">
            <option value="All">All Floors</option>
          </select>
          <label for="slot-status-filter">Status:</label>
          <select id="slot-status-filter">
            <option value="All">All</option>
            <option value="Available">Available</option>
            <option value="Occupied">Occupied</option>
            <option value="Reserved">Reserved</option>
            <option value="Maintenance">Maintenance</option>
          </select>
        </div>
        ${
          isAdmin
            ? `<div class="toolbar-group">
                 <button id="add-floor-btn" type="button" class="btn btn-success btn-sm">🏢 + Add Extra Floor</button>
                 <button id="add-slots-floor-btn" type="button" class="btn btn-primary btn-sm">➕ Add Slots to Floor</button>
                 <button id="adjust-capacity-btn" type="button" class="btn btn-secondary btn-sm">⚙ Adjust Capacity</button>
               </div>`
            : ""
        }
      </div>
      <div id="floors-strip" class="card" style="margin-bottom:14px;">Loading building floors...</div>
      <div id="slots-summary-bar" class="summary-bar">Loading slot statistics...</div>
      <div id="slots-grid" class="slots-grid"></div>
    `;

    const floorSel = document.getElementById("slot-floor-filter");
    const statusSel = document.getElementById("slot-status-filter");
    let floorsCache = [];

    async function refreshSlots() {
      try {
        const res = await apiRequest(
          `/api/slots?floor_id=${encodeURIComponent(floorSel.value)}&status=${encodeURIComponent(statusSel.value)}`
        );
        state.slotsCache = res.slots || [];
        floorsCache = res.floors || [];

        const prevFloor = floorSel.value;
        floorSel.innerHTML = [
          `<option value="All">All Floors (${floorsCache.length})</option>`,
          ...floorsCache.map(
            (f) => `<option value="${escapeHtml(f.floor_id)}">${escapeHtml(f.floor_name)} [${escapeHtml(f.floor_code)}]</option>`
          ),
        ].join("");
        if ([...floorSel.options].some((o) => o.value === prevFloor)) {
          floorSel.value = prevFloor;
        }

        const strip = document.getElementById("floors-strip");
        strip.innerHTML = `
          <div class="toolbar" style="margin-bottom:8px;">
            <h3 class="card-title" style="margin:0;">🏢 Building Floors Overview</h3>
            <span class="muted" style="font-size:12px;">${isAdmin ? "All parking bays use uniform vehicle-based pricing." : "Multi-floor parking directory"}</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>Code</th><th>Floor Name</th><th>Level</th><th>Status</th><th>Available</th><th>Occupied</th><th>Total Slots</th>${isAdmin ? "<th>Actions</th>" : ""}</tr>
              </thead>
              <tbody>
                ${floorsCache
                  .map(
                    (f) => `
                  <tr>
                    <td><span class="badge badge-blue">${escapeHtml(f.floor_code)}</span></td>
                    <td><strong>${escapeHtml(f.floor_name)}</strong>${f.description ? `<div class="muted" style="font-size:11px;">${escapeHtml(f.description)}</div>` : ""}</td>
                    <td>${escapeHtml(f.floor_number)}</td>
                    <td>${f.is_active ? '<span class="badge badge-green">Active</span>' : '<span class="badge badge-red">Inactive</span>'}</td>
                    <td>${escapeHtml(f.available_slots)}</td>
                    <td>${escapeHtml(f.occupied_slots)}</td>
                    <td><strong>${escapeHtml(f.total_slots)}</strong></td>
                    ${isAdmin ? `<td><button type="button" class="btn btn-secondary btn-xs edit-floor-btn" data-fid="${escapeHtml(f.floor_id)}">Edit Floor</button></td>` : ""}
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        `;

        if (isAdmin) {
          strip.querySelectorAll(".edit-floor-btn").forEach((btn) => {
            btn.addEventListener("click", () => {
              const fl = floorsCache.find((x) => String(x.floor_id) === btn.dataset.fid);
              if (fl) openEditFloorModal(fl, refreshSlots);
            });
          });
        }

        const c = res.counts || {};
        document.getElementById("slots-summary-bar").innerHTML = `
          <span>Floors: <strong>${escapeHtml(floorsCache.length)}</strong></span>
          <span>Total Capacity: <strong>${escapeHtml(res.capacity)}</strong> slots</span>
          <span>🟢 Available: <strong>${escapeHtml(c.Available || 0)}</strong></span>
          <span>🔴 Occupied: <strong>${escapeHtml(c.Occupied || 0)}</strong></span>
          <span>🟡 Reserved: <strong>${escapeHtml(c.Reserved || 0)}</strong></span>
          <span>⚪ Maintenance: <strong>${escapeHtml((c.Maintenance || 0) + (c.Disabled || 0))}</strong></span>
        `;

        const grid = document.getElementById("slots-grid");
        if (!state.slotsCache.length) {
          grid.innerHTML = `<div class="card muted">No parking slots match the selected filters.</div>`;
          return;
        }
        grid.innerHTML = state.slotsCache
          .map((s) => {
            const badgeClass =
              s.status === "Available"
                ? "badge-green"
                : s.status === "Occupied"
                ? "badge-red"
                : s.status === "Reserved"
                ? "badge-amber"
                : "badge-gray";
            return `
              <div class="slot-card ${isAdmin ? "admin-clickable" : ""}" data-status="${escapeHtml(s.status)}" data-slot="${escapeHtml(s.slot_id)}">
                <div class="slot-id">${escapeHtml(s.slot_id)}</div>
                <div class="slot-meta"><strong>${escapeHtml(s.floor_name || "Floor 1")}</strong><br/>Parking Bay</div>
                <span class="badge ${badgeClass}">${escapeHtml(s.status)}${isAdmin ? " ✏️" : ""}</span>
              </div>
            `;
          })
          .join("");

        if (isAdmin) {
          grid.querySelectorAll(".slot-card").forEach((card) => {
            card.addEventListener("click", () => {
              const slot = state.slotsCache.find((item) => item.slot_id === card.dataset.slot);
              if (slot) openEditSlotModal(slot, refreshSlots);
            });
          });
        }
      } catch (err) {
        showToast(err.message, "error");
      }
    }

    floorSel.addEventListener("change", refreshSlots);
    statusSel.addEventListener("change", refreshSlots);

    if (isAdmin) {
      document.getElementById("add-floor-btn").addEventListener("click", () => openAddFloorModal(refreshSlots));
      document.getElementById("add-slots-floor-btn").addEventListener("click", () => openAddSlotsToFloorModal(floorsCache, refreshSlots));
      document.getElementById("adjust-capacity-btn").addEventListener("click", () => {
        openCapacityModal(refreshSlots);
      });
    }

    refreshSlots();
  }

  function openEditSlotModal(slot, onSaved) {
    const isOccupied = slot.status === "Occupied";
    const statusOpts = isOccupied ? ["Occupied"] : ["Available", "Reserved", "Maintenance"];

    openModal(
      `Manage Slot ${slot.slot_id}`,
      `
        <p class="muted" style="margin-top:0;font-size:13px;">
          Floor: <strong>${escapeHtml(slot.floor_name || "Floor 1")}</strong> • Tariff is based strictly on Vehicle Type.
        </p>
        <form id="slot-status-form" class="form-stack">
          <div class="field">
            <label for="edit-slot-status">Slot Status ${isOccupied ? "(Locked while Occupied)" : ""}</label>
            <select id="edit-slot-status" ${isOccupied ? "disabled" : ""}>
              ${statusOpts
                .map((st) => `<option value="${st}" ${st === slot.status ? "selected" : ""}>${st}</option>`)
                .join("")}
            </select>
          </div>
          <div id="slot-status-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-primary btn-block" ${isOccupied ? "disabled" : ""}>Save Slot Status</button>
        </form>
      `,
      () => {
        document.getElementById("slot-status-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          if (isOccupied) return;
          const errEl = document.getElementById("slot-status-error");
          errEl.classList.add("hidden");
          try {
            const res = await apiRequest(`/api/slots/${encodeURIComponent(slot.slot_id)}/status`, {
              method: "POST",
              body: {
                status: document.getElementById("edit-slot-status").value,
              },
            });
            closeModal();
            showToast(res.message, "success");
            onSaved();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  }

  function openAddFloorModal(onSaved) {
    openModal(
      "Add Extra Building Floor",
      `
        <form id="add-floor-form" class="form-stack">
          <div class="form-grid-2">
            <div class="field">
              <label for="fl-code">Floor Code *</label>
              <input id="fl-code" type="text" placeholder="e.g. L2 or B1" required />
            </div>
            <div class="field">
              <label for="fl-num">Level Number *</label>
              <input id="fl-num" type="number" value="2" required />
            </div>
          </div>
          <div class="field">
            <label for="fl-name">Floor Name *</label>
            <input id="fl-name" type="text" placeholder="e.g. Second Floor (L2)" required />
          </div>
          <div class="field">
            <label for="fl-desc">Description (Optional)</label>
            <input id="fl-desc" type="text" placeholder="e.g. Covered Parking Deck" />
          </div>
          <div class="field">
            <label for="fl-init-slots">Initial Slots (0 - 100)</label>
            <input id="fl-init-slots" type="number" min="0" max="100" value="10" />
          </div>
          <div id="add-floor-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-success btn-block">Create Extra Floor</button>
        </form>
      `,
      () => {
        document.getElementById("add-floor-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = document.getElementById("add-floor-error");
          errEl.classList.add("hidden");
          try {
            const res = await apiRequest("/api/floors", {
              method: "POST",
              body: {
                floor_code: document.getElementById("fl-code").value,
                floor_number: document.getElementById("fl-num").value,
                floor_name: document.getElementById("fl-name").value,
                description: document.getElementById("fl-desc").value,
                initial_slots: document.getElementById("fl-init-slots").value,
              },
            });
            closeModal();
            showToast(res.message, "success");
            onSaved();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  }

  function openEditFloorModal(floor, onSaved) {
    openModal(
      `Edit Floor — ${floor.floor_code}`,
      `
        <form id="edit-floor-form" class="form-stack">
          <div class="field">
            <label for="efl-name">Floor Name *</label>
            <input id="efl-name" type="text" value="${escapeHtml(floor.floor_name)}" required />
          </div>
          <div class="field">
            <label for="efl-desc">Description</label>
            <input id="efl-desc" type="text" value="${escapeHtml(floor.description || "")}" />
          </div>
          <div class="field">
            <label for="efl-active">Floor Status</label>
            <select id="efl-active">
              <option value="1" ${floor.is_active ? "selected" : ""}>Active (Open for Parking)</option>
              <option value="0" ${!floor.is_active ? "selected" : ""}>Inactive (Closed)</option>
            </select>
          </div>
          <div id="edit-floor-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-primary btn-block">Save Floor Changes</button>
        </form>
      `,
      () => {
        document.getElementById("edit-floor-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = document.getElementById("edit-floor-error");
          errEl.classList.add("hidden");
          try {
            const res = await apiRequest(`/api/floors/${floor.floor_id}/update`, {
              method: "POST",
              body: {
                floor_name: document.getElementById("efl-name").value,
                description: document.getElementById("efl-desc").value,
                is_active: document.getElementById("efl-active").value === "1",
              },
            });
            closeModal();
            showToast(res.message, "success");
            onSaved();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  }

  function openAddSlotsToFloorModal(floors, onSaved) {
    const activeFloors = (floors || []).filter((f) => f.is_active);
    if (!activeFloors.length) {
      showToast("No active floors available. Create or activate a floor first.", "error");
      return;
    }
    openModal(
      "Add New Parking Slots to Floor",
      `
        <form id="add-slots-floor-form" class="form-stack">
          <div class="field">
            <label for="asf-floor">Target Building Floor *</label>
            <select id="asf-floor">
              ${activeFloors
                .map((f) => `<option value="${escapeHtml(f.floor_id)}">${escapeHtml(f.floor_name)} [${escapeHtml(f.floor_code)}]</option>`)
                .join("")}
            </select>
          </div>
          <div class="field">
            <label for="asf-count">Slots to Add (1 - 100) *</label>
            <input id="asf-count" type="number" min="1" max="100" value="5" required />
          </div>
          <div id="asf-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-primary btn-block">Add Parking Slots</button>
        </form>
      `,
      () => {
        document.getElementById("add-slots-floor-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = document.getElementById("asf-error");
          errEl.classList.add("hidden");
          const fid = document.getElementById("asf-floor").value;
          try {
            const res = await apiRequest(`/api/floors/${fid}/slots`, {
              method: "POST",
              body: {
                count: document.getElementById("asf-count").value,
              },
            });
            closeModal();
            showToast(res.message, "success");
            onSaved();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  }

  async function openCapacityModal(onSaved) {
    try {
      const info = await apiRequest("/api/slots");
      openModal(
        "Adjust Total Parking Capacity",
        `
          <div class="info-banner" style="margin-bottom:14px;">
            <strong>Current Total Capacity: ${escapeHtml(info.capacity)} slots</strong><br/>
            <span style="font-size:12px;">
              • Increasing creates new sequential slots (e.g. P021, P022).<br/>
              • Reducing safely fails if any target slot is occupied.<br/>
              • Historical parking records are always preserved.
            </span>
          </div>
          <form id="capacity-form" class="form-stack">
            <div class="field">
              <label for="cap-input">New Capacity (1 - 500)</label>
              <input id="cap-input" type="number" min="1" max="500" value="${escapeHtml(info.capacity)}" required />
            </div>
            <div id="cap-error" class="form-error hidden"></div>
            <button type="submit" class="btn btn-success btn-block">Apply Capacity Change</button>
          </form>
        `,
        () => {
          document.getElementById("capacity-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            const errEl = document.getElementById("cap-error");
            errEl.classList.add("hidden");
            try {
              const res = await apiRequest("/api/capacity", {
                method: "POST",
                body: { capacity: document.getElementById("cap-input").value },
              });
              closeModal();
              showToast(res.message, "success");
              onSaved();
            } catch (err) {
              errEl.textContent = err.message;
              errEl.classList.remove("hidden");
            }
          });
        }
      );
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function openPricingHistoryModal() {
    try {
      const res = await apiRequest("/api/pricing-history");
      const rows = (res.history || [])
        .map(
          (h) => `
          <tr>
            <td><strong>${escapeHtml(h.slot_id)}</strong></td>
            <td>${escapeHtml(currency(h.old_rate))}</td>
            <td>${escapeHtml(currency(h.new_rate))}</td>
            <td>${escapeHtml(h.changed_by_username)}</td>
            <td>${escapeHtml((h.changed_at || "").slice(0, 16))}</td>
            <td>${escapeHtml(h.reason || "")}</td>
          </tr>`
        )
        .join("");

      openModal(
        "Slot Pricing Audit History",
        rows
          ? `<div class="table-wrap"><table><thead><tr><th>Slot</th><th>Old</th><th>New</th><th>By</th><th>When</th><th>Reason</th></tr></thead><tbody>${rows}</tbody></table></div>`
          : `<div class="muted">No slot pricing changes recorded yet.</div>`
      );
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  // ==========================================================================
  // VIEW 5: RECORDS & HISTORY
  // ==========================================================================

  async function loadRecordsView() {
    const container = document.getElementById("view-records");
    container.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <input id="rec-search" type="text" placeholder="Search vehicle no..." />
          <label for="rec-status">Status:</label>
          <select id="rec-status">
            <option value="all">All</option>
            <option value="active">Active Only</option>
            <option value="exited">Exited Only</option>
          </select>
          <button id="rec-filter-btn" type="button" class="btn btn-secondary btn-sm">Filter</button>
        </div>
        <button id="rec-export-btn" type="button" class="btn btn-primary btn-sm">📥 Export to CSV</button>
      </div>
      <div class="card">
        <div id="records-table-wrap" class="table-wrap">Loading parking records...</div>
      </div>
    `;

    const searchInput = document.getElementById("rec-search");
    const statusSel = document.getElementById("rec-status");

    async function refreshRecords() {
      const wrap = document.getElementById("records-table-wrap");
      try {
        const res = await apiRequest(
          `/api/records?status=${encodeURIComponent(statusSel.value)}&vehicle=${encodeURIComponent(searchInput.value.trim())}`
        );
        state.recordsCache = res.records || [];
        if (!state.recordsCache.length) {
          wrap.innerHTML = `<div class="muted" style="padding:20px;text-align:center;">No parking records found matching your search.</div>`;
          return;
        }
        wrap.innerHTML = `
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Vehicle No</th>
                <th>Type</th>
                <th>Slot</th>
                <th>Entry Time</th>
                <th>Exit Time</th>
                <th>Duration</th>
                <th>Total Fee</th>
                <th>Receipt</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${state.recordsCache
                .map((r) => {
                  const active = r.is_currently_parked;
                  return `
                    <tr class="clickable" data-rid="${escapeHtml(r.record_id)}">
                      <td>${escapeHtml(r.record_id)}</td>
                      <td><strong>${escapeHtml(r.vehicle_number)}</strong></td>
                      <td>${escapeHtml(r.vehicle_type)}</td>
                      <td>${escapeHtml(r.slot_id)}</td>
                      <td>${escapeHtml((r.entry_time || "").slice(0, 16))}</td>
                      <td>${escapeHtml(r.exit_time ? r.exit_time.slice(0, 16) : "Active")}</td>
                      <td>${escapeHtml(r.duration_formatted || "-")}</td>
                      <td>${escapeHtml(r.total_amount !== null ? currency(r.total_amount) : "-")}</td>
                      <td>${escapeHtml(r.receipt_number || "-")}</td>
                      <td>${active ? '<span class="badge badge-green">Parked</span>' : '<span class="badge badge-gray">Exited</span>'}</td>
                      <td>${active ? "-" : `<button type="button" class="btn btn-primary btn-xs rec-receipt-btn" data-rid="${escapeHtml(r.record_id)}">🧾 Receipt</button>`}</td>
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        `;

        wrap.querySelectorAll(".rec-receipt-btn").forEach((btn) => {
          btn.addEventListener("click", async (e) => {
            e.stopPropagation();
            try {
              const receipt = await apiRequest(`/api/records/${encodeURIComponent(btn.dataset.rid)}/receipt`);
              showReceiptModal(receipt);
            } catch (err) {
              showToast(err.message, "error");
            }
          });
        });

        wrap.querySelectorAll("tr[data-rid]").forEach((row) => {
          row.addEventListener("click", () => {
            const rec = state.recordsCache.find((x) => String(x.record_id) === row.dataset.rid);
            if (!rec) return;
            openModal(
              `Record #${rec.record_id} — ${rec.vehicle_number}`,
              `<div class="form-stack" style="gap:8px;font-size:14px;">
                <div><strong>Vehicle Type:</strong> ${escapeHtml(rec.vehicle_type)}</div>
                <div><strong>Building Floor:</strong> ${escapeHtml(rec.floor_name || "Building Parking")}</div>
                <div><strong>Slot ID:</strong> ${escapeHtml(rec.slot_id)}</div>
                <div><strong>Customer:</strong> ${escapeHtml(rec.customer_name || "Walk-in")} ${rec.customer_phone ? `(${escapeHtml(rec.customer_phone)})` : ""}</div>
                <div><strong>Entry Time:</strong> ${escapeHtml(rec.entry_time)} (by ${escapeHtml(rec.entry_by_username || "-")})</div>
                <div><strong>Exit Time:</strong> ${escapeHtml(rec.exit_time || "Currently Parked")} ${rec.exit_by_username ? `(by ${escapeHtml(rec.exit_by_username)})` : ""}</div>
                <div><strong>Hourly Rate Applied:</strong> ${escapeHtml(currency(rec.hourly_rate_applied))}/hr</div>
                <div><strong>Duration:</strong> ${escapeHtml(rec.duration_formatted || "-")}</div>
                <div><strong>Total Amount:</strong> ${escapeHtml(rec.total_amount !== null ? currency(rec.total_amount) : "-")} (${escapeHtml(rec.payment_status)})</div>
                <div><strong>Receipt Number:</strong> ${escapeHtml(rec.receipt_number || "-")}</div>
                ${rec.is_currently_parked ? "" : `<button id="modal-open-receipt-btn" type="button" class="btn btn-primary btn-block" style="margin-top:8px;">🧾 Open Official Receipt (Print / Download)</button>`}
              </div>`,
              () => {
                const openRecBtn = document.getElementById("modal-open-receipt-btn");
                if (openRecBtn) {
                  openRecBtn.addEventListener("click", async () => {
                    try {
                      const receipt = await apiRequest(`/api/records/${encodeURIComponent(rec.record_id)}/receipt`);
                      showReceiptModal(receipt);
                    } catch (err) {
                      showToast(err.message, "error");
                    }
                  });
                }
              }
            );
          });
        });
      } catch (err) {
        wrap.innerHTML = `<div class="form-error">${escapeHtml(err.message)}</div>`;
      }
    }

    document.getElementById("rec-filter-btn").addEventListener("click", refreshRecords);
    statusSel.addEventListener("change", refreshRecords);
    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") refreshRecords();
    });
    document.getElementById("rec-export-btn").addEventListener("click", () => {
      window.location.href = `/api/records/export?status=${encodeURIComponent(statusSel.value)}&vehicle=${encodeURIComponent(searchInput.value.trim())}`;
    });

    refreshRecords();
  }

  // ==========================================================================
  // VIEW 6: EMPLOYEES (ADMIN ONLY)
  // ==========================================================================

  async function loadEmployeesView() {
    const container = document.getElementById("view-employees");
    container.innerHTML = `
      <div class="toolbar">
        <h3 class="card-title" style="margin:0;">👥 Employee Accounts &amp; Permissions</h3>
        <button id="add-emp-btn" type="button" class="btn btn-success btn-sm">➕ Add New Employee</button>
      </div>
      <div class="card">
        <div id="employees-table-wrap" class="table-wrap">Loading employee directory...</div>
      </div>
    `;

    async function refreshEmployees() {
      const wrap = document.getElementById("employees-table-wrap");
      try {
        const res = await apiRequest("/api/employees");
        state.employeesCache = res.employees || [];
        wrap.innerHTML = `
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Username</th>
                <th>Full Name</th>
                <th>Role</th>
                <th>Status</th>
                <th>Entries</th>
                <th>Exits</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${state.employeesCache
                .map((emp) => {
                  const active = Boolean(emp.is_active);
                  const roleBadge = emp.role_name.toLowerCase() === "admin" ? "badge-blue" : "badge-green";
                  return `
                    <tr>
                      <td>${escapeHtml(emp.user_id)}</td>
                      <td><strong>${escapeHtml(emp.username)}</strong></td>
                      <td>${escapeHtml(emp.full_name)}</td>
                      <td><span class="badge ${roleBadge}">${escapeHtml(emp.role_name)}</span></td>
                      <td>${active ? '<span class="badge badge-green">Active</span>' : '<span class="badge badge-red">Inactive</span>'}</td>
                      <td>${escapeHtml(emp.entries_count)}</td>
                      <td>${escapeHtml(emp.exits_count)}</td>
                      <td>
                        <div class="toolbar-group" style="gap:6px;">
                          <button type="button" class="btn btn-secondary btn-xs emp-reset-btn" data-uid="${escapeHtml(emp.user_id)}">Reset Password</button>
                          <button type="button" class="btn ${active ? "btn-danger" : "btn-success"} btn-xs emp-toggle-btn" data-uid="${escapeHtml(emp.user_id)}" data-active="${active ? "1" : "0"}">
                            ${active ? "Deactivate" : "Activate"}
                          </button>
                        </div>
                      </td>
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        `;

        wrap.querySelectorAll(".emp-reset-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            const emp = state.employeesCache.find((e) => String(e.user_id) === btn.dataset.uid);
            if (emp) openResetPasswordModal(emp);
          });
        });

        wrap.querySelectorAll(".emp-toggle-btn").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const isCurrentlyActive = btn.dataset.active === "1";
            try {
              const res = await apiRequest(`/api/employees/${btn.dataset.uid}/status`, {
                method: "POST",
                body: { is_active: !isCurrentlyActive },
              });
              showToast(res.message, "success");
              refreshEmployees();
            } catch (err) {
              showToast(err.message, "error");
            }
          });
        });
      } catch (err) {
        wrap.innerHTML = `<div class="form-error">${escapeHtml(err.message)}</div>`;
      }
    }

    document.getElementById("add-emp-btn").addEventListener("click", () => openAddEmployeeModal(refreshEmployees));
    refreshEmployees();
  }

  function openAddEmployeeModal(onSaved) {
    openModal(
      "Create Employee Account",
      `
        <form id="create-emp-form" class="form-stack">
          <div class="field">
            <label for="emp-fullname">Full Name *</label>
            <input id="emp-fullname" type="text" placeholder="e.g. Rajesh Kumar" required />
          </div>
          <div class="field">
            <label for="emp-username">Username *</label>
            <input id="emp-username" type="text" placeholder="e.g. attendant_rajesh" required />
          </div>
          <div class="field">
            <label for="emp-role">Role *</label>
            <select id="emp-role">
              <option value="Attendant">Attendant</option>
              <option value="Admin">Admin</option>
            </select>
          </div>
          <div class="field">
            <label for="emp-password">Initial Password *</label>
            <input id="emp-password" type="password" placeholder="Min 6 chars with letter & number" required />
          </div>
          <div id="emp-create-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-success btn-block">Create Account</button>
        </form>
      `,
      () => {
        document.getElementById("create-emp-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = document.getElementById("emp-create-error");
          errEl.classList.add("hidden");
          try {
            const res = await apiRequest("/api/employees", {
              method: "POST",
              body: {
                full_name: document.getElementById("emp-fullname").value,
                username: document.getElementById("emp-username").value,
                role_name: document.getElementById("emp-role").value,
                password: document.getElementById("emp-password").value,
              },
            });
            closeModal();
            showToast(res.message, "success");
            onSaved();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  }

  function openResetPasswordModal(emp) {
    openModal(
      `Reset Password — ${emp.username}`,
      `
        <form id="reset-emp-pwd-form" class="form-stack">
          <div class="field">
            <label for="reset-new-pwd">New Password *</label>
            <input id="reset-new-pwd" type="password" placeholder="Min 6 chars with letter & number" required />
          </div>
          <div id="reset-pwd-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-primary btn-block">Update Password</button>
        </form>
      `,
      () => {
        document.getElementById("reset-emp-pwd-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = document.getElementById("reset-pwd-error");
          errEl.classList.add("hidden");
          try {
            const res = await apiRequest(`/api/employees/${emp.user_id}/reset-password`, {
              method: "POST",
              body: { new_password: document.getElementById("reset-new-pwd").value },
            });
            closeModal();
            showToast(res.message, "success");
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  }

  // ==========================================================================
  // VIEW 7: BUG TRACKER (TQM Q09)
  // ==========================================================================

  async function loadBugTrackerView() {
    const container = document.getElementById("view-bug_tracker");
    container.innerHTML = `
      <div id="bug-kpi-row" class="kpi-grid-4"></div>
      <div class="toolbar">
        <div class="toolbar-group">
          <label for="bug-status-filter">Status:</label>
          <select id="bug-status-filter">
            <option value="All">All</option>
            <option value="Open">Open</option>
            <option value="In Progress">In Progress</option>
            <option value="Resolved">Resolved</option>
            <option value="Closed">Closed</option>
            <option value="Reopened">Reopened</option>
          </select>
          <label for="bug-sev-filter">Severity:</label>
          <select id="bug-sev-filter">
            <option value="All">All</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
        </div>
        <div class="toolbar-group">
          <button id="bug-export-btn" type="button" class="btn btn-secondary btn-sm">📥 Export CSV</button>
          <button id="new-bug-btn" type="button" class="btn btn-danger btn-sm">🐛 Log New Defect</button>
        </div>
      </div>
      <div id="bug-list-container" class="bug-list">Loading defect records...</div>
    `;

    const statusSel = document.getElementById("bug-status-filter");
    const sevSel = document.getElementById("bug-sev-filter");

    async function refreshBugs() {
      try {
        const res = await apiRequest(
          `/api/bugs?status=${encodeURIComponent(statusSel.value)}&severity=${encodeURIComponent(sevSel.value)}`
        );
        state.bugsCache = res.bugs || [];
        const stats = res.statistics || { total: 0, open: 0, resolved: 0, by_severity: {} };
        const highRisk = (stats.by_severity?.Critical || 0) + (stats.by_severity?.High || 0);

        document.getElementById("bug-kpi-row").innerHTML = `
          <div class="stat-card">
            <div class="stat-card-top"><span>🐛 Total Defects</span><span class="badge badge-blue">TRACKED</span></div>
            <div class="stat-value">${escapeHtml(stats.total)}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>⚠️ Active / Open</span><span class="badge badge-amber">OPEN</span></div>
            <div class="stat-value">${escapeHtml(stats.open)}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>✅ Resolved Defects</span><span class="badge badge-green">FIXED</span></div>
            <div class="stat-value">${escapeHtml(stats.resolved)}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>🔥 Critical / High</span><span class="badge badge-red">HIGH RISK</span></div>
            <div class="stat-value">${escapeHtml(highRisk)}</div>
          </div>
        `;

        const listEl = document.getElementById("bug-list-container");
        if (!state.bugsCache.length) {
          listEl.innerHTML = `<div class="card muted" style="text-align:center;">No defect records found matching current criteria.</div>`;
          return;
        }

        const sevColor = { Critical: "badge-red", High: "badge-amber", Medium: "badge-blue", Low: "badge-gray" };
        const stColor = { Open: "badge-red", "In Progress": "badge-blue", Resolved: "badge-green", Closed: "badge-gray", Reopened: "badge-amber" };

        listEl.innerHTML = state.bugsCache
          .map(
            (b) => `
            <div class="bug-card">
              <div class="bug-id">${escapeHtml(b.bug_id)}</div>
              <div class="bug-main">
                <div class="bug-title">${escapeHtml(b.title)}</div>
                <div class="bug-sub">Reported by ${escapeHtml(b.reporter_username || "User")} • ${escapeHtml((b.reported_at || "").slice(0, 16))} | Priority: ${escapeHtml(b.priority)}</div>
              </div>
              <div class="bug-actions">
                <span class="badge ${sevColor[b.severity] || "badge-gray"}">${escapeHtml(b.severity)}</span>
                <span class="badge ${stColor[b.status] || "badge-gray"}">${escapeHtml(b.status)}</span>
                <button type="button" class="btn btn-primary btn-xs bug-detail-btn" data-bid="${escapeHtml(b.bug_id)}">Details →</button>
              </div>
            </div>`
          )
          .join("");

        listEl.querySelectorAll(".bug-detail-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            const bug = state.bugsCache.find((x) => x.bug_id === btn.dataset.bid);
            if (bug) openBugDetailsModal(bug, refreshBugs);
          });
        });
      } catch (err) {
        showToast(err.message, "error");
      }
    }

    statusSel.addEventListener("change", refreshBugs);
    sevSel.addEventListener("change", refreshBugs);
    document.getElementById("bug-export-btn").addEventListener("click", () => {
      window.location.href = "/api/bugs/export";
    });
    document.getElementById("new-bug-btn").addEventListener("click", () => openNewBugModal(refreshBugs));

    refreshBugs();
  }

  function openNewBugModal(onSaved) {
    openModal(
      "Log Software Defect (TQM Q09)",
      `
        <form id="new-bug-form" class="form-stack">
          <div class="field">
            <label for="bug-title">Defect Title *</label>
            <input id="bug-title" type="text" placeholder="e.g. Receipt alignment shift on narrow view" required />
          </div>
          <div class="form-grid-2">
            <div class="field">
              <label for="bug-sev">Severity *</label>
              <select id="bug-sev">
                <option value="Low">Low</option>
                <option value="Medium" selected>Medium</option>
                <option value="High">High</option>
                <option value="Critical">Critical</option>
              </select>
            </div>
            <div class="field">
              <label for="bug-pri">Priority *</label>
              <select id="bug-pri">
                <option value="Low">Low</option>
                <option value="Medium" selected>Medium</option>
                <option value="High">High</option>
                <option value="Urgent">Urgent</option>
              </select>
            </div>
          </div>
          <div class="field">
            <label for="bug-desc">Detailed Description *</label>
            <textarea id="bug-desc" placeholder="Describe what happened..." required></textarea>
          </div>
          <div class="field">
            <label for="bug-steps">Steps to Reproduce</label>
            <textarea id="bug-steps" placeholder="1. Navigate to...\n2. Click..."></textarea>
          </div>
          <div class="field">
            <label for="bug-expected">Expected Result</label>
            <input id="bug-expected" type="text" placeholder="Expected behavior" />
          </div>
          <div class="field">
            <label for="bug-actual">Actual Result</label>
            <input id="bug-actual" type="text" placeholder="Observed behavior" />
          </div>
          <div id="new-bug-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-danger btn-block">Submit Defect to Tracker</button>
        </form>
      `,
      () => {
        document.getElementById("new-bug-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = document.getElementById("new-bug-error");
          errEl.classList.add("hidden");
          try {
            const res = await apiRequest("/api/bugs", {
              method: "POST",
              body: {
                title: document.getElementById("bug-title").value,
                severity: document.getElementById("bug-sev").value,
                priority: document.getElementById("bug-pri").value,
                description: document.getElementById("bug-desc").value,
                steps_to_reproduce: document.getElementById("bug-steps").value,
                expected_result: document.getElementById("bug-expected").value,
                actual_result: document.getElementById("bug-actual").value,
              },
            });
            closeModal();
            showToast(res.message, "success");
            onSaved();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  }

  function openBugDetailsModal(bug, onSaved) {
    openModal(
      `${bug.bug_id} — ${bug.title}`,
      `
        <div class="form-stack" style="gap:10px;font-size:13px;">
          <div class="muted">Reported on ${escapeHtml(bug.reported_at)} by ${escapeHtml(bug.reporter_username || "User")}</div>
          <div><strong>Severity:</strong> ${escapeHtml(bug.severity)} &nbsp;|&nbsp; <strong>Priority:</strong> ${escapeHtml(bug.priority)} &nbsp;|&nbsp; <strong>Status:</strong> ${escapeHtml(bug.status)}</div>
          <div><strong>Description:</strong><br/>${escapeHtml(bug.description)}</div>
          <div><strong>Steps to Reproduce:</strong><br/>${escapeHtml(bug.steps_to_reproduce || "None provided")}</div>
          <div><strong>Expected Result:</strong> ${escapeHtml(bug.expected_result || "None provided")}</div>
          <div><strong>Actual Result:</strong> ${escapeHtml(bug.actual_result || "None provided")}</div>
          <div><strong>Resolution Notes:</strong> ${escapeHtml(bug.resolution_notes || "Pending resolution")}</div>
        </div>
        <hr style="border:none;border-top:1px solid var(--border);margin:16px 0;" />
        <form id="bug-status-form" class="form-stack">
          <div class="form-grid-2">
            <div class="field">
              <label for="bug-upd-status">Update Status</label>
              <select id="bug-upd-status">
                ${["Open", "In Progress", "Resolved", "Closed", "Reopened"]
                  .map((s) => `<option value="${s}" ${s === bug.status ? "selected" : ""}>${s}</option>`)
                  .join("")}
              </select>
            </div>
            <div class="field">
              <label for="bug-upd-notes">Resolution Notes</label>
              <input id="bug-upd-notes" type="text" value="${escapeHtml(bug.resolution_notes || "")}" placeholder="Add resolution notes..." />
            </div>
          </div>
          <div id="bug-upd-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-primary btn-block">Update Status</button>
        </form>
      `,
      () => {
        document.getElementById("bug-status-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = document.getElementById("bug-upd-error");
          errEl.classList.add("hidden");
          try {
            const res = await apiRequest(`/api/bugs/${encodeURIComponent(bug.bug_id)}/status`, {
              method: "POST",
              body: {
                status: document.getElementById("bug-upd-status").value,
                resolution_notes: document.getElementById("bug-upd-notes").value,
              },
            });
            closeModal();
            showToast(res.message, "info");
            onSaved();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  }

  // ==========================================================================
  // VIEW 7B: BILLING FUNCTIONS (ADMIN ONLY)
  // ==========================================================================

  async function loadBillingRulesView() {
    const container = document.getElementById("view-billing_rules");
    container.innerHTML = `<div class="card card-centered muted">Loading vehicle pricing &amp; billing functions...</div>`;
    try {
      const rules = await apiRequest("/api/billing-rules");
      const policyInputs = (rules.vehicle_policies || [])
        .map(
          (p) => `
          <div class="field">
            <label for="vrate-${escapeHtml(p.vehicle_type)}">${escapeHtml(p.vehicle_type)} Hourly Rate (${escapeHtml(state.meta?.currency_symbol || "₹")}/hr)</label>
            <input id="vrate-${escapeHtml(p.vehicle_type)}" class="vrate-input" data-vtype="${escapeHtml(p.vehicle_type)}" type="number" step="1" min="0" max="100000" value="${escapeHtml(Number(p.hourly_rate ?? 30).toFixed(2))}" required />
          </div>`
        )
        .join("");

      container.innerHTML = `
        <div class="card card-centered">
          <h3 class="card-title" style="font-size:21px;">⚙️ Vehicle Pricing &amp; Billing Functions</h3>
          <p class="muted" style="margin-top:0;margin-bottom:18px;font-size:13px;">
            Parking fees are calculated strictly by Vehicle Type. Configure hourly rates, grace period, and minimum charge below.
          </p>
          <form id="billing-rules-form" class="form-stack">
            <div class="form-grid-2">
              <div class="field">
                <label for="rule-grace">Free Grace Period (Minutes)</label>
                <input id="rule-grace" type="number" min="0" max="180" value="${escapeHtml(rules.grace_period_minutes)}" required />
              </div>
              <div class="field">
                <label for="rule-min-fee">Minimum Parking Fee</label>
                <input id="rule-min-fee" type="number" step="0.01" min="0" value="${escapeHtml(Number(rules.minimum_charge).toFixed(2))}" required />
              </div>
            </div>
            <h4 style="margin:6px 0 0;font-size:14px;">Hourly Rate by Vehicle Type</h4>
            <div class="form-grid-2">${policyInputs}</div>
            <div id="rules-error" class="form-error hidden"></div>
            <button type="submit" class="btn btn-primary btn-block">Save Billing Functions</button>
          </form>
        </div>
      `;

      document.getElementById("billing-rules-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const errEl = document.getElementById("rules-error");
        errEl.classList.add("hidden");
        const vehicle_rates = {};
        document.querySelectorAll(".vrate-input").forEach((inp) => {
          vehicle_rates[inp.dataset.vtype] = inp.value;
        });
        try {
          const res = await apiRequest("/api/billing-rules", {
            method: "POST",
            body: {
              grace_period_minutes: document.getElementById("rule-grace").value,
              minimum_charge: document.getElementById("rule-min-fee").value,
              vehicle_rates,
            },
          });
          showToast(res.message, "success");
          loadBillingRulesView();
        } catch (err) {
          errEl.textContent = err.message;
          errEl.classList.remove("hidden");
        }
      });
    } catch (err) {
      container.innerHTML = `<div class="form-error">${escapeHtml(err.message)}</div>`;
    }
  }

  // ==========================================================================
  // VIEW 8: REPORTS & ANALYTICS (ADMIN ONLY)
  // ==========================================================================

  async function loadReportsView() {
    const container = document.getElementById("view-reports");
    container.innerHTML = `<div class="card muted">Generating analytics...</div>`;
    try {
      const data = await apiRequest("/api/reports");
      const fin = data.financial;
      const barHtml = buildBarChartSvg(data.daily_trend.labels, data.daily_trend.values);
      const donutSegments = (data.vehicle_distribution || []).map((v) => ({
        label: v.type,
        value: v.count,
        color: v.color,
      }));
      const totalVeh = donutSegments.reduce((a, b) => a + b.value, 0);
      const donutHtml = buildDonutSvg(donutSegments, String(totalVeh), "VEHICLES");

      const topRows = (data.top_slots || []).length
        ? data.top_slots
            .map(
              (s) => `
              <tr>
                <td><strong>${escapeHtml(s.slot_id)}</strong></td>
                <td>${escapeHtml(s.floor_name)}</td>
                <td>${escapeHtml(s.total_uses)}</td>
                <td><strong>${escapeHtml(currency(s.revenue_generated))}</strong></td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="4" class="muted">No slot utilization data yet.</td></tr>`;

      const floorRows = (data.floor_utilization || []).length
        ? data.floor_utilization
            .map(
              (f) => `
              <tr>
                <td><strong>${escapeHtml(f.floor_name)}</strong> <span class="badge badge-blue">${escapeHtml(f.floor_code)}</span></td>
                <td>${escapeHtml(f.occupied_slots)} / ${escapeHtml(f.total_slots)}</td>
                <td>${escapeHtml(f.total_uses)}</td>
                <td><strong>${escapeHtml(currency(f.revenue_generated))}</strong></td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="4" class="muted">No floor data available.</td></tr>`;

      container.innerHTML = `
        <div class="toolbar">
          <h3 class="card-title" style="margin:0;">📈 Reports &amp; Executive Analytics</h3>
          <button id="rep-export-btn" type="button" class="btn btn-primary btn-sm">📥 Export Financial CSV</button>
        </div>

        <div class="kpi-grid-4">
          <div class="stat-card">
            <div class="stat-card-top"><span>📅 Today's Revenue</span><span class="badge badge-blue">TODAY</span></div>
            <div class="stat-value">${escapeHtml(currency(fin.today_revenue))}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>🗓️ This Week</span><span class="badge badge-blue">7 DAYS</span></div>
            <div class="stat-value">${escapeHtml(currency(fin.week_revenue))}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>📊 This Month</span><span class="badge badge-blue">MONTH</span></div>
            <div class="stat-value">${escapeHtml(currency(fin.month_revenue))}</div>
          </div>
          <div class="stat-card">
            <div class="stat-card-top"><span>💰 All-Time Revenue</span><span class="badge badge-green">TOTAL</span></div>
            <div class="stat-value">${escapeHtml(currency(fin.total_revenue))}</div>
          </div>
        </div>

        <div class="grid-split">
          <div class="card">
            <h3 class="card-title">Daily Revenue Trend (Past 7 Days)</h3>
            ${barHtml}
          </div>
          <div class="card">
            <h3 class="card-title">Vehicle Type Distribution</h3>
            ${donutHtml}
          </div>
        </div>

        <div class="grid-split">
          <div class="card">
            <h3 class="card-title">🏢 Floor Utilization &amp; Revenue</h3>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr><th>Floor</th><th>Occupied / Total</th><th>Total Uses</th><th>Revenue</th></tr>
                </thead>
                <tbody>${floorRows}</tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <h3 class="card-title">Top Utilized Parking Slots</h3>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr><th>Slot ID</th><th>Floor</th><th>Total Uses</th><th>Revenue Generated</th></tr>
                </thead>
                <tbody>${topRows}</tbody>
              </table>
            </div>
          </div>
        </div>
      `;

      document.getElementById("rep-export-btn").addEventListener("click", () => {
        window.location.href = "/api/reports/export";
      });
    } catch (err) {
      container.innerHTML = `<div class="form-error">${escapeHtml(err.message)}</div>`;
    }
  }

  // ==========================================================================
  // CHANGE OWN PASSWORD & MOBILE NAV
  // ==========================================================================

  function openChangePasswordModal() {
    openModal(
      `Account Security — ${state.user.username}`,
      `
        <form id="self-pwd-form" class="form-stack">
          <div class="field">
            <label for="cur-pwd">Current Password</label>
            <input id="cur-pwd" type="password" required />
          </div>
          <div class="field">
            <label for="new-pwd">New Password</label>
            <input id="new-pwd" type="password" placeholder="Min 6 chars with letter & number" required />
          </div>
          <div class="field">
            <label for="conf-pwd">Confirm New Password</label>
            <input id="conf-pwd" type="password" required />
          </div>
          <div id="self-pwd-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-primary btn-block">Update Password</button>
        </form>
      `,
      () => {
        document.getElementById("self-pwd-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = document.getElementById("self-pwd-error");
          errEl.classList.add("hidden");
          try {
            const res = await apiRequest("/api/auth/change-password", {
              method: "POST",
              body: {
                current_password: document.getElementById("cur-pwd").value,
                new_password: document.getElementById("new-pwd").value,
                confirm_password: document.getElementById("conf-pwd").value,
              },
            });
            closeModal();
            showToast(res.message, "success");
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  }

  function openMobileSidebar() {
    document.getElementById("sidebar").classList.add("open");
    document.getElementById("sidebar-backdrop").classList.remove("hidden");
  }

  function closeMobileSidebar() {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebar-backdrop").classList.add("hidden");
  }

  // ==========================================================================
  // EVENT WIRING
  // ==========================================================================

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("theme-toggle-btn").addEventListener("click", toggleTheme);
    document.getElementById("auth-theme-toggle").addEventListener("click", toggleTheme);
    document.getElementById("home-theme-toggle").addEventListener("click", toggleTheme);
    document.getElementById("home-signin-btn").addEventListener("click", () => openSignInFromHome(null));
    document.getElementById("hero-signin-btn").addEventListener("click", () => openSignInFromHome(null));
    document.getElementById("footer-signin-btn").addEventListener("click", () => openSignInFromHome(null));
    document.getElementById("portal-admin-signin-btn").addEventListener("click", () => openSignInFromHome("admin"));
    document.getElementById("portal-user-signin-btn").addEventListener("click", () => openSignInFromHome("attendant"));
    document.getElementById("auth-back-home").addEventListener("click", () => renderHomeScreen(true));
    document.getElementById("app-home-btn").addEventListener("click", () => renderHomeScreen(true));
    document.getElementById("user-profile-btn").addEventListener("click", openChangePasswordModal);
    document.getElementById("mobile-menu-btn").addEventListener("click", openMobileSidebar);
    document.getElementById("sidebar-backdrop").addEventListener("click", closeMobileSidebar);
    document.getElementById("modal-close").addEventListener("click", closeModal);
    document.getElementById("modal-root").addEventListener("click", (e) => {
      if (e.target.id === "modal-root") closeModal();
    });

    document.querySelectorAll(".toggle-pwd").forEach((btn) => {
      btn.addEventListener("click", () => {
        const inp = document.getElementById(btn.dataset.target);
        if (inp) inp.type = inp.type === "password" ? "text" : "password";
      });
    });

    document.getElementById("login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = document.getElementById("login-error");
      errEl.classList.add("hidden");
      try {
        const res = await apiRequest("/api/auth/login", {
          method: "POST",
          body: {
            username: document.getElementById("login-username").value,
            password: document.getElementById("login-password").value,
          },
        });
        state.user = res.user;
        document.getElementById("login-password").value = "";
        renderAppShell();
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      }
    });

    document.getElementById("setup-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = document.getElementById("setup-error");
      errEl.classList.add("hidden");
      try {
        const res = await apiRequest("/api/setup", {
          method: "POST",
          body: {
            full_name: document.getElementById("setup-fullname").value,
            username: document.getElementById("setup-username").value,
            password: document.getElementById("setup-password").value,
            confirm_password: document.getElementById("setup-confirm").value,
          },
        });
        state.user = res.user;
        state.meta.is_first_run = false;
        showToast("Administrator account created successfully.", "success");
        renderAppShell();
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      }
    });

    document.getElementById("logout-btn").addEventListener("click", async () => {
      try {
        await apiRequest("/api/auth/logout", { method: "POST" });
      } catch (_) {}
      state.user = null;
      await renderHomeScreen(true);
      showToast("Signed out successfully.", "info");
    });

    bootstrap();
  });
})();

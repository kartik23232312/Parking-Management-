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
    { key: "dashboard", label: "Dashboard", icon: "📊", adminOnly: false, title: "Dashboard Overview" },
    { key: "entry", label: "Vehicle Entry", icon: "🚗", adminOnly: false, title: "Vehicle Entry Registration" },
    { key: "exit", label: "Vehicle Exit & Bill", icon: "💳", adminOnly: false, title: "Vehicle Exit & Automated Billing" },
    { key: "slots", label: "Slots & Pricing", icon: "🅿️", adminOnly: false, title: "Dynamic Slot Management & Pricing" },
    { key: "records", label: "Records & History", icon: "📋", adminOnly: false, title: "Parking Records & History" },
    { key: "employees", label: "Employees", icon: "👥", adminOnly: true, title: "Employee Account Management" },
    { key: "bug_tracker", label: "Bug Tracker (Q09)", icon: "🐛", adminOnly: false, title: "Q09 Bug Tracker & Quality Assurance" },
    { key: "reports", label: "Reports & Analytics", icon: "📈", adminOnly: true, title: "Analytical Reports & Export" },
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
    if (topBtn) topBtn.textContent = btnText;
    if (authBtn) authBtn.textContent = btnText;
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
  // BOOTSTRAP & AUTH FLOW
  // ==========================================================================

  async function bootstrap() {
    try {
      const data = await apiRequest("/api/bootstrap");
      state.meta = data;
      state.user = data.user;
      const savedLocalTheme = localStorage.getItem("parksmart_theme");
      applyTheme(savedLocalTheme || data.theme || "dark");

      document.getElementById("brand-meta").textContent = `v${data.version} • Q09`;
      document.getElementById("auth-subtitle").textContent = `${data.subtitle} • ${data.quality_goal}`;

      if (data.user) {
        renderAppShell();
      } else {
        renderAuthScreen(data.is_first_run);
      }
    } catch (err) {
      showToast(`Startup error: ${err.message}`, "error");
    }
  }

  function renderAuthScreen(isFirstRun) {
    document.getElementById("app-shell").classList.add("hidden");
    document.getElementById("auth-screen").classList.remove("hidden");

    const loginForm = document.getElementById("login-form");
    const setupForm = document.getElementById("setup-form");
    document.getElementById("login-error").classList.add("hidden");
    document.getElementById("setup-error").classList.add("hidden");

    if (isFirstRun) {
      document.getElementById("auth-title").textContent = "ParkSmart First-Run Setup";
      loginForm.classList.add("hidden");
      setupForm.classList.remove("hidden");
    } else {
      document.getElementById("auth-title").textContent = state.meta?.app_name || "ParkSmart";
      setupForm.classList.add("hidden");
      loginForm.classList.remove("hidden");
      document.getElementById("login-username").focus();
    }
  }

  function renderAppShell() {
    document.getElementById("auth-screen").classList.add("hidden");
    document.getElementById("app-shell").classList.remove("hidden");

    const user = state.user;
    document.getElementById("user-display-name").textContent = user.full_name;
    const roleBadge = document.getElementById("user-role-badge");
    roleBadge.textContent = user.role_name.toUpperCase();
    roleBadge.className = `role-badge ${user.is_admin ? "badge-blue" : "badge-green"}`;

    const navEl = document.getElementById("sidebar-nav");
    navEl.innerHTML = "";
    const allowedItems = NAV_ITEMS.filter((item) => !item.adminOnly || user.is_admin);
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
    if (!item || (item.adminOnly && !state.user?.is_admin)) {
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
                  <td>${escapeHtml(r.slot_id)}</td>
                  <td>${escapeHtml((r.entry_time || "").slice(0, 16))}</td>
                  <td>${badge}</td>
                  <td>${escapeHtml(fee)}</td>
                </tr>`;
            })
            .join("")
        : `<tr><td colspan="6" class="muted">No recent parking transactions yet.</td></tr>`;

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
            <button type="button" class="btn btn-success" data-nav="entry">🚗 Register Vehicle Entry</button>
            <button type="button" class="btn btn-primary" data-nav="exit">💳 Vehicle Exit &amp; Checkout</button>
            <button type="button" class="btn btn-secondary" data-nav="slots">🅿️ View All Parking Slots</button>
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
    container.innerHTML = `<div class="card card-centered muted">Loading available slots...</div>`;
    try {
      const slotRes = await apiRequest("/api/slots?status=Available");
      const availSlots = (slotRes.slots || []).filter((s) => s.is_enabled);
      const vehicleTypes = Object.keys(state.meta?.vehicle_types || { Car: 1.0, Bike: 0.5, Scooter: 0.5, Other: 1.5 });

      const slotOptions = availSlots.length
        ? availSlots
            .map(
              (s) =>
                `<option value="${escapeHtml(s.slot_id)}">${escapeHtml(s.slot_id)} • ${escapeHtml(s.category)} (${escapeHtml(currency(s.base_hourly_rate))}/hr)</option>`
            )
            .join("")
        : `<option value="">No available slots</option>`;

      const typeOptions = vehicleTypes
        .map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`)
        .join("");

      container.innerHTML = `
        <div class="card card-centered">
          <h3 class="card-title" style="font-size:21px;">🚗 New Vehicle Entry</h3>
          <p class="muted" style="margin-top:0;margin-bottom:18px;font-size:13px;">Assign a slot and record vehicle entry timestamp.</p>

          <form id="entry-form" class="form-stack">
            <div class="field">
              <label for="entry-reg">Vehicle Registration No. *</label>
              <input id="entry-reg" type="text" placeholder="e.g. MH12AB1234 or DL 01 CD 5678" required />
            </div>

            <div class="form-grid-2">
              <div class="field">
                <label for="entry-type">Vehicle Type *</label>
                <select id="entry-type">${typeOptions}</select>
              </div>
              <div class="field">
                <label for="entry-slot">Assign Parking Slot *</label>
                <select id="entry-slot" ${availSlots.length ? "" : "disabled"}>${slotOptions}</select>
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

            <button type="submit" class="btn btn-success btn-block" ${availSlots.length ? "" : "disabled"}>
              Confirm &amp; Register Vehicle Entry
            </button>
          </form>
        </div>
      `;

      const slotSelect = document.getElementById("entry-slot");
      const typeSelect = document.getElementById("entry-type");
      const previewEl = document.getElementById("entry-preview");

      async function updatePreview() {
        const sid = slotSelect.value;
        const vtype = typeSelect.value;
        if (!sid) {
          previewEl.textContent = "No available parking slots remaining.";
          return;
        }
        try {
          const p = await apiRequest("/api/pricing/preview", {
            method: "POST",
            body: { slot_id: sid, vehicle_type: vtype },
          });
          previewEl.textContent = `Selected: ${p.slot_id}  |  Base: ${currency(p.base_rate)}/hr  |  Multiplier (${p.vehicle_type}): ${p.multiplier.toFixed(1)}x  |  Effective Rate: ${currency(p.effective_rate)}/hr`;
        } catch (e) {
          previewEl.textContent = e.message;
        }
      }

      slotSelect.addEventListener("change", updatePreview);
      typeSelect.addEventListener("change", updatePreview);
      updatePreview();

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
              <div><strong>Assigned Slot:</strong> ${escapeHtml(r.slot_id)}</div>
              <div><strong>Entry Time:</strong> ${escapeHtml(r.entry_time)}</div>
              <div><strong>Duration:</strong> ${escapeHtml(data.duration_formatted)} (${escapeHtml(data.duration_minutes)} mins)</div>
              <div><strong>Customer:</strong> ${escapeHtml(r.customer_name || "Walk-in")} ${r.customer_phone ? `(${escapeHtml(r.customer_phone)})` : ""}</div>
            </div>
          </div>

          <div class="form-stack">
            <h3 class="card-title">Billing Breakdown</h3>
            <div class="preview-box form-stack" style="gap:8px;font-weight:400;">
              <div><strong>Base Rate:</strong> ${escapeHtml(currency(b.base_hourly_rate))}/hr</div>
              <div><strong>Vehicle Multiplier:</strong> ${escapeHtml(b.vehicle_multiplier.toFixed(1))}x</div>
              <div><strong>Effective Rate:</strong> ${escapeHtml(currency(b.effective_hourly_rate))}/hr</div>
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

  function showReceiptModal(res) {
    openModal(
      `Official Receipt — ${res.receipt_number}`,
      `
        <pre class="receipt-pre">${escapeHtml(res.receipt_text)}</pre>
        <div class="toolbar" style="margin-top:14px;margin-bottom:0;">
          <button id="copy-receipt-btn" type="button" class="btn btn-secondary">📋 Copy Receipt</button>
          <button id="print-receipt-btn" type="button" class="btn btn-primary">🖨️ Print Receipt</button>
        </div>
      `,
      () => {
        document.getElementById("copy-receipt-btn").addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(res.receipt_text);
            showToast("Receipt copied to clipboard", "info");
          } catch (_) {
            showToast("Clipboard permission unavailable", "warning");
          }
        });
        document.getElementById("print-receipt-btn").addEventListener("click", () => window.print());
      }
    );
  }

  // ==========================================================================
  // VIEW 4: SLOTS & PRICING
  // ==========================================================================

  async function loadSlotsView() {
    const container = document.getElementById("view-slots");
    const isAdmin = !!state.user?.is_admin;
    const categories = Object.keys(state.meta?.slot_categories || { Standard: 30, Premium: 50, VIP: 100, "Disabled/EV": 25 });

    container.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <label for="slot-cat-filter">Category:</label>
          <select id="slot-cat-filter">
            <option value="All">All</option>
            ${categories.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("")}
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
                 <button id="pricing-history-btn" type="button" class="btn btn-secondary btn-sm">📜 Pricing History</button>
                 <button id="adjust-capacity-btn" type="button" class="btn btn-primary btn-sm">⚙ Adjust Capacity</button>
               </div>`
            : ""
        }
      </div>
      <div id="slots-summary-bar" class="summary-bar">Loading slot statistics...</div>
      <div id="slots-grid" class="slots-grid"></div>
    `;

    const catSel = document.getElementById("slot-cat-filter");
    const statusSel = document.getElementById("slot-status-filter");

    async function refreshSlots() {
      try {
        const res = await apiRequest(
          `/api/slots?category=${encodeURIComponent(catSel.value)}&status=${encodeURIComponent(statusSel.value)}`
        );
        state.slotsCache = res.slots || [];
        const c = res.counts || {};
        document.getElementById("slots-summary-bar").innerHTML = `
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
                <div class="slot-meta">${escapeHtml(s.category)}<br/>${escapeHtml(currency(s.base_hourly_rate))}/hr</div>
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

    catSel.addEventListener("change", refreshSlots);
    statusSel.addEventListener("change", refreshSlots);

    if (isAdmin) {
      document.getElementById("adjust-capacity-btn").addEventListener("click", () => {
        openCapacityModal(refreshSlots);
      });
      document.getElementById("pricing-history-btn").addEventListener("click", openPricingHistoryModal);
    }

    refreshSlots();
  }

  function openEditSlotModal(slot, onSaved) {
    const categories = Object.keys(state.meta?.slot_categories || { Standard: 30, Premium: 50, VIP: 100, "Disabled/EV": 25 });
    openModal(
      `Edit Slot ${slot.slot_id} Pricing`,
      `
        <p class="muted" style="margin-top:0;font-size:13px;">
          Current Rate: <strong>${escapeHtml(currency(slot.base_hourly_rate))}/hr</strong> (${escapeHtml(slot.category)})
        </p>
        <form id="slot-price-form" class="form-stack">
          <div class="field">
            <label for="edit-slot-cat">Category</label>
            <select id="edit-slot-cat">
              ${categories
                .map(
                  (c) => `<option value="${escapeHtml(c)}" ${c === slot.category ? "selected" : ""}>${escapeHtml(c)}</option>`
                )
                .join("")}
            </select>
          </div>
          <div class="field">
            <label for="edit-slot-rate">Hourly Rate</label>
            <input id="edit-slot-rate" type="number" step="0.01" min="0" value="${escapeHtml(Number(slot.base_hourly_rate).toFixed(2))}" required />
          </div>
          <div class="field">
            <label for="edit-slot-reason">Reason for Change</label>
            <input id="edit-slot-reason" type="text" placeholder="e.g. Rate revision for VIP zone" />
          </div>
          <div id="slot-price-error" class="form-error hidden"></div>
          <button type="submit" class="btn btn-primary btn-block">Save Price Changes</button>
        </form>
      `,
      () => {
        document.getElementById("slot-price-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = document.getElementById("slot-price-error");
          errEl.classList.add("hidden");
          try {
            const res = await apiRequest(`/api/slots/${encodeURIComponent(slot.slot_id)}/pricing`, {
              method: "POST",
              body: {
                category: document.getElementById("edit-slot-cat").value,
                new_rate: document.getElementById("edit-slot-rate").value,
                reason: document.getElementById("edit-slot-reason").value,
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
                    </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        `;

        wrap.querySelectorAll("tr[data-rid]").forEach((row) => {
          row.addEventListener("click", () => {
            const rec = state.recordsCache.find((x) => String(x.record_id) === row.dataset.rid);
            if (!rec) return;
            openModal(
              `Record #${rec.record_id} — ${rec.vehicle_number}`,
              `<div class="form-stack" style="gap:8px;font-size:14px;">
                <div><strong>Vehicle Type:</strong> ${escapeHtml(rec.vehicle_type)}</div>
                <div><strong>Slot ID:</strong> ${escapeHtml(rec.slot_id)}</div>
                <div><strong>Customer:</strong> ${escapeHtml(rec.customer_name || "Walk-in")} ${rec.customer_phone ? `(${escapeHtml(rec.customer_phone)})` : ""}</div>
                <div><strong>Entry Time:</strong> ${escapeHtml(rec.entry_time)} (by ${escapeHtml(rec.entry_by_username || "-")})</div>
                <div><strong>Exit Time:</strong> ${escapeHtml(rec.exit_time || "Currently Parked")} ${rec.exit_by_username ? `(by ${escapeHtml(rec.exit_by_username)})` : ""}</div>
                <div><strong>Hourly Rate Applied:</strong> ${escapeHtml(currency(rec.hourly_rate_applied))}/hr</div>
                <div><strong>Duration:</strong> ${escapeHtml(rec.duration_formatted || "-")}</div>
                <div><strong>Total Amount:</strong> ${escapeHtml(rec.total_amount !== null ? currency(rec.total_amount) : "-")} (${escapeHtml(rec.payment_status)})</div>
                <div><strong>Receipt Number:</strong> ${escapeHtml(rec.receipt_number || "-")}</div>
              </div>`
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
                <td>${escapeHtml(s.category)}</td>
                <td>${escapeHtml(s.total_uses)}</td>
                <td><strong>${escapeHtml(currency(s.revenue_generated))}</strong></td>
              </tr>`
            )
            .join("")
        : `<tr><td colspan="4" class="muted">No slot utilization data yet.</td></tr>`;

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

        <div class="card">
          <h3 class="card-title">Top Utilized Parking Slots</h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>Slot ID</th><th>Category</th><th>Total Uses</th><th>Revenue Generated</th></tr>
              </thead>
              <tbody>${topRows}</tbody>
            </table>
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
      renderAuthScreen(false);
    });

    bootstrap();
  });
})();

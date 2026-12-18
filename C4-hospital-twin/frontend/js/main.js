/**
 * Orchestrator: wires the REST API, the WebSocket live feed, the Chart.js
 * dashboards and the Three.js digital twin together. Plain DOM code on
 * purpose (no framework) so the project stays a handful of readable files.
 */

let allDepartments = []; // flattened from layout, [{id, name, color, beds}]
let latestSnapshot = null;
let selectedForecastDept = null;

function flattenDepartments(layout) {
  const list = [];
  layout.floors.forEach((floor) => {
    floor.departments.forEach((d) => list.push(d));
  });
  return list;
}

// ---------------------------------------------------------------- KPI strip
function updateKpiStrip(kpis) {
  const fmt = {
    global_utilization_pct: (v) => `${v.toFixed(1)}%`,
    patients_in_system: (v) => `${v}`,
    total_occupied: (v) => `${v} / ${kpis.total_beds}`,
    admissions_total: (v) => `${v}`,
    discharges_total: (v) => `${v}`,
    diverted_total: (v) => `${v}`,
    avg_length_of_stay_hours: (v) => `${v.toFixed(1)} h`,
    avg_wait_time_minutes: (v) => `${v.toFixed(1)} min`,
  };

  document.querySelectorAll(".kpi-card").forEach((card) => {
    const key = card.dataset.kpi;
    if (!(key in kpis) && key !== "total_occupied") return;
    const value = kpis[key];
    const valueEl = card.querySelector(".kpi-value");
    valueEl.textContent = fmt[key] ? fmt[key](value) : value;

    const bar = card.querySelector(".kpi-bar-fill");
    if (bar && key === "global_utilization_pct") {
      bar.style.width = `${Math.min(100, value)}%`;
    }
  });
}

// ---------------------------------------------------------------- Dept grid
function renderDeptGrid(departments) {
  const grid = document.getElementById("dept-grid");
  grid.innerHTML = departments
    .map(
      (d) => `
      <div class="dept-card" data-dept="${d.id}">
        <span class="dept-name"><span class="swatch" style="background:${d.color}"></span>${d.name}</span>
        <span class="dept-metric">${d.utilization_pct.toFixed(0)}%</span>
        <span class="dept-sub">${d.beds_occupied} / ${d.beds_total} beds · ${d.critical_patients} critical</span>
        <div class="kpi-bar"><div class="kpi-bar-fill" style="width:${d.utilization_pct}%"></div></div>
      </div>`
    )
    .join("");
}

// ---------------------------------------------------------------- Event log
function renderEvents(events) {
  const list = document.getElementById("event-log");
  list.innerHTML = events
    .map(
      (e) => `
      <li class="event-item ${e.type}">
        <span class="event-time">${formatSimTime(e.sim_time_minutes)}</span>${e.message}
      </li>`
    )
    .join("");
}

// ---------------------------------------------------------------- Sim clock
function updateSimClock(kpis, running) {
  document.getElementById("sim-clock").textContent = formatSimTime(kpis.sim_time_minutes).replace("D", "Day ") + (running ? "" : " (paused)");
}

// ---------------------------------------------------------------- AI panel
async function refreshAiPanel() {
  if (!selectedForecastDept) return;
  try {
    const [forecast, anomalies, recos] = await Promise.all([
      Api.getForecast(selectedForecastDept, 12),
      Api.getAnomalies(),
      Api.getRecommendations(),
    ]);

    const dept = allDepartments.find((d) => d.id === selectedForecastDept);
    const currentOccupied = latestSnapshot?.departments.find((d) => d.id === selectedForecastDept)?.beds_occupied || 0;
    DashboardCharts.updateForecastChart(forecast, currentOccupied, dept?.color || "#38bdf8");

    renderRecommendations(recos.recommendations);
    renderStaffPlan(recos.staff_reallocation);
    renderAnomalies(anomalies);
  } catch (err) {
    console.warn("AI panel refresh failed (models may still be warming up):", err.message);
  }
}

function renderRecommendations(recos) {
  const list = document.getElementById("recommendations-list");
  list.innerHTML = recos
    .map(
      (r) => `
      <li class="reco-item ${r.severity}">
        <span class="reco-title">${r.title}</span>
        <span class="reco-detail">${r.detail}</span>
        <span class="reco-action">→ ${r.suggested_action}</span>
      </li>`
    )
    .join("");
}

function renderStaffPlan(plan) {
  const container = document.getElementById("staff-plan");
  if (!plan.transfers.length) {
    container.innerHTML = `<p>${plan.note}</p>`;
    return;
  }
  container.innerHTML =
    plan.transfers.map((t) => `<div class="transfer-row">${t.from} → ${t.to} &nbsp; <b>+${t.nurses} nurse(s)</b></div>`).join("") +
    `<p style="margin-top:6px;">${plan.note}</p>`;
}

function renderAnomalies(anomalies) {
  const container = document.getElementById("anomaly-list");
  container.innerHTML = Object.values(anomalies)
    .map(
      (a) => `
      <div class="anomaly-card ${a.is_anomaly ? "flagged" : ""}">
        <div class="a-dept">${a.department}</div>
        <div>${a.is_anomaly ? "⚠ Anomaly detected" : "Normal"}</div>
        <div>Observed: ${a.observed_admission_rate}/h · Expected: ${a.expected_admission_rate}/h</div>
      </div>`
    )
    .join("");
}

// ---------------------------------------------------------------- Controls
function setupControls() {
  document.getElementById("btn-start").addEventListener("click", () => Api.control("start"));
  document.getElementById("btn-pause").addEventListener("click", () => Api.control("pause"));
  document.getElementById("btn-reset").addEventListener("click", async () => {
    await Api.control("reset");
    // Occupancy chart buffers hold stale data after a reset; the easiest
    // safe fix is a full page reload of the (static, instant) dashboard.
    window.location.reload();
  });

  const slider = document.getElementById("speed-slider");
  const speedValue = document.getElementById("speed-value");
  let debounce;
  slider.addEventListener("input", () => {
    speedValue.textContent = `×${slider.value}`;
    clearTimeout(debounce);
    debounce = setTimeout(() => Api.control("set_speed", Number(slider.value)), 250);
  });
}

function setupTabs() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
      btn.classList.add("active");
      document.querySelector(`[data-tab-content="${btn.dataset.tab}"]`).classList.add("active");
    });
  });
}

function setupForecastSelect() {
  const select = document.getElementById("forecast-dept");
  select.innerHTML = allDepartments.map((d) => `<option value="${d.id}">${d.name}</option>`).join("");
  selectedForecastDept = allDepartments[0]?.id || null;
  select.addEventListener("change", () => {
    selectedForecastDept = select.value;
    refreshAiPanel();
  });
}

// ---------------------------------------------------------------- Boot
async function boot() {
  const layout = await Api.getLayout();
  allDepartments = flattenDepartments(layout);

  window.DigitalTwin3D.init(layout);
  DashboardCharts.initOccupancyChart(allDepartments);
  DashboardCharts.initUtilizationChart(allDepartments);
  DashboardCharts.initForecastChart();

  renderDeptGrid(allDepartments.map((d) => ({ ...d, beds_total: d.beds, beds_occupied: 0, critical_patients: 0, utilization_pct: 0 })));
  setupForecastSelect();
  setupControls();
  setupTabs();

  const feed = new LiveFeed();
  feed.onStatus((status) => {
    const pill = document.getElementById("conn-status");
    pill.className = `status-pill status-${status}`;
    pill.textContent = status === "live" ? "Live" : status === "connecting" ? "Connecting…" : "Offline — retrying";
  });
  feed.onMessage((snapshot) => {
    latestSnapshot = snapshot;
    updateKpiStrip(snapshot.kpis);
    updateSimClock(snapshot.kpis, snapshot.running);
    renderDeptGrid(snapshot.departments);
    renderEvents(snapshot.recent_events);
    window.DigitalTwin3D.update(snapshot.departments);
    DashboardCharts.updateOccupancyChart(snapshot);
    DashboardCharts.updateUtilizationChart(snapshot);
  });
  feed.connect();

  // AI panel: refresh periodically (model inference is heavier than a
  // simple state read, so it doesn't need to run on every WS tick).
  setInterval(refreshAiPanel, 5000);
  setTimeout(refreshAiPanel, 2000);
}

boot().catch((err) => {
  console.error("Failed to start dashboard:", err);
  document.getElementById("conn-status").textContent = "Init error — check console";
});

/**
 * Chart.js setup + update functions for the "Live Monitoring" and
 * "AI Insights" tabs. Kept framework-free (no React/Vue) on purpose so the
 * whole frontend is a handful of static files anyone on the team can open
 * and edit directly.
 */
const CHART_COLORS = {
  ER: "#f97316",
  ICU: "#ef4444",
  SURG: "#8b5cf6",
  GEN: "#22c55e",
};
const MAX_POINTS = 90;

Chart.defaults.color = "#93a1bd";
Chart.defaults.borderColor = "#24304a";
Chart.defaults.font.family = "'Inter', sans-serif";

const DashboardCharts = {
  occupancyChart: null,
  utilizationChart: null,
  forecastChart: null,
  _occupancyBuffers: {}, // deptId -> {labels: [], data: []}

  initOccupancyChart(departments) {
    const ctx = document.getElementById("chart-occupancy").getContext("2d");
    departments.forEach((d) => {
      this._occupancyBuffers[d.id] = { labels: [], data: [] };
    });

    this.occupancyChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: [],
        datasets: departments.map((d) => ({
          label: d.name,
          data: [],
          borderColor: d.color,
          backgroundColor: d.color + "33",
          tension: 0.3,
          pointRadius: 0,
          borderWidth: 2,
        })),
      },
      options: {
        animation: false,
        responsive: true,
        interaction: { mode: "index", intersect: false },
        scales: {
          x: { ticks: { maxTicksLimit: 8 }, grid: { display: false } },
          y: { beginAtZero: true, title: { display: true, text: "Occupied beds" } },
        },
        plugins: { legend: { position: "bottom", labels: { boxWidth: 10, padding: 12 } } },
      },
    });
  },

  updateOccupancyChart(snapshot) {
    if (!this.occupancyChart) return;
    const label = formatSimTime(snapshot.kpis.sim_time_minutes);

    snapshot.departments.forEach((dept, i) => {
      const buf = this._occupancyBuffers[dept.id];
      if (!buf) return;
      buf.labels.push(label);
      buf.data.push(dept.beds_occupied);
      if (buf.data.length > MAX_POINTS) {
        buf.labels.shift();
        buf.data.shift();
      }
      this.occupancyChart.data.datasets[i].data = buf.data;
    });
    this.occupancyChart.data.labels = this._occupancyBuffers[snapshot.departments[0]?.id]?.labels || [];
    this.occupancyChart.update("none");
  },

  initUtilizationChart(departments) {
    const ctx = document.getElementById("chart-utilization").getContext("2d");
    this.utilizationChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels: departments.map((d) => d.name),
        datasets: [
          {
            label: "Utilization %",
            data: departments.map(() => 0),
            backgroundColor: departments.map((d) => d.color),
            borderRadius: 6,
          },
        ],
      },
      options: {
        animation: false,
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, max: 100, title: { display: true, text: "%" } },
          x: { grid: { display: false } },
        },
      },
    });
  },

  updateUtilizationChart(snapshot) {
    if (!this.utilizationChart) return;
    this.utilizationChart.data.datasets[0].data = snapshot.departments.map((d) => d.utilization_pct);
    this.utilizationChart.update("none");
  },

  initForecastChart() {
    const ctx = document.getElementById("chart-forecast").getContext("2d");
    this.forecastChart = new Chart(ctx, {
      type: "line",
      data: { labels: [], datasets: [] },
      options: {
        responsive: true,
        interaction: { mode: "index", intersect: false },
        scales: {
          y: { beginAtZero: true, title: { display: true, text: "Occupied beds" } },
          x: { grid: { display: false } },
        },
        plugins: { legend: { position: "bottom", labels: { boxWidth: 10, padding: 12 } } },
      },
    });
  },

  updateForecastChart(forecastResponse, currentOccupied, deptColor) {
    if (!this.forecastChart) return;
    const labels = ["now", ...forecastResponse.points.map((p) => p.timestamp_label)];
    const mean = [currentOccupied, ...forecastResponse.points.map((p) => p.predicted_occupied_beds)];
    const lower = [currentOccupied, ...forecastResponse.points.map((p) => p.lower_bound)];
    const upper = [currentOccupied, ...forecastResponse.points.map((p) => p.upper_bound)];

    this.forecastChart.data.labels = labels;
    this.forecastChart.data.datasets = [
      {
        label: "Upper bound",
        data: upper,
        borderColor: "transparent",
        backgroundColor: deptColor + "22",
        pointRadius: 0,
        fill: "+1",
      },
      {
        label: "Lower bound",
        data: lower,
        borderColor: "transparent",
        backgroundColor: deptColor + "22",
        pointRadius: 0,
        fill: false,
      },
      {
        label: "Predicted occupancy",
        data: mean,
        borderColor: deptColor,
        backgroundColor: deptColor,
        borderWidth: 2.5,
        pointRadius: 3,
        tension: 0.25,
        fill: false,
      },
    ];
    this.forecastChart.update();
  },
};

function formatSimTime(simMinutes) {
  const totalMinutes = Math.round(simMinutes);
  const day = Math.floor(totalMinutes / (60 * 24));
  const hour = Math.floor((totalMinutes % (60 * 24)) / 60);
  const minute = totalMinutes % 60;
  return `D${day} ${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
}

window.DashboardCharts = DashboardCharts;
window.formatSimTime = formatSimTime;
window.CHART_COLORS = CHART_COLORS;

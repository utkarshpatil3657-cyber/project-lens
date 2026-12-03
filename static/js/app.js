/* NutriLife interactions: navigation, confirmations, serving preview and charts. */
(function () {
  "use strict";

  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* Mobile navigation -------------------------------------------------- */
  const sidebar = document.querySelector("[data-sidebar]");
  const scrim = document.querySelector("[data-scrim]");
  const menuButtons = document.querySelectorAll("[data-menu-toggle]");

  function setMenu(open) {
    if (!sidebar) return;
    sidebar.classList.toggle("is-open", open);
    if (scrim) scrim.classList.toggle("is-open", open);
    menuButtons.forEach((button) => button.setAttribute("aria-expanded", String(open)));
    document.body.style.overflow = open ? "hidden" : "";
  }

  menuButtons.forEach((button) => {
    button.addEventListener("click", () => {
      setMenu(!sidebar.classList.contains("is-open"));
    });
  });
  if (scrim) scrim.addEventListener("click", () => setMenu(false));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && sidebar && sidebar.classList.contains("is-open")) {
      setMenu(false);
    }
  });

  /* Destructive actions ask once --------------------------------------- */
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) {
        event.preventDefault();
      }
    });
  });

  /* Dismiss messages ---------------------------------------------------- */
  document.querySelectorAll("[data-dismiss]").forEach((button) => {
    button.addEventListener("click", () => {
      const message = button.closest(".message");
      if (message) message.remove();
    });
  });

  /* Serving size presets and live nutrition preview --------------------- */
  const quantityInput = document.querySelector("[data-quantity]");
  const previewValues = document.querySelectorAll("[data-preview]");

  function formatValue(value) {
    if (!Number.isFinite(value)) return "0";
    return Number.isInteger(value) ? String(value) : value.toFixed(1);
  }

  function updatePreview() {
    if (!quantityInput) return;
    const quantity = parseFloat(quantityInput.value || "0");
    previewValues.forEach((node) => {
      const per100 = parseFloat(node.dataset.per100 || "0");
      const factor = Number.isFinite(quantity) ? quantity / 100 : 0;
      node.textContent = formatValue(per100 * factor);
    });
    const gramNote = document.querySelector("[data-quantity-label]");
    if (gramNote) gramNote.textContent = `${formatValue(quantity)} g`;
  }

  if (quantityInput) {
    quantityInput.addEventListener("input", updatePreview);
    updatePreview();
  }

  document.querySelectorAll("[data-preset]").forEach((button) => {
    button.addEventListener("click", () => {
      if (!quantityInput) return;
      quantityInput.value = button.dataset.preset;
      updatePreview();
      quantityInput.focus();
    });
  });

  /* Charts -------------------------------------------------------------- */
  const hasChartJs = typeof window.Chart !== "undefined";
  const fontBody = css("--font-body") || "sans-serif";

  if (hasChartJs) {
    Chart.defaults.font.family = fontBody;
    Chart.defaults.font.size = 11;
    Chart.defaults.color = css("--muted");
    Chart.defaults.borderColor = css("--rule");
    Chart.defaults.animation = reduceMotion ? false : { duration: 420 };
    Chart.defaults.plugins.legend.display = false;
    Chart.defaults.plugins.tooltip.backgroundColor = css("--surface");
    Chart.defaults.plugins.tooltip.titleColor = css("--ink");
    Chart.defaults.plugins.tooltip.bodyColor = css("--ink-2");
    Chart.defaults.plugins.tooltip.borderColor = css("--rule");
    Chart.defaults.plugins.tooltip.borderWidth = 1;
    Chart.defaults.plugins.tooltip.padding = 10;
    Chart.defaults.plugins.tooltip.cornerRadius = 10;
    Chart.defaults.plugins.tooltip.displayColors = false;
  }

  function readJson(id) {
    const node = document.getElementById(id);
    if (!node) return null;
    try {
      return JSON.parse(node.textContent);
    } catch (error) {
      return null;
    }
  }

  const tooltipLabel = (context) => {
    const value = context.parsed.y;
    return `${context.label}: ${Math.round(value)} kcal`;
  };

  const goalLinePlugin = {
    id: "goalLine",
    afterDatasetsDraw(chart, args, options) {
      if (!options || !options.value) return;
      const { ctx, chartArea, scales } = chart;
      const y = scales.y.getPixelForValue(options.value);
      if (y < chartArea.top || y > chartArea.bottom) return;
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(chartArea.left, y);
      ctx.lineTo(chartArea.right, y);
      ctx.lineWidth = 1;
      ctx.strokeStyle = options.color || css("--muted-2");
      ctx.stroke();
      ctx.fillStyle = options.color || css("--muted-2");
      ctx.font = `500 10px ${fontBody}`;
      ctx.textAlign = "right";
      ctx.fillText("goal", chartArea.right, y - 5);
      ctx.restore();
    },
  };

  const weekData = readJson("week-data");
  const weekCanvas = document.getElementById("week-chart");
  if (weekData && weekCanvas) {
    new Chart(weekCanvas, {
      type: "bar",
      data: {
        labels: weekData.rows.map((row) => row.label),
        datasets: [
          {
            data: weekData.rows.map((row) => row.calories),
            backgroundColor: weekData.rows.map((row) => (row.logged ? css("--accent") : css("--macro-track"))),
            hoverBackgroundColor: css("--accent-hover"),
            borderRadius: 2,
            maxBarThickness: 22,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          goalLine: { value: weekData.goal || 0, color: css("--muted-2") },
          tooltip: { callbacks: { label: tooltipLabel } },
        },
        scales: {
          x: {
            grid: { display: false },
            border: { display: false },
            ticks: { color: css("--muted") },
          },
          y: {
            beginAtZero: true,
            border: { display: false },
            grid: { color: css("--rule"), drawTicks: false },
            ticks: {
              color: css("--muted"),
              maxTicksLimit: 4,
              callback: (value) => `${value}`,
            },
          },
        },
      },
      plugins: [goalLinePlugin],
    });
  }

  const analytics = readJson("analytics-data");
  const caloriesCanvas = document.getElementById("calories-chart");
  if (analytics && caloriesCanvas) {
    new Chart(caloriesCanvas, {
      type: "line",
      data: {
        labels: analytics.rows.map((row) => row.short_date),
        datasets: [
          {
            data: analytics.rows.map((row) => row.calories),
            borderColor: css("--accent"),
            borderWidth: 2,
            pointRadius: 0,
            pointHoverRadius: 4,
            pointHoverBackgroundColor: css("--accent"),
            pointHoverBorderColor: css("--surface"),
            pointHoverBorderWidth: 2,
            tension: 0.28,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          goalLine: { value: analytics.goal || 0, color: css("--muted-2") },
          tooltip: {
            callbacks: {
              label: (context) => `${Math.round(context.parsed.y)} kcal`,
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            border: { display: false },
            ticks: { color: css("--muted"), maxTicksLimit: 8 },
          },
          y: {
            beginAtZero: true,
            border: { display: false },
            grid: { color: css("--rule"), drawTicks: false },
            ticks: { color: css("--muted"), maxTicksLimit: 4 },
          },
        },
      },
      plugins: [goalLinePlugin],
    });
  }

  const macroCanvas = document.getElementById("macro-chart");  if (analytics && macroCanvas) {
    new Chart(macroCanvas, {
      type: "bar",
      data: {
        labels: ["Macro split"],
        datasets: [
          {
            label: "Protein",
            data: [analytics.macro.protein],
            backgroundColor: css("--macro-protein"),
            borderRadius: 2,
          },
          {
            label: "Carbs",
            data: [analytics.macro.carbs],
            backgroundColor: css("--macro-carbs"),
            borderRadius: 2,
          },
          {
            label: "Fat",
            data: [analytics.macro.fat],
            backgroundColor: css("--macro-fat"),
            borderRadius: 2,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          tooltip: {
            callbacks: {
              label: (context) => `${context.dataset.label}: ${context.parsed.x}%`,
            },
          },
        },
        scales: {
          x: {
            stacked: true,
            min: 0,
            max: 100,
            border: { display: false },
            grid: { color: css("--rule"), drawTicks: false },
            ticks: { color: css("--muted"), maxTicksLimit: 3, callback: (value) => `${value}%` },
          },
          y: {
            stacked: true,
            display: false,
          },
        },
      },
    });
  }

  /* Food search autocomplete -------------------------------------------- */
  document.querySelectorAll("[data-suggest-input]").forEach((input) => {
    const list = document.querySelector("[data-suggest-list]");
    if (!list || !input.dataset.suggestUrl) return;
    input.setAttribute("list", list.id);
    let timer = null;

    input.addEventListener("input", () => {
      const query = input.value.trim();
      window.clearTimeout(timer);
      if (query.length < 2) {
        list.innerHTML = "";
        return;
      }
      timer = window.setTimeout(() => {
        const url = `${input.dataset.suggestUrl}?q=${encodeURIComponent(query)}`;
        fetch(url, { headers: { Accept: "application/json" } })
          .then((response) => (response.ok ? response.json() : null))
          .then((data) => {
            list.innerHTML = "";
            const results = (data && data.results) || [];
            results.forEach((food) => {
              const option = document.createElement("option");
              option.value = food.name;
              option.label = `${food.calories} kcal / 100 g`;
              list.appendChild(option);
            });
          })
          .catch(() => {});
      }, 220);
    });
  });
})();

/**
 * Student Expense Tracker - Client-side Scripts
 * Handles mobile sidebar navigation, category quick-select chips,
 * delete confirmation modal, and Chart.js rendering helpers.
 */

document.addEventListener("DOMContentLoaded", () => {
  initSidebarToggle();
  initCategoryChips();
  initDeleteModal();
  initPasswordMatch();
  autoDismissAlerts();
});

function initSidebarToggle() {
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const openBtn = document.getElementById("sidebarOpenBtn");
  const closeBtn = document.getElementById("sidebarCloseBtn");

  if (!sidebar) return;

  const openSidebar = () => {
    sidebar.classList.add("open");
    if (backdrop) backdrop.classList.add("show");
  };

  const closeSidebar = () => {
    sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("show");
  };

  if (openBtn) openBtn.addEventListener("click", openSidebar);
  if (closeBtn) closeBtn.addEventListener("click", closeSidebar);
  if (backdrop) backdrop.addEventListener("click", closeSidebar);
}

function initCategoryChips() {
  const chips = document.querySelectorAll(".category-chip");
  const selectEl = document.getElementById("categorySelect");
  if (!chips.length || !selectEl) return;

  const syncChips = () => {
    chips.forEach((chip) => {
      const isMatch = chip.dataset.category === selectEl.value;
      chip.classList.toggle("selected", isMatch);
    });
  };

  chips.forEach((chip) => {
    chip.addEventListener("click", () => {
      selectEl.value = chip.dataset.category;
      syncChips();
    });
  });

  selectEl.addEventListener("change", syncChips);
  syncChips();
}

function initDeleteModal() {
  const deleteModalEl = document.getElementById("deleteConfirmModal");
  if (!deleteModalEl) return;

  const formEl = document.getElementById("deleteExpenseForm");
  const itemTextEl = document.getElementById("deleteExpenseLabel");

  deleteModalEl.addEventListener("show.bs.modal", (event) => {
    const triggerBtn = event.relatedTarget;
    if (!triggerBtn) return;

    const deleteUrl = triggerBtn.getAttribute("data-delete-url");
    const description = triggerBtn.getAttribute("data-description") || "this expense";

    if (formEl && deleteUrl) {
      formEl.setAttribute("action", deleteUrl);
    }
    if (itemTextEl) {
      itemTextEl.textContent = description;
    }
  });
}

function initPasswordMatch() {
  const passwordInput = document.getElementById("password");
  const confirmInput = document.getElementById("confirm_password");
  const feedbackEl = document.getElementById("passwordMatchFeedback");

  if (!passwordInput || !confirmInput || !feedbackEl) return;

  const validateMatch = () => {
    if (!confirmInput.value) {
      feedbackEl.textContent = "";
      confirmInput.setCustomValidity("");
      return;
    }
    if (passwordInput.value !== confirmInput.value) {
      feedbackEl.textContent = "Passwords do not match.";
      feedbackEl.className = "form-text text-danger";
      confirmInput.setCustomValidity("Passwords do not match.");
    } else {
      feedbackEl.textContent = "Passwords match.";
      feedbackEl.className = "form-text text-success";
      confirmInput.setCustomValidity("");
    }
  };

  passwordInput.addEventListener("input", validateMatch);
  confirmInput.addEventListener("input", validateMatch);
}

function autoDismissAlerts() {
  const alerts = document.querySelectorAll(".alert.auto-dismiss");
  alerts.forEach((alertEl) => {
    setTimeout(() => {
      if (window.bootstrap && bootstrap.Alert) {
        const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
        bsAlert.close();
      }
    }, 5000);
  });
}

function fillDemoCredentials() {
  const emailField = document.getElementById("loginEmail");
  const passwordField = document.getElementById("loginPassword");
  if (emailField && passwordField) {
    emailField.value = "demo@student.edu";
    passwordField.value = "Student@123";
  }
}

/**
 * Shared helper to render a Doughnut/Pie Chart using Chart.js
 */
function renderCategoryPieChart(canvasId, labels, values, colors, currencySymbol) {
  const canvas = document.getElementById(canvasId);
  if (!canvas || typeof Chart === "undefined") return null;

  return new Chart(canvas, {
    type: "doughnut",
    data: {
      labels: labels,
      datasets: [
        {
          data: values,
          backgroundColor: colors,
          borderColor: "#ffffff",
          borderWidth: 2,
          hoverOffset: 8,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "62%",
      plugins: {
        legend: {
          position: "bottom",
          labels: {
            usePointStyle: true,
            padding: 14,
            font: { size: 12 },
          },
        },
        tooltip: {
          callbacks: {
            label: (ctx) => {
              const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
              const val = Number(ctx.raw || 0);
              const pct = total > 0 ? ((val / total) * 100).toFixed(1) : "0.0";
              return ` ${ctx.label}: ${currencySymbol}${val.toLocaleString()} (${pct}%)`;
            },
          },
        },
      },
    },
  });
}

/**
 * Shared helper to render a Bar Chart using Chart.js
 */
function renderBarChart(canvasId, labels, values, currencySymbol, datasetLabel = "Spending") {
  const canvas = document.getElementById(canvasId);
  if (!canvas || typeof Chart === "undefined") return null;

  const ctx = canvas.getContext("2d");
  const gradient = ctx.createLinearGradient(0, 0, 0, 280);
  gradient.addColorStop(0, "rgba(79, 70, 229, 0.92)");
  gradient.addColorStop(1, "rgba(37, 99, 235, 0.55)");

  return new Chart(canvas, {
    type: "bar",
    data: {
      labels: labels,
      datasets: [
        {
          label: datasetLabel,
          data: values,
          backgroundColor: gradient,
          borderRadius: 8,
          maxBarThickness: 42,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (context) => ` ${datasetLabel}: ${currencySymbol}${Number(context.raw || 0).toLocaleString()}`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
        },
        y: {
          beginAtZero: true,
          grid: { color: "rgba(148, 163, 184, 0.16)" },
          ticks: {
            callback: (val) => `${currencySymbol}${val}`,
          },
        },
      },
    },
  });
}

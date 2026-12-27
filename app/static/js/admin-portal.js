(function () {
  "use strict";

  const normalize = (value) => String(value || "").trim().toLowerCase();
  const filters = [];

  function createEmptyRow() {
    const row = document.createElement("tr");
    row.className = "filter-empty-row";
    const cell = document.createElement("td");
    cell.className = "empty-note";
    cell.textContent = "No matching records.";
    row.appendChild(cell);
    return row;
  }

  function setupTableFilter(input) {
    const body = document.getElementById(input.dataset.filterTarget);
    if (!body) return;

    const count = input.dataset.filterCount
      ? document.getElementById(input.dataset.filterCount)
      : null;
    const table = body.closest("table");

    const state = { query: "", category: "all" };

    const update = () => {
      const query = normalize(input.value);
      const rows = Array.from(body.querySelectorAll("tr[data-filter-row]"));
      const existingEmpty = body.querySelector(".filter-empty-row");
      if (existingEmpty) existingEmpty.remove();

      let visible = 0;
      rows.forEach((row) => {
        const haystack = normalize(
          `${row.dataset.search || ""} ${row.textContent || ""}`
        );
        const matchesQuery = !query || haystack.includes(query);
        const matchesCategory =
          state.category === "all" ||
          (row.dataset.category || "") === state.category;
        const show = matchesQuery && matchesCategory;
        row.classList.toggle("hidden-row", !show);
        if (show) visible += 1;
      });

      if (rows.length > 0 && visible === 0) {
        const emptyRow = createEmptyRow();
        const cell = emptyRow.firstElementChild;
        const columns = table ? table.querySelectorAll("thead th").length : 1;
        cell.colSpan = Math.max(columns, 1);
        body.appendChild(emptyRow);
      }

      if (count) count.textContent = String(visible);
    };

    input.addEventListener("input", update);
    filters.push({
      state,
      update,
      targetId: input.dataset.filterTarget,
    });
    update();
  }

  function setupCategoryButtons(button) {
    const group = button.dataset.categoryFilter;
    const targetId = button.dataset.filterTarget;
    const category = button.dataset.category || "all";

    button.addEventListener("click", () => {
      document
        .querySelectorAll(`[data-category-filter="${group}"]`)
        .forEach((other) => {
          const isActive = other === button;
          other.classList.toggle("active", isActive);
          other.setAttribute("aria-pressed", isActive ? "true" : "false");
        });

      filters
        .filter((filter) => filter.targetId === targetId)
        .forEach((filter) => {
          filter.state.category = category;
          filter.update();
        });
    });
  }

  function setupConfirmForms() {
    document.querySelectorAll("form[data-confirm]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        if (!window.confirm(form.dataset.confirm)) {
          event.preventDefault();
        }
      });
    });
  }

  function setupCurrentDate() {
    const dateElement = document.getElementById("current-date");
    if (!dateElement) return;
    dateElement.textContent = new Date().toLocaleDateString("en-US", {
      weekday: "long",
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  }

  function setupSidebar() {
    const sidebar = document.getElementById("adminSidebar");
    const toggle = document.getElementById("adminMenuToggle");
    if (!sidebar || !toggle) return;
    const closeButton = document.getElementById("adminSidebarClose");
    const backdrop = document.getElementById("adminSidebarBackdrop");

    const setOpen = (open) => {
      sidebar.classList.toggle("open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (backdrop) backdrop.hidden = !open;
    };

    toggle.addEventListener("click", () => {
      setOpen(!sidebar.classList.contains("open"));
    });
    if (closeButton) {
      closeButton.addEventListener("click", () => setOpen(false));
    }
    if (backdrop) {
      backdrop.addEventListener("click", () => setOpen(false));
    }
    sidebar.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => setOpen(false));
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") setOpen(false);
    });
  }

  function setupUserMenu() {
    const toggle = document.getElementById("adminUserToggle");
    const menu = document.getElementById("adminUserMenu");
    if (!toggle || !menu) return;

    const setOpen = (open) => {
      menu.hidden = !open;
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    };

    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      setOpen(menu.hidden);
    });
    document.addEventListener("click", (event) => {
      if (
        !menu.hidden &&
        !menu.contains(event.target) &&
        !toggle.contains(event.target)
      ) {
        setOpen(false);
      }
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") setOpen(false);
    });
  }

  function setupChartBars() {
    document.querySelectorAll(".chart-bar[data-chart-height]").forEach((bar) => {
      const pct = Number(bar.dataset.chartHeight);
      if (!Number.isFinite(pct)) return;
      bar.style.height = `${Math.min(Math.max(pct, 0), 100)}%`;
    });
  }

  function init() {
    setupCurrentDate();
    setupSidebar();
    setupUserMenu();
    setupChartBars();
    document.querySelectorAll("[data-filter-input]").forEach(setupTableFilter);
    document
      .querySelectorAll("[data-category-filter]")
      .forEach(setupCategoryButtons);
    setupConfirmForms();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

(function () {
  const $ = (id) => document.getElementById(id);

  function toFiniteNumber(value) {
    if (value === null || value === undefined || value === "") return null;
    const num = Number(value);
    return Number.isFinite(num) ? num : null;
  }

  function loadHospitals() {
    const dataEl = $("mlHospitals");
    if (!dataEl) return [];

    let rawRows = [];
    try {
      const parsed = JSON.parse(dataEl.textContent || "[]");
      rawRows = Array.isArray(parsed) ? parsed : [];
    } catch (err) {
      console.error("Failed to parse #mlHospitals JSON:", err);
      return [];
    }

    return rawRows.map((row, idx) => {
      const id = row.id ?? row.slug ?? `hospital-${idx}`;
      return {
        id: String(id),
        name: row.name ?? "",
        category: row.category ?? "",
        categoryLabel: row.category_label ?? row.categoryLabel ?? "General Hospital",
        city: row.city ?? "",
        address: row.address ?? "",
        phone: row.phone ?? "",
        specialty: row.specialty ?? "",
        services: row.services_summary ?? row.services ?? "",
        hours: row.hours_text ?? row.hours ?? "",
        open24: Boolean(row.open_24_7 ?? row.open24),
        lat: toFiniteNumber(row.lat),
        lng: toFiniteNumber(row.lng),
      };
    });
  }

  const HOSPITALS = loadHospitals();

  let selectedId = HOSPITALS[0]?.id ?? null;
  let toastTimer = null;

  const search = $("mlSearchInput");
  const category = $("mlCategorySelect");
  const city = $("mlCitySelect");
  const open24 = $("mlOpen24Checkbox");

  function applyQueryParams() {
    const params = new URLSearchParams(window.location.search);
    const qParam = params.get("q");
    const catParam = params.get("category");
    const cityParam = params.get("city");
    const open24Param = params.get("open_24_7");

    if (qParam && search && !search.value) {
      search.value = qParam;
    }
    if (catParam && category) {
      category.value = catParam;
    }
    if (cityParam && city) {
      city.value = cityParam;
    }
    if (open24 && (open24Param === "1" || open24Param === "true")) {
      open24.checked = true;
    }
  }

  const escapeHtml = (value) =>
    String(value ?? "").replace(
      /[&<>"']/g,
      (ch) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[ch]
    );

  const badgeClass = (cat) =>
    cat === "trauma" ? "badge-trauma" : "badge-hospital";

  function getFiltered() {
    const q = search.value.trim().toLowerCase();
    return HOSPITALS.filter((h) => {
      const matchesQuery =
        !q ||
        [h.name, h.address, h.city, h.specialty, h.services, h.phone]
          .join(" ")
          .toLowerCase()
          .includes(q);
      const matchesCategory = !category.value || h.category === category.value;
      const matchesCity = !city.value || h.city === city.value;
      const matches24 = !open24.checked || h.open24;
      return matchesQuery && matchesCategory && matchesCity && matches24;
    });
  }

  function renderCards(list) {
    const container = $("mlDirectoryList");
    if (!container) return;

    if (!list.length) {
      container.innerHTML =
        '<div class="no-facilities-message"><strong>No matching hospitals found.</strong><span>Try another keyword or reset your filters.</span></div>';
      return;
    }

    container.innerHTML = list
      .map(
        (h) => `
      <button type="button" class="facility-item ${h.id === selectedId ? "selected" : ""}" data-id="${escapeHtml(h.id)}">
        <div class="facility-item-top">
          <span class="${badgeClass(h.category)}">${escapeHtml(h.categoryLabel)}</span>
          <span class="facility-hours">${escapeHtml(h.hours)}</span>
        </div>
        <div class="facility-name">${escapeHtml(h.name)}</div>
        <div class="facility-address">${escapeHtml(h.address)} · ${escapeHtml(h.phone)}</div>
      </button>`
      )
      .join("");

    container.querySelectorAll("[data-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedId = btn.dataset.id;
        render();
      });
    });
  }

  function renderDetails(h) {
    $("mlDetailBadge").className = badgeClass(h?.category);
    $("mlDetailBadge").textContent = h?.categoryLabel || "General Hospital";
    $("mlDetailName").textContent = h?.name || "No hospital selected";
    $("mlDetailSpec").textContent = h?.specialty || "Adjust your search or filters.";
    $("mlDetailCity").textContent = h?.city || "—";
    $("mlDetailAddress").textContent = h?.address || "—";
    $("mlDetailPhone").textContent = h?.phone || "—";
    $("mlDetailHours").textContent = h?.hours || "—";
    $("mlDetailServices").textContent = h?.services || "—";

    const callBtn = $("mlCallBtn");
    if (h?.phone) {
      callBtn.href = `tel:${h.phone.replace(/\s+/g, "")}`;
      callBtn.classList.remove("is-hidden");
    } else {
      callBtn.href = "#";
      callBtn.classList.add("is-hidden");
    }

    $("mlDirectionsLink").href =
      h && typeof h.lat === "number" && typeof h.lng === "number"
        ? `/map?lat=${encodeURIComponent(h.lat)}&lng=${encodeURIComponent(h.lng)}`
        : "/map";
  }

  function showToast(title, desc) {
    $("mlToastTitle").textContent = title;
    $("mlToastDesc").textContent = desc;
    $("mlToast").classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(hideToast, 3500);
  }

  function hideToast() {
    $("mlToast").classList.remove("is-visible");
  }

  function render() {
    const list = getFiltered();
    if (!list.some((h) => h.id === selectedId)) {
      selectedId = list[0]?.id ?? null;
    }

    $("mlClearSearchBtn").classList.toggle("is-hidden", !search.value);
    $("mlResetFiltersBtn").classList.toggle(
      "is-hidden",
      !(search.value || category.value || city.value || open24.checked)
    );
    $("mlResultCount").textContent = `${list.length} ${list.length === 1 ? "hospital" : "hospitals"}`;

    renderCards(list);
    renderDetails(list.find((h) => h.id === selectedId));
  }

  search.addEventListener("input", render);
  [category, city, open24].forEach((el) => el.addEventListener("change", render));

  $("mlClearSearchBtn").addEventListener("click", () => {
    search.value = "";
    search.focus();
    render();
  });

  $("mlResetFiltersBtn").addEventListener("click", () => {
    search.value = "";
    category.value = "";
    city.value = "";
    open24.checked = false;
    render();
  });

  $("mlSearchForm").addEventListener("submit", (e) => {
    e.preventDefault();
    render();
  });

  $("mlCallBtn").addEventListener("click", () => {
    const h = getFiltered().find((x) => x.id === selectedId);
    if (h) {
      showToast("Calling Hospital", `${h.name}: ${h.phone}`);
    }
  });

  $("mlToastClose").addEventListener("click", hideToast);

  applyQueryParams();
  render();
})();
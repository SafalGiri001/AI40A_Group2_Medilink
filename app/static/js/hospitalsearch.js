(function () {
  const $ = (id) => document.getElementById(id);

  function toFiniteNumber(value) {
    if (value === null || value === undefined || value === "") return null;
    const num = Number(value);
    return Number.isFinite(num) ? num : null;
  }

  function toBoolean(value) {
    if (value === true || value === 1) return true;
    if (typeof value === "string") {
      return ["1", "true", "on", "yes"].includes(value.trim().toLowerCase());
    }
    return false;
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
        open24: toBoolean(row.open_24_7 ?? row.open24 ?? row.emergency_24_7),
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
    const keywordParam = params.get("keyword") || params.get("q");
    const catParam = params.get("category");
    const cityParam = params.get("city");
    const open24Param = params.get("open_24_7");

    if (keywordParam && search && !search.value) {
      search.value = keywordParam;
    }
    if (catParam && category) {
      category.value = catParam.trim().toLowerCase();
    }
    if (cityParam && city) {
      city.value = cityParam.trim();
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
    cat === "trauma"
      ? "badge-trauma"
      : cat === "pharmacy"
      ? "badge-pharmacy"
      : "badge-hospital";

  const profileIdFor = (id) => {
    const match = String(id ?? "").match(/^(?:hospital-)?(\d+)$/);
    return match ? match[1] : null;
  };

  function getFiltered() {
    const q = (search?.value || "").trim().toLowerCase();
    const selectedCategory = (category?.value || "").trim().toLowerCase();
    const selectedCity = (city?.value || "").trim().toLowerCase();
    const requires24 = Boolean(open24?.checked);

    return HOSPITALS.filter((h) => {
      const matchesQuery =
        !q ||
        [h.name, h.address, h.city, h.specialty, h.services, h.phone]
          .join(" ")
          .toLowerCase()
          .includes(q);
      const matchesCategory =
        !selectedCategory || String(h.category ?? "").toLowerCase() === selectedCategory;
      const matchesCity =
        !selectedCity || String(h.city ?? "").trim().toLowerCase() === selectedCity;
      const matches24 = !requires24 || h.open24;
      return matchesQuery && matchesCategory && matchesCity && matches24;
    });
  }

  function renderCards(list) {
    const container = $("mlDirectoryList");
    if (!container) return;

    if (!list.length) {
      container.innerHTML =
        '<div class="no-facilities-message"><strong>No matching hospitals found.</strong></div>';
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
    $("mlDetailCity").textContent = h?.city || "—";
    $("mlDetailAddress").textContent = h?.address || "—";
    $("mlDetailPhone").textContent = h?.phone || "—";
    $("mlDetailHours").textContent = h?.hours || "—";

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

    const profileLink = $("mlProfileLink");
    if (profileLink) {
      const profileId = h ? profileIdFor(h.id) : null;
      if (profileId) {
        profileLink.href = `/hospitalprofile/${encodeURIComponent(profileId)}`;
        profileLink.classList.remove("is-hidden");
      } else {
        profileLink.href = "/hospitalprofile";
        profileLink.classList.add("is-hidden");
      }
    }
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

    const searchVal = search?.value || "";
    const hasFilter = Boolean(
      searchVal || category?.value || city?.value || open24?.checked
    );

    $("mlClearSearchBtn").classList.toggle("is-hidden", !searchVal);
    $("mlResetFiltersBtn").classList.toggle("is-hidden", !hasFilter);
    $("mlResultCount").textContent = `${list.length} ${list.length === 1 ? "facility" : "facilities"}`;

    renderCards(list);
    const hasResults = list.length > 0;
    document.querySelector(".detail-card")?.classList.toggle("is-hidden", !hasResults);
    document.querySelector(".map-layout")?.classList.toggle("no-detail", !hasResults);
    renderDetails(list.find((h) => h.id === selectedId));
  }

  search?.addEventListener("input", render);
  search?.addEventListener("search", render);
  [category, city, open24].forEach((el) => el?.addEventListener("change", render));

  $("mlClearSearchBtn")?.addEventListener("click", () => {
    if (search) {
      search.value = "";
      search.focus();
    }
    render();
  });

  $("mlResetFiltersBtn")?.addEventListener("click", () => {
    if (search) search.value = "";
    if (category) category.value = "";
    if (city) city.value = "";
    if (open24) open24.checked = false;
    render();
  });

  $("mlSearchForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    render();
  });

  $("mlCallBtn")?.addEventListener("click", () => {
    const h = getFiltered().find((x) => x.id === selectedId);
    if (h) {
      showToast("Calling Hospital", `${h.name}: ${h.phone}`);
    }
  });

  $("mlToastClose")?.addEventListener("click", hideToast);

  applyQueryParams();
  render();
})();
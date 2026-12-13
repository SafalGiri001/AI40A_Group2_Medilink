(function () {
  const HOSPITALS = [
    {
      id: "norvic",
      name: "Norvic International Hospital",
      category: "specialty",
      categoryLabel: "Specialty Hospital",
      city: "Kathmandu",
      address: "Maternity Hospital Road, Thapathali, Kathmandu",
      phone: "+977-1-5970032",
      specialty: "Cardiology, Emergency & Multi-Specialty",
      services: "24/7 Emergency Care, Cardiology, ICU, Diagnostic Imaging, Laboratory & Outpatient Clinics.",
      hours: "Open 24 Hours",
      open24: true,
      lat: 27.6904,
      lng: 85.3196
    },
    {
      id: "national-trauma",
      name: "National Trauma Center",
      category: "trauma",
      categoryLabel: "Trauma Center",
      city: "Kathmandu",
      address: "Mahankal, Kathmandu",
      phone: "+977-1-4239161",
      specialty: "Acute Trauma & Emergency Surgery",
      services: "24/7 Trauma Care, Emergency Surgery, Orthopedics, ICU & Acute Resuscitation.",
      hours: "Open 24 Hours",
      open24: true,
      lat: 27.7056,
      lng: 85.3156
    },
    {
      id: "tuth",
      name: "Tribhuvan University Teaching Hospital (TUTH)",
      category: "general",
      categoryLabel: "General Hospital",
      city: "Kathmandu",
      address: "Maharajgunj, Kathmandu",
      phone: "+977-1-4412505",
      specialty: "General Medicine, Surgery & Emergency",
      services: "24/7 Emergency, General Medicine, Surgery, Extended Hospital Service & Specialist OPD.",
      hours: "Open 24 Hours",
      open24: true,
      lat: 27.7440,
      lng: 85.3300
    },
    {
      id: "grande",
      name: "Grande International Hospital",
      category: "specialty",
      categoryLabel: "Specialty Hospital",
      city: "Kathmandu",
      address: "Dhapasi, Kathmandu",
      phone: "+977-1-5159266",
      specialty: "Orthopedics, Cardiology & Critical Care",
      services: "24/7 Emergency & Trauma Team, Cardiology, Orthopedics, ICU & Ambulance Services.",
      hours: "Open 24 Hours",
      open24: true,
      lat: 27.7524,
      lng: 85.3259
    },
    {
      id: "patan-hospital",
      name: "Patan Hospital (PAHS)",
      category: "general",
      categoryLabel: "General Hospital",
      city: "Lalitpur",
      address: "Lagankhel, Lalitpur",
      phone: "+977-1-5445112",
      specialty: "General Medicine, Emergency & Teaching Care",
      services: "24/7 Emergency Care, ICU, Ambulance Service, General Medicine & Outpatient Clinics.",
      hours: "Open 24 Hours",
      open24: true,
      lat: 27.6681,
      lng: 85.3206
    },
    {
      id: "bnb-hospital",
      name: "B&B Hospital",
      category: "trauma",
      categoryLabel: "Trauma Center",
      city: "Lalitpur",
      address: "Gwarko, Lalitpur",
      phone: "+977-1-5970999",
      specialty: "Orthopedic Trauma & Multi-Specialty Care",
      services: "24/7 Emergency & Trauma Care, Orthopedics, Surgery, ICU & Diagnostic Services.",
      hours: "Open 24 Hours",
      open24: true,
      lat: 27.6650,
      lng: 85.3340
    },
    {
      id: "mediciti",
      name: "Nepal Mediciti Hospital",
      category: "specialty",
      categoryLabel: "Specialty Hospital",
      city: "Lalitpur",
      address: "Bhaisepati, Lalitpur",
      phone: "+977-1-4217766",
      specialty: "Neurology, Oncology & Critical Care",
      services: "24/7 Emergency & ICU, Specialist OPD, Diagnostics & Ambulance Support.",
      hours: "Open 24 Hours",
      open24: true,
      lat: 27.6606,
      lng: 85.3025
    },
    {
      id: "manipal-pokhara",
      name: "Manipal Teaching Hospital",
      category: "general",
      categoryLabel: "General Hospital",
      city: "Pokhara",
      address: "Phulbari / Pokhara-16, Kaski, Pokhara",
      phone: "+977-61-443387",
      specialty: "Tertiary Care, Emergency & Teaching Hospital",
      services: "24/7 Emergency Care, ICU, Ambulance, Outpatient Clinics & Diagnostic Labs.",
      hours: "Open 24 Hours",
      open24: true,
      lat: 28.2380,
      lng: 83.9956
    }
  ];

  const $ = (id) => document.getElementById(id);

  let selectedId = HOSPITALS[0].id;
  let toastTimer = null;

  const search = $("mlSearchInput");
  const category = $("mlCategorySelect");
  const city = $("mlCitySelect");
  const open24 = $("mlOpen24Checkbox");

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

  render();
})();
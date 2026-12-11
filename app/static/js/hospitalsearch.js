(function () {
  // id, name, category, city, address, phone, specialty, services, lat, lng
  const FALLBACK = [
    ["norvic", "Norvic International Hospital", "general", "Kathmandu", "Thapathali, Kathmandu 44600", "+977-1-5970032", "Multi-specialty, Emergency & Cardiology", "24/7 Cardiac Catheterization Lab, Intensive Care Unit (ICU), Emergency Trauma Wing, Diagnostic Imaging & Outpatient Clinics.", 27.6904, 85.3196],
    ["tuth", "Tribhuvan University Teaching Hospital", "trauma", "Kathmandu", "Maharajgunj, Kathmandu 44600", "+977-1-4412303", "Emergency & Trauma, General Medicine", "24/7 Emergency & Trauma Ward, General Surgery, Internal Medicine, Nephrology, Dialysis Unit & Referral Outpatient Services."],
    ["grande", "Grande International Hospital", "specialty", "Kathmandu", "Dhapasi, Tokha, Kathmandu 44600", "+977-1-5159266", "Cardiology & Orthopedics", "24/7 Emergency Care, Joint Replacement & Sports Orthopedics, Interventional Cardiology, Neurology & Air Ambulance Helipad."],
    ["mediciti", "Nepal Mediciti Hospital", "specialty", "Lalitpur", "Bhaisepati, Lalitpur 44700", "+977-1-4217766", "Neurology & Oncology", "Comprehensive Cancer Care, Neurosurgery, Stroke Unit, 24/7 Emergency Department, Advanced Radiology & Rehabilitation."],
    ["patan", "Patan Hospital", "general", "Lalitpur", "Lagankhel, Lalitpur 44700", "+977-1-5522295", "General Medicine, Pediatrics & Maternity", "24/7 Emergency Services, Maternity & Neonatal Intensive Care (NICU), Pediatrics, Internal Medicine & Community Health Clinics.", 27.6681, 85.3206],
    ["bhaktapur", "Bhaktapur Hospital", "trauma", "Bhaktapur", "Doodhpati, Bhaktapur 44800", "+977-1-6610798", "General Medicine & Emergency", "24/7 District Emergency Service, General Medicine, Orthopedics, Obstetrics & Gynecology, Laboratory & Pharmacy."]
  ].map(([id, name, category, city, address, phone, specialty, services_summary, lat, lng]) =>
    ({ id, name, category, city, address, phone, specialty, services_summary, lat, lng }));

  const LABELS = { trauma: "Trauma Center", specialty: "Specialty Hospital", general: "General Hospital" };
  const $ = (id) => document.getElementById(id);

  function normalize(item) {
    const raw = String(item.category || item.categoryLabel || "").toLowerCase();
    const category = raw.includes("trauma") ? "trauma" : raw.includes("specialty") ? "specialty" : "general";
    const emergency = Boolean(item.emergency_available ?? item.emergency_24_7 ?? 1);
    return {
      id: String(item.id),
      name: item.name || "",
      category,
      categoryLabel: item.categoryLabel || LABELS[category],
      specialty: item.specialty || "General Medicine",
      services_summary: item.services_summary || item.servicesSummary || "",
      city: item.city || "",
      address: item.address || "",
      phone: item.phone || "",
      hours_text: item.hours_text || item.hoursText || (emergency ? "Open 24 Hours" : "Scheduled Hours"),
      emergency,
      lat: item.lat ?? item.latitude,
      lng: item.lng ?? item.longitude
    };
  }

  function loadData() {
    try {
      const parsed = JSON.parse($("initialHospitalsData")?.textContent || "[]");
      if (Array.isArray(parsed) && parsed.length) return parsed.map(normalize);
    } catch (_err) { /* use fallback */ }
    return FALLBACK.map(normalize);
  }

  let hospitals = loadData();
  let selectedId = hospitals[0]?.id;
  let toastTimer, searchTimer;

  const search = $("mlSearchInput");
  const category = $("mlCategorySelect");
  const city = $("mlCitySelect");
  const open24 = $("mlOpen24Checkbox");

  const escapeHtml = (v) => String(v ?? "").replace(/[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const badge = (key) => (key === "trauma" ? "badge-trauma" : "badge-hospital");

  function getFiltered() {
    const q = search.value.trim().toLowerCase();
    return hospitals.filter((h) =>
      (!q || [h.name, h.address, h.city, h.specialty, h.services_summary].join(" ").toLowerCase().includes(q)) &&
      (!category.value || h.category === category.value) &&
      (!city.value || h.city === city.value) &&
      (!open24.checked || h.emergency || /24\s*(\/|hr|hour)/i.test(h.hours_text)));
  }

  function renderCards(container, list) {
    container.innerHTML = list.length ? list.map((h) => `
      <button type="button" class="facility-item ${h.id === selectedId ? "selected" : ""}" data-id="${escapeHtml(h.id)}">
        <div class="facility-item-top">
          <span class="${badge(h.category)}">${escapeHtml(h.categoryLabel)}</span>
          <span class="facility-hours">${escapeHtml(h.hours_text)}</span>
        </div>
        <div class="facility-name">${escapeHtml(h.name)}</div>
        <div class="facility-address">${escapeHtml(h.address)}</div>
      </button>`).join("")
      : `<div class="no-facilities-message"><strong>No matching hospitals found.</strong><span>Try another keyword or filter.</span></div>`;

    container.querySelectorAll("[data-id]").forEach((el) =>
      el.addEventListener("click", () => { selectedId = el.dataset.id; render(); }));
  }

  function renderDetails(h) {
    $("mlDetailBadge").className = badge(h?.category);
    $("mlDetailBadge").textContent = h?.categoryLabel || "General";
    $("mlDetailName").textContent = h?.name || "No hospital selected";
    $("mlDetailSpec").textContent = h?.specialty || "Adjust your search or filters.";
    $("mlDetailAddress").textContent = h?.address || "—";
    $("mlDetailPhone").textContent = h?.phone || "—";
    $("mlDetailHours").textContent = h?.hours_text || "—";
    $("mlDetailServices").textContent = h?.services_summary || "—";
    $("mlDirectionsLink").href = h?.lat && h?.lng ? `/map?lat=${h.lat}&lng=${h.lng}` : "/map";
  }

  function render() {
    const list = getFiltered();
    if (!list.some((h) => h.id === selectedId) && list[0]) selectedId = list[0].id;

    $("mlClearSearchBtn").classList.toggle("is-hidden", !search.value);
    $("mlResetFiltersBtn").classList.toggle("is-hidden",
      !(search.value || category.value || city.value || open24.checked));
    $("mlResultCount").textContent = `${list.length} ${list.length === 1 ? "hospital" : "hospitals"}`;
    $("mlAvailableCount").textContent = `${list.length} available`;

    renderCards($("mlDirectoryList"), list);
    renderCards($("mlAvailableGrid"), list);
    renderDetails(list.find((h) => h.id === selectedId));
  }

  async function syncApi() {
    const params = new URLSearchParams({
      q: search.value.trim(), category: category.value,
      city: city.value, open24: open24.checked ? "1" : "0"
    });
    try {
      const res = await fetch(`/api/hospitals/search?${params}`);
      if (!res.ok) return;
      const data = await res.json();
      if (Array.isArray(data.hospitals) && data.hospitals.length) {
        hospitals = data.hospitals.map(normalize);
        render();
      }
    } catch (_err) { /* keep local data */ }
  }

  function onChange() {
    render();
    clearTimeout(searchTimer);
    searchTimer = setTimeout(syncApi, 200);
  }

  const hideToast = () => $("mlToast").classList.remove("is-visible");

  search.addEventListener("input", onChange);
  [category, city, open24].forEach((el) => el.addEventListener("change", onChange));
  $("mlClearSearchBtn").addEventListener("click", () => { search.value = ""; search.focus(); onChange(); });
  $("mlResetFiltersBtn").addEventListener("click", () => {
    search.value = category.value = city.value = "";
    open24.checked = false;
    onChange();
  });
  $("mlSearchForm").addEventListener("submit", (e) => { e.preventDefault(); onChange(); });
  $("mlToastClose").addEventListener("click", hideToast);
  $("mlBookVisitBtn").addEventListener("click", () => {
    const h = getFiltered().find((x) => x.id === selectedId);
    $("mlToastTitle").textContent = h ? "Visit Request Ready" : "Select a Hospital";
    $("mlToastDesc").textContent = h ? `Selected ${h.name} (${h.phone}).` : "Choose a hospital first.";
    $("mlToast").classList.add("is-visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(hideToast, 4000);
  });

  render();
  syncApi();
})();
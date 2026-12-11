(function () {
    const FALLBACK_HOSPITALS = [
        {
            id: "norvic",
            name: "Norvic International Hospital",
            category: "general",
            categoryLabel: "General Hospital",
            specialty: "Multi-specialty, Emergency & Cardiology",
            services_summary: "24/7 Cardiac Catheterization Lab, Intensive Care Unit (ICU), Emergency Trauma Wing, Diagnostic Imaging & Outpatient Clinics.",
            city: "Kathmandu",
            address: "Thapathali, Kathmandu 44600",
            phone: "+977-1-5970032",
            hours_text: "Open 24 Hours",
            emergency_available: 1
        },
        {
            id: "tuth",
            name: "Tribhuvan University Teaching Hospital",
            category: "trauma",
            categoryLabel: "Trauma Center",
            specialty: "Emergency & Trauma, General Medicine",
            services_summary: "24/7 Emergency & Trauma Ward, General Surgery, Internal Medicine, Nephrology, Dialysis Unit & Referral Outpatient Services.",
            city: "Kathmandu",
            address: "Maharajgunj, Kathmandu 44600",
            phone: "+977-1-4412303",
            hours_text: "Open 24 Hours",
            emergency_available: 1
        },
        {
            id: "grande",
            name: "Grande International Hospital",
            category: "specialty",
            categoryLabel: "Specialty Hospital",
            specialty: "Cardiology & Orthopedics",
            services_summary: "24/7 Emergency Care, Joint Replacement & Sports Orthopedics, Interventional Cardiology, Neurology & Air Ambulance Helipad.",
            city: "Kathmandu",
            address: "Dhapasi, Tokha, Kathmandu 44600",
            phone: "+977-1-5159266",
            hours_text: "Open 24 Hours",
            emergency_available: 1
        },
        {
            id: "mediciti",
            name: "Nepal Mediciti Hospital",
            category: "specialty",
            categoryLabel: "Specialty Hospital",
            specialty: "Neurology & Oncology",
            services_summary: "Comprehensive Cancer Care, Neurosurgery, Stroke Unit, 24/7 Emergency Department, Advanced Radiology & Rehabilitation.",
            city: "Lalitpur",
            address: "Bhaisepati, Lalitpur 44700",
            phone: "+977-1-4217766",
            hours_text: "Open 24 Hours",
            emergency_available: 1
        },
        {
            id: "patan",
            name: "Patan Hospital",
            category: "general",
            categoryLabel: "General Hospital",
            specialty: "General Medicine, Pediatrics & Maternity",
            services_summary: "24/7 Emergency Services, Maternity & Neonatal Intensive Care (NICU), Pediatrics, Internal Medicine & Community Health Clinics.",
            city: "Lalitpur",
            address: "Lagankhel, Lalitpur 44700",
            phone: "+977-1-5522295",
            hours_text: "Open 24 Hours",
            emergency_available: 1
        },
        {
            id: "bhaktapur",
            name: "Bhaktapur Hospital",
            category: "trauma",
            categoryLabel: "Trauma Center",
            specialty: "General Medicine & Emergency",
            services_summary: "24/7 District Emergency Service, General Medicine, Orthopedics, Obstetrics & Gynecology, Laboratory & Pharmacy.",
            city: "Bhaktapur",
            address: "Doodhpati, Bhaktapur 44800",
            phone: "+977-1-6610798",
            hours_text: "Open 24 Hours",
            emergency_available: 1
        }
    ];

    function normalizeCategory(rawCategory, rawLabel) {
        const val = String(rawCategory || rawLabel || "general").trim().toLowerCase();
        if (val.includes("trauma")) {
            return { key: "trauma", label: rawLabel || "Trauma Center" };
        }
        if (val.includes("specialty")) {
            return { key: "specialty", label: rawLabel || "Specialty Hospital" };
        }
        return { key: "general", label: rawLabel || "General Hospital" };
    }

    function normalizeHospital(item) {
        const emergency = Boolean(item.emergency_available ?? item.emergency_24_7 ?? 1);
        const cat = normalizeCategory(item.category, item.categoryLabel);
        return {
            id: String(item.id),
            name: item.name || "",
            category: cat.key,
            categoryLabel: cat.label,
            specialty: item.specialty || "General Medicine",
            services_summary: item.services_summary || item.servicesSummary || "",
            city: item.city || "",
            address: item.address || "",
            phone: item.phone || "",
            hours_text: item.hours_text || item.hoursText || (emergency ? "Open 24 Hours" : "Scheduled Hours"),
            emergency_available: emergency ? 1 : 0
        };
    }

    function loadInitialData() {
        const dataEl = document.getElementById("initialHospitalsData");
        if (dataEl && dataEl.textContent) {
            try {
                const parsed = JSON.parse(dataEl.textContent);
                if (Array.isArray(parsed) && parsed.length > 0) {
                    return parsed.map(normalizeHospital);
                }
            } catch (_err) {
                // Fall back to static directory entries
            }
        }
        return FALLBACK_HOSPITALS.map(normalizeHospital);
    }

    let hospitals = loadInitialData();
    let selectedId = hospitals[0] ? hospitals[0].id : null;
    let toastTimer = null;
    let debounceTimer = null;

    const searchForm = document.getElementById("mlSearchForm");
    const searchInput = document.getElementById("mlSearchInput");
    const clearSearchBtn = document.getElementById("mlClearSearchBtn");
    const categorySelect = document.getElementById("mlCategorySelect");
    const citySelect = document.getElementById("mlCitySelect");
    const open24Checkbox = document.getElementById("mlOpen24Checkbox");
    const resetFiltersBtn = document.getElementById("mlResetFiltersBtn");

    const directoryList = document.getElementById("mlDirectoryList");
    const resultCount = document.getElementById("mlResultCount");
    const availableGrid = document.getElementById("mlAvailableGrid");
    const availableCount = document.getElementById("mlAvailableCount");

    const detailBadge = document.getElementById("mlDetailBadge");
    const detailName = document.getElementById("mlDetailName");
    const detailSpec = document.getElementById("mlDetailSpec");
    const detailAddress = document.getElementById("mlDetailAddress");
    const detailHours = document.getElementById("mlDetailHours");
    const detailPhone = document.getElementById("mlDetailPhone");
    const detailServices = document.getElementById("mlDetailServices");
    const bookVisitBtn = document.getElementById("mlBookVisitBtn");
    const directionsLink = document.getElementById("mlDirectionsLink");

    const toastEl = document.getElementById("mlToast");
    const toastTitle = document.getElementById("mlToastTitle");
    const toastDesc = document.getElementById("mlToastDesc");
    const toastCloseBtn = document.getElementById("mlToastClose");

    function escapeHtml(value) {
        const div = document.createElement("div");
        div.textContent = value ?? "";
        return div.innerHTML;
    }

    function getBadgeClass(categoryKey) {
        if (categoryKey === "trauma") return "ml-badge ml-badge--trauma";
        if (categoryKey === "specialty") return "ml-badge ml-badge--specialty";
        return "ml-badge";
    }

    function is24HourFacility(h) {
        return Boolean(h.emergency_available) || /24\s*(\/|hr|hour)/i.test(h.hours_text || "");
    }

    function getFilteredHospitals() {
        const q = searchInput ? searchInput.value.trim().toLowerCase() : "";
        const category = categorySelect ? categorySelect.value.trim().toLowerCase() : "";
        const city = citySelect ? citySelect.value.trim().toLowerCase() : "";
        const open24Only = Boolean(open24Checkbox && open24Checkbox.checked);

        return hospitals.filter((h) => {
            const matchesQuery =
                !q ||
                h.name.toLowerCase().includes(q) ||
                h.address.toLowerCase().includes(q) ||
                h.city.toLowerCase().includes(q) ||
                h.specialty.toLowerCase().includes(q) ||
                h.services_summary.toLowerCase().includes(q);

            const matchesCategory = !category || h.category === category;
            const matchesCity = !city || h.city.toLowerCase() === city;
            const matchesOpen24 = !open24Only || is24HourFacility(h);

            return matchesQuery && matchesCategory && matchesCity && matchesOpen24;
        });
    }

    function showToast(title, description) {
        if (!toastEl || !toastTitle || !toastDesc) return;
        toastTitle.textContent = title;
        toastDesc.textContent = description;
        toastEl.classList.add("is-visible");
        clearTimeout(toastTimer);
        toastTimer = setTimeout(hideToast, 4000);
    }

    function hideToast() {
        if (!toastEl) return;
        toastEl.classList.remove("is-visible");
    }

    function selectHospital(id) {
        selectedId = String(id);
        renderAll();
    }

    function renderDirectory(filtered) {
        if (clearSearchBtn && searchInput) {
            clearSearchBtn.classList.toggle("is-hidden", searchInput.value.trim().length === 0);
        }

        const hasActiveFilters = Boolean(
            (searchInput && searchInput.value.trim()) ||
            (categorySelect && categorySelect.value) ||
            (citySelect && citySelect.value) ||
            (open24Checkbox && open24Checkbox.checked)
        );
        if (resetFiltersBtn) {
            resetFiltersBtn.classList.toggle("is-hidden", !hasActiveFilters);
        }

        if (resultCount) {
            resultCount.textContent = `${filtered.length} ${filtered.length === 1 ? "hospital" : "hospitals"}`;
        }

        if (!directoryList) return;

        if (filtered.length === 0) {
            directoryList.innerHTML = `
                <div class="ml-dir-item">
                    <p class="ml-item-title">No matching hospitals found</p>
                    <p class="ml-item-sub">Try another keyword, facility type, city, or 24/7 filter.</p>
                </div>
            `;
            return;
        }

        directoryList.innerHTML = filtered.map((h) => {
            const isSelected = String(h.id) === String(selectedId);
            return `
                <div
                    class="ml-dir-item ${isSelected ? "is-selected" : ""}"
                    role="option"
                    aria-selected="${isSelected ? "true" : "false"}"
                    tabindex="0"
                    data-hospital-id="${escapeHtml(h.id)}"
                >
                    <div class="ml-dir-top">
                        <div>
                            <div class="ml-badge-row">
                                <span class="${getBadgeClass(h.category)}">${escapeHtml(h.categoryLabel)}</span>
                                <span class="ml-hours-text">${escapeHtml(h.hours_text)}</span>
                            </div>
                            <h3 class="ml-item-title">${escapeHtml(h.name)}</h3>
                            <p class="ml-item-sub">${escapeHtml(h.specialty)}</p>
                        </div>
                        <span class="ml-city-pill">${escapeHtml(h.city)}</span>
                    </div>
                    <div class="ml-dir-foot">
                        <span class="ml-meta-inline"><i data-lucide="map-pin"></i>${escapeHtml(h.address)}</span>
                        <span class="ml-meta-inline"><i data-lucide="phone"></i>${escapeHtml(h.phone)}</span>
                    </div>
                </div>
            `;
        }).join("");

        directoryList.querySelectorAll("[data-hospital-id]").forEach((el) => {
            el.addEventListener("click", () => selectHospital(el.getAttribute("data-hospital-id")));
            el.addEventListener("keydown", (evt) => {
                if (evt.key === "Enter" || evt.key === " ") {
                    evt.preventDefault();
                    selectHospital(el.getAttribute("data-hospital-id"));
                }
            });
        });
    }

    function renderDetailPanel(filtered) {
        const hospital =
            filtered.find((h) => String(h.id) === String(selectedId)) ||
            hospitals.find((h) => String(h.id) === String(selectedId)) ||
            filtered[0] ||
            null;

        if (!hospital) {
            if (detailBadge) {
                detailBadge.className = "ml-badge";
                detailBadge.textContent = "General";
            }
            if (detailName) detailName.textContent = "No hospital selected";
            if (detailSpec) detailSpec.textContent = "Adjust your search or filters to view a hospital.";
            if (detailAddress) detailAddress.textContent = "—";
            if (detailHours) detailHours.textContent = "—";
            if (detailPhone) detailPhone.textContent = "—";
            if (detailServices) detailServices.textContent = "No hospital selected.";
            if (directionsLink) directionsLink.setAttribute("href","#hospitals");
            return;
        }

        if (detailBadge) {
            detailBadge.className = getBadgeClass(hospital.category);
            detailBadge.textContent = hospital.categoryLabel;
        }
        if (detailName) detailName.textContent = hospital.name;
        if (detailSpec) detailSpec.textContent = hospital.specialty;
        if (detailAddress) detailAddress.textContent = hospital.address || "—";
        if (detailHours) detailHours.textContent = hospital.hours_text || "—";
        if (detailPhone) detailPhone.textContent = hospital.phone || "—";
        if (detailServices) {
            detailServices.textContent = hospital.services_summary || "General hospital services available.";
        }
        if (directionsLink) {
            directionsLink.setAttribute("href", `/map?hospital_id=${encodeURIComponent(hospital.id)}`);
        }
    }

    function renderAvailableGrid(filtered) {
        if (availableCount) {
            availableCount.textContent = `${filtered.length} available`;
        }

        if (!availableGrid) return;

        if (filtered.length === 0) {
            availableGrid.innerHTML = `<p class="ml-item-sub">No hospitals match the selected filters.</p>`;
            return;
        }

        availableGrid.innerHTML = filtered.map((h) => {
            const isSelected = String(h.id) === String(selectedId);
            return `
                <article class="ml-avail-card ${isSelected ? "is-selected" : ""}" data-avail-id="${escapeHtml(h.id)}">
                    <div class="ml-badge-row">
                        <span class="${getBadgeClass(h.category)}">${escapeHtml(h.categoryLabel)}</span>
                        <span class="ml-hours-text">${escapeHtml(h.hours_text)}</span>
                    </div>
                    <h3 class="ml-item-title">${escapeHtml(h.name)}</h3>
                    <p class="ml-item-sub">${escapeHtml(h.address)}</p>
                    <div class="ml-avail-foot">
                        <span>${escapeHtml(h.phone)}</span>
                        <span class="ml-select-link">Select Facility →</span>
                    </div>
                </article>
            `;
        }).join("");

        availableGrid.querySelectorAll("[data-avail-id]").forEach((card) => {
            card.addEventListener("click", () => selectHospital(card.getAttribute("data-avail-id")));
        });
    }

    function renderAll() {
        const filtered = getFilteredHospitals();
        if (filtered.length > 0 && !filtered.some((h) => String(h.id) === String(selectedId))) {
            selectedId = filtered[0].id;
        }
        renderDirectory(filtered);
        renderDetailPanel(filtered);
        renderAvailableGrid(filtered);
        if (window.lucide && typeof window.lucide.createIcons === "function") {
            window.lucide.createIcons();
        }
    }

    async function syncApiResults() {
        const params = new URLSearchParams({
            q: searchInput ? searchInput.value.trim() : "",
            category: categorySelect ? categorySelect.value : "",
            city: citySelect ? citySelect.value : "",
            open24: open24Checkbox && open24Checkbox.checked ? "1" : "0"
        });

        try {
            const res = await fetch(`/api/hospitals/search?${params.toString()}`);
            if (!res.ok) return;
            const data = await res.json();
            if (Array.isArray(data.hospitals) && data.hospitals.length > 0) {
                hospitals = data.hospitals.map(normalizeHospital);
                renderAll();
            }
        } catch (_err) {
            // Keep local/initial directory working when API is unavailable
        }
    }

    function onControlsChange() {
        renderAll();
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(syncApiResults, 200);
    }

    function resetFilters() {
        if (searchInput) searchInput.value = "";
        if (categorySelect) categorySelect.value = "";
        if (citySelect) citySelect.value = "";
        if (open24Checkbox) open24Checkbox.checked = false;
        renderAll();
        syncApiResults();
    }

    if (searchInput) searchInput.addEventListener("input", onControlsChange);
    if (clearSearchBtn) {
        clearSearchBtn.addEventListener("click", () => {
            if (!searchInput) return;
            searchInput.value = "";
            searchInput.focus();
            onControlsChange();
        });
    }
    if (categorySelect) categorySelect.addEventListener("change", onControlsChange);
    if (citySelect) citySelect.addEventListener("change", onControlsChange);
    if (open24Checkbox) open24Checkbox.addEventListener("change", onControlsChange);
    if (resetFiltersBtn) resetFiltersBtn.addEventListener("click", resetFilters);
    if (toastCloseBtn) toastCloseBtn.addEventListener("click", hideToast);

    if (bookVisitBtn) {
        bookVisitBtn.addEventListener("click", () => {
            const active = hospitals.find((h) => String(h.id) === String(selectedId));
            if (!active) {
                showToast("Select a Hospital", "Choose a hospital first to start a visit request.");
                return;
            }
            showToast("Visit Request Ready", `Selected ${active.name} (${active.phone}).`);
        });
    }

    if (searchForm) {
        searchForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            await syncApiResults();
            const filtered = getFilteredHospitals();
            if (filtered.length > 0) {
                selectHospital(filtered[0].id);
            } else {
                renderAll();
            }
        });
    }

    document.addEventListener("DOMContentLoaded", () => {
        renderAll();
        syncApiResults();
    });
})();
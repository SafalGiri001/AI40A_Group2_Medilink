(function () {
  "use strict";

  const container = document.getElementById("sectionsContainer");
  if (!container) return;

  const searchInput = document.getElementById("searchInput");
  const clearButton = document.getElementById("clearSearchBtn");
  const resetButton = document.getElementById("resetFiltersBtn");
  const meta = document.getElementById("emergencyMeta");
  const liveSummary = document.getElementById("emergencyLiveSummary");
  const liveTime = document.getElementById("emergencyLiveTime");
  const livePulse = document.getElementById("emergencyLivePulse");
  const escapeHtml = window.MediLink.escapeHtml;
  const mapBase = container.dataset.mapBase || "/map";

  const HOTLINE_ICONS = {
    "ambulance services": "phone-call",
    "emergency & trauma care": "heart-pulse",
    "blood & poison control": "droplet",
  };
  const CITY_ORDER = ["Kathmandu", "Lalitpur", "Bhaktapur"];

  let emergencyGroups = [];
  let selectedTraumaCity = "";

  function normalize(value) {
    return String(value ?? "").trim().toLowerCase();
  }

  function pluralize(count, singular, plural) {
    return `${count} ${count === 1 ? singular : plural}`;
  }

  function getKind(group) {
    return group.kind === "trauma" ? "trauma" : "hotline";
  }

  function telHref(phone) {
    return `tel:${String(phone ?? "").replace(/[^+\d]/g, "")}`;
  }

  function isTraumaOpen(item) {
    return item.openNow === true || item.emergency247 === true;
  }

  function nepalTimeLabel() {
    try {
      return new Date().toLocaleTimeString("en-US", {
        timeZone: "Asia/Kathmandu",
        hour: "numeric",
        minute: "2-digit",
      });
    } catch (error) {
      return new Date().toLocaleTimeString();
    }
  }

  function traumaItems() {
    const items = [];
    emergencyGroups.forEach((group) => {
      if (getKind(group) !== "trauma") return;
      if (Array.isArray(group.items)) items.push(...group.items);
    });
    return items;
  }

  function hotlineCount() {
    return emergencyGroups.reduce(
      (total, group) =>
        total +
        (getKind(group) === "hotline" && Array.isArray(group.items)
          ? group.items.length
          : 0),
      0
    );
  }

  function updateLiveStatus() {
    if (!liveSummary) return;
    const centers = traumaItems();
    const openCount = centers.filter(isTraumaOpen).length;
    const hotlines = hotlineCount();

    if (!centers.length) {
      liveSummary.textContent = hotlines
        ? `${pluralize(hotlines, "hotline", "hotlines")} available · no trauma centers listed`
        : "No emergency services are available right now.";
    } else {
      liveSummary.textContent = `${openCount} of ${pluralize(
        centers.length,
        "trauma center",
        "trauma centers"
      )} open now · ${pluralize(hotlines, "hotline", "hotlines")} available`;
    }

    livePulse?.classList.toggle("is-closed", centers.length > 0 && openCount === 0);
    if (liveTime) liveTime.textContent = `Checked at ${nepalTimeLabel()} NPT`;
  }

  function directionsHref(item) {
    const params = new URLSearchParams();
    if (typeof item.lat === "number" && typeof item.lng === "number") {
      params.set("lat", item.lat);
      params.set("lng", item.lng);
    }
    if (item.title) params.set("q", item.title);
    const query = params.toString();
    return query ? `${mapBase}?${query}` : mapBase;
  }

  function locationText(item) {
    const address = String(item.address || "").trim();
    const city = String(item.city || "").trim();
    if (!address) return city;
    if (!city || normalize(address).includes(normalize(city))) return address;
    return `${address}, ${city}`;
  }

  function searchableText(item) {
    return [
      item.title,
      item.desc,
      item.phone,
      item.city,
      item.address,
      item.level,
      item.hours,
    ]
      .join(" ")
      .toLowerCase();
  }

  function hotlineMatches(item, query) {
    return !query || searchableText(item).includes(query);
  }

  function traumaMatches(item, query) {
    if (
      selectedTraumaCity &&
      normalize(item.city) !== normalize(selectedTraumaCity)
    ) {
      return false;
    }
    return !query || searchableText(item).includes(query);
  }

  function cityRank(city) {
    const index = CITY_ORDER.indexOf(city);
    return index === -1 ? CITY_ORDER.length : index;
  }

  function sortTrauma(items) {
    return [...items].sort(
      (a, b) =>
        cityRank(a.city) - cityRank(b.city) ||
        String(a.title).localeCompare(String(b.title))
    );
  }

  function renderHotlineCard(item, group) {
    const icon =
      HOTLINE_ICONS[normalize(group.category)] || "phone-call";
    const phone = String(item.phone || "").trim();
    const callAction = phone
      ? `<a href="${escapeHtml(telHref(phone))}" class="ec-call-btn">
           <i data-lucide="phone" aria-hidden="true"></i>
           <span>Call now</span>
         </a>`
      : "";

    return `
      <article class="ec-card ec-hotline-card">
        <div class="ec-card-head">
          <span class="ec-card-icon">
            <i data-lucide="${icon}" aria-hidden="true"></i>
          </span>
          <span class="ec-card-tag">Hotline</span>
        </div>
        <h3>${escapeHtml(item.title || "Emergency contact")}</h3>
        <p class="ec-card-desc">${escapeHtml(item.desc || "")}</p>
        <div class="ec-card-footer">
          <span class="ec-phone">${phone ? escapeHtml(phone) : "Number not listed"}</span>
          ${callAction}
        </div>
      </article>`;
  }

  function renderTraumaCard(item) {
    const phone = String(item.phone || "").trim();
    const callAction = phone
      ? `<a href="${escapeHtml(telHref(phone))}" class="ec-call-btn">
           <i data-lucide="phone" aria-hidden="true"></i>
           <span>Call</span>
         </a>`
      : "";
    const city = String(item.city || "").trim();
    const openNow = isTraumaOpen(item);

    return `
      <article class="ec-card ec-trauma-card">
        <div class="ec-card-head">
          <span class="ec-tag ec-tag-trauma">${escapeHtml(item.level || "Trauma Center")}</span>
          <div class="ec-card-tags">
            <span class="ec-live ${openNow ? "is-open" : "is-closed"}">
              <span class="live-dot ${openNow ? "is-open" : "is-closed"}" aria-hidden="true"></span>
              ${openNow ? "Open now" : "Closed now"}
            </span>
            ${city ? `<span class="ec-tag ec-tag-city">${escapeHtml(city)}</span>` : ""}
          </div>
        </div>
        <h3>${escapeHtml(item.title || "Trauma center")}</h3>
        <p class="ec-card-desc">${escapeHtml(item.desc || "")}</p>
        <p class="ec-trauma-address">
          <i data-lucide="map-pin" aria-hidden="true"></i>
          <span>${escapeHtml(locationText(item) || "Address not listed")}</span>
        </p>
        <div class="ec-card-footer">
          <span class="ec-phone">${phone ? escapeHtml(phone) : "Number not listed"}</span>
          <div class="ec-trauma-actions">
            ${callAction}
            <a href="${escapeHtml(directionsHref(item))}" class="ec-direction-btn">
              <i data-lucide="navigation" aria-hidden="true"></i>
              <span>Directions</span>
            </a>
          </div>
        </div>
      </article>`;
  }

  function renderHotlineSection(group, visible) {
    const icon = HOTLINE_ICONS[normalize(group.category)] || "phone-call";

    return `
      <section class="ec-section">
        <div class="ec-section-head">
          <div class="ec-section-title-group">
            <span class="ec-section-icon">
              <i data-lucide="${icon}" aria-hidden="true"></i>
            </span>
            <div>
              <h2>${escapeHtml(group.category || "Emergency hotlines")}</h2>
              <p class="section-subtitle">Direct emergency hotline numbers.</p>
            </div>
          </div>
          <span class="ec-count">${pluralize(visible.length, "number", "numbers")}</span>
        </div>
        <div class="ec-grid">
          ${visible.map((item) => renderHotlineCard(item, group)).join("")}
        </div>
      </section>`;
  }

  function renderTraumaSection(group, visible) {
    const items = Array.isArray(group.items) ? group.items : [];
    const cities = [];
    items.forEach((item) => {
      const city = String(item.city || "").trim();
      if (city && !cities.includes(city)) cities.push(city);
    });
    cities.sort(
      (a, b) => cityRank(a) - cityRank(b) || a.localeCompare(b)
    );

    const cityFilter = cities.length
      ? `
        <div class="ec-city-filter" role="group" aria-label="Filter trauma centers by city">
          <button
            type="button"
            class="ec-city-pill${selectedTraumaCity ? "" : " active"}"
            data-trauma-city=""
            aria-pressed="${selectedTraumaCity ? "false" : "true"}"
          >All cities <span>${items.length}</span></button>
          ${cities
            .map((city) => {
              const active = normalize(city) === normalize(selectedTraumaCity);
              const count = items.filter(
                (item) => normalize(item.city) === normalize(city)
              ).length;
              return `<button
                type="button"
                class="ec-city-pill${active ? " active" : ""}"
                data-trauma-city="${escapeHtml(city)}"
                aria-pressed="${active ? "true" : "false"}"
              >${escapeHtml(city)} <span>${count}</span></button>`;
            })
            .join("")}
        </div>`
      : "";

    const cards = visible.length
      ? `<div class="ec-grid">${sortTrauma(visible)
          .map(renderTraumaCard)
          .join("")}</div>`
      : `<p class="ec-no-match">No trauma centers match these filters. Try another city or clear the search.</p>`;

    return `
      <section class="ec-section ec-section-trauma" id="ec-trauma">
        <div class="ec-section-head">
          <div class="ec-section-title-group">
            <span class="ec-section-icon ec-section-icon-trauma">
              <i data-lucide="siren" aria-hidden="true"></i>
            </span>
            <div>
              <h2>${escapeHtml(group.category || "Trauma Centers & Emergency Hospitals")}</h2>
              <p class="section-subtitle">24/7 emergency departments and trauma-rated hospitals with direct phone numbers.</p>
            </div>
          </div>
          <span class="ec-count">${pluralize(visible.length, "center", "centers")}</span>
        </div>
        ${cityFilter}
        ${cards}
      </section>`;
  }

  function updateMeta(totalHotlines, totalTrauma, visibleTotal, isFiltered) {
    if (!meta) return;
    const total = totalHotlines + totalTrauma;
    if (!total) {
      meta.innerHTML = "";
      return;
    }

    const parts = [
      `<span class="ec-meta-chip">
         <i data-lucide="phone-call" aria-hidden="true"></i>
         ${pluralize(totalHotlines, "hotline", "hotlines")}
       </span>`,
      `<span class="ec-meta-chip ec-meta-chip-trauma">
         <i data-lucide="siren" aria-hidden="true"></i>
         ${pluralize(totalTrauma, "trauma center", "trauma centers")}
       </span>`,
    ];
    if (totalTrauma) {
      const openCount = traumaItems().filter(isTraumaOpen).length;
      parts.push(
        `<span class="ec-meta-chip ec-meta-chip-live">
           <span class="live-dot ${openCount ? "is-open" : "is-closed"}" aria-hidden="true"></span>
           ${openCount} of ${totalTrauma} open now
         </span>`
      );
    }
    if (isFiltered) {
      parts.push(
        `<span class="ec-meta-status">${visibleTotal} of ${total} numbers shown</span>`
      );
    }
    meta.innerHTML = parts.join("");
  }

  function render() {
    const query = normalize(searchInput?.value || "");
    const isFiltered = Boolean(query || selectedTraumaCity);
    const sections = [];
    let totalHotlines = 0;
    let totalTrauma = 0;
    let visibleHotlines = 0;
    let visibleTrauma = 0;

    emergencyGroups.forEach((group) => {
      const items = Array.isArray(group.items) ? group.items : [];
      if (getKind(group) === "trauma") {
        totalTrauma += items.length;
        if (!items.length) return;
        const visible = items.filter((item) => traumaMatches(item, query));
        visibleTrauma += visible.length;
        sections.push(renderTraumaSection(group, visible));
        return;
      }

      totalHotlines += items.length;
      const visible = items.filter((item) => hotlineMatches(item, query));
      visibleHotlines += visible.length;
      if (visible.length) sections.push(renderHotlineSection(group, visible));
    });

    const total = totalHotlines + totalTrauma;
    if (!sections.length) {
      container.innerHTML = total
        ? `<div class="ec-empty">
             <span class="ec-empty-icon">
               <i data-lucide="search" aria-hidden="true"></i>
             </span>
             <strong>No emergency numbers match your search.</strong>
             <span>Try a different keyword or reset the filters.</span>
           </div>`
        : `<p class="ec-no-match">No emergency contacts are available right now.</p>`;
    } else {
      container.innerHTML = sections.join("");
    }

    if (clearButton) clearButton.classList.toggle("is-hidden", !query);
    if (resetButton) resetButton.classList.toggle("is-hidden", !isFiltered);
    updateMeta(
      totalHotlines,
      totalTrauma,
      visibleHotlines + visibleTrauma,
      isFiltered
    );
    updateLiveStatus();

    if (window.MediLink) window.MediLink.initIcons();
  }

  function renderLoadingSkeleton() {
    const cards = Array.from({ length: 3 })
      .map(
        () => `
          <div class="ec-card ec-skeleton-card" aria-hidden="true">
            <div class="skeleton-line is-short"></div>
            <div class="skeleton-line"></div>
            <div class="skeleton-line is-medium"></div>
            <div class="skeleton-line is-short"></div>
          </div>`
      )
      .join("");
    container.innerHTML = `
      <div class="ec-skeleton" role="status" aria-live="polite">
        <span class="visually-hidden">Loading emergency contacts…</span>
        <div class="ec-grid">${cards}</div>
      </div>`;
  }

  async function loadContacts() {
    container.setAttribute("aria-busy", "true");
    renderLoadingSkeleton();
    if (meta) meta.innerHTML = "";

    try {
      const res = await fetch("/api/emergency-contacts");
      if (!res.ok) throw new Error(`Request failed: ${res.status}`);
      emergencyGroups = await res.json();
      container.setAttribute("aria-busy", "false");
      render();
    } catch (err) {
      container.setAttribute("aria-busy", "false");
      container.innerHTML =
        '<p class="contacts-error">Could not load emergency contacts. Please try again.</p>';
      if (liveSummary) {
        liveSummary.textContent = "Live emergency status is unavailable right now.";
      }
      livePulse?.classList.add("is-closed");
    }
  }

  searchInput?.addEventListener("input", render);

  clearButton?.addEventListener("click", () => {
    if (searchInput) {
      searchInput.value = "";
      searchInput.focus();
    }
    render();
  });

  resetButton?.addEventListener("click", () => {
    if (searchInput) searchInput.value = "";
    selectedTraumaCity = "";
    render();
  });

  container.addEventListener("click", (event) => {
    const button = event.target.closest("[data-trauma-city]");
    if (!button) return;
    selectedTraumaCity = button.dataset.traumaCity || "";
    render();
  });

  loadContacts();
})();

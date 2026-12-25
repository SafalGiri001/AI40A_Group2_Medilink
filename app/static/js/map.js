/*
 * MediLink interactive healthcare map.
 * User stories:
 *   US13 — Proximity filter (geolocation + radius)
 *   US14 — Facility map (markers, filters, facility list)
 *   US15 — Navigation (route drawing, ETA/distance)
 *   US16 — Pharmacy finder (pharmacy markers/filter)
 *   US17 — Trauma center finder (trauma markers/filter)
 */
(function () {
  "use strict";

  const { haversineKm, formatKm, formatEta, escapeHtml, getUserLocation } = window.MediLink;

  // ---------------------------------------------------------------------------
  // US14 — Facility map: data comes from /api/facilities (DB-backed).
  // US16 pharmacy entries use type "pharmacy"; US17 trauma entries use "trauma".
  // ---------------------------------------------------------------------------
  const FACILITY_TYPES = ["hospital", "trauma", "pharmacy"];
  const CITIES = ["Kathmandu", "Bhaktapur", "Lalitpur"];
  const TRAUMA_CAPABILITY_LABELS = {
    dedicated_trauma_center: "Dedicated Trauma Center",
    specialized_trauma_services: "Specialized Trauma Services",
    general_emergency_trauma: "General Emergency Trauma",
    orthopedic_trauma: "Orthopedic Trauma",
    burn_trauma: "Burn Trauma",
    unverified: "Unverified",
  };
  const VERIFICATION_LABELS = {
    verified: "Verified",
    partially_verified: "Partially Verified",
    unverified: "Unverified",
  };

  function capabilityLabel(value) {
    return TRAUMA_CAPABILITY_LABELS[value] || "Unverified";
  }

  function verificationLabel(value) {
    return VERIFICATION_LABELS[value] || "Unverified";
  }

  let facilities = [];
  let facilitiesLoadFailed = false;
  let activeCity = "";
  let searchQuery = "";
  let openNowEnabled = false;

  function setActiveFilter(type, updateUrl) {
    activeFilter = type;
    document.querySelectorAll(".filter-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.type === type);
    });

    if (updateUrl) {
      const url = new URL(window.location.href);
      if (type === "all") {
        url.searchParams.delete("type");
      } else {
        url.searchParams.set("type", type);
      }
      window.history.replaceState(null, "", url);
    }
  }

  function normalizeCity(value) {
    const clean = String(value || "").trim().toLowerCase();
    return CITIES.find((city) => city.toLowerCase() === clean) || "";
  }

  function setActiveCity(city, updateUrl) {
    activeCity = normalizeCity(city);
    const cityFilter = document.getElementById("cityFilter");
    if (cityFilter) cityFilter.value = activeCity;

    if (updateUrl) {
      const url = new URL(window.location.href);
      if (activeCity) {
        url.searchParams.set("city", activeCity);
      } else {
        url.searchParams.delete("city");
      }
      window.history.replaceState(null, "", url);
    }
  }

  function setSearchQuery(query, updateUrl) {
    searchQuery = String(query || "").trim();
    const searchInput = document.getElementById("facilitySearch");
    if (searchInput && searchInput.value !== searchQuery) {
      searchInput.value = searchQuery;
    }

    if (updateUrl) {
      const url = new URL(window.location.href);
      if (searchQuery) {
        url.searchParams.set("q", searchQuery);
      } else {
        url.searchParams.delete("q");
      }
      window.history.replaceState(null, "", url);
    }
  }

  function setOpenNow(enabled, updateUrl) {
    openNowEnabled = Boolean(enabled);
    const toggle = document.getElementById("openNowToggle");
    if (toggle) toggle.checked = openNowEnabled;

    if (updateUrl) {
      const url = new URL(window.location.href);
      if (openNowEnabled) {
        url.searchParams.set("openNow", "1");
      } else {
        url.searchParams.delete("openNow");
      }
      window.history.replaceState(null, "", url);
    }
  }

  function parseCoordinate(value) {
    if (value === null || value === undefined || value === "") return null;
    const coordinate = Number(value);
    return Number.isFinite(coordinate) ? coordinate : null;
  }

  async function loadFacilities() {
    const params = new URLSearchParams(window.location.search);
    const requestedType = params.get("type");
    const requestedCity = params.get("city");
    const requestedLatitude = parseCoordinate(params.get("lat"));
    const requestedLongitude = parseCoordinate(params.get("lng"));
    setActiveFilter(FACILITY_TYPES.includes(requestedType) ? requestedType : "all", false);
    setActiveCity(requestedCity, false);
    setSearchQuery(params.get("q") || "", false);
    setOpenNow(
      ["1", "true", "yes"].includes((params.get("openNow") || "").toLowerCase()),
      false
    );

    try {
      const response = await fetch("/api/facilities", {
        headers: { Accept: "application/json" },
      });
      if (!response.ok) {
        throw new Error(`Request failed (${response.status})`);
      }
      const payload = await response.json();
      facilities = Array.isArray(payload.facilities) ? payload.facilities : [];
    } catch (error) {
      facilities = [];
      facilitiesLoadFailed = true;
      console.error("Could not load facilities:", error);
    }

    renderMapAndList();

    const focusId = params.get("facility");
    let target = null;
    if (focusId) {
      focusFacility(focusId);
      target = facilities.find((f) => String(f.id) === String(focusId)) || null;
    } else {
      target = findRequestedFacility(
        requestedLatitude,
        requestedLongitude,
        params.get("q") || ""
      );
      if (target) focusFacility(target.id);
    }

    const shouldRoute = ["1", "true", "yes"].includes(
      (params.get("directions") || "").toLowerCase()
    );
    if (shouldRoute && target) {
      drawRouteToFacility(target);
    }
  }

  // ---------------------------------------------------------------------------
  // US17 — Trauma center finder: database-backed centers with distances.
  // ---------------------------------------------------------------------------
  const DEFAULT_CITY = { latitude: 27.688, longitude: 85.318 };
  let traumaOrigin = DEFAULT_CITY;
  let traumaSearched = false;

  function toFacility(center) {
    const capability = center.trauma_capability || "unverified";
    const verification = center.verification_status || "unverified";
    const hours =
      center.hours_badge ||
      (center.emergency_24_7 ? "24/7 Emergency" : "Not 24/7");
    const tags =
      Array.isArray(center.tags) && center.tags.length
        ? center.tags
        : capability === "dedicated_trauma_center"
        ? ["trauma"]
        : ["hospital", "trauma"];
    return {
      id: `trauma-${center.id}`,
      name: center.name,
      facilityType: center.facility_type || "hospital",
      type: "trauma",
      typeLabel: "Trauma Center",
      tags: tags,
      address: center.address,
      city: center.city || "",
      phone: center.phone,
      hours: hours,
      specialty:
        center.specialty ||
        center.trauma_level ||
        "Trauma & Emergency Care",
      lat: center.latitude,
      lng: center.longitude,
      traumaLevel: center.trauma_level || capabilityLabel(capability),
      traumaCapability: capability,
      traumaCapabilityLabel:
        center.trauma_capability_label || capabilityLabel(capability),
      emergency247: Boolean(center.emergency_24_7),
      emergencyAvailable: Boolean(center.emergency_available),
      openNow: Boolean(center.open_now) || Boolean(center.emergency_24_7),
      verificationStatus: verification,
      verificationLabel:
        center.verification_label || verificationLabel(verification),
      sourceUrl: center.source_url || "",
      lastVerified: center.last_verified || "",
      distanceKm: center.distance_km,
    };
  }

  async function loadTraumaCenters(coords) {
    const response = await fetch(
      `/api/trauma-centers?lat=${coords.latitude}&lng=${coords.longitude}`
    );
    if (!response.ok) throw new Error("request failed");

    const centers = await response.json();
    facilities = facilities
      .filter((facility) => facility.type !== "trauma")
      .concat(centers.map(toFacility));
  }

  function setTraumaStatus(message) {
    traumaStatus.textContent = message;
    traumaStatus.hidden = !message;
  }

  // Ask for the user's position; fall back to the default city when the
  // browser refuses or cannot provide one.
  function locateForTraumaSearch() {
    return getUserLocation()
      .then((coords) => {
        userCoordinates = coords;
        return { coords, fallbackReason: "" };
      })
      .catch((error) => ({
        coords: DEFAULT_CITY,
        fallbackReason:
          error && error.message === "unsupported"
            ? "Location is not supported by your browser."
            : "Location access was denied.",
      }));
  }

  async function runTraumaSearch() {
    if (traumaSearched) {
      renderMapAndList();
      return;
    }

    setTraumaStatus("Finding trauma centers near you…");
    const { coords, fallbackReason } = await locateForTraumaSearch();
    traumaOrigin = coords;

    try {
      await loadTraumaCenters(coords);
      traumaSearched = true;
      setTraumaStatus(
        fallbackReason
          ? `${fallbackReason} Showing trauma centers near Kathmandu.`
          : ""
      );
    } catch (error) {
      console.error("Could not load trauma centers", error);
      setTraumaStatus("Could not load trauma centers. Please try again.");
    }

    map.setView([coords.latitude, coords.longitude], 13, { animate: true });
    renderMapAndList();
  }

  const markerIcons = {
    hospital: "hospital",
    trauma: "siren",
    pharmacy: "pill",
  };

  // ---------------------------------------------------------------------------
  // US14 — Facility map: Leaflet setup.
  // ---------------------------------------------------------------------------
  const map = L.map("facilityMap", {
    zoomControl: true,
  }).setView([27.688, 85.318], 13);

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  const TRAVEL_MODES = [
    { id: "walking", label: "Walking", icon: "🚶" },
    { id: "bike", label: "Bike", icon: "🏍️" },
    { id: "car", label: "Car", icon: "🚗" },
  ];
  const DEFAULT_TRAVEL_MODE = "car";

  let activeFilter = "all";
  let markerLayers = [];
  let userMarker = null;
  let userCoordinates = null;
  let proximityEnabled = false;
  let routeLine = null;
  let routeFacility = null;
  let routeSession = 0;
  let routeRequestSeq = 0;
  let routeRequests = {};
  let routeControllers = {};
  let routeResults = {};
  let activeTravelMode = DEFAULT_TRAVEL_MODE;
  let selectedFacilityId = null;

  const detailCard = document.getElementById("facilityDetailCard");
  const detailContent = document.getElementById("detailContent");
  const proximityPanel = document.getElementById("proximityPanel");
  const radiusSlider = document.getElementById("radiusSlider");
  const radiusValue = document.getElementById("radiusValue");
  const radiusText = document.getElementById("radiusText");
  const facilityList = document.getElementById("facilityList");
  const facilityCount = document.getElementById("facilityCount");
  const mapLiveSummary = document.getElementById("mapLiveSummary");
  const mapLiveUpdated = document.getElementById("mapLiveUpdated");
  const mapLivePulse = document.getElementById("mapLivePulse");
  const proximityToggle = document.getElementById("proximityToggle");
  const proximityStatus = document.getElementById("proximityStatus");
  const traumaStatus = document.getElementById("traumaStatus");
  const routeBadge = document.getElementById("routeBadge");
  const routeBadgeMeta = document.getElementById("routeBadgeMeta");
  const routeBadgeDest = document.getElementById("routeBadgeDest");
  const routeBadgeModes = document.getElementById("routeBadgeModes");
  const clearRouteBadgeBtn = document.getElementById("clearRouteBadgeBtn");

  // ---------------------------------------------------------------------------
  // US15 — Navigation: routed road paths with per-mode time and distance.
  // ---------------------------------------------------------------------------
  function removeRouteLine() {
    if (routeLine) {
      map.removeLayer(routeLine);
      routeLine = null;
    }
  }

  function abortRouteRequests() {
    Object.values(routeControllers).forEach((controller) => controller.abort());
    routeControllers = {};
    routeRequests = {};
  }

  function modeResult(modeId) {
    return routeResults[modeId] || { status: "loading" };
  }

  function modeSummaryText(modeId) {
    const result = modeResult(modeId);
    if (result.status === "ready") return formatEta(result.durationS);
    if (result.status === "unavailable") return "Not available";
    return "Loading…";
  }

  function modeChipTitle(modeId) {
    const result = modeResult(modeId);
    if (result.status === "ready") {
      return `${formatEta(result.durationS)} · ${formatKm(result.distanceM)}`;
    }
    if (result.status === "unavailable") return "Not available";
    return "Loading route…";
  }

  function modeChipsMarkup() {
    return TRAVEL_MODES.map((mode) => {
      const active = mode.id === activeTravelMode;
      return `
        <button type="button" class="route-mode-chip${active ? " active" : ""}" data-mode="${mode.id}" aria-pressed="${active}" title="${escapeHtml(modeChipTitle(mode.id))}">
          <span class="route-mode-icon" aria-hidden="true">${mode.icon}</span>
          <span class="route-mode-label">${mode.label}</span>
          <span class="route-mode-time">${escapeHtml(modeSummaryText(mode.id))}</span>
        </button>
      `;
    }).join("");
  }

  function renderRouteUI() {
    if (!routeFacility) {
      routeBadge.hidden = true;
      routeBadgeMeta.textContent = "";
      routeBadgeDest.textContent = "";
      routeBadgeModes.innerHTML = "";
      document.getElementById("detailRouteModes")?.replaceChildren();
      return;
    }

    const activeResult = modeResult(activeTravelMode);
    let summary;
    if (activeResult.status === "ready") {
      summary = `${formatEta(activeResult.durationS)} · ${formatKm(activeResult.distanceM)}`;
    } else if (activeResult.status === "unavailable") {
      summary = "Not available";
    } else {
      summary = "Calculating route…";
    }

    routeBadge.hidden = false;
    routeBadgeMeta.textContent = summary;
    routeBadgeDest.textContent = `→ ${routeFacility.name}`;
    routeBadgeModes.innerHTML = modeChipsMarkup();

    const detailRouteMeta = document.getElementById("detailRouteMeta");
    const detailRouteModes = document.getElementById("detailRouteModes");
    if (detailRouteMeta) detailRouteMeta.textContent = summary;
    if (detailRouteModes) detailRouteModes.innerHTML = modeChipsMarkup();
  }

  function drawActiveRoute(coordinates) {
    removeRouteLine();
    if (!Array.isArray(coordinates) || coordinates.length < 2) return;

    const points = coordinates.map((point) => [Number(point[0]), Number(point[1])]);
    if (points.some(([lat, lng]) => !Number.isFinite(lat) || !Number.isFinite(lng))) return;

    routeLine = L.polyline(points, {
      color: "#1d4ed8",
      opacity: 0.9,
      weight: 6,
      lineCap: "round",
      lineJoin: "round",
    }).addTo(map);
    map.fitBounds(routeLine.getBounds(), { padding: [36, 36] });
  }

  function fetchRouteForMode(modeId) {
    if (!routeFacility || !userCoordinates) return;
    const session = routeSession;

    routeControllers[modeId]?.abort();
    const requestId = ++routeRequestSeq;
    routeRequests[modeId] = requestId;
    routeResults[modeId] = { status: "loading" };
    if (activeTravelMode === modeId) removeRouteLine();
    renderRouteUI();

    const controller = new AbortController();
    routeControllers[modeId] = controller;

    const params = new URLSearchParams({
      from: `${userCoordinates.latitude},${userCoordinates.longitude}`,
      to: `${routeFacility.lat},${routeFacility.lng}`,
      mode: modeId,
    });

    fetch(`/api/directions?${params.toString()}`, {
      headers: { Accept: "application/json" },
      signal: controller.signal,
    })
      .then(async (response) => {
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) {
          throw new Error(payload.error || "Not available");
        }
        return payload;
      })
      .then((payload) => {
        if (session !== routeSession || routeRequests[modeId] !== requestId) return;

        routeResults[modeId] = {
          status: "ready",
          distanceM: Number(payload.distance_m),
          durationS: Number(payload.duration_s),
          raw: payload.raw,
          provider: payload.provider,
        };

        console.log("[MediLink directions] raw routing API response", {
          mode: modeId,
          provider: payload.provider,
          distance_m: payload.raw ? payload.raw.distance : payload.distance_m,
          duration_s: payload.raw ? payload.raw.duration : payload.base_duration_s,
          adjusted_duration_s: payload.duration_s,
          traffic_factor: payload.traffic_factor,
        });

        if (activeTravelMode === modeId) drawActiveRoute(payload.coordinates);
        renderRouteUI();
      })
      .catch((error) => {
        if (error.name === "AbortError") return;
        if (session !== routeSession || routeRequests[modeId] !== requestId) return;

        routeResults[modeId] = { status: "unavailable" };
        if (activeTravelMode === modeId) removeRouteLine();
        renderRouteUI();
      });
  }

  function selectTravelMode(modeId) {
    if (!routeFacility) return;
    if (!TRAVEL_MODES.some((mode) => mode.id === modeId)) return;
    activeTravelMode = modeId;
    removeRouteLine();
    fetchRouteForMode(modeId);
  }

  function clearRoute() {
    routeSession += 1;
    abortRouteRequests();
    removeRouteLine();
    routeFacility = null;
    routeResults = {};
    activeTravelMode = DEFAULT_TRAVEL_MODE;
    renderRouteUI();

    if (selectedFacilityId !== null) {
      const current = facilities.find((f) => f.id === selectedFacilityId);
      if (current) renderDetails(current);
    }
  }

  function drawRouteToFacility(facility) {
    const startRoute = () => {
      if (!userCoordinates) return;
      selectedFacilityId = facility.id;

      routeSession += 1;
      abortRouteRequests();
      removeRouteLine();
      routeFacility = {
        id: facility.id,
        name: facility.name,
        lat: facility.lat,
        lng: facility.lng,
      };
      routeResults = {};
      TRAVEL_MODES.forEach((mode) => {
        routeResults[mode.id] = { status: "loading" };
      });
      activeTravelMode = DEFAULT_TRAVEL_MODE;

      const currentFacility = facilities.find((f) => f.id === facility.id) || facility;
      renderDetails(currentFacility);
      renderRouteUI();
      TRAVEL_MODES.forEach((mode) => fetchRouteForMode(mode.id));
    };

    if (!userCoordinates) {
      requestUserLocation(startRoute);
    } else {
      startRoute();
    }
  }

  // ---------------------------------------------------------------------------
  // US13 — Proximity filter: geolocation, radius and nearby sorting.
  // ---------------------------------------------------------------------------
  function facilityMatchesType(facility, type) {
    if (type === "all") return true;
    const tags = Array.isArray(facility.tags) ? facility.tags : [facility.type];
    return tags.includes(type);
  }

  function getVisibleFacilities() {
    let visible =
      activeFilter === "all"
        ? [...facilities]
        : facilities.filter((facility) => facilityMatchesType(facility, activeFilter));

    if (activeCity) {
      visible = visible.filter(
        (facility) =>
          (facility.city || "").trim().toLowerCase() === activeCity.toLowerCase()
      );
    }

    if (openNowEnabled) {
      visible = visible.filter((facility) => facility.openNow === true);
    }

    if (searchQuery) {
      const needle = searchQuery.toLowerCase();
      visible = visible.filter((facility) =>
        [facility.name, facility.address, facility.city, facility.specialty, facility.typeLabel]
          .join(" ")
          .toLowerCase()
          .includes(needle)
      );
    }

    if (proximityEnabled && userCoordinates) {
      const radius = Number(radiusSlider.value);
      visible = visible.filter(
        (facility) =>
          haversineKm(
            userCoordinates.latitude,
            userCoordinates.longitude,
            facility.lat,
            facility.lng
          ) <= radius
      );
      visible.sort(
        (a, b) =>
          haversineKm(userCoordinates.latitude, userCoordinates.longitude, a.lat, a.lng) -
          haversineKm(userCoordinates.latitude, userCoordinates.longitude, b.lat, b.lng)
      );
    } else if (activeFilter === "trauma") {
      visible.sort((a, b) => (a.distanceKm ?? Infinity) - (b.distanceKm ?? Infinity));
    }

    return visible;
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

  function updateLiveStatus(filtered) {
    if (!mapLiveSummary) return;
    const total = facilities.length;
    const openTotal = facilities.filter((facility) => facility.openNow === true).length;
    const openShown = filtered.filter((facility) => facility.openNow === true).length;

    if (!total) {
      mapLiveSummary.textContent = facilitiesLoadFailed
        ? "Live status is unavailable because facilities could not be loaded."
        : "No facilities are available to check right now.";
      mapLivePulse?.classList.add("is-closed");
    } else if (!filtered.length) {
      mapLiveSummary.textContent = `No facilities match the current filters · ${openTotal} of ${total} open overall`;
      mapLivePulse?.classList.toggle("is-closed", openTotal === 0);
    } else {
      mapLiveSummary.textContent = `${openShown} of ${filtered.length} ${
        filtered.length === 1 ? "facility" : "facilities"
      } shown open now · ${filtered.length - openShown} closed`;
      mapLivePulse?.classList.toggle("is-closed", openShown === 0);
    }

    if (mapLiveUpdated) {
      mapLiveUpdated.textContent = `Checked at ${nepalTimeLabel()} NPT`;
    }
  }

  function updateProximityStatus(count) {
    if (!proximityEnabled) {
      proximityStatus.textContent = "Turn on Nearby facilities to filter by distance.";
      proximityStatus.classList.remove("is-active");
    } else if (!userCoordinates) {
      proximityStatus.textContent = "Waiting for your location permission...";
      proximityStatus.classList.remove("is-active");
    } else {
      proximityStatus.textContent = `${count} ${
        count === 1 ? "facility" : "facilities"
      } within ${radiusSlider.value} km of your location.`;
      proximityStatus.classList.add("is-active");
    }
  }

  // US13 — current location marker. While the marker sits near the center of
  // the map it shows a pulsing blue glow; once the user pans away it becomes a
  // static pin.
  const USER_FOCUS_RADIUS_PX = 60;

  const userIconFocused = L.divIcon({
    className: "user-location-marker",
    html: '<span class="user-location-pulse"></span><span class="user-location-dot"></span>',
    iconSize: [24, 24],
    iconAnchor: [12, 12],
  });

  const userIconPin = L.divIcon({
    className: "user-location-marker",
    html: '<span class="user-location-pin"></span>',
    iconSize: [30, 38],
    iconAnchor: [15, 38],
  });

  function updateUserMarkerFocus() {
    if (!userMarker || !userCoordinates) return;
    const userPoint = map.latLngToContainerPoint([
      userCoordinates.latitude,
      userCoordinates.longitude,
    ]);
    const mapCenter = map.getSize().divideBy(2);
    const focused = userPoint.distanceTo(mapCenter) <= USER_FOCUS_RADIUS_PX;
    const nextIcon = focused ? userIconFocused : userIconPin;
    if (userMarker.options.icon !== nextIcon) userMarker.setIcon(nextIcon);
  }

  function requestUserLocation(onSuccess) {
    proximityStatus.textContent = "Finding your location...";
    getUserLocation()
      .then((coords) => {
        userCoordinates = coords;

        if (userMarker) map.removeLayer(userMarker);
        userMarker = L.marker(
          [userCoordinates.latitude, userCoordinates.longitude],
          { icon: userIconFocused, zIndexOffset: 1000, title: "Your location" }
        )
          .addTo(map)
          .bindTooltip("You are here", { direction: "top" });

        map.setView(
          [userCoordinates.latitude, userCoordinates.longitude],
          14,
          { animate: true }
        );
        updateUserMarkerFocus();

        if (typeof onSuccess === "function") onSuccess();
        renderMapAndList();
      })
      .catch((error) => {
        alert(
          error && error.message === "unsupported"
            ? "Location is not supported by your browser."
            : "Location permission was denied or unavailable. Please allow location access and try again."
        );
        proximityToggle.checked = false;
        proximityEnabled = false;
        proximityPanel.hidden = true;
        detailCard.classList.remove("proximity-active");
        updateProximityStatus(0);
        renderMapAndList();
      });
  }

  // ---------------------------------------------------------------------------
  // US14 — Facility map: detail panel, markers and list rendering.
  // ---------------------------------------------------------------------------
  function detailValue(value) {
    return value ? escapeHtml(value) : "Not available";
  }

  function phoneLink(phone) {
    if (!phone) return "Not available";
    return `<a href="tel:${phone.replace(/[^+\d]/g, "")}">${escapeHtml(phone)}</a>`;
  }

  function navigationUrl(facility) {
    const origin = userCoordinates || traumaOrigin;
    const params = new URLSearchParams({
      api: "1",
      origin: `${origin.latitude},${origin.longitude}`,
      destination: `${facility.lat},${facility.lng}`,
    });
    return `https://www.google.com/maps/dir/?${params}`;
  }

  function profileUrl(facility) {
    if (!facility || facility.type === "pharmacy") return null;
    const id = String(facility.id || "");
    const traumaMatch = /^trauma-(\d+)$/.exec(id);
    if (traumaMatch) return `/hospitalprofile/trauma/${traumaMatch[1]}`;
    const hospitalMatch = /^hospital-(\d+)$/.exec(id);
    return hospitalMatch ? `/hospitalprofile/${hospitalMatch[1]}` : null;
  }

  function facilityDistanceKm(facility) {
    if (!userCoordinates) return null;
    if (
      typeof facility.lat !== "number" ||
      typeof facility.lng !== "number"
    ) {
      return null;
    }
    return haversineKm(
      userCoordinates.latitude,
      userCoordinates.longitude,
      facility.lat,
      facility.lng
    );
  }

  function detailDistance(facility) {
    const distance = facilityDistanceKm(facility);
    return typeof distance === "number"
      ? `${distance.toFixed(1)} km`
      : "Not available";
  }

  function detailRows(facility) {
    const rows = [
      ["Address", detailValue(facility.address)],
      ["Contact", phoneLink(facility.phone)],
      ["Hours", detailValue(facility.hours)],
    ];

    if (facility.type === "trauma") {
      const verification =
        facility.verificationLabel ||
        verificationLabel(facility.verificationStatus);
      const capability =
        facility.traumaCapabilityLabel ||
        facility.traumaLevel ||
        capabilityLabel(facility.traumaCapability);
      rows.push(
        ["Trauma capability", detailValue(capability)],
        ["24/7 emergency", facility.emergency247 ? "Yes" : "No"],
        ["Verification", detailValue(verification)],
        [
          "Last verified",
          detailValue(facility.lastVerified || "Not available"),
        ]
      );
    }

    if (facilityDistanceKm(facility) !== null) {
      rows.push(["Distance", detailDistance(facility)]);
    }

    return rows
      .map(
        ([label, value]) => `
          <div class="detail-row">
            <strong>${label}</strong>
            <span>${value}</span>
          </div>
        `
      )
      .join("");
  }

  function renderDetails(facility) {
    const hasActiveRoute =
      routeFacility && String(routeFacility.id) === String(facility.id);
    const profileHref = profileUrl(facility);
    const profileLabel =
      facility.type === "trauma"
        ? "View Trauma Center Profile"
        : "View Hospital Profile";
    const isOpen = facility.openNow === true;

    detailContent.innerHTML = `
      <div class="detail-content">
        <div class="detail-badge-row">
          <span class="badge-${escapeHtml(facility.type)}">${escapeHtml(facility.typeLabel)}</span>
          <span class="detail-live-status ${isOpen ? "is-open" : "is-closed"}">
            <span class="live-dot ${isOpen ? "is-open" : "is-closed"}" aria-hidden="true"></span>
            ${isOpen ? "Open now" : "Closed now"}
          </span>
        </div>
        <h2 class="detail-title">${escapeHtml(facility.name)}</h2>
        <p class="detail-specialty">${escapeHtml(facility.specialty)}</p>

        <div class="detail-rows">${detailRows(facility)}</div>

        ${
          hasActiveRoute
            ? `
          <div class="detail-route-summary">
            <div class="detail-route-head">
              <span id="detailRouteMeta" class="detail-route-meta"></span>
              <button type="button" class="btn-outline-sm" id="clearRouteDetailBtn">Clear Route</button>
            </div>
            <div id="detailRouteModes" class="route-mode-chips" role="group" aria-label="Travel mode"></div>
          </div>
        `
            : ""
        }

        <div class="detail-actions">
          ${
            facility.type === "trauma"
              ? `<a href="${navigationUrl(facility)}" target="_blank" rel="noopener noreferrer" class="btn-emergency-sm">Start Navigation</a>`
              : ""
          }
          ${
            profileHref
              ? `<a href="${profileHref}" class="btn-outline-sm">${profileLabel}</a>`
              : ""
          }
          <button type="button" class="btn-primary-sm" id="directionsBtn">Directions</button>
          ${
            facility.phone
              ? `<a href="tel:${facility.phone.replace(/[^+\d]/g, "")}" class="btn-outline-sm">Call Facility</a>`
              : ""
          }
          <button type="button" class="btn-outline-sm" id="centerPinBtn">Center on Pin</button>
        </div>
      </div>
    `;

    document.getElementById("directionsBtn")?.addEventListener("click", () => {
      drawRouteToFacility(facility);
    });

    document.getElementById("clearRouteDetailBtn")?.addEventListener("click", () => {
      clearRoute();
    });

    document.getElementById("centerPinBtn")?.addEventListener("click", () => {
      focusFacility(facility.id);
    });

    renderRouteUI();
  }

  function focusFacility(id) {
    const target = facilities.find((f) => String(f.id) === String(id));
    if (!target) return;
    if (routeFacility && String(routeFacility.id) !== String(target.id)) {
      clearRoute();
    }
    selectedFacilityId = target.id;
    map.setView([target.lat, target.lng], 15, { animate: true });
    renderDetails(target);
    markerLayers.forEach((layer) => {
      layer.getElement()?.classList.toggle("is-selected", layer.facilityId === target.id);
    });
    document.querySelectorAll(".facility-item").forEach((el) => {
      el.classList.toggle("selected", el.dataset.id === String(target.id));
    });
  }

  function findRequestedFacility(latitude, longitude, query) {
    const needle = query.trim().toLowerCase();
    const named = needle
      ? facilities.filter((facility) => facility.name.trim().toLowerCase() === needle)
      : [];

    if (latitude !== null && longitude !== null) {
      const pool = named.length ? named : facilities;
      const byCoordinates = pool.find(
        (facility) =>
          Number.isFinite(facility.lat) &&
          Number.isFinite(facility.lng) &&
          Math.abs(facility.lat - latitude) < 0.0005 &&
          Math.abs(facility.lng - longitude) < 0.0005
      );
      if (byCoordinates) return byCoordinates;
    }

    if (named.length) return named[0];

    if (needle) {
      const visible = getVisibleFacilities();
      if (visible.length === 1) return visible[0];
    }

    return null;
  }

  function createFacilityMarker(f) {
    const iconName = markerIcons[f.type] || "cross";
    return L.divIcon({
      className: "facility-marker",
      html: `<span class="facility-marker-badge facility-marker-${escapeHtml(f.type)}"><i data-lucide="${iconName}"></i></span>`,
      iconSize: [30, 30],
      iconAnchor: [15, 15],
    });
  }

  function renderMapAndList() {
    markerLayers.forEach((layer) => map.removeLayer(layer));
    markerLayers = [];

    const filtered = getVisibleFacilities();
    facilityList.setAttribute("aria-busy", "false");
    facilityCount.textContent = `${filtered.length} ${
      filtered.length === 1 ? "facility" : "facilities"
    } shown`;
    facilityList.innerHTML = "";
    updateProximityStatus(filtered.length);
    updateLiveStatus(filtered);

    if (filtered.length === 0) {
      facilityList.innerHTML = facilitiesLoadFailed
        ? `
        <div class="no-facilities-message">
          <strong>Facilities could not be loaded.</strong>
          <span>Please refresh the page or try again in a moment.</span>
        </div>
      `
        : `
        <div class="no-facilities-message">
          <strong>No facilities found in this area.</strong>
          <span>Try increasing the radius or choosing another facility type or city.</span>
        </div>
      `;
    }

    filtered.forEach((f) => {
      const distanceKm = facilityDistanceKm(f);

      const pin = L.marker([f.lat, f.lng], {
        icon: createFacilityMarker(f),
        title: f.name,
      }).addTo(map);
      pin.facilityId = f.id;
      if (selectedFacilityId === f.id) pin.getElement()?.classList.add("is-selected");

      pin.bindTooltip(escapeHtml(f.name), { direction: "top" });
      pin.on("click", () => focusFacility(f.id));
      markerLayers.push(pin);

      const isOpen = f.openNow === true;
      const item = document.createElement("button");
      item.type = "button";
      item.className = "facility-item";
      if (selectedFacilityId === f.id) item.classList.add("selected");
      item.dataset.id = String(f.id);
      item.innerHTML = `
        <div class="facility-item-top">
          <span class="badge-${escapeHtml(f.type)}">${escapeHtml(f.typeLabel)}</span>
          <span class="facility-hours">${escapeHtml(f.hours)}</span>
        </div>
        <div class="facility-name">${escapeHtml(f.name)}</div>
        <div class="facility-address">${escapeHtml(f.address)}</div>
        <div class="facility-status-row">
          <span class="facility-status ${isOpen ? "is-open" : "is-closed"}">
            <span class="live-dot ${isOpen ? "is-open" : "is-closed"}" aria-hidden="true"></span>
            ${isOpen ? "Open now" : "Closed now"}
          </span>
        </div>
        ${
          distanceKm !== null
            ? `<div class="facility-distance"><i data-lucide="navigation" aria-hidden="true"></i>${distanceKm.toFixed(1)} km away</div>`
            : ""
        }
      `;
      item.addEventListener("click", () => focusFacility(f.id));
      facilityList.appendChild(item);
    });

    window.MediLink.initIcons();
  }

  // ---------------------------------------------------------------------------
  // US14 / US16 / US17 — Facility type filter.
  // ---------------------------------------------------------------------------
  document.querySelectorAll(".filter-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      setActiveFilter(btn.dataset.type, true);
      clearRoute();

      if (activeFilter === "trauma") {
        runTraumaSearch();
      } else {
        setTraumaStatus("");
        renderMapAndList();
      }
    });
  });

  document.getElementById("cityFilter").addEventListener("change", (event) => {
    setActiveCity(event.target.value, true);
    clearRoute();
    renderMapAndList();
  });

  document.getElementById("facilitySearch").addEventListener("input", (event) => {
    setSearchQuery(event.target.value, true);
    clearRoute();
    renderMapAndList();
  });

  document.getElementById("openNowToggle").addEventListener("change", (event) => {
    setOpenNow(event.target.checked, true);
    clearRoute();
    renderMapAndList();
  });

  // US13 — Proximity filter controls.
  proximityToggle.addEventListener("change", () => {
    proximityEnabled = proximityToggle.checked;
    proximityPanel.hidden = !proximityEnabled;
    detailCard.classList.toggle("proximity-active", proximityEnabled);
    if (proximityEnabled && !userCoordinates) {
      requestUserLocation();
    } else {
      renderMapAndList();
    }
    window.MediLink.initIcons();
  });

  radiusSlider.addEventListener("input", () => {
    radiusValue.textContent = `${radiusSlider.value} km`;
    radiusText.textContent = `${radiusSlider.value} km`;
    renderMapAndList();
  });

  document.getElementById("resetProximityBtn").addEventListener("click", () => {
    radiusSlider.value = 5;
    radiusValue.textContent = "5 km";
    radiusText.textContent = "5 km";
    setActiveCity("", true);
    setActiveFilter("all", true);
    setSearchQuery("", true);
    setOpenNow(false, true);
    clearRoute();
    renderMapAndList();
  });

  document.getElementById("locateBtn").addEventListener("click", () => {
    requestUserLocation();
  });

  map.on("moveend zoomend", updateUserMarkerFocus);

  clearRouteBadgeBtn.addEventListener("click", clearRoute);

  function handleModeChipClick(event) {
    const chip = event.target.closest("[data-mode]");
    if (chip) selectTravelMode(chip.dataset.mode);
  }

  routeBadgeModes.addEventListener("click", handleModeChipClick);
  detailContent.addEventListener("click", handleModeChipClick);

  loadFacilities();
})();

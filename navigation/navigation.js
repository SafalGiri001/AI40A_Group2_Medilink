document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    lucide.createIcons();
  }

  // Sample placeholder facilities (replace with JSON from Flask/MySQL later)
  const facilities = [
    {
      id: 1,
      name: "Norvic International Hospital",
      type: "hospital",
      typeLabel: "Hospital",
      address: "Thapathali, Kathmandu 44600",
      phone: "+977-1-5970032",
      hours: "Open 24 Hours",
      specialty: "Multi-specialty, Emergency & Cardiology",
      lat: 27.6904,
      lng: 85.3196
    },
    {
      id: 2,
      name: "National Trauma Center",
      type: "trauma",
      typeLabel: "Trauma Center",
      address: "Mahankal, Kathmandu 44600",
      phone: "+977-1-4219608",
      hours: "Open 24 Hours (Emergency)",
      specialty: "Trauma & Emergency Care",
      lat: 27.7056,
      lng: 85.3156
    },
    {
      id: 3,
      name: "Patan Hospital",
      type: "hospital",
      typeLabel: "Hospital",
      address: "Lagankhel, Lalitpur 44700",
      phone: "+977-1-5522266",
      hours: "Open 24 Hours",
      specialty: "General Medicine, Surgery & OPD",
      lat: 27.6681,
      lng: 85.3206
    },
    {
      id: 4,
      name: "CareWell 24/7 Pharmacy",
      type: "pharmacy",
      typeLabel: "Pharmacy",
      address: "Kupondole, Lalitpur 44600",
      phone: "+977-1-5541120",
      hours: "Open Daily · 6:00 AM – 11:00 PM",
      specialty: "Prescription Medicines & Essentials",
      lat: 27.6845,
      lng: 85.3162
    }
  ];

  const markerColors = {
    hospital: "#2f68b8",
    trauma: "#dc2626",
    pharmacy: "#15803d"
  };

  // Travel mode configurations (OSRM profile + fallback average city speed in km/h + route style)
  const travelModes = {
    driving: {
      label: "Car",
      osrmProfile: "driving",
      avgSpeedKmh: 28,
      roadFactor: 1.25,
      lineColor: "#1d4ed8",
      glowColor: "#93c5fd",
      dashArray: null
    },
    cycling: {
      label: "Bike",
      osrmProfile: "cycling",
      avgSpeedKmh: 15,
      roadFactor: 1.2,
      lineColor: "#047857",
      glowColor: "#6ee7b7",
      dashArray: null
    },
    walking: {
      label: "Walk",
      osrmProfile: "walking",
      avgSpeedKmh: 4.8,
      roadFactor: 1.18,
      lineColor: "#7c3aed",
      glowColor: "#c4b5fd",
      dashArray: "8, 8"
    }
  };

  // Initialize interactive map centered on Kathmandu Valley
  const map = L.map("facilityMap", {
    zoomControl: true
  }).setView([27.688, 85.318], 13);

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors"
  }).addTo(map);

  let activeFilter = "all";
  let activeTravelMode = "driving";
  let markerLayers = [];
  let userMarker = null;
  let userCoordinates = null;
  let proximityEnabled = false;
  let routingControl = null;
  let activeRouteInfo = null;
  let selectedFacilityId = null;

  // DOM Elements
  const detailCard = document.getElementById("facilityDetailCard");
  const detailContent = document.getElementById("detailContent");
  const proximityPanel = document.getElementById("proximityPanel");
  const radiusSlider = document.getElementById("radiusSlider");
  const radiusValue = document.getElementById("radiusValue");
  const radiusText = document.getElementById("radiusText");
  const facilityTypeChecks = [...document.querySelectorAll(".facility-type-check")];
  const facilityList = document.getElementById("facilityList");
  const facilityCount = document.getElementById("facilityCount");
  const proximityToggle = document.getElementById("proximityToggle");
  const proximityStatus = document.getElementById("proximityStatus");
  const routeBadge = document.getElementById("routeBadge");
  const routeBadgeMeta = document.getElementById("routeBadgeMeta");
  const routeBadgeDest = document.getElementById("routeBadgeDest");
  const clearRouteBadgeBtn = document.getElementById("clearRouteBadgeBtn");

  function formatEta(seconds) {
    const mins = Math.max(1, Math.round(seconds / 60));
    if (mins < 60) return `${mins} min`;
    const hours = Math.floor(mins / 60);
    const remMins = mins % 60;
    return remMins ? `${hours} hr ${remMins} min` : `${hours} hr`;
  }

  function formatKm(meters) {
    return `${(meters / 1000).toFixed(1)} km`;
  }

  // Straight-line Haversine distance in kilometers
  function distanceInKm(lat1, lng1, lat2, lng2) {
    const earthRadiusKm = 6371;
    const toRadians = (degrees) => (degrees * Math.PI) / 180;
    const dLat = toRadians(lat2 - lat1);
    const dLng = toRadians(lng2 - lng1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRadians(lat1)) *
        Math.cos(toRadians(lat2)) *
        Math.sin(dLng / 2) ** 2;
    return earthRadiusKm * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  // Estimate road distance and duration for a given mode when userCoordinates is available
  function estimateTravelByMode(facility, modeKey) {
    if (!userCoordinates) return null;
    const mode = travelModes[modeKey] || travelModes.driving;
    const straightKm = distanceInKm(
      userCoordinates.latitude,
      userCoordinates.longitude,
      facility.lat,
      facility.lng
    );
    const estimatedRoadKm = straightKm * mode.roadFactor;
    const estimatedSeconds = (estimatedRoadKm / mode.avgSpeedKmh) * 3600;
    return {
      kmText: `${estimatedRoadKm.toFixed(1)} km`,
      etaText: formatEta(estimatedSeconds)
    };
  }

  function setTravelMode(modeKey) {
    if (!travelModes[modeKey]) return;
    activeTravelMode = modeKey;

    document.querySelectorAll(".mode-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.mode === modeKey);
    });

    // Re-draw active route in the newly selected travel mode
    if (activeRouteInfo && activeRouteInfo.facilityId) {
      const target = facilities.find((f) => f.id === activeRouteInfo.facilityId);
      if (target) {
        drawRouteToFacility(target);
      }
    } else if (selectedFacilityId !== null) {
      const current = facilities.find((f) => f.id === selectedFacilityId);
      if (current) renderDetails(current);
    }

    renderMapAndList();
  }

  function clearRoute() {
    if (routingControl) {
      map.removeControl(routingControl);
      routingControl = null;
    }
    activeRouteInfo = null;
    routeBadge.hidden = true;
    routeBadgeMeta.textContent = "";
    routeBadgeDest.textContent = "";

    if (selectedFacilityId !== null) {
      const current = facilities.find((f) => f.id === selectedFacilityId);
      if (current) renderDetails(current);
    }
  }

  function drawRouteToFacility(facility) {
    const startRoute = () => {
      if (!userCoordinates) return;
      selectedFacilityId = facility.id;

      if (routingControl) {
        map.removeControl(routingControl);
        routingControl = null;
      }

      const modeConfig = travelModes[activeTravelMode];
      const fallbackEstimate = estimateTravelByMode(facility, activeTravelMode);

      activeRouteInfo = {
        facilityId: facility.id,
        facilityName: facility.name,
        mode: activeTravelMode,
        modeLabel: modeConfig.label,
        etaText: fallbackEstimate ? fallbackEstimate.etaText : "Calculating…",
        kmText: fallbackEstimate ? fallbackEstimate.kmText : ""
      };

      routeBadge.hidden = false;
      routeBadgeMeta.textContent = `${modeConfig.label}: Calculating route…`;
      routeBadgeDest.textContent = `→ ${facility.name}`;

      const currentFacility = facilities.find((f) => f.id === facility.id) || facility;
      renderDetails(currentFacility);

      const lineStyle = {
        color: modeConfig.lineColor,
        opacity: 0.92,
        weight: 6
      };
      if (modeConfig.dashArray) {
        lineStyle.dashArray = modeConfig.dashArray;
      }

      routingControl = L.Routing.control({
        waypoints: [
          L.latLng(userCoordinates.latitude, userCoordinates.longitude),
          L.latLng(facility.lat, facility.lng)
        ],
        router: L.Routing.osrmv1({
          serviceUrl: "https://router.project-osrm.org/route/v1",
          profile: modeConfig.osrmProfile
        }),
        lineOptions: {
          styles: [
            lineStyle,
            { color: modeConfig.glowColor, opacity: 0.4, weight: 10 }
          ],
          addWaypoints: false
        },
        createMarker: () => null,
        addWaypoints: false,
        draggableWaypoints: false,
        fitSelectedRoutes: true,
        show: false
      })
        .on("routesfound", (e) => {
          const summary = e.routes?.[0]?.summary;
          if (!summary) return;

          // Public OSRM demo server sometimes defaults all profiles to car speed;
          // adjust duration proportionally when cycling/walking speeds are returned identically
          let totalSeconds = summary.totalTime;
          const distKm = summary.totalDistance / 1000;
          if (activeTravelMode === "walking" && distKm > 0 && totalSeconds / 60 < distKm * 7) {
            totalSeconds = (distKm / travelModes.walking.avgSpeedKmh) * 3600;
          } else if (activeTravelMode === "cycling" && distKm > 0 && totalSeconds / 60 < distKm * 2.5) {
            totalSeconds = (distKm / travelModes.cycling.avgSpeedKmh) * 3600;
          }

          const etaText = formatEta(totalSeconds);
          const kmText = formatKm(summary.totalDistance);

          activeRouteInfo = {
            facilityId: facility.id,
            facilityName: facility.name,
            mode: activeTravelMode,
            modeLabel: modeConfig.label,
            etaText,
            kmText
          };

          routeBadgeMeta.textContent = `${modeConfig.label}: ${etaText} · ${kmText}`;
          routeBadgeDest.textContent = `→ ${facility.name}`;

          if (selectedFacilityId === facility.id) {
            renderDetails(currentFacility);
          }
        })
        .on("routingerror", () => {
          if (fallbackEstimate) {
            routeBadgeMeta.textContent = `${modeConfig.label}: ~${fallbackEstimate.etaText} · ~${fallbackEstimate.kmText}`;
          } else {
            routeBadgeMeta.textContent = "Route unavailable";
          }
          routeBadgeDest.textContent = `→ ${facility.name}`;
        })
        .addTo(map);
    };

    if (!userCoordinates) {
      requestUserLocation(startRoute);
    } else {
      startRoute();
    }
  }

  function getVisibleFacilities() {
    let visible =
      activeFilter === "all"
        ? [...facilities]
        : facilities.filter((facility) => facility.type === activeFilter);

    if (proximityEnabled) {
      const selectedTypes = facilityTypeChecks
        .filter((check) => check.checked)
        .map((check) => check.value);
      visible = visible.filter((facility) => selectedTypes.includes(facility.type));
    }

    if (proximityEnabled && userCoordinates) {
      const radius = Number(radiusSlider.value);
      visible = visible.filter(
        (facility) =>
          distanceInKm(
            userCoordinates.latitude,
            userCoordinates.longitude,
            facility.lat,
            facility.lng
          ) <= radius
      );
      visible.sort(
        (a, b) =>
          distanceInKm(userCoordinates.latitude, userCoordinates.longitude, a.lat, a.lng) -
          distanceInKm(userCoordinates.latitude, userCoordinates.longitude, b.lat, b.lng)
      );
    }

    return visible;
  }

  function updateProximityStatus(count) {
    if (!proximityEnabled) {
      proximityStatus.textContent = "Turn on Nearby facilities to filter by distance.";
      proximityStatus.classList.remove("is-active");
    } else if (!userCoordinates) {
      proximityStatus.textContent = "Waiting for your location permission...";
      proximityStatus.classList.remove("is-active");
    } else {
      proximityStatus.textContent = `${count} ${count === 1 ? "facility" : "facilities"} within ${radiusSlider.value} km of your location.`;
      proximityStatus.classList.add("is-active");
    }
  }

  function requestUserLocation(onSuccess) {
    if (!navigator.geolocation) {
      alert("Location is not supported by your browser.");
      proximityToggle.checked = false;
      proximityEnabled = false;
      proximityPanel.hidden = true;
      detailCard.classList.remove("proximity-active");
      renderMapAndList();
      return;
    }

    proximityStatus.textContent = "Finding your location...";
    navigator.geolocation.getCurrentPosition(
      (position) => {
        userCoordinates = {
          latitude: position.coords.latitude,
          longitude: position.coords.longitude
        };

        if (userMarker) map.removeLayer(userMarker);
        userMarker = L.circleMarker(
          [userCoordinates.latitude, userCoordinates.longitude],
          {
            radius: 9,
            fillColor: "#0f766e",
            color: "#ffffff",
            weight: 3,
            opacity: 1,
            fillOpacity: 1
          }
        )
          .addTo(map)
          .bindTooltip("Your Current Location", { direction: "top" });

        map.setView(
          [userCoordinates.latitude, userCoordinates.longitude],
          14,
          { animate: true }
        );

        if (typeof onSuccess === "function") onSuccess();

        if (selectedFacilityId !== null) {
          const current = facilities.find((f) => f.id === selectedFacilityId);
          if (current) renderDetails(current);
        }
        renderMapAndList();
      },
      () => {
        alert("Location permission was denied or unavailable. Please allow location access and try again.");
        proximityToggle.checked = false;
        proximityEnabled = false;
        proximityPanel.hidden = true;
        detailCard.classList.remove("proximity-active");
        updateProximityStatus(0);
        renderMapAndList();
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
    );
  }

  function renderDetails(facility) {
    const hasActiveRoute = activeRouteInfo && activeRouteInfo.facilityId === facility.id;
    const carEst = estimateTravelByMode(facility, "driving");
    const bikeEst = estimateTravelByMode(facility, "cycling");
    const walkEst = estimateTravelByMode(facility, "walking");

    detailContent.innerHTML = `
      <div class="detail-content">
        <span class="badge-${facility.type}">${facility.typeLabel}</span>
        <h2 class="detail-title">${facility.name}</h2>
        <p class="detail-specialty">${facility.specialty}</p>

        <div class="detail-rows">
          <div class="detail-row">
            <strong>Address</strong>
            <span>${facility.address}</span>
          </div>
          <div class="detail-row">
            <strong>Contact</strong>
            <span>${facility.phone}</span>
          </div>
          <div class="detail-row">
            <strong>Hours</strong>
            <span>${facility.hours}</span>
          </div>
        </div>

        ${
          userCoordinates
            ? `
          <div class="travel-estimates-box" aria-label="Estimated travel times by mode">
            <div class="travel-estimates-title">Estimated Travel Time (${carEst.kmText})</div>
            <div class="travel-estimates-grid">
              <button type="button" class="travel-est-card ${activeTravelMode === "driving" ? "is-selected" : ""}" data-est-mode="driving">
                <i data-lucide="car" class="icon-xs" aria-hidden="true"></i>
                <span class="est-mode-name">Car</span>
                <strong class="est-mode-time">${hasActiveRoute && activeTravelMode === "driving" ? activeRouteInfo.etaText : carEst.etaText}</strong>
              </button>
              <button type="button" class="travel-est-card ${activeTravelMode === "cycling" ? "is-selected" : ""}" data-est-mode="cycling">
                <i data-lucide="bike" class="icon-xs" aria-hidden="true"></i>
                <span class="est-mode-name">Bike</span>
                <strong class="est-mode-time">${hasActiveRoute && activeTravelMode === "cycling" ? activeRouteInfo.etaText : bikeEst.etaText}</strong>
              </button>
              <button type="button" class="travel-est-card ${activeTravelMode === "walking" ? "is-selected" : ""}" data-est-mode="walking">
                <i data-lucide="footprints" class="icon-xs" aria-hidden="true"></i>
                <span class="est-mode-name">Walk</span>
                <strong class="est-mode-time">${hasActiveRoute && activeTravelMode === "walking" ? activeRouteInfo.etaText : walkEst.etaText}</strong>
              </button>
            </div>
          </div>
        `
            : `
          <div class="travel-location-prompt">
            <span>Enable <strong>My Location</strong> to compare Car, Bike, and Walking travel times.</span>
          </div>
        `
        }

        ${
          hasActiveRoute
            ? `
          <div class="detail-route-summary">
            <span><strong>${activeRouteInfo.modeLabel}: ${activeRouteInfo.etaText}</strong> (${activeRouteInfo.kmText})</span>
            <button type="button" class="btn-secondary-sm" id="clearRouteDetailBtn">Clear Route</button>
          </div>
        `
            : ""
        }

        <div class="detail-actions">
          <button type="button" class="btn-primary-sm" id="directionsBtn">
            Directions (${travelModes[activeTravelMode].label})
          </button>
          <a href="tel:${facility.phone.replace(/[^+\d]/g, "")}" class="btn-secondary-sm">Call Facility</a>
          <button type="button" class="btn-secondary-sm" id="centerPinBtn">Center on Pin</button>
        </div>
      </div>
    `;

    if (window.lucide) lucide.createIcons();

    detailContent.querySelectorAll("[data-est-mode]").forEach((cardBtn) => {
      cardBtn.addEventListener("click", () => {
        setTravelMode(cardBtn.dataset.estMode);
        drawRouteToFacility(facility);
      });
    });

    document.getElementById("directionsBtn")?.addEventListener("click", () => {
      drawRouteToFacility(facility);
    });

    document.getElementById("clearRouteDetailBtn")?.addEventListener("click", () => {
      clearRoute();
    });

    document.getElementById("centerPinBtn")?.addEventListener("click", () => {
      focusFacility(facility.id);
    });
  }

  function focusFacility(id) {
    const target = facilities.find((f) => f.id === id);
    if (!target) return;
    selectedFacilityId = target.id;
    map.setView([target.lat, target.lng], 15, { animate: true });
    renderDetails(target);
    document.querySelectorAll(".facility-item").forEach((el) => {
      el.classList.toggle("selected", Number(el.dataset.id) === id);
    });
  }

  function renderMapAndList() {
    markerLayers.forEach((layer) => map.removeLayer(layer));
    markerLayers = [];

    const filtered = getVisibleFacilities();
    facilityCount.textContent = `${filtered.length} ${filtered.length === 1 ? "facility" : "facilities"} shown`;
    facilityList.innerHTML = "";
    updateProximityStatus(filtered.length);

    if (filtered.length === 0) {
      facilityList.innerHTML = `
        <div class="no-facilities-message">
          <strong>No facilities found in this area.</strong>
          <span>Try increasing the radius or choosing another facility type.</span>
        </div>
      `;
    }

    const modeLabel = travelModes[activeTravelMode].label;

    filtered.forEach((f) => {
      const distance = userCoordinates
        ? distanceInKm(userCoordinates.latitude, userCoordinates.longitude, f.lat, f.lng)
        : null;
      const est = estimateTravelByMode(f, activeTravelMode);

      const pin = L.circleMarker([f.lat, f.lng], {
        radius: 9,
        fillColor: markerColors[f.type] || "#2f68b8",
        color: "#ffffff",
        weight: 2.5,
        opacity: 1,
        fillOpacity: 0.95
      }).addTo(map);

      pin.bindTooltip(f.name, { direction: "top" });
      pin.on("click", () => focusFacility(f.id));
      markerLayers.push(pin);

      const item = document.createElement("button");
      item.type = "button";
      item.className = "facility-item";
      if (selectedFacilityId === f.id) item.classList.add("selected");
      item.dataset.id = f.id;
      item.innerHTML = `
        <div class="facility-item-top">
          <span class="badge-${f.type}">${f.typeLabel}</span>
          <span class="facility-hours">${f.hours}</span>
        </div>
        <div class="facility-name">${f.name}</div>
        <div class="facility-address">${f.address}</div>
        ${
          distance !== null && est
            ? `<div class="facility-distance">
                <i data-lucide="navigation" aria-hidden="true"></i>
                ${distance.toFixed(1)} km away &middot; <strong>${est.etaText} by ${modeLabel}</strong>
              </div>`
            : ""
        }
      `;
      item.addEventListener("click", () => focusFacility(f.id));
      facilityList.appendChild(item);
    });

    if (window.lucide) lucide.createIcons();
  }

  // Event Listeners
  clearRouteBadgeBtn.addEventListener("click", clearRoute);

  document.querySelectorAll(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      setTravelMode(btn.dataset.mode);
    });
  });

  document.querySelectorAll(".filter-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".filter-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      activeFilter = btn.dataset.type;
      clearRoute();
      renderMapAndList();
    });
  });

  proximityToggle.addEventListener("change", () => {
    proximityEnabled = proximityToggle.checked;
    proximityPanel.hidden = !proximityEnabled;
    detailCard.classList.toggle("proximity-active", proximityEnabled);
    if (proximityEnabled && !userCoordinates) {
      requestUserLocation();
    } else {
      renderMapAndList();
    }
    if (window.lucide) lucide.createIcons();
  });

  radiusSlider.addEventListener("input", () => {
    radiusValue.textContent = `${radiusSlider.value} km`;
    radiusText.textContent = `${radiusSlider.value} km`;
    renderMapAndList();
  });

  facilityTypeChecks.forEach((check) => check.addEventListener("change", renderMapAndList));

  document.getElementById("resetProximityBtn").addEventListener("click", () => {
    radiusSlider.value = 5;
    radiusValue.textContent = "5 km";
    radiusText.textContent = "5 km";
    facilityTypeChecks.forEach((check) => {
      check.checked = true;
    });
    document
      .querySelectorAll(".filter-btn")
      .forEach((button) => button.classList.toggle("active", button.dataset.type === "all"));
    activeFilter = "all";
    clearRoute();
    renderMapAndList();
  });

  document.getElementById("locateBtn").addEventListener("click", () => {
    requestUserLocation();
  });

  renderMapAndList();
});
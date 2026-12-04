(function () {
  const LOCATIONS = {
    tuth: {
      id: "tuth",
      name: "Tribhuvan University Teaching Hospital",
      shortName: "TU Teaching Hospital",
      lat: 27.7358,
      lng: 85.3304,
      x: 245,
      y: 95
    },
    bir: {
      id: "bir",
      name: "Bir Hospital Trauma Center",
      shortName: "Bir Hospital",
      lat: 27.7052,
      lng: 85.3137,
      x: 275,
      y: 215
    },
    patan: {
      id: "patan",
      name: "Patan Hospital",
      shortName: "Patan Hospital",
      lat: 27.6683,
      lng: 85.3206,
      x: 325,
      y: 345
    },
    grande: {
      id: "grande",
      name: "Grande City Clinic & Diagnostics",
      shortName: "Grande Clinic",
      lat: 27.7524,
      lng: 85.3263,
      x: 455,
      y: 85
    },
    tokha: {
      id: "tokha",
      name: "Tokha Community Health Care",
      shortName: "Tokha Health Care",
      lat: 27.7712,
      lng: 85.3289,
      x: 565,
      y: 165
    }
  };

  const ROAD_GRAPH = {
    tuth: [
      { to: "bir", distance: 4.3, time: 11, road: "Head South on Maharajgunj–Kantipath Corridor", icon: "↓" },
      { to: "grande", distance: 3.1, time: 8, road: "Take Ring Road East toward Dhapasi", icon: "→" }
    ],
    bir: [
      { to: "tuth", distance: 4.3, time: 11, road: "Head North via Lazimpat toward Maharajgunj", icon: "↑" },
      { to: "patan", distance: 5.1, time: 13, road: "Continue via Tripureshwor & cross Bagmati Bridge to Patan", icon: "↘" },
      { to: "grande", distance: 5.8, time: 15, road: "Follow Bishnumati Link Road North to Grande", icon: "↗" }
    ],
    patan: [
      { to: "bir", distance: 5.1, time: 13, road: "Cross Bagmati Bridge North toward Tripureshwor", icon: "↖" },
      { to: "tokha", distance: 11.4, time: 28, road: "Take UN Park Corridor & Ring Road North", icon: "↑" }
    ],
    grande: [
      { to: "tuth", distance: 3.1, time: 8, road: "Head West along Ring Road to Maharajgunj", icon: "←" },
      { to: "bir", distance: 5.8, time: 15, road: "Head South along Bishnumati Corridor to Bir Hospital", icon: "↙" },
      { to: "tokha", distance: 3.6, time: 9, road: "Continue North on Tokha Road", icon: "↗" }
    ],
    tokha: [
      { to: "grande", distance: 3.6, time: 9, road: "Head South on Tokha Road toward Grande", icon: "↙" },
      { to: "patan", distance: 11.4, time: 28, road: "Follow Ring Road & Bagmati Corridor South", icon: "↓" }
    ]
  };

  let currentOrigin = "tuth";
  let currentDestination = "patan";
  let mapClickTarget = "destination";

  const originSelect = document.getElementById("origin-select");
  const destinationSelect = document.getElementById("destination-select");
  const swapBtn = document.getElementById("swap-btn");
  const findRouteBtn = document.getElementById("find-route-btn");

  const metricDistance = document.getElementById("metric-distance");
  const metricStatusText = document.getElementById("metric-status-text");
  const metricTimeText = document.getElementById("metric-time-text");

  const summaryDistance = document.getElementById("summary-distance");
  const summaryTime = document.getElementById("summary-time");
  const segmentsList = document.getElementById("segments-list");

  const polylineEl = document.getElementById("route-polyline");
  const calloutGroup = document.getElementById("route-callout");
  const calloutText = document.getElementById("map-callout-text");
  const pinsLayer = document.getElementById("map-pins-layer");
  const mapSyncNote = document.getElementById("map-sync-note");

  function computeShortestPath(startId, endId) {
    if (startId === endId) {
      return {
        path: [startId],
        steps: [],
        totalDistance: 0,
        totalTime: 0,
        sameLocation: true
      };
    }

    const distances = {};
    const times = {};
    const previous = {};
    const unvisited = new Set(Object.keys(LOCATIONS));

    Object.keys(LOCATIONS).forEach((node) => {
      distances[node] = Infinity;
      times[node] = Infinity;
      previous[node] = null;
    });

    distances[startId] = 0;
    times[startId] = 0;

    while (unvisited.size > 0) {
      let current = null;
      unvisited.forEach((node) => {
        if (current === null || distances[node] < distances[current]) {
          current = node;
        }
      });

      if (current === null || current === endId) break;
      unvisited.delete(current);

      const neighbors = ROAD_GRAPH[current] || [];
      neighbors.forEach((edge) => {
        if (!unvisited.has(edge.to)) return;
        const candidateDist = distances[current] + edge.distance;
        if (candidateDist < distances[edge.to]) {
          distances[edge.to] = candidateDist;
          times[edge.to] = times[current] + edge.time;
          previous[edge.to] = { from: current, edge };
        }
      });
    }

    const path = [];
    const steps = [];
    let cursor = endId;

    while (cursor) {
      path.unshift(cursor);
      const prev = previous[cursor];
      if (prev) {
        steps.unshift({
          from: LOCATIONS[prev.from].name,
          to: LOCATIONS[cursor].name,
          road: prev.edge.road,
          distance: prev.edge.distance,
          time: prev.edge.time,
          icon: prev.edge.icon
        });
        cursor = prev.from;
      } else {
        cursor = null;
      }
    }

    return {
      path,
      steps,
      totalDistance: Number(distances[endId].toFixed(1)),
      totalTime: Math.round(times[endId]),
      sameLocation: false
    };
  }

  function populateSelects() {
    const entries = Object.values(LOCATIONS);
    [originSelect, destinationSelect].forEach((select) => {
      select.innerHTML = "";
      entries.forEach((loc) => {
        const option = document.createElement("option");
        option.value = loc.id;
        option.textContent = loc.name;
        select.appendChild(option);
      });
    });

    originSelect.value = currentOrigin;
    destinationSelect.value = currentDestination;
  }

  function updateNavigationUI() {
    currentOrigin = originSelect.value;
    currentDestination = destinationSelect.value;

    const result = computeShortestPath(currentOrigin, currentDestination);
    const distanceLabel = `${result.totalDistance} km`;
    const timeLabel = `${result.totalTime} mins`;

    metricDistance.textContent = distanceLabel;
    metricTimeText.textContent = timeLabel;
    metricStatusText.textContent = result.sameLocation
      ? "Same Origin & Destination"
      : "Optimal Path Found";

    summaryDistance.textContent = distanceLabel;
    summaryTime.textContent = timeLabel;

    segmentsList.innerHTML = "";

    if (result.sameLocation) {
      segmentsList.innerHTML = `
        <li class="segment-row">
          <div class="segment-left">
            <span class="turn-badge">•</span>
            <span class="segment-text">Already at ${LOCATIONS[currentOrigin].name}</span>
          </div>
          <span class="segment-dist">0 km</span>
        </li>
      `;
    } else {
      const startLoc = LOCATIONS[currentOrigin];
      const departLi = document.createElement("li");
      departLi.className = "segment-row";
      departLi.innerHTML = `
        <div class="segment-left">
          <span class="turn-badge">↱</span>
          <span class="segment-text">Depart from ${startLoc.name}</span>
        </div>
        <span class="segment-dist">Start</span>
      `;
      segmentsList.appendChild(departLi);

      result.steps.forEach((step, idx) => {
        const isLast = idx === result.steps.length - 1;
        const li = document.createElement("li");
        li.className = "segment-row";
        li.innerHTML = `
          <div class="segment-left">
            <span class="turn-badge">${step.icon}</span>
            <span class="segment-text">${step.road}${isLast ? ` — arrive at ${step.to}` : ""}</span>
          </div>
          <span class="segment-dist">${step.distance.toFixed(1)} km</span>
        `;
        segmentsList.appendChild(li);
      });
    }

    renderSchematicPreview(result.path, distanceLabel);

    document.dispatchEvent(
      new CustomEvent("medilink:route-calculated", {
        detail: {
          origin: LOCATIONS[currentOrigin],
          destination: LOCATIONS[currentDestination],
          waypoints: result.path.map((id) => LOCATIONS[id]),
          totalDistanceKm: result.totalDistance,
          estimatedTimeMins: result.totalTime
        }
      })
    );
  }

  function renderSchematicPreview(pathIds, distanceLabel) {
    if (!polylineEl || !pinsLayer) return;

    const points = pathIds.map((id) => `${LOCATIONS[id].x},${LOCATIONS[id].y}`).join(" ");
    polylineEl.setAttribute("points", points);

    const midIdx = Math.floor(pathIds.length / 2);
    const pA = LOCATIONS[pathIds[Math.max(0, midIdx - 1)]];
    const pB = LOCATIONS[pathIds[midIdx]];
    const midX = (pA.x + pB.x) / 2 + 48;
    const midY = (pA.y + pB.y) / 2;
    calloutGroup.setAttribute("transform", `translate(${midX}, ${midY})`);
    calloutText.textContent = distanceLabel;

    pinsLayer.innerHTML = "";
    Object.values(LOCATIONS).forEach((loc) => {
      const isOrigin = loc.id === currentOrigin;
      const isDest = loc.id === currentDestination;
      const isSelected = isOrigin || isDest;

      const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
      g.setAttribute("class", "map-pin");
      g.setAttribute("transform", `translate(${loc.x}, ${loc.y})`);
      g.addEventListener("click", () => handleMapClick(loc.id));

      const outerCircle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      outerCircle.setAttribute("r", isSelected ? "11" : "8");
      outerCircle.setAttribute("fill", isSelected ? "#2563EB" : "#64748B");
      outerCircle.setAttribute("stroke", "#FFFFFF");
      outerCircle.setAttribute("stroke-width", "3");

      const labelBg = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      const labelWidth = loc.shortName.length * 7.2 + 18;
      labelBg.setAttribute("x", "14");
      labelBg.setAttribute("y", "-13");
      labelBg.setAttribute("width", String(labelWidth));
      labelBg.setAttribute("height", "26");
      labelBg.setAttribute("rx", "6");
      labelBg.setAttribute("fill", "#FFFFFF");
      labelBg.setAttribute("stroke", isSelected ? "#2563EB" : "#CBD5E1");
      labelBg.setAttribute("stroke-width", "1.2");

      const labelText = document.createElementNS("http://www.w3.org/2000/svg", "text");
      labelText.setAttribute("x", "23");
      labelText.setAttribute("y", "4");
      labelText.setAttribute("font-size", "12");
      labelText.setAttribute("font-weight", isSelected ? "700" : "500");
      labelText.setAttribute("fill", "#0F172A");
      labelText.textContent = loc.shortName;

      g.appendChild(outerCircle);
      g.appendChild(labelBg);
      g.appendChild(labelText);
      pinsLayer.appendChild(g);
    });
  }

  function handleMapClick(payload, explicitTarget) {
    const target = explicitTarget || mapClickTarget;
    let matchedId = null;

    if (typeof payload === "string" && LOCATIONS[payload]) {
      matchedId = payload;
    } else if (payload && typeof payload === "object") {
      if (payload.id && LOCATIONS[payload.id]) {
        matchedId = payload.id;
      } else if (payload.name) {
        const found = Object.values(LOCATIONS).find((loc) =>
          loc.name.toLowerCase().includes(payload.name.toLowerCase())
        );
        if (found) matchedId = found.id;
      }
    }

    if (!matchedId) return;

    if (target === "origin") {
      originSelect.value = matchedId;
    } else {
      destinationSelect.value = matchedId;
    }

    mapSyncNote.textContent = `Updated ${target} from map selection: ${LOCATIONS[matchedId].shortName}`;
    updateNavigationUI();
  }

  originSelect.addEventListener("change", updateNavigationUI);
  destinationSelect.addEventListener("change", updateNavigationUI);
  findRouteBtn.addEventListener("click", updateNavigationUI);

  swapBtn.addEventListener("click", () => {
    const temp = originSelect.value;
    originSelect.value = destinationSelect.value;
    destinationSelect.value = temp;
    updateNavigationUI();
  });

  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      mapClickTarget = btn.dataset.mode;
    });
  });

  document.addEventListener("medilink:map-location-selected", (event) => {
    if (event.detail) {
      handleMapClick(event.detail, event.detail.target);
    }
  });

  window.MediLinkNavigation = {
    handleMapClick,
    setOrigin: (id) => handleMapClick(id, "origin"),
    setDestination: (id) => handleMapClick(id, "destination"),
    getLocations: () => ({ ...LOCATIONS })
  };

  populateSelects();
  updateNavigationUI();
})();
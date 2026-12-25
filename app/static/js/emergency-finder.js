(function () {
  "use strict";

  const radios = Array.from(
    document.querySelectorAll(
      'input[name="facility"][data-detail-target], input[name="facility"][data-detail-id]'
    )
  );
  const details = Array.from(
    document.querySelectorAll(".detail[data-detail-id], [data-detail-panel]")
  );

  if (radios.length && details.length) {
    const detailTarget = (radio) =>
      radio.dataset.detailTarget ||
      radio.dataset.detailId ||
      radio.getAttribute("data-detail-id") ||
      "";
    const detailId = (panel) =>
      panel.dataset.detailId ||
      panel.dataset.detailPanel ||
      panel.getAttribute("data-detail-panel") ||
      panel.id;

    const showDetail = (radio) => {
      const targetId = detailTarget(radio);

      details.forEach((panel) => {
        const isActive = detailId(panel) === targetId;
        panel.classList.toggle("is-active", isActive);
        panel.hidden = !isActive;
      });
    };

    radios.forEach((radio) => {
      radio.addEventListener("change", () => {
        if (radio.checked) showDetail(radio);
      });
    });

    const initial = radios.find((radio) => radio.checked) || radios[0];
    showDetail(initial);
  }

  const form = document.getElementById("finderFilterForm");
  const carePicker = document.getElementById("careTypePicker");
  const locationBtn = document.getElementById("useLocationBtn");
  const locationNote = document.getElementById("finderLocationNote");
  const latInput = document.getElementById("finderLat");
  const lngInput = document.getElementById("finderLng");

  const submitFilters = () => {
    if (!form) return;
    if (typeof form.requestSubmit === "function") {
      form.requestSubmit();
    } else {
      form.submit();
    }
  };

  if (form) {
    const searchInput = document.getElementById("finderSearchInput");
    if (searchInput) {
      searchInput.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          submitFilters();
        }
      });
    }

    form
      .querySelectorAll('select, input[type="checkbox"]')
      .forEach((control) => control.addEventListener("change", submitFilters));
  }

  if (carePicker) {
    document.addEventListener("click", (event) => {
      if (carePicker.open && !carePicker.contains(event.target)) {
        carePicker.open = false;
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && carePicker.open) {
        carePicker.open = false;
        carePicker.querySelector("summary")?.focus();
      }
    });
  }

  if (!form || !locationBtn || !latInput || !lngInput) return;

  const locationLabel = locationBtn.querySelector("span");

  locationBtn.addEventListener("click", async () => {
    if (!window.MediLink || typeof window.MediLink.getUserLocation !== "function") {
      if (locationNote) {
        locationNote.textContent =
          "Location is unavailable in this browser. Showing the Kathmandu area.";
      }
      return;
    }

    locationBtn.disabled = true;
    if (locationLabel) locationLabel.textContent = "Locating...";
    if (locationNote) locationNote.textContent = "Finding your location...";

    try {
      const coords = await window.MediLink.getUserLocation();
      latInput.value = coords.latitude.toFixed(6);
      lngInput.value = coords.longitude.toFixed(6);
      if (locationNote) locationNote.textContent = "Distances from your location";

      submitFilters();
    } catch (error) {
      locationBtn.disabled = false;
      if (locationLabel) locationLabel.textContent = "Use my location";
      if (locationNote) {
        locationNote.textContent =
          "Location access was not available. Showing the Kathmandu area.";
      }
    }
  });
})();

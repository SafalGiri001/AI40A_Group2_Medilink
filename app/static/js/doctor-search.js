(() => {
  const input = document.getElementById("q");
  const suggestions = document.getElementById("suggestions");
  const specialtySelect = document.getElementById("specialty");
  const list = document.getElementById("doctorList");
  const resultCount = document.getElementById("resultCount");
  const emptyState = document.getElementById("emptyState");
  const form = document.getElementById("doctorSearchForm");
  const skeleton = document.getElementById("doctorSkeleton");
  const availableToggle = document.getElementById("availableOnlyToggle");

  if (!input || !list) return;

  const cards = Array.from(list.querySelectorAll(".doctor-card"));
  const ui = window.MediLink;

  const reducedMotion = () =>
    (ui && typeof ui.prefersReducedMotion === "function" && ui.prefersReducedMotion()) ||
    (typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  let availableOnly = false;
  let filterTimer = null;

  function openSuggestions() {
    if (!suggestions) return;
    if (ui && ui.showAnimated) ui.showAnimated(suggestions);
    else suggestions.hidden = false;
  }

  function closeSuggestions() {
    if (!suggestions || suggestions.hidden) return;
    if (suggestions.classList.contains("is-closing")) return;
    if (ui && ui.hideAnimated) ui.hideAnimated(suggestions);
    else suggestions.hidden = true;
  }

  function setSkeleton(show) {
    if (!skeleton) return;
    skeleton.hidden = !show;
    list.classList.toggle("is-swapping", show);
    list.setAttribute("aria-busy", show ? "true" : "false");
  }

  function restartReveal() {
    list.classList.remove("is-updating", "is-revealing");
    void list.offsetWidth; // force a reflow so the reveal replays on every update
    list.classList.add("is-updating", "is-revealing");
  }

  function updateResultCount(visible, animate) {
    if (!resultCount) return;
    resultCount.textContent = `${visible} doctor${visible === 1 ? "" : "s"} found`;
    if (!animate || reducedMotion()) return;
    resultCount.classList.remove("is-ticking");
    void resultCount.offsetWidth;
    resultCount.classList.add("is-ticking");
  }

  function matchesFilters(card) {
    const terms = input.value
      .trim()
      .toLowerCase()
      .split(/\s+/)
      .filter(Boolean);
    const haystack = (card.dataset.search || card.dataset.name || "").toLowerCase();
    const matchesTerm = terms.every((term) => haystack.includes(term));
    const specialty = specialtySelect ? specialtySelect.value : "";
    const cardSpecialties = (card.dataset.specialties || card.dataset.specialty || "")
      .split("|")
      .map((value) => value.trim().toLowerCase())
      .filter(Boolean);
    const matchesSpecialty =
      !specialty || cardSpecialties.includes(specialty.trim().toLowerCase());
    const matchesAvailability = !availableOnly || card.dataset.available === "true";
    return matchesTerm && matchesSpecialty && matchesAvailability;
  }

  function applyFilters(options = {}) {
    if (filterTimer) {
      clearTimeout(filterTimer);
      filterTimer = null;
    }
    setSkeleton(false);

    let visible = 0;
    cards.forEach((card) => {
      const matches = matchesFilters(card);
      card.hidden = !matches;
      if (matches) {
        card.style.setProperty("--reveal-index", String(visible));
        visible += 1;
      }
    });

    updateResultCount(visible, options.animate !== false);
    if (emptyState) emptyState.hidden = visible > 0;
    if (options.reveal !== false) restartReveal();
    return visible;
  }

  function queueLiveFilter() {
    if (filterTimer) clearTimeout(filterTimer);
    filterTimer = setTimeout(() => {
      filterTimer = null;
      applyFilters({ animate: true, reveal: true });
    }, 130);
  }

  if (specialtySelect) {
    specialtySelect.addEventListener("change", () => {
      applyFilters({ animate: true, reveal: true });
    });
  }

  if (availableToggle) {
    availableToggle.addEventListener("click", () => {
      availableOnly = !availableOnly;
      availableToggle.setAttribute("aria-pressed", String(availableOnly));
      availableToggle.classList.toggle("is-active", availableOnly);
      applyFilters({ animate: true, reveal: true });
    });
  }

  function showCard(card) {
    if (card.hidden) {
      if (specialtySelect) specialtySelect.value = "";
      availableOnly = false;
      if (availableToggle) {
        availableToggle.setAttribute("aria-pressed", "false");
        availableToggle.classList.remove("is-active");
      }
      applyFilters({ animate: false, reveal: false });
    }

    closeSuggestions();
    card.scrollIntoView({
      behavior: reducedMotion() ? "auto" : "smooth",
      block: "center",
    });
    card.classList.add("is-highlighted");
    setTimeout(() => card.classList.remove("is-highlighted"), 1600);
  }

  function renderSuggestions() {
    if (!suggestions) return;
    const term = input.value.trim().toLowerCase();
    suggestions.replaceChildren();

    if (!term) {
      closeSuggestions();
      return;
    }

    const terms = term.split(/\s+/).filter(Boolean);
    const matches = cards.filter((card) => {
      const haystack = (card.dataset.search || card.dataset.name).toLowerCase();
      return terms.every((word) => haystack.includes(word));
    });

    if (matches.length === 0) {
      const empty = document.createElement("li");
      empty.className = "suggestion-empty";
      empty.textContent = "No doctors found";
      suggestions.append(empty);
      openSuggestions();
      return;
    }

    matches.forEach((card) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "suggestion";
      button.textContent = card.querySelector("h2").textContent;
      button.addEventListener("click", () => showCard(card));
      item.append(button);
      suggestions.append(item);
    });

    openSuggestions();
  }

  input.addEventListener("input", () => {
    renderSuggestions();
    queueLiveFilter();
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeSuggestions();
    }
  });

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".search-field")) closeSuggestions();
  });

  if (form) {
    form.addEventListener("submit", () => {
      closeSuggestions();
      setSkeleton(true);
    });
  }

  /* Saved doctors persist locally so the heart survives reloads. */
  const FAVORITES_KEY = "medilink.favoriteDoctors";
  const favorites = (() => {
    try {
      const raw = window.localStorage.getItem(FAVORITES_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return new Set(Array.isArray(parsed) ? parsed.map(String) : []);
    } catch (error) {
      return new Set();
    }
  })();

  function persistFavorites() {
    try {
      window.localStorage.setItem(
        FAVORITES_KEY,
        JSON.stringify(Array.from(favorites))
      );
    } catch (error) {
      // Storage can be unavailable in private mode; keep the in-page state.
    }
  }

  function syncFavorite(button) {
    const id = button.dataset.favoriteDoctor;
    const saved = favorites.has(id);
    const name = button.dataset.doctorName || "doctor";
    button.classList.toggle("is-saved", saved);
    button.setAttribute("aria-pressed", String(saved));
    button.setAttribute(
      "aria-label",
      saved ? `Remove ${name} from saved doctors` : `Save ${name}`
    );
  }

  document.querySelectorAll("[data-favorite-doctor]").forEach((button) => {
    syncFavorite(button);
    button.addEventListener("click", () => {
      const id = button.dataset.favoriteDoctor;
      if (!id) return;
      if (favorites.has(id)) favorites.delete(id);
      else favorites.add(id);
      persistFavorites();
      syncFavorite(button);
      if (ui && typeof ui.toast === "function") {
        const name = button.dataset.doctorName || "Doctor";
        const saved = favorites.has(id);
        ui.toast(
          saved ? `${name} saved to your doctors` : `${name} removed from saved doctors`,
          { type: saved ? "success" : "info", duration: 2600 }
        );
      }
      if (!reducedMotion()) {
        button.classList.remove("is-pop");
        void button.offsetWidth;
        button.classList.add("is-pop");
      }
    });
    button.addEventListener("animationend", () => {
      button.classList.remove("is-pop");
    });
  });

  applyFilters({ animate: false, reveal: true });
})();

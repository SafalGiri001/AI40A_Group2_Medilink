(() => {
  const input = document.getElementById("q");
  const suggestions = document.getElementById("suggestions");
  const specialtySelect = document.getElementById("specialty");
  const list = document.getElementById("doctorList");
  const resultCount = document.getElementById("resultCount");
  const emptyState = document.getElementById("emptyState");

  if (!input || !list) return;

  const cards = Array.from(list.querySelectorAll(".doctor-card"));

  function restartFade() {
    list.classList.remove("is-updating");
    void list.offsetWidth; // force a reflow so the fade replays on every update
    list.classList.add("is-updating");
  }

  function applySpecialtyFilter() {
    const specialty = specialtySelect.value;
    let visible = 0;

    cards.forEach((card) => {
      const matches = !specialty || card.dataset.specialty === specialty;
      card.hidden = !matches;
      if (matches) visible += 1;
    });

    resultCount.textContent = `${visible} doctor${visible === 1 ? "" : "s"} found`;
    emptyState.hidden = visible > 0;
    restartFade();
  }

  specialtySelect.addEventListener("change", applySpecialtyFilter);

  function showCard(card) {
    if (card.hidden) {
      specialtySelect.value = "";
      applySpecialtyFilter();
    }

    suggestions.hidden = true;
    card.scrollIntoView({ behavior: "smooth", block: "center" });
    card.classList.add("is-highlighted");
    setTimeout(() => card.classList.remove("is-highlighted"), 1600);
  }

  function renderSuggestions() {
    const term = input.value.trim().toLowerCase();
    suggestions.replaceChildren();

    if (!term) {
      suggestions.hidden = true;
      return;
    }

    const matches = cards.filter((card) => card.dataset.name.includes(term));

    if (matches.length === 0) {
      const empty = document.createElement("li");
      empty.className = "suggestion-empty";
      empty.textContent = "No doctors found";
      suggestions.append(empty);
      suggestions.hidden = false;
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

    suggestions.hidden = false;
  }

  input.addEventListener("input", renderSuggestions);

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".search-field")) suggestions.hidden = true;
  });
})();

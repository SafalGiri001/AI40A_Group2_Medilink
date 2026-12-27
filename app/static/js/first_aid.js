let activeCategory = "all";

function applyFilters() {
    const input = document.getElementById("searchInput");
    const query = input ? input.value.toLowerCase().trim() : "";
    const cards = document.querySelectorAll(".guide-card");
    let visibleCount = 0;

    cards.forEach(card => {
        const matchesCategory =
            activeCategory === "all" || card.dataset.category === activeCategory;
        const matchesSearch = card.innerText.toLowerCase().includes(query);
        const show = matchesCategory && matchesSearch;

        card.style.display = show ? "block" : "none";
        if (show) visibleCount += 1;
    });

    const noResults = document.getElementById("noResults");
    if (noResults) {
        noResults.hidden = visibleCount > 0;
    }
}

function searchTopics() {
    applyFilters();
}

function filterCategory(category) {
    activeCategory = category || "all";
    applyFilters();

    const guides = document.getElementById("guides");
    if (guides) {
        guides.scrollIntoView({ behavior: window.MediLink?.scrollBehavior?.() ?? "smooth" });
    }
}

document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-filter]").forEach(button => {
        button.addEventListener("click", function () {
            filterCategory(this.dataset.filter);
        });
    });

    const searchButton = document.getElementById("searchButton");
    if (searchButton) {
        searchButton.addEventListener("click", searchTopics);
    }

    const searchInput = document.getElementById("searchInput");
    if (searchInput) {
        searchInput.addEventListener("input", searchTopics);
    }
});
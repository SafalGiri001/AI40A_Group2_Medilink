const container = document.getElementById("sectionsContainer");
const searchInput = document.getElementById("searchInput");
const escapeHtml = window.MediLink.escapeHtml;
let emergencyData = [];

function renderSkeleton() {
  const cards = Array.from({ length: 3 }, () => `
    <div class="card skeleton-card" aria-hidden="true">
      <div class="skeleton skeleton-line skeleton-line-lg"></div>
      <div class="skeleton skeleton-line"></div>
      <div class="skeleton skeleton-line skeleton-line-sm"></div>
      <div class="skeleton skeleton-pill"></div>
    </div>
  `).join("");

  container.setAttribute("aria-busy", "true");
  container.innerHTML = Array.from({ length: 2 }, () => `
    <section class="section skeleton-section" aria-hidden="true">
      <div class="skeleton skeleton-title"></div>
      <div class="grid">${cards}</div>
    </section>
  `).join("");
}

function renderContacts(filter = "") {
  const query = filter.toLowerCase();
  container.removeAttribute("aria-busy");
  container.innerHTML = "";

  emergencyData.forEach(group => {
    const filtered = group.items.filter(
      item =>
        item.title.toLowerCase().includes(query) ||
        item.desc.toLowerCase().includes(query) ||
        item.phone.includes(query)
    );

    if (filtered.length > 0) {
      const section = document.createElement("section");
      section.className = "section";
      section.innerHTML = `
        <h2>${escapeHtml(group.category)}</h2>
        <div class="grid">
          ${filtered
            .map(
              item => `
            <div class="card">
              <h3>${escapeHtml(item.title)}</h3>
              <p>${escapeHtml(item.desc)}</p>
              <a href="tel:${escapeHtml(item.phone)}" class="call-btn">
                <i data-lucide="phone"></i> Call ${escapeHtml(item.phone)}
              </a>
            </div>
          `
            )
            .join("")}
        </div>
      `;
      container.appendChild(section);
    }
  });

  // Render Lucide icons for newly created elements without failing offline
  if (window.MediLink) window.MediLink.initIcons();
}

function showLoadError() {
  container.removeAttribute("aria-busy");
  container.innerHTML =
    '<p class="contacts-error">Could not load emergency contacts. Please try again.</p>';
}

async function loadContacts() {
  renderSkeleton();

  try {
    const res = await fetch("/api/emergency-contacts");
    if (!res.ok) throw new Error(`Request failed: ${res.status}`);
    emergencyData = await res.json();
    renderContacts();
  } catch (err) {
    showLoadError();
  }
}

// Live search filtering
searchInput.addEventListener("input", e => renderContacts(e.target.value));

loadContacts();

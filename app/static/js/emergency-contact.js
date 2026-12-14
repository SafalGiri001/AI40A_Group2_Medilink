const container = document.getElementById("sectionsContainer");
const searchInput = document.getElementById("searchInput");
const escapeHtml = window.MediLink.escapeHtml;
let emergencyData = [];

function renderContacts(filter = "") {
  const query = filter.toLowerCase();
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
  container.innerHTML =
    '<p class="contacts-error">Could not load emergency contacts. Please try again.</p>';
}

async function loadContacts() {
  container.innerHTML = '<p class="contacts-loading">Loading emergency contacts…</p>';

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

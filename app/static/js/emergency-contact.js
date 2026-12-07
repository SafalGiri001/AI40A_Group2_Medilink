const emergencyData = [
  {
    category: "Ambulance Services",
    items: [
      { title: "National Ambulance Service", desc: "24/7 emergency medical transport", phone: "102" },
      { title: "Red Cross Ambulance", desc: "Emergency and medical transport", phone: "4228094" },
      { title: "Air Rescue Ambulance", desc: "Critical air rescue and transport", phone: "1142" }
    ]
  },
  {
    category: "Emergency & Trauma Care",
    items: [
      { title: "Emergency Trauma Center", desc: "Acute trauma and surgical care", phone: "4221119" },
      { title: "24/7 Cardiac Emergency", desc: "Immediate cardiac care and support", phone: "4412505" },
      { title: "Pediatric Emergency Ward", desc: "Specialized pediatric urgent care", phone: "4411550" }
    ]
  },
  {
    category: "Blood & Poison Control",
    items: [
      { title: "Central Blood Bank", desc: "24/7 blood and plasma services", phone: "4288485" },
      { title: "Poison Control Helpline", desc: "Emergency poison and toxicity support", phone: "1166" },
      { title: "24/7 Medical Helpline", desc: "Instant medical advice and support", phone: "1115" }
    ]
  }
];

const container = document.getElementById("sectionsContainer");
const searchInput = document.getElementById("searchInput");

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
        <h2>${group.category}</h2>
        <div class="grid">
          ${filtered
            .map(
              item => `
            <div class="card">
              <h3>${item.title}</h3>
              <p>${item.desc}</p>
              <a href="tel:${item.phone}" class="call-btn">
                <i data-lucide="phone"></i> Call ${item.phone}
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

  // Render Lucide icons for newly created elements
  lucide.createIcons();
}

// Initial render
renderContacts();

// Live search filtering
searchInput.addEventListener("input", e => renderContacts(e.target.value));

// Load user profile dynamically
function loadUserProfile() {
  const user = JSON.parse(localStorage.getItem("medilink_user")) || { name: "Guest User" };
  const parts = user.name.trim().split(" ");
  const initials = parts.length > 1 ? parts[0][0] + parts[parts.length - 1][0] : user.name.slice(0, 2);

  document.getElementById("userName").textContent = user.name;
  document.getElementById("userAvatar").textContent = initials.toUpperCase();
}

loadUserProfile();
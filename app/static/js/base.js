/* Shared helpers available on every page as window.MediLink. */
(function (global) {
  "use strict";

  const MediLink = {
    /* Re-run lucide after injecting markup that contains data-lucide icons. */
    initIcons() {
      if (global.lucide) global.lucide.createIcons();
    },

    /* Straight-line distance between two coordinates, in kilometres. */
    haversineKm(lat1, lng1, lat2, lng2) {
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
    },

    /* Route distance in metres -> "1.2 km". */
    formatKm(meters) {
      return `${(meters / 1000).toFixed(1)} km`;
    },

    /* Route duration in seconds -> "5 min" or "1 hr 20 min". */
    formatEta(seconds) {
      const mins = Math.max(1, Math.round(seconds / 60));
      if (mins < 60) return `${mins} min`;
      const hours = Math.floor(mins / 60);
      const remMins = mins % 60;
      return remMins ? `${hours} hr ${remMins} min` : `${hours} hr`;
    },

    /* Promise wrapper around the geolocation callback API. */
    getUserLocation(options) {
      return new Promise((resolve, reject) => {
        if (!navigator.geolocation) {
          reject(new Error("unsupported"));
          return;
        }
        navigator.geolocation.getCurrentPosition(
          (position) =>
            resolve({
              latitude: position.coords.latitude,
              longitude: position.coords.longitude,
            }),
          reject,
          Object.assign(
            { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
            options
          )
        );
      });
    },

    /* Escape text before inserting it into innerHTML. */
    escapeHtml(value) {
      return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    },
  };

  global.MediLink = MediLink;

  /* Slide the sidebar in and out from the hamburger button. */
  function initSidebar() {
    const button = document.getElementById("hamburgerBtn");
    const sidebar = document.getElementById("siteSidebar");
    const overlay = document.getElementById("sidebarOverlay");

    if (!button || !sidebar || !overlay) return;

    function setOpen(isOpen) {
      button.classList.toggle("is-open", isOpen);
      sidebar.classList.toggle("is-open", isOpen);
      overlay.classList.toggle("is-open", isOpen);
      button.setAttribute("aria-expanded", String(isOpen));
      button.setAttribute("aria-label", isOpen ? "Close menu" : "Open menu");
      sidebar.setAttribute("aria-hidden", String(!isOpen));
    }

    button.addEventListener("click", () => {
      setOpen(!sidebar.classList.contains("is-open"));
    });

    document.addEventListener("click", (event) => {
      if (!sidebar.classList.contains("is-open")) return;
      if (sidebar.contains(event.target) || button.contains(event.target)) return;
      setOpen(false);
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && sidebar.classList.contains("is-open")) {
        setOpen(false);
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    MediLink.initIcons();
    initSidebar();
  });
})(window);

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

    /* Route distance in metres -> "850 m" under 1 km, otherwise "1.2 km". */
    formatDistance(meters) {
      const value = Number(meters);
      if (!Number.isFinite(value)) return "Not available";
      if (value < 1000) return `${Math.round(value)} m`;
      return `${(value / 1000).toFixed(1)} km`;
    },

    /* Route distance in metres. Kept as the shared name used by the map. */
    formatKm(meters) {
      return MediLink.formatDistance(meters);
    },

    /* Route duration in seconds -> "45 min" or "2 h 10 min". */
    formatEta(seconds) {
      const mins = Math.max(1, Math.round(seconds / 60));
      if (mins < 60) return `${mins} min`;
      const hours = Math.floor(mins / 60);
      const remMins = mins % 60;
      return remMins ? `${hours} h ${remMins} min` : `${hours} h`;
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


  document.addEventListener("DOMContentLoaded", () => {
    MediLink.initIcons();

    const dismissFlash = (flash) => {
      if (!flash.isConnected || flash.classList.contains("is-leaving")) return;
      const stack = flash.parentElement;
      let removed = false;
      const finish = () => {
        if (removed) return;
        removed = true;
        flash.remove();
        if (stack && !stack.querySelector(".flash")) {
          stack.remove();
        }
      };
      const onAnimationEnd = (event) => {
        if (event.target !== flash) return;
        flash.removeEventListener("animationend", onAnimationEnd);
        finish();
      };
      flash.classList.add("is-leaving");
      flash.addEventListener("animationend", onAnimationEnd);
      window.setTimeout(() => {
        flash.removeEventListener("animationend", onAnimationEnd);
        finish();
      }, 280);
    };

    document.querySelectorAll(".flash").forEach((flash) => {
      const closeButton = flash.querySelector("[data-dismiss-flash]");
      if (closeButton) {
        closeButton.addEventListener("click", () => dismissFlash(flash));
      }
      setTimeout(() => {
        if (flash.isConnected) dismissFlash(flash);
      }, 5000);
    });
  });
})(window);

document.addEventListener("DOMContentLoaded", () => {
  const params = new URLSearchParams(window.location.search);
  const rawLat = params.get("lat");
  const rawLng = params.get("lng");

  if (rawLat === null || rawLng === null) {
    return;
  }

  const lat = Number.parseFloat(rawLat);
  const lng = Number.parseFloat(rawLng);
  const validLat = Number.isFinite(lat) && lat >= -90 && lat <= 90;
  const validLng = Number.isFinite(lng) && lng >= -180 && lng <= 180;

  if (!validLat || !validLng) {
    return;
  }

  window.medilinkTargetCoords = { lat, lng };
  if (typeof window.focusMapLocation === "function") {
    window.focusMapLocation(lat, lng);
  }
});
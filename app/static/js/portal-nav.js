/* Portal navigation toggle: drawer on small screens, collapsible rail on desktop. */
(function () {
  "use strict";

  const MOBILE_QUERY = "(max-width: 820px)";

  const button = document.getElementById("portalMenuButton");
  const sidebar = document.getElementById("portalSidebar");
  const overlay = document.getElementById("portalOverlay");

  if (!button || !sidebar || !overlay) return;

  const mobile = window.matchMedia(MOBILE_QUERY);

  const isMobile = () => mobile.matches;

  const isExpanded = () =>
    isMobile()
      ? sidebar.classList.contains("is-open")
      : !sidebar.classList.contains("is-collapsed");

  function setExpanded(expanded) {
    const drawer = isMobile();
    sidebar.classList.toggle("is-open", drawer && expanded);
    sidebar.classList.toggle("is-collapsed", !drawer && !expanded);
    overlay.classList.toggle("is-open", drawer && expanded);
    button.classList.toggle("is-open", expanded);
    button.setAttribute("aria-expanded", String(expanded));
  }

  button.addEventListener("click", () => setExpanded(!isExpanded()));

  mobile.addEventListener("change", () => setExpanded(!isMobile()));

  setExpanded(!isMobile());
})();

/* Portal navigation toggle: drawer on small screens, collapsible rail on desktop. */
(function () {
  "use strict";

  const MOBILE_QUERY = "(max-width: 820px)";
  const OPEN_LABEL = "Close navigation menu";
  const CLOSED_LABEL = "Open navigation menu";

  const button = document.getElementById("portalMenuButton");
  const sidebar = document.getElementById("portalSidebar");
  const overlay = document.getElementById("portalOverlay");

  if (!button || !sidebar || !overlay) return;

  /* The top bar stays interactive while the drawer is open, so only the page
     content behind the overlay is made inert. */
  const background = document.querySelectorAll(
    ".portal-body > main, .portal-body > .page-footer"
  );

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
    button.setAttribute("aria-label", expanded ? OPEN_LABEL : CLOSED_LABEL);

    document.body.classList.toggle("nav-locked", drawer && expanded);
    background.forEach((node) =>
      drawer && expanded
        ? node.setAttribute("inert", "")
        : node.removeAttribute("inert")
    );
  }

  /* Focus enters the drawer on open so the first destination is the next tab
     stop, and returns to the toggle when the drawer is dismissed. */
  function openDrawer() {
    setExpanded(true);
    const firstLink = sidebar.querySelector(".sidebar-link");
    if (firstLink) firstLink.focus();
  }

  function closeDrawer(returnFocus) {
    setExpanded(false);
    if (returnFocus) button.focus();
  }

  const isDrawerOpen = () => isMobile() && isExpanded();

  button.addEventListener("click", () => {
    if (!isMobile()) {
      setExpanded(!isExpanded());
    } else if (isExpanded()) {
      closeDrawer(true);
    } else {
      openDrawer();
    }
  });

  overlay.addEventListener("click", () => {
    if (isDrawerOpen()) closeDrawer(true);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && isDrawerOpen()) closeDrawer(true);
  });

  /* Choosing a destination dismisses the drawer so the next page is not left
     with an overlay covering it. */
  sidebar.addEventListener("click", (event) => {
    if (isDrawerOpen() && event.target.closest("a[href]")) closeDrawer(false);
  });

  mobile.addEventListener("change", () => setExpanded(!isMobile()));

  setExpanded(!isMobile());
})();

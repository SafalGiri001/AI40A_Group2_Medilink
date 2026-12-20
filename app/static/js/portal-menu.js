/* Portal menu: the desktop handle collapses the rail, and on mobile the header
   hamburger opens the sidebar as a drawer. */
(function () {
  "use strict";

  const STORAGE_KEY = "medilink.menu.open";
  const MOBILE_QUERY = "(max-width: 767px)";

  const menu = document.getElementById("portalMenu");
  const handle = document.getElementById("portalMenuHandle");
  const toggle = document.getElementById("portalMenuToggle");
  const closeButton = document.getElementById("portalMenuClose");
  const backdrop = document.getElementById("portalBackdrop");
  const shell = document.querySelector(".portal-shell");

  if (!menu || !handle) return;

  const mobile = window.matchMedia(MOBILE_QUERY);

  /* Storage is unavailable in some privacy modes; the menu still works
     without it, it just stops remembering the choice. */
  function readStored() {
    try {
      const stored = window.localStorage.getItem(STORAGE_KEY);
      return stored === null ? null : stored === "true";
    } catch (error) {
      return null;
    }
  }

  function store(open) {
    try {
      window.localStorage.setItem(STORAGE_KEY, String(open));
    } catch (error) {
      /* Nothing to do: the toggle already took effect on screen. */
    }
  }

  function setOpen(open) {
    menu.classList.toggle("is-collapsed", !open);
    if (shell) shell.classList.toggle("is-collapsed", !open);
    handle.setAttribute("aria-expanded", String(open));
    handle.setAttribute(
      "aria-label",
      open ? "Collapse navigation menu" : "Expand navigation menu"
    );
  }

  function setMobileOpen(open) {
    menu.classList.toggle("is-open", open);
    if (shell) shell.classList.toggle("is-open", open);
    if (toggle) {
      toggle.setAttribute("aria-expanded", String(open));
      toggle.setAttribute(
        "aria-label",
        open ? "Close navigation menu" : "Open navigation menu"
      );
    }
  }

  handle.addEventListener("click", () => {
    const open = menu.classList.contains("is-collapsed");
    setOpen(open);
    store(open);
  });

  if (toggle) {
    toggle.addEventListener("click", () => {
      setMobileOpen(!menu.classList.contains("is-open"));
    });
  }
  if (closeButton) {
    closeButton.addEventListener("click", () => setMobileOpen(false));
  }
  if (backdrop) {
    backdrop.addEventListener("click", () => setMobileOpen(false));
  }
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && menu.classList.contains("is-open")) {
      setMobileOpen(false);
    }
  });

  function applyViewport() {
    setMobileOpen(false);
    if (mobile.matches) {
      setOpen(true);
      return;
    }
    const stored = readStored();
    setOpen(stored === null ? true : stored);
  }

  applyViewport();
  if (mobile.addEventListener) {
    mobile.addEventListener("change", applyViewport);
  } else if (mobile.addListener) {
    mobile.addListener(applyViewport);
  }
})();

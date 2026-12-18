/* Sliding portal menu: the handle toggles it and the choice survives page loads. */
(function () {
  "use strict";

  const STORAGE_KEY = "medilink.menu.open";
  const NARROW_QUERY = "(max-width: 820px)";

  const menu = document.getElementById("portalMenu");
  const handle = document.getElementById("portalMenuHandle");
  const backdrop = document.getElementById("portalBackdrop");

  if (!menu || !handle) return;

  const narrow = window.matchMedia(NARROW_QUERY);
  const menuSections = menu.querySelectorAll(".menu-nav, .menu-footer");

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
    handle.setAttribute("aria-expanded", String(open));
    handle.setAttribute(
      "aria-label",
      open ? "Collapse navigation menu" : "Expand navigation menu"
    );
    /* On narrow screens the closed drawer is off-canvas, so keep its links
       out of the tab order until it is opened. */
    const hidden = narrow.matches && !open;
    menuSections.forEach((section) => {
      section.inert = hidden;
    });
    if (backdrop) {
      backdrop.hidden = !(narrow.matches && open);
    }
    document.body.classList.toggle("portal-drawer-open", narrow.matches && open);
  }

  handle.addEventListener("click", () => {
    const open = menu.classList.contains("is-collapsed");
    setOpen(open);
    store(open);
  });

  if (backdrop) {
    backdrop.addEventListener("click", () => {
      setOpen(false);
      store(false);
    });
  }

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !narrow.matches) return;
    if (menu.classList.contains("is-collapsed")) return;
    setOpen(false);
    store(false);
    handle.focus();
  });

  document.addEventListener("click", (event) => {
    if (!narrow.matches) return;
    if (menu.classList.contains("is-collapsed")) return;
    if (menu.contains(event.target)) return;
    setOpen(false);
    store(false);
  });

  narrow.addEventListener("change", () => {
    setOpen(!menu.classList.contains("is-collapsed"));
  });

  const stored = readStored();
  setOpen(stored === null ? !narrow.matches : stored);
})();

/* Sliding portal menu: the handle toggles it and the choice survives page loads. */
(function () {
  "use strict";

  const STORAGE_KEY = "medilink.menu.open";
  const NARROW_QUERY = "(max-width: 820px)";

  const menu = document.getElementById("portalMenu");
  const handle = document.getElementById("portalMenuHandle");
  const shell = document.querySelector(".portal-shell");

  if (!menu || !handle) return;

  const narrow = window.matchMedia(NARROW_QUERY);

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

  handle.addEventListener("click", () => {
    const open = menu.classList.contains("is-collapsed");
    setOpen(open);
    store(open);
  });

  const stored = readStored();
  setOpen(stored === null ? !narrow.matches : stored);
})();

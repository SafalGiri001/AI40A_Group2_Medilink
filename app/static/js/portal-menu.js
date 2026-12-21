/* Floating portal menu: collapse state, moving active marker, tooltips,
   animated hamburger, and the mobile bottom navigation sync. */
(function () {
  "use strict";

  const STORAGE_KEY = "medilink.menu.open";
  const INDICATOR_KEY = "medilink.menu.indicator";
  const BOTTOM_INDICATOR_KEY = "medilink.bottom.indicator";
  const NARROW_QUERY = "(max-width: 820px)";
  const REDUCED_QUERY = "(prefers-reduced-motion: reduce)";

  const menu = document.getElementById("portalMenu");
  const handle = document.getElementById("portalMenuHandle");
  const toggle = document.getElementById("portalNavToggle");
  const backdrop = document.getElementById("portalBackdrop");
  const menuIndicator = document.getElementById("portalMenuIndicator");
  const bottomNav = document.getElementById("portalBottomNav");
  const bottomIndicator = document.getElementById("portalBottomIndicator");

  if (!menu || !handle) return;

  const narrow = window.matchMedia(NARROW_QUERY);
  const reduced = window.matchMedia(REDUCED_QUERY);
  const menuSections = menu.querySelectorAll(".menu-nav, .menu-footer");
  const nav = menu.querySelector(".menu-nav");
  const links = Array.from(menu.querySelectorAll(".menu-link"));
  const bottomLinks = bottomNav
    ? Array.from(bottomNav.querySelectorAll(".bottom-nav-link"))
    : [];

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

  function readSession(key) {
    try {
      const value = window.sessionStorage.getItem(key);
      if (value === null) return -1;
      const index = Number(value);
      return Number.isInteger(index) && index >= 0 ? index : -1;
    } catch (error) {
      return -1;
    }
  }

  function writeSession(key, value) {
    try {
      window.sessionStorage.setItem(key, String(value));
    } catch (error) {
      /* Indicator still works; it just won't glide across page loads. */
    }
  }

  function setOpen(open) {
    menu.classList.toggle("is-collapsed", !open);
    handle.setAttribute("aria-expanded", String(open));
    handle.setAttribute(
      "aria-label",
      open ? "Collapse navigation menu" : "Expand navigation menu"
    );
    if (toggle) {
      toggle.setAttribute("aria-expanded", String(open));
      toggle.setAttribute(
        "aria-label",
        open ? "Collapse navigation menu" : "Expand navigation menu"
      );
    }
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
    if (open) revealActiveLink();
  }

  /* Copy native titles into data attributes once script runs so the custom
     tooltip has text while the native delayed tooltip stays out of the way. */
  links.forEach((link) => {
    const title = link.getAttribute("title");
    if (title) {
      link.dataset.tooltip = title;
      if (!link.hasAttribute("aria-label")) {
        link.setAttribute("aria-label", title);
      }
      link.removeAttribute("title");
    }

    const placeTooltip = () => {
      const rect = link.getBoundingClientRect();
      link.style.setProperty("--tooltip-x", Math.round(rect.right + 12) + "px");
      link.style.setProperty(
        "--tooltip-y",
        Math.round(rect.top + rect.height / 2) + "px"
      );
    };

    link.addEventListener("pointerenter", placeTooltip);
    link.addEventListener("focus", placeTooltip);
  });

  function activeIndex(list) {
    return list.findIndex(
      (item) =>
        item.classList.contains("active") ||
        item.getAttribute("aria-current") === "page"
    );
  }

  function revealActiveLink() {
    if (!nav) return;
    const current = activeIndex(links);
    if (current === -1) return;
    const item = links[current];
    const navRect = nav.getBoundingClientRect();
    const itemRect = item.getBoundingClientRect();
    const top = itemRect.top - navRect.top + nav.scrollTop;
    const bottom = top + item.offsetHeight;
    if (top < nav.scrollTop || bottom > nav.scrollTop + nav.clientHeight) {
      nav.scrollTop = Math.max(
        0,
        top - (nav.clientHeight - item.offsetHeight) / 2
      );
    }
  }

  function centerWithin(item, container) {
    const itemRect = item.getBoundingClientRect();
    const containerRect = container.getBoundingClientRect();
    return (
      itemRect.top -
      containerRect.top +
      container.scrollTop +
      itemRect.height / 2
    );
  }

  function setMenuIndicatorY(value) {
    if (!menuIndicator) return;
    menuIndicator.style.transform = "translate3d(0, " + value + "px, 0)";
  }

  function positionMenuIndicator(previousIndex, animate) {
    if (!menuIndicator || !nav) return;
    const current = activeIndex(links);
    if (current === -1) {
      menuIndicator.classList.remove("is-ready");
      return;
    }

    const half = (menuIndicator.offsetHeight || 22) / 2;
    const targetY = centerWithin(links[current], nav) - half;
    const canGlide =
      animate &&
      !reduced.matches &&
      !document.hidden &&
      previousIndex >= 0 &&
      previousIndex < links.length;

    if (canGlide) {
      const startY = centerWithin(links[previousIndex], nav) - half;
      menuIndicator.style.transition = "none";
      setMenuIndicatorY(startY);
      void menuIndicator.offsetWidth;
      menuIndicator.style.removeProperty("transition");
      menuIndicator.classList.add("is-ready");
      window.requestAnimationFrame(() => setMenuIndicatorY(targetY));
      window.setTimeout(() => setMenuIndicatorY(targetY), 120);
    } else {
      setMenuIndicatorY(targetY);
      menuIndicator.classList.add("is-ready");
    }
    writeSession(INDICATOR_KEY, current);
  }

  function setBottomIndicatorX(value) {
    if (!bottomIndicator) return;
    bottomIndicator.style.transform = "translate3d(" + value + "px, 0, 0)";
  }

  function positionBottomIndicator(previousIndex, animate) {
    if (!bottomNav || !bottomIndicator) return;
    if (bottomNav.getClientRects().length === 0) return;
    const current = activeIndex(bottomLinks);
    if (current === -1) {
      bottomIndicator.classList.remove("is-ready");
      return;
    }

    const width = bottomIndicator.offsetWidth || 24;
    const navRect = bottomNav.getBoundingClientRect();
    const centerFor = (item) => {
      const rect = item.getBoundingClientRect();
      return rect.left - navRect.left + rect.width / 2 - width / 2;
    };
    const targetX = centerFor(bottomLinks[current]);
    const canGlide =
      animate &&
      !reduced.matches &&
      !document.hidden &&
      previousIndex >= 0 &&
      previousIndex < bottomLinks.length;

    if (canGlide) {
      bottomIndicator.style.transition = "none";
      setBottomIndicatorX(centerFor(bottomLinks[previousIndex]));
      void bottomIndicator.offsetWidth;
      bottomIndicator.style.removeProperty("transition");
      bottomIndicator.classList.add("is-ready");
      window.requestAnimationFrame(() => setBottomIndicatorX(targetX));
      window.setTimeout(() => setBottomIndicatorX(targetX), 120);
    } else {
      setBottomIndicatorX(targetX);
      bottomIndicator.classList.add("is-ready");
    }
    writeSession(BOTTOM_INDICATOR_KEY, current);
  }

  let refreshFrame = 0;
  function scheduleRefresh() {
    if (refreshFrame) return;
    refreshFrame = window.requestAnimationFrame(() => {
      refreshFrame = 0;
      positionMenuIndicator(-1, false);
      positionBottomIndicator(-1, false);
    });
  }

  function toggleMenu() {
    const open = menu.classList.contains("is-collapsed");
    setOpen(open);
    store(open);
  }

  handle.addEventListener("click", toggleMenu);
  if (toggle) {
    toggle.addEventListener("click", toggleMenu);
  }

  if (backdrop) {
    backdrop.addEventListener("click", () => {
      setOpen(false);
      store(false);
      if (toggle) toggle.focus();
    });
  }

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !narrow.matches) return;
    if (menu.classList.contains("is-collapsed")) return;
    setOpen(false);
    store(false);
    (toggle || handle).focus();
  });

  document.addEventListener("click", (event) => {
    if (!narrow.matches) return;
    if (menu.classList.contains("is-collapsed")) return;
    if (menu.contains(event.target)) return;
    if (toggle && toggle.contains(event.target)) return;
    setOpen(false);
    store(false);
  });

  narrow.addEventListener("change", () => {
    const stored = readStored();
    setOpen(narrow.matches ? false : stored === null ? true : stored);
    scheduleRefresh();
  });

  menu.addEventListener("transitionend", (event) => {
    if (event.target === menu && event.propertyName === "width") {
      scheduleRefresh();
    }
  });

  window.addEventListener("resize", scheduleRefresh);
  window.addEventListener("orientationchange", scheduleRefresh);
  window.addEventListener("load", scheduleRefresh);

  const stored = readStored();
  setOpen(narrow.matches ? false : stored === null ? true : stored);
  positionMenuIndicator(readSession(INDICATOR_KEY), true);
  positionBottomIndicator(readSession(BOTTOM_INDICATOR_KEY), true);
})();

/* Shared helpers available on every page as window.MediLink. */
(function (global) {
  "use strict";

  const focusableSelector = [
    "a[href]",
    "button:not([disabled])",
    "input:not([disabled]):not([type='hidden'])",
    "select:not([disabled])",
    "textarea:not([disabled])",
    "[tabindex]:not([tabindex='-1'])",
  ].join(",");

  /* Fallback timers mirror the shared CSS motion tokens for animationend misses. */
  const MOTION_FALLBACK_MS = { fast: 120, base: 200, slow: 300 };

  const hideTimers = new WeakMap();
  const overlayStates = new WeakMap();
  const overlayStack = [];
  let scrollLocks = 0;
  let previousBodyOverflow = "";

  const prefersReducedMotion = () =>
    typeof global.matchMedia === "function" &&
    global.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const focusableIn = (container) =>
    Array.from(container.querySelectorAll(focusableSelector)).filter(
      (node) =>
        !node.hidden &&
        node.getAttribute("aria-hidden") !== "true" &&
        (node.offsetWidth > 0 || node.offsetHeight > 0)
    );

  const lockBodyScroll = () => {
    if (scrollLocks === 0) {
      previousBodyOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
    }
    scrollLocks += 1;
  };

  const unlockBodyScroll = () => {
    scrollLocks = Math.max(0, scrollLocks - 1);
    if (scrollLocks === 0) {
      document.body.style.overflow = previousBodyOverflow;
    }
  };

  const MediLink = {
    /* Re-run lucide after injecting markup that contains data-lucide icons. */
    initIcons() {
      if (global.lucide) global.lucide.createIcons();
    },

    prefersReducedMotion,

    scrollBehavior() {
      return prefersReducedMotion() ? "auto" : "smooth";
    },

    /* Toggle a button's busy look while keeping its label and icon markup. */
    setLoading(element, loading) {
      if (!element) return;
      element.classList.toggle("is-loading", Boolean(loading));
      element.setAttribute("aria-busy", loading ? "true" : "false");
      if (element.tagName !== "BUTTON") return;
      if (loading) {
        if (!("mediLinkWasDisabled" in element.dataset)) {
          element.dataset.mediLinkWasDisabled = String(element.disabled);
        }
        element.disabled = true;
      } else if (element.dataset.mediLinkWasDisabled === "false") {
        element.disabled = false;
      }
    },

    /* Hide an element after its closing animation, with a small fallback. */
    hideAnimated(element) {
      if (!element || element.hidden) return Promise.resolve();
      const pending = hideTimers.get(element);
      if (pending) clearTimeout(pending);
      if (prefersReducedMotion()) {
        element.hidden = true;
        element.classList.remove("is-closing");
        return Promise.resolve();
      }
      element.classList.add("is-closing");
      return new Promise((resolve) => {
        let done = false;
        const finish = () => {
          if (done) return;
          done = true;
          hideTimers.delete(element);
          element.removeEventListener("animationend", onEnd);
          if (!element.classList.contains("is-closing")) {
            resolve();
            return;
          }
          element.hidden = true;
          element.classList.remove("is-closing");
          resolve();
        };
        const onEnd = (event) => {
          if (event.target === element) finish();
        };
        element.addEventListener("animationend", onEnd);
        hideTimers.set(element, setTimeout(finish, MOTION_FALLBACK_MS.fast));
      });
    },

    /* Show a dropdown/panel again, cancelling any in-flight closing motion. */
    showAnimated(element) {
      if (!element) return;
      const pending = hideTimers.get(element);
      if (pending) {
        clearTimeout(pending);
        hideTimers.delete(element);
      }
      element.classList.remove("is-closing");
      element.hidden = false;
    },

    /* Transient, accessible feedback message that stacks in the corner. */
    toast(message, options = {}) {
      const text = String(message ?? "").trim();
      if (!text) return null;

      let region = document.getElementById("toastRegion");
      if (!region) {
        region = document.createElement("div");
        region.id = "toastRegion";
        region.className = "toast-region";
        region.setAttribute("role", "region");
        region.setAttribute("aria-label", "Notifications");
        region.setAttribute("aria-live", "polite");
        document.body.appendChild(region);
      }

      const types = ["info", "success", "error", "warning"];
      const type = types.includes(options.type) ? options.type : "info";
      const requestedDuration = Number(options.duration);
      const duration = Number.isFinite(requestedDuration)
        ? Math.max(0, requestedDuration)
        : 4500;
      const icons = {
        success: "check-circle-2",
        error: "alert-circle",
        warning: "alert-triangle",
        info: "info",
      };

      const active = Array.from(region.querySelectorAll(".toast:not(.is-leaving)"));
      while (active.length >= 4) active.shift().remove();

      const toast = document.createElement("div");
      toast.className = `toast toast-${type}`;
      toast.setAttribute("role", type === "error" ? "alert" : "status");

      const iconWrap = document.createElement("span");
      iconWrap.className = "toast-icon";
      iconWrap.setAttribute("aria-hidden", "true");
      const icon = document.createElement("i");
      icon.setAttribute("data-lucide", options.icon || icons[type]);
      iconWrap.appendChild(icon);

      const body = document.createElement("div");
      body.className = "toast-body";
      if (options.title) {
        const heading = document.createElement("strong");
        heading.className = "toast-title";
        heading.textContent = String(options.title);
        body.appendChild(heading);
      }
      const copy = document.createElement("p");
      copy.className = "toast-message";
      copy.textContent = text;
      body.appendChild(copy);
      toast.append(iconWrap, body);

      const progress = document.createElement("span");
      progress.className = "toast-progress";
      progress.setAttribute("aria-hidden", "true");
      progress.hidden = duration === 0;
      progress.style.setProperty("--toast-duration", `${duration}ms`);
      toast.appendChild(progress);

      let timer = null;
      let startedAt = 0;
      let remaining = duration;
      let dismissed = false;

      const dismiss = () => {
        if (dismissed) return;
        dismissed = true;
        if (timer) clearTimeout(timer);
        toast.classList.add("is-leaving");
        const remove = () => toast.remove();
        if (prefersReducedMotion()) {
          remove();
        } else {
          let done = false;
          const finish = () => {
            if (done) return;
            done = true;
            toast.removeEventListener("animationend", onEnd);
            remove();
          };
          const onEnd = (event) => {
            if (event.target === toast) finish();
          };
          toast.addEventListener("animationend", onEnd);
          setTimeout(finish, MOTION_FALLBACK_MS.base);
        }
        if (typeof options.onDismiss === "function") options.onDismiss();
      };

      const startTimer = () => {
        if (dismissed || duration === 0 || timer) return;
        startedAt = Date.now();
        timer = setTimeout(dismiss, remaining);
        toast.classList.remove("is-paused");
      };

      const pauseTimer = () => {
        if (dismissed || !timer) return;
        clearTimeout(timer);
        timer = null;
        remaining = Math.max(0, remaining - (Date.now() - startedAt));
        toast.classList.add("is-paused");
      };

      toast.addEventListener("mouseenter", pauseTimer);
      toast.addEventListener("mouseleave", startTimer);
      toast.addEventListener("focusin", pauseTimer);
      toast.addEventListener("focusout", (event) => {
        if (!toast.contains(event.relatedTarget)) startTimer();
      });

      if (options.action && options.action.label) {
        const action = document.createElement("button");
        action.type = "button";
        action.className = "toast-action";
        action.textContent = String(options.action.label);
        action.addEventListener("click", () => {
          if (typeof options.action.onClick === "function") options.action.onClick();
          dismiss();
        });
        toast.appendChild(action);
      }

      if (options.dismissible !== false) {
        const close = document.createElement("button");
        close.type = "button";
        close.className = "toast-close";
        close.setAttribute("aria-label", "Dismiss notification");
        const closeIcon = document.createElement("i");
        closeIcon.setAttribute("data-lucide", "x");
        closeIcon.setAttribute("aria-hidden", "true");
        close.appendChild(closeIcon);
        close.addEventListener("click", dismiss);
        toast.appendChild(close);
      }

      region.appendChild(toast);
      MediLink.initIcons();
      startTimer();
      return { element: toast, dismiss };
    },

    /* Accessible overlay helper: focus entry/trap/restore and closing motion. */
    openOverlay(overlay, options = {}) {
      if (!overlay) return;
      const existing = overlayStates.get(overlay);
      const pending = hideTimers.get(overlay);
      if (pending) {
        clearTimeout(pending);
        hideTimers.delete(overlay);
      }
      if (existing) {
        overlay.classList.remove("is-closing");
        overlay.hidden = false;
        overlay.setAttribute("aria-hidden", "false");
        const first = focusableIn(existing.dialog)[0] || existing.dialog;
        first.focus({ preventScroll: true });
        return;
      }
      const dialog =
        options.dialog ||
        overlay.querySelector("[role='dialog'], .modal-card, .vault-modal") ||
        overlay;
      const trigger = options.returnFocus || document.activeElement;
      overlay.classList.remove("is-closing");
      overlay.hidden = false;
      overlay.setAttribute("aria-hidden", "false");
      overlayStates.set(overlay, { trigger, dialog, options });
      if (!overlayStack.includes(overlay)) overlayStack.push(overlay);
      lockBodyScroll();
      if (options.initialFocus) {
        options.initialFocus.focus({ preventScroll: true });
        return;
      }
      const target = focusableIn(dialog)[0] || dialog;
      if (target === dialog && !dialog.hasAttribute("tabindex")) {
        dialog.setAttribute("tabindex", "-1");
      }
      target.focus({ preventScroll: true });
    },

    closeOverlay(overlay, options = {}) {
      const state = overlayStates.get(overlay);
      if (!state || overlay.hidden || overlay.classList.contains("is-closing")) {
        return;
      }
      const finish = () => {
        const pending = hideTimers.get(overlay);
        if (pending) {
          clearTimeout(pending);
          hideTimers.delete(overlay);
        }
        overlay.removeEventListener("animationend", onEnd);
        if (!overlay.classList.contains("is-closing")) return;
        overlay.hidden = true;
        overlay.classList.remove("is-closing");
        overlay.setAttribute("aria-hidden", "true");
        overlayStates.delete(overlay);
        const index = overlayStack.indexOf(overlay);
        if (index !== -1) overlayStack.splice(index, 1);
        unlockBodyScroll();
        if (options.restoreFocus !== false && state.trigger && state.trigger.focus) {
          state.trigger.focus({ preventScroll: true });
        }
        if (typeof state.options.onClose === "function") state.options.onClose();
        overlay.dispatchEvent(new CustomEvent("medilink:overlayclosed"));
      };
      const onEnd = (event) => {
        if (event.target === overlay) finish();
      };
      if (prefersReducedMotion()) {
        overlay.classList.add("is-closing");
        finish();
        return;
      }
      overlay.classList.add("is-closing");
      overlay.addEventListener("animationend", onEnd);
      hideTimers.set(overlay, setTimeout(finish, MOTION_FALLBACK_MS.fast));
    },

    isOverlayOpen(overlay) {
      return Boolean(
        overlay &&
          !overlay.hidden &&
          !overlay.classList.contains("is-closing") &&
          overlayStates.has(overlay)
      );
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

  /* One keyboard handler for every overlay: Escape closes the topmost one and
     Tab cycles inside its dialog instead of escaping to the page behind it. */
  document.addEventListener("keydown", (event) => {
    if (!overlayStack.length) return;
    const overlay = overlayStack[overlayStack.length - 1];
    const state = overlayStates.get(overlay);
    if (!state) return;

    if (event.key === "Escape") {
      if (state.options.closeOnEscape === false) return;
      event.preventDefault();
      MediLink.closeOverlay(overlay);
      return;
    }

    if (event.key !== "Tab") return;
    const focusable = focusableIn(state.dialog);
    if (!focusable.length) {
      event.preventDefault();
      state.dialog.focus({ preventScroll: true });
      return;
    }
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && (document.activeElement === first || !state.dialog.contains(document.activeElement))) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && (document.activeElement === last || !state.dialog.contains(document.activeElement))) {
      event.preventDefault();
      first.focus();
    }
  });

  document.addEventListener("DOMContentLoaded", () => {
    MediLink.initIcons();

    const THEME_KEY = "medilink.theme";
    const root = document.documentElement;
    const themeButtons = document.querySelectorAll("[data-theme-toggle]");

    const syncThemeControls = () => {
      const dark = root.dataset.theme === "dark";
      const label = dark ? "Switch to light theme" : "Switch to dark theme";
      themeButtons.forEach((button) => {
        button.setAttribute("aria-label", label);
        button.setAttribute("title", label);
        button.setAttribute("aria-pressed", dark ? "true" : "false");
      });
      const themeColor = document.querySelector('meta[name="theme-color"]');
      if (themeColor) {
        themeColor.setAttribute("content", dark ? "#0b0c0e" : "#2563eb");
      }
    };

    if (root.dataset.theme !== "dark" && root.dataset.theme !== "light") {
      try {
        const stored = window.localStorage.getItem(THEME_KEY);
        root.dataset.theme = stored === "dark" ? "dark" : "light";
      } catch (error) {
        root.dataset.theme = "light";
      }
    }

    themeButtons.forEach((button) => {
      button.addEventListener("click", () => {
        const next = root.dataset.theme === "dark" ? "light" : "dark";
        root.dataset.theme = next;
        try {
          window.localStorage.setItem(THEME_KEY, next);
        } catch (error) {
          /* storage can be unavailable in private mode */
        }
        syncThemeControls();
      });
    });

    window.addEventListener("storage", (event) => {
      if (event.key !== THEME_KEY) return;
      root.dataset.theme = event.newValue === "dark" ? "dark" : "light";
      syncThemeControls();
    });

    syncThemeControls();

    const dismissFlash = (flash) => {
      if (!flash || flash.classList.contains("is-leaving")) return;
      const stack = flash.parentElement;
      const remove = () => {
        flash.remove();
        if (stack && stack.isConnected && !stack.querySelector(".flash")) {
          stack.remove();
        }
      };
      flash.classList.add("is-leaving");
      if (prefersReducedMotion()) {
        remove();
      } else {
        setTimeout(remove, MOTION_FALLBACK_MS.base);
      }
    };

    document.querySelectorAll(".flash").forEach((flash) => {
      const closeButton = flash.querySelector("[data-dismiss-flash]");
      if (closeButton) {
        closeButton.addEventListener("click", () => dismissFlash(flash));
      }
      let timer = null;
      let startedAt = 0;
      let remaining = 5000;
      const start = () => {
        if (timer || !flash.isConnected) return;
        startedAt = Date.now();
        timer = setTimeout(() => {
          if (flash.isConnected) dismissFlash(flash);
        }, remaining);
      };
      const pause = () => {
        if (!timer) return;
        clearTimeout(timer);
        timer = null;
        remaining = Math.max(0, remaining - (Date.now() - startedAt));
      };
      flash.addEventListener("mouseenter", pause);
      flash.addEventListener("mouseleave", start);
      flash.addEventListener("focusin", pause);
      flash.addEventListener("focusout", (event) => {
        if (!flash.contains(event.relatedTarget)) start();
      });
      start();
    });

    /* The sticky header is content-sized and wraps to two rows on narrow
       screens, so anything that docks beneath it reads the real height. */
    const header = document.querySelector(".top-header");
    const backToTop = document.getElementById("backToTop");

    const syncHeaderState = () => {
      const scrolled = window.scrollY > 8;
      if (header) header.classList.toggle("is-scrolled", scrolled);
      if (backToTop) backToTop.hidden = window.scrollY < 420;
    };

    if (header) {
      const syncHeaderHeight = () => {
        document.documentElement.style.setProperty(
          "--site-header-h",
          `${header.offsetHeight}px`
        );
      };
      syncHeaderHeight();
      if (typeof ResizeObserver === "function") {
        new ResizeObserver(syncHeaderHeight).observe(header);
      }
    }

    if (backToTop) {
      backToTop.addEventListener("click", () => {
        window.scrollTo({
          top: 0,
          behavior: MediLink.scrollBehavior(),
        });
      });
    }

    syncHeaderState();
    window.addEventListener("scroll", syncHeaderState, { passive: true });
    window.addEventListener("resize", syncHeaderState);
  });
})(window);

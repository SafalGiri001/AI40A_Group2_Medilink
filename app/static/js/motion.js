/* MOTION LAYER — vanilla JS, only transforms/opacity, respects reduced motion. */
(function () {
  "use strict";

  const root = document.documentElement;
  const THEME_KEY = "medilink.theme";
  const reducedMotion = () =>
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- Theme toggle ---------- */

  function readTheme() {
    try {
      return window.localStorage.getItem(THEME_KEY);
    } catch (error) {
      return null;
    }
  }

  function syncThemeButton(button) {
    if (!button) return;
    const dark = root.dataset.theme === "dark";
    const label = dark ? "Switch to light theme" : "Switch to dark theme";
    button.setAttribute("aria-label", label);
    button.setAttribute("title", label);
    button.setAttribute("aria-pressed", dark ? "true" : "false");
    button.innerHTML = `<i data-lucide="${dark ? "sun" : "moon"}" aria-hidden="true"></i>`;
    if (window.MediLink && window.MediLink.initIcons) window.MediLink.initIcons();
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", dark ? "#08111f" : "#2563eb");
  }

  function initTheme() {
    const stored = readTheme();
    if (stored === "dark" || stored === "light") root.dataset.theme = stored;

    let host = document.querySelector(".header-actions");
    let before = null;
    if (!host) {
      const admin = document.querySelector(".dashboard .admin");
      if (admin) {
        host = admin;
        before = admin.firstChild;
      }
    }
    if (!host || host.querySelector(".motion-theme-toggle")) return;

    let transitionTimer = null;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "motion-theme-toggle";
    button.addEventListener("click", () => {
      const next = root.dataset.theme === "dark" ? "light" : "dark";
      if (!reducedMotion()) {
        root.classList.add("is-theme-transitioning");
        if (transitionTimer) clearTimeout(transitionTimer);
        transitionTimer = setTimeout(
          () => root.classList.remove("is-theme-transitioning"),
          320
        );
      }
      root.dataset.theme = next;
      try {
        window.localStorage.setItem(THEME_KEY, next);
      } catch (error) {
        /* storage can be unavailable in private mode */
      }
      syncThemeButton(button);
    });
    if (before) host.insertBefore(button, before);
    else host.appendChild(button);
    syncThemeButton(button);
  }

  /* ---------- Page transitions ---------- */

  const crossDocumentViewTransitions = (() => {
    if (typeof CSSStyleSheet !== "function") return false;
    try {
      const probe = new CSSStyleSheet();
      probe.replaceSync("@view-transition { navigation: auto; }");
      return Array.from(probe.cssRules).some((rule) =>
        /view-transition/i.test(rule.cssText || "")
      );
    } catch (error) {
      return false;
    }
  })();

  let navProgress = null;
  let navProgressTimer = null;

  function showNavProgress() {
    if (reducedMotion()) return;
    if (!navProgress) {
      navProgress = document.createElement("div");
      navProgress.className = "motion-nav-progress";
      navProgress.setAttribute("aria-hidden", "true");
      document.body.appendChild(navProgress);
    }
    navProgress.classList.remove("is-active");
    void navProgress.offsetWidth;
    navProgress.classList.add("is-active");
    if (navProgressTimer) clearTimeout(navProgressTimer);
    navProgressTimer = setTimeout(() => {
      if (navProgress) navProgress.classList.remove("is-active");
    }, 4000);
  }

  function hideNavProgress() {
    if (navProgressTimer) {
      clearTimeout(navProgressTimer);
      navProgressTimer = null;
    }
    if (navProgress) navProgress.classList.remove("is-active");
  }

  function eligibleNavigationUrl(event) {
    if (event.defaultPrevented || event.button !== 0) return null;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return null;

    const link = event.target.closest && event.target.closest("a[href]");
    if (!link) return null;
    if (link.target && link.target !== "_self") return null;
    if (link.hasAttribute("download") || link.dataset.noMotion !== undefined) return null;
    if (link.getAttribute("aria-disabled") === "true") return null;

    const href = link.getAttribute("href");
    if (
      !href ||
      href.startsWith("#") ||
      href.startsWith("javascript:") ||
      href.startsWith("mailto:") ||
      href.startsWith("tel:")
    ) {
      return null;
    }

    let url;
    try {
      url = new URL(link.href, window.location.href);
    } catch (error) {
      return null;
    }
    if (url.origin !== window.location.origin) return null;
    if (url.href === window.location.href) return null;
    if (
      url.pathname === window.location.pathname &&
      url.search === window.location.search &&
      url.hash
    ) {
      return null;
    }
    return url;
  }

  function initPageTransitions() {
    document.addEventListener("click", (event) => {
      if (reducedMotion()) return;
      const url = eligibleNavigationUrl(event);
      if (!url) return;

      showNavProgress();
      if (crossDocumentViewTransitions) return;

      event.preventDefault();
      root.classList.add("motion-page-leaving");
      setTimeout(() => {
        window.location.href = url.href;
      }, 150);
    });

    window.addEventListener("pageshow", (event) => {
      if (event.persisted) root.classList.add("motion-no-entrance");
      root.classList.remove("motion-page-leaving");
      hideNavProgress();
      document.querySelectorAll(".motion-loading").forEach((button) => {
        button.classList.remove("motion-loading");
        button.removeAttribute("aria-busy");
        if (button.dataset.motionPrevDisabled !== undefined) {
          button.disabled = button.dataset.motionPrevDisabled === "true";
          delete button.dataset.motionPrevDisabled;
        }
      });
    });
  }

  /* ---------- Buttons, cards, ripple, stagger ---------- */

  const RIPPLE_SELECTOR = [
    ".btn-primary",
    ".btn-primary-sm",
    ".btn-submit",
    ".btn-book",
    ".btn-directions",
    ".btn-chip-primary",
    ".qr-btn-primary",
    ".vault-upload-btn",
    ".vault-btn-primary",
    ".vault-apply-btn",
    ".checker-active-button",
    ".btn-white",
  ].join(",");

  const CARD_SELECTOR = [
    ".card",
    ".feature-card",
    ".stat-card",
    ".doctor-card",
    ".facility-item",
    ".vault-kpi-card",
    ".rx-item",
    ".ec-card",
    ".health-record",
    ".pillar-card",
    ".facility",
    ".checker-card",
    ".vault-card",
  ].join(",");

  const STAGGER_GROUPS = [
    "table tbody",
    ".features-grid",
    ".pillars-grid:not(#guideContainer)",
    ".health-timeline",
    ".vault-kpi-grid",
    ".stats",
    ".main-grid",
    ".kpi-grid",
    ".vault-grid",
    ".checker-grid",
    ".overview-bars",
    ".stats-grid",
    ".two-col-grid",
  ].join(",");

  function initButtonMotion() {
    document.querySelectorAll(CARD_SELECTOR).forEach((card) => {
      card.classList.add("motion-card");
    });

    document.addEventListener("pointerdown", (event) => {
      if (reducedMotion()) return;
      const button = event.target.closest && event.target.closest(RIPPLE_SELECTOR);
      if (!button || button.disabled || button.getAttribute("aria-disabled") === "true") return;
      if (!button.matches("button, a")) return;

      const rect = button.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const size = Math.max(rect.width, rect.height) * 2;
      const ink = document.createElement("span");
      ink.className = "motion-ripple-ink";
      ink.setAttribute("aria-hidden", "true");
      ink.style.width = `${size}px`;
      ink.style.height = `${size}px`;
      ink.style.left = `${event.clientX - rect.left}px`;
      ink.style.top = `${event.clientY - rect.top}px`;
      ink.addEventListener("animationend", () => ink.remove(), { once: true });
      setTimeout(() => ink.remove(), 600);
      button.appendChild(ink);
    });
  }

  function initStagger() {
    if (root.classList.contains("motion-no-entrance")) return;
    const viewportHeight = window.innerHeight || document.documentElement.clientHeight;
    const seen = new Set();
    document.querySelectorAll(STAGGER_GROUPS).forEach((group) => {
      if (seen.has(group)) return;
      seen.add(group);
      if (group.closest(".doctor-list, .doctor-skeleton")) return;

      const visibleItems = Array.from(group.children)
        .filter((item) => {
          if (item.matches("script, style, .filter-empty-row, .skeleton-card")) return false;
          if (item.closest("[hidden]")) return false;
          const rect = item.getBoundingClientRect();
          const isItem =
            item.matches(
              "tr, li, article, .card, .facility, .kpi-card, .stat-card, .vault-kpi-card, .health-record, .feature-card, .pillar-card, .checker-card, .vault-card"
            ) || item.children.length > 0;
          return isItem && rect.height > 0 && rect.width > 0 && rect.top < viewportHeight && rect.bottom > 0;
        })
        .slice(0, 6);
      if (!visibleItems.length) return;

      if (visibleItems.length >= 2) group.classList.add("motion-stagger");
      visibleItems.forEach((item, index) => {
        item.classList.add("motion-stagger-item");
        item.style.setProperty("--i", String(index));
      });
    });
  }

  /* ---------- Forms ---------- */

  const shakeTimers = new WeakMap();

  function triggerShake(element) {
    if (!element || reducedMotion()) return;
    const previous = shakeTimers.get(element);
    if (previous) clearTimeout(previous);
    element.classList.remove("motion-shake");
    void element.offsetWidth;
    element.classList.add("motion-shake");
    const timer = setTimeout(() => {
      element.classList.remove("motion-shake");
      shakeTimers.delete(element);
    }, 360);
    shakeTimers.set(element, timer);
  }

  function initFieldMotion() {
    document
      .querySelectorAll(".field, .health-field, .checker-field")
      .forEach((field) => {
        if (field.classList.contains("motion-field")) return;
        if (field.querySelector("input[type='checkbox'], input[type='radio']")) return;

        const label = Array.from(field.children).find(
          (child) =>
            child.tagName === "LABEL" && !child.classList.contains("visually-hidden")
        );
        const control = field.querySelector(
          "input:not([type='hidden']):not([type='checkbox']):not([type='radio']), select, textarea"
        );
        if (!label || !control) return;

        field.classList.add("motion-field");
        const sync = () => {
          const filled =
            control.tagName === "SELECT" ||
            control.type === "file" ||
            String(control.value || "").trim() !== "";
          field.classList.toggle("is-filled", filled);
        };
        ["input", "change", "focus", "blur"].forEach((eventName) =>
          control.addEventListener(eventName, sync)
        );
        sync();
      });

    document.addEventListener(
      "invalid",
      (event) => {
        if (event.target) triggerShake(event.target);
      },
      true
    );

    if (typeof MutationObserver !== "function") return;
    const invalidObserver = new MutationObserver((mutations) => {
      mutations.forEach((mutation) => {
        if (
          mutation.attributeName === "aria-invalid" &&
          mutation.target.getAttribute("aria-invalid") === "true"
        ) {
          triggerShake(mutation.target);
        }
      });
    });
    document.querySelectorAll("input, select, textarea").forEach((control) => {
      invalidObserver.observe(control, {
        attributes: true,
        attributeFilter: ["aria-invalid"],
      });
    });
  }

  function removeWithAnimation(element, done) {
    if (!element) {
      if (done) done();
      return;
    }
    if (reducedMotion()) {
      if (element.isConnected) element.remove();
      if (done) done();
      return;
    }

    element.classList.add("motion-deleting");
    let finished = false;
    const finish = () => {
      if (finished) return;
      finished = true;
      element.removeEventListener("animationend", onEnd);
      element.classList.remove("motion-deleting");
      if (element.isConnected) element.remove();
      if (done) done();
    };
    const onEnd = (event) => {
      if (event.target === element) finish();
    };
    element.addEventListener("animationend", onEnd);
    setTimeout(finish, 360);
  }

  function initSubmitAndDelete() {
    document.addEventListener("submit", (event) => {
      if (event.defaultPrevented) return;
      const form = event.target;
      if (!form || form.tagName !== "FORM") return;

      /* Vault delete: collapse the table row, then submit the POST form. */
      if (form.id === "deleteRecordForm") {
        const action = form.getAttribute("action") || form.action || "";
        const match = /\/records?\/([^/]+)\/delete/i.exec(action);
        if (match && !reducedMotion()) {
          const recordId = match[1];
          const row = Array.from(document.querySelectorAll(".vault-record-row")).find(
            (candidate) => candidate.dataset.recordId === recordId
          );
          if (row) {
            event.preventDefault();
            removeWithAnimation(row, () => {
              if (typeof form.submit === "function") {
                HTMLFormElement.prototype.submit.call(form);
              }
            });
            return;
          }
        }
      }

      /* Spinner + disabled state while a normal form submission is in flight. */
      const submitter =
        event.submitter ||
        form.querySelector("button[type='submit'], input[type='submit']");
      if (!submitter || submitter.name) return;
      if (submitter.classList.contains("motion-loading")) return;
      if (!submitter.dataset.motionPrevDisabled) {
        submitter.dataset.motionPrevDisabled = String(submitter.disabled);
      }
      submitter.classList.add("motion-loading");
      submitter.setAttribute("aria-busy", "true");
      submitter.disabled = true;
    });

    /* Prescription medicine row removal: fade + collapse, then replay the
       original delegated click so the page's own refresh logic still runs. */
    document.addEventListener(
      "click",
      (event) => {
        if (reducedMotion() || event.defaultPrevented) return;
        const button = event.target.closest && event.target.closest(".rx-remove-row");
        if (!button || button.disabled) return;
        if (button.dataset.motionDeleting === "true") return;
        const row = button.closest(".rx-medicine-row");
        if (!row) return;

        event.preventDefault();
        event.stopPropagation();
        button.dataset.motionDeleting = "true";
        row.classList.add("motion-deleting");
        let finished = false;
        const finish = () => {
          if (finished) return;
          finished = true;
          row.removeEventListener("animationend", onEnd);
          row.classList.remove("motion-deleting");
          button.click();
          if (row.isConnected) row.remove();
        };
        const onEnd = (event) => {
          if (event.target === row) finish();
        };
        row.addEventListener("animationend", onEnd);
        setTimeout(finish, 360);
      },
      true
    );
  }

  /* ---------- Flash progress ---------- */

  function initFlashProgress() {
    if (reducedMotion()) return;
    document.querySelectorAll(".flash").forEach((flash) => {
      if (flash.querySelector(".flash-progress")) return;
      const bar = document.createElement("span");
      bar.className = "flash-progress";
      bar.setAttribute("aria-hidden", "true");
      flash.appendChild(bar);
    });
  }

  /* ---------- Live search fade ---------- */

  function initLiveFiltering() {
    if (typeof MutationObserver !== "function") return;

    function observeFilterItem(element, hideTest) {
      let state = hideTest(element) ? "hidden" : "visible";
      let timer = null;
      if (state === "hidden") element.classList.add("motion-filter-hidden");

      const apply = () => {
        const shouldHide = hideTest(element);
        const next = shouldHide ? "hidden" : "visible";
        if (next === state) return;
        state = next;
        if (timer) {
          clearTimeout(timer);
          timer = null;
        }
        if (shouldHide) {
          element.classList.remove("motion-filter-hidden");
          void element.offsetWidth;
          element.classList.add("motion-filter-leaving");
          timer = setTimeout(() => {
            if (hideTest(element)) element.classList.add("motion-filter-hidden");
            element.classList.remove("motion-filter-leaving");
            timer = null;
          }, 200);
        } else {
          element.classList.remove("motion-filter-hidden");
          element.classList.add("motion-filter-leaving");
          requestAnimationFrame(() => {
            requestAnimationFrame(() => {
              if (!hideTest(element)) element.classList.remove("motion-filter-leaving");
            });
          });
        }
      };

      new MutationObserver(apply).observe(element, {
        attributes: true,
        attributeFilter: ["class", "hidden", "style"],
      });
    }

    document
      .querySelectorAll(".admin-table tbody tr[data-filter-row]")
      .forEach((row) =>
        observeFilterItem(row, (element) => element.classList.contains("hidden-row"))
      );

    document
      .querySelectorAll(".guide-card")
      .forEach((card) =>
        observeFilterItem(card, (element) => element.style.display === "none")
      );
  }

  /* ---------- Scroll reveal ---------- */

  function initScrollReveal() {
    if (
      reducedMotion() ||
      root.classList.contains("motion-no-entrance") ||
      typeof IntersectionObserver !== "function"
    ) {
      return;
    }
    const selectors = [
      ".page-shell > section",
      ".page-shell > .card",
      ".page-shell > .checker-grid",
      ".page-shell > .finder",
      ".page-shell > .vault-kpi-grid",
      ".page-shell > .vault-grid",
      ".dashboard > .stats",
      ".dashboard > .main-grid",
      ".dashboard > .content-box",
      ".dashboard > .welcome",
    ].join(",");
    const viewportHeight = window.innerHeight || document.documentElement.clientHeight;
    const seen = new Set();
    const targets = [];
    document.querySelectorAll(selectors).forEach((element) => {
      if (seen.has(element)) return;
      seen.add(element);
      if (element.classList.contains("motion-stagger")) return;
      const rect = element.getBoundingClientRect();
      if (rect.height > 0 && rect.top > viewportHeight * 0.8) targets.push(element);
    });
    if (!targets.length) return;

    const observer = new IntersectionObserver(
      (entries, currentObserver) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const element = entry.target;
          element.classList.add("is-visible");
          currentObserver.unobserve(element);
          let cleaned = false;
          const cleanup = () => {
            if (cleaned) return;
            cleaned = true;
            element.classList.remove("motion-reveal", "is-visible");
          };
          element.addEventListener("animationend", cleanup, { once: true });
          setTimeout(cleanup, 520);
        });
      },
      { threshold: 0.08, rootMargin: "0px 0px -8% 0px" }
    );

    targets.forEach((element) => {
      element.classList.add("motion-reveal");
      observer.observe(element);
    });
  }

  /* ---------- Count-up ---------- */

  function initCountUp() {
    if (reducedMotion() || root.classList.contains("motion-no-entrance")) return;
    const selector =
      ".vault-kpi-value, .kpi-value:not([data-count-to]), .stat-card h2, .overview-bar-row strong, .metric-value";
    document.querySelectorAll(selector).forEach((element) => {
      if (element.dataset.motionCounted === "true") return;
      if (element.closest("[hidden]")) return;
      const raw = (element.textContent || "").trim();
      if (!/^\d[\d,]*$/.test(raw)) return;
      const target = Number(raw.replace(/,/g, ""));
      if (!Number.isFinite(target) || target <= 0) return;

      element.dataset.motionCounted = "true";
      element.classList.add("motion-counting");
      const format = (value) =>
        raw.includes(",") ? value.toLocaleString("en-US") : String(value);
      const startedAt = performance.now();
      element.textContent = format(0);

      const tick = (now) => {
        const progress = Math.min((now - startedAt) / 500, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        element.textContent = format(Math.round(target * eased));
        if (progress < 1) {
          requestAnimationFrame(tick);
        } else {
          element.textContent = raw;
          element.classList.remove("motion-counting");
        }
      };
      requestAnimationFrame(tick);
    });
  }

  /* ---------- Init ---------- */

  function init() {
    root.style.removeProperty("background-color");
    initTheme();
    initPageTransitions();
    initButtonMotion();
    initStagger();
    initFieldMotion();
    initSubmitAndDelete();
    initFlashProgress();
    initLiveFiltering();
    initScrollReveal();
    initCountUp();
    root.classList.add("motion-ready");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();

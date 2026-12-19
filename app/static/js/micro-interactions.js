/* Shared micro-interactions: press ripple, form feedback, dropdowns,
   page transitions, toast motion and loading skeletons. */
(function () {
  "use strict";

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  /* Physical buttons and button-styled links get a ripple from the press point. */
  const RIPPLE_SELECTOR = [
    "a.btn-primary",
    "a.btn-primary-sm",
    "a.btn-outline-sm",
    "a.btn-secondary",
    "a.btn-white",
    "a.quick-chip",
    "button.btn-primary",
    "button.btn-primary-sm",
    "button.btn-outline-sm",
    "button.btn-secondary",
    "button.btn-secondary-sm",
    "button.btn-white",
    "button.btn-submit",
    "button.btn-book",
    "button.btn-directions",
    "button.slider-arrow",
    "button.time-slot-btn",
    "button.filter-btn",
    "button.btn-chip-primary",
    "button.btn-chip-ghost",
    "button.btn-chip-outline",
    "button.vault-btn-primary",
    "button.vault-btn-secondary",
    "button.vault-btn-danger",
    "button.rx-btn-danger",
    "button.qr-btn",
    "button.qr-btn-primary",
    "button.qr-btn-outline",
    "button.checker-active-button",
    "form:not(.logout-form) > button[type='submit']",
    ".search-bar button[type='submit']",
  ].join(",");

  function addRipple(event) {
    if (reducedMotion.matches) return;
    if (event.button !== undefined && event.button !== 0) return;
    if (!(event.target instanceof Element)) return;

    const button = event.target.closest(RIPPLE_SELECTOR);
    if (!button || button.disabled || button.getAttribute("aria-disabled") === "true") {
      return;
    }
    if (button.dataset.noRipple !== undefined) return;

    const rect = button.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height) * 2.4;
    button.classList.add("micro-ripple-host");

    const ripple = document.createElement("span");
    ripple.className = "micro-ripple";
    ripple.setAttribute("aria-hidden", "true");
    ripple.style.width = size + "px";
    ripple.style.height = size + "px";
    ripple.style.left = event.clientX - rect.left + "px";
    ripple.style.top = event.clientY - rect.top + "px";
    ripple.addEventListener("animationend", () => ripple.remove(), { once: true });
    button.appendChild(ripple);
  }

  document.addEventListener("pointerdown", addRipple, { passive: true });
})();

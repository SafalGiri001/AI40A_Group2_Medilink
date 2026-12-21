/* Emergency Finder: keep the detail panel in sync with the selected facility. */
(function () {
  "use strict";

  const finder = document.querySelector(".finder");
  if (!finder) return;

  const radios = finder.querySelectorAll('input[name="facility"]');
  const details = finder.querySelectorAll(".detail");

  function showDetailFor(radio) {
    const target = radio ? radio.dataset.detailTarget : "";
    details.forEach((detail) => {
      detail.classList.toggle("is-active", detail.dataset.detailId === target);
    });
  }

  radios.forEach((radio) => {
    radio.addEventListener("change", () => showDetailFor(radio));
  });

  const checked = finder.querySelector('input[name="facility"]:checked');
  if (checked) showDetailFor(checked);
})();

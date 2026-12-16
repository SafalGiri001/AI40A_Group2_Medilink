/* Add and remove medicine rows on the prescription upload form. */
(function () {
  "use strict";

  const rows = document.getElementById("medicineRows");
  const template = document.getElementById("medicineRowTemplate");
  const addButton = document.getElementById("addMedicineRow");

  if (!rows || !template || !addButton) return;

  function refresh() {
    const items = rows.querySelectorAll(".rx-medicine-row");
    items.forEach(function (row) {
      const remove = row.querySelector(".rx-remove-row");
      if (remove) remove.disabled = items.length === 1;
    });
  }

  addButton.addEventListener("click", function () {
    const row = template.content.firstElementChild.cloneNode(true);
    rows.appendChild(row);

    if (window.MediLink) window.MediLink.initIcons();
    refresh();

    const name = row.querySelector("input[name='medicine_name']");
    if (name) name.focus();
  });

  rows.addEventListener("click", function (event) {
    const remove = event.target.closest(".rx-remove-row");
    if (!remove || remove.disabled) return;

    const row = remove.closest(".rx-medicine-row");
    if (row) row.remove();
    refresh();
  });

  refresh();
})();

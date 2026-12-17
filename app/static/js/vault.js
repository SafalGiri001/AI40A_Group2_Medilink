(function () {
  "use strict";

  function openModal(id) {
    const modal = document.getElementById(id);
    if (!modal) return;
    modal.hidden = false;
    document.body.style.overflow = "hidden";
    const focusTarget = modal.querySelector("input, select, button, a");
    if (focusTarget) focusTarget.focus();
  }

  function closeModal(modal) {
    if (!modal) return;
    modal.hidden = true;
    if (!document.querySelector(".vault-modal-backdrop:not([hidden])")) {
      document.body.style.overflow = "";
    }
  }

  document.querySelectorAll("[data-open-modal]").forEach((button) => {
    button.addEventListener("click", () => openModal(button.dataset.openModal));
  });

  document.querySelectorAll(".vault-modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) closeModal(backdrop);
    });
    backdrop.querySelectorAll("[data-close-modal]").forEach((button) => {
      button.addEventListener("click", () => closeModal(backdrop));
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    document
      .querySelectorAll(".vault-modal-backdrop:not([hidden])")
      .forEach(closeModal);
  });

  const filterToggle = document.getElementById("vaultFilterToggle");
  const filterPanel = document.getElementById("vaultFilterPanel");
  if (filterToggle && filterPanel) {
    filterToggle.addEventListener("click", (event) => {
      event.stopPropagation();
      const willOpen = filterPanel.hidden;
      filterPanel.hidden = !willOpen;
      filterToggle.setAttribute("aria-expanded", String(willOpen));
    });

    document.addEventListener("click", (event) => {
      if (filterPanel.hidden) return;
      if (filterPanel.contains(event.target) || filterToggle.contains(event.target)) {
        return;
      }
      filterPanel.hidden = true;
      filterToggle.setAttribute("aria-expanded", "false");
    });
  }

  const detailModal = document.getElementById("recordDetailModal");
  if (detailModal) {
    const fields = {
      title: document.getElementById("detailTitle"),
      type: document.getElementById("detailType"),
      facility: document.getElementById("detailFacility"),
      date: document.getElementById("detailDate"),
      status: document.getElementById("detailStatus"),
    };
    const fileLink = document.getElementById("detailFileLink");
    let currentRow = null;

    function showRecord(row) {
      currentRow = row;
      if (fields.title) fields.title.textContent = row.dataset.recordTitle || "";
      if (fields.type) fields.type.textContent = row.dataset.recordType || "";
      if (fields.facility) {
        fields.facility.textContent = row.dataset.recordFacility || "Not specified";
      }
      if (fields.date) fields.date.textContent = row.dataset.recordDate || "";
      if (fields.status) {
        const statusClass = row.dataset.recordStatusClass || "indexed";
        fields.status.textContent = row.dataset.recordStatus || "Indexed";
        fields.status.className = "vault-status-badge vault-status-" + statusClass;
      }
      if (fileLink) {
        const fileUrl = row.dataset.recordFile;
        if (fileUrl) {
          fileLink.href = fileUrl;
          fileLink.hidden = false;
        } else {
          fileLink.hidden = true;
          fileLink.href = "";
        }
      }
      openModal("recordDetailModal");
    }

    document.querySelectorAll(".vault-record-row").forEach((row) => {
      row.addEventListener("click", () => showRecord(row));
      row.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          showRecord(row);
        }
      });
    });

    const updateBtn = document.getElementById("detailUpdateBtn");
    const updateForm = document.getElementById("updateRecordForm");
    if (updateBtn && updateForm) {
      updateBtn.addEventListener("click", () => {
        if (!currentRow) return;
        const recordId = currentRow.dataset.recordId || "";
        const urlTemplate = updateForm.dataset.updateUrl || "";
        updateForm.action = urlTemplate.replace("/0/update", "/" + recordId + "/update");
        const titleInput = document.getElementById("updateRecordTitle");
        const typeSelect = document.getElementById("updateRecordType");
        const dateInput = document.getElementById("updateRecordDate");
        const facilityInput = document.getElementById("updateRecordFacility");
        const fileInput = document.getElementById("updateRecordDocument");
        if (titleInput) titleInput.value = currentRow.dataset.recordTitle || "";
        if (typeSelect) {
          const recordType = currentRow.dataset.recordType || "";
          if (!Array.from(typeSelect.options).some((option) => option.value === recordType)) {
            const option = document.createElement("option");
            option.value = recordType;
            option.textContent = recordType;
            typeSelect.appendChild(option);
          }
          typeSelect.value = recordType;
        }
        if (dateInput) dateInput.value = currentRow.dataset.recordDateIso || "";
        if (facilityInput) facilityInput.value = currentRow.dataset.recordFacility || "";
        if (fileInput) fileInput.value = "";
        closeModal(detailModal);
        openModal("updateRecordModal");
      });
    }
  }
})();

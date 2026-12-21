(function () {
  "use strict";

  const ui = window.MediLink;

  function openModal(id, options) {
    const modal = document.getElementById(id);
    if (!modal) return;
    if (ui && ui.openOverlay) {
      ui.openOverlay(modal, options || { returnFocus: document.activeElement });
      return;
    }
    modal.hidden = false;
    document.body.style.overflow = "hidden";
    const focusTarget = modal.querySelector("input, select, button, a");
    if (focusTarget) focusTarget.focus();
  }

  function closeModal(modal, options) {
    if (!modal) return;
    if (ui && ui.closeOverlay) {
      ui.closeOverlay(modal, options || {});
      return;
    }
    modal.hidden = true;
    if (!document.querySelector(".vault-modal-backdrop:not([hidden])")) {
      document.body.style.overflow = "";
    }
  }

  document.querySelectorAll("[data-open-modal]").forEach((button) => {
    button.addEventListener("click", () =>
      openModal(button.dataset.openModal, { returnFocus: button })
    );
  });

  document.querySelectorAll(".vault-modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) closeModal(backdrop);
    });
    backdrop.querySelectorAll("[data-close-modal]").forEach((button) => {
      button.addEventListener("click", () => closeModal(backdrop));
    });
  });

  const filterToggle = document.getElementById("vaultFilterToggle");
  const filterPanel = document.getElementById("vaultFilterPanel");
  if (filterToggle && filterPanel) {
    const setFilterOpen = (open) => {
      if (open) {
        if (ui && ui.showAnimated) ui.showAnimated(filterPanel);
        else filterPanel.hidden = false;
      } else if (ui && ui.hideAnimated) {
        ui.hideAnimated(filterPanel);
      } else {
        filterPanel.hidden = true;
      }
      filterToggle.setAttribute("aria-expanded", String(open));
    };

    filterToggle.addEventListener("click", (event) => {
      event.stopPropagation();
      setFilterOpen(filterPanel.hidden);
    });

    document.addEventListener("click", (event) => {
      if (filterPanel.hidden || filterPanel.classList.contains("is-closing")) return;
      if (filterPanel.contains(event.target) || filterToggle.contains(event.target)) {
        return;
      }
      setFilterOpen(false);
    });

    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      if (filterPanel.hidden || filterPanel.classList.contains("is-closing")) return;
      event.stopPropagation();
      setFilterOpen(false);
      filterToggle.focus();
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
    const previewLink = document.getElementById("detailPreviewLink");
    const deleteForm = document.getElementById("deleteRecordForm");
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
        const statusClass = row.dataset.recordStatusClass || "empty";
        fields.status.textContent = row.dataset.recordStatus || "Details only";
        fields.status.className = "vault-status-badge vault-status-" + statusClass;
      }
      const fileUrl = row.dataset.recordFile;
      if (fileLink) {
        if (fileUrl) {
          fileLink.href = fileUrl;
          fileLink.hidden = false;
        } else {
          fileLink.hidden = true;
          fileLink.href = "";
        }
      }
      const previewUrl = row.dataset.recordPreview;
      if (previewLink) {
        if (previewUrl) {
          previewLink.href = previewUrl;
          previewLink.hidden = false;
        } else {
          previewLink.hidden = true;
          previewLink.href = "";
        }
      }
      if (deleteForm) {
        const recordId = row.dataset.recordId || "";
        const deleteTemplate = deleteForm.dataset.deleteUrl || "";
        deleteForm.action = deleteTemplate.replace("/0/delete", "/" + recordId + "/delete");
      }
      openModal("recordDetailModal", { returnFocus: row });
    }

    if (deleteForm) {
      deleteForm.addEventListener("submit", (event) => {
        if (!window.confirm("Delete this record permanently? This cannot be undone.")) {
          event.preventDefault();
        }
      });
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
        closeModal(detailModal, { restoreFocus: false });
        openModal("updateRecordModal", { returnFocus: currentRow || updateBtn });
      });
    }
  }

  function wireFilePreview(inputId, previewId) {
    const input = document.getElementById(inputId);
    const preview = document.getElementById(previewId);
    if (!input || !preview) return;
    input.addEventListener("change", () => {
      preview.innerHTML = "";
      preview.hidden = true;
      const file = input.files && input.files[0];
      if (!file) return;
      preview.hidden = false;
      if (file.type.startsWith("image/")) {
        const image = document.createElement("img");
        image.src = URL.createObjectURL(file);
        image.alt = "Selected file preview";
        preview.appendChild(image);
      }
      const caption = document.createElement("span");
      caption.textContent = file.name + " (" + Math.ceil(file.size / 1024) + " KB)";
      preview.appendChild(caption);
    });
  }

  wireFilePreview("recordDocument", "uploadFilePreview");
  wireFilePreview("updateRecordDocument", "updateFilePreview");

  document.querySelectorAll("[data-copy-link]").forEach((button) => {
    button.addEventListener("click", async () => {
      const link = button.dataset.copyLink || "";
      try {
        if (navigator.clipboard) await navigator.clipboard.writeText(link);
        button.textContent = "Copied";
      } catch (error) {
        button.textContent = "Copy failed";
      }
      setTimeout(() => {
        button.textContent = "Copy link";
      }, 1800);
    });
  });

  const exportSelectAll = document.getElementById("exportSelectAll");
  if (exportSelectAll) {
    const boxes = () =>
      document.querySelectorAll('#exportVaultModal input[name="record_ids"]');
    exportSelectAll.addEventListener("change", () => {
      boxes().forEach((box) => {
        box.checked = exportSelectAll.checked;
      });
    });
  }
})();

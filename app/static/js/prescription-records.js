/* Medicine rows and automatic interaction check on the prescription forms. */
(function () {
  "use strict";

  const rows = document.getElementById("medicineRows");
  const template = document.getElementById("medicineRowTemplate");
  const addButton = document.getElementById("addMedicineRow");

  if (!rows || !template || !addButton) return;

  const form = document.getElementById("prescriptionUploadForm");
  const checkResults = document.getElementById("uploadConflictResults");
  const checkStatus = document.getElementById("uploadCheckStatus");

  const escapeHtml = (window.MediLink && window.MediLink.escapeHtml)
    ? window.MediLink.escapeHtml
    : function (value) {
        return String(value == null ? "" : value)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      };

  let checkTimer = null;
  let requestSequence = 0;

  function medicineNames() {
    return Array.from(rows.querySelectorAll("input[name='medicine_name']"))
      .map(function (input) {
        return input.value.trim();
      })
      .filter(Boolean);
  }

  function refresh() {
    const items = rows.querySelectorAll(".rx-medicine-row");
    items.forEach(function (row) {
      const remove = row.querySelector(".rx-remove-row");
      if (remove) remove.disabled = items.length === 1;
    });
  }

  function refreshIcons() {
    if (window.MediLink && window.MediLink.initIcons) {
      window.MediLink.initIcons();
    } else if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }

  function csrfToken() {
    const input = form ? form.querySelector("input[name='csrf_token']") : null;
    return input ? input.value : "";
  }

  function setStatus(message, kind) {
    if (!checkStatus) return;
    checkStatus.textContent = message || "";
    checkStatus.className = "checker-status" + (kind ? " is-" + kind : "");
  }

  function renderCheck(data) {
    const parts = [];
    const conflicts = Array.isArray(data.conflicts) ? data.conflicts : [];
    const allergyAlerts = Array.isArray(data.allergy_alerts) ? data.allergy_alerts : [];
    const unknown = Array.isArray(data.unknown_medicines) ? data.unknown_medicines : [];

    allergyAlerts.forEach(function (alert) {
      const severity = escapeHtml(alert.severity || "high");
      const label = escapeHtml(alert.severity_label || "Allergy alert");
      parts.push(
        '<article class="conflict-alert severity-' + severity + ' allergy-alert">' +
          '<div class="conflict-alert-head">' +
            '<span class="severity-badge">' + label + "</span>" +
            '<h4 class="conflict-alert-title">Recorded allergy match</h4>' +
          "</div>" +
          '<p class="conflict-medicines"><strong>Medicine:</strong> ' + escapeHtml(alert.medicine || "") + "</p>" +
          '<p class="conflict-description">' + escapeHtml(alert.description || "") + "</p>" +
        "</article>"
      );
    });

    conflicts.forEach(function (conflict) {
      const severity = escapeHtml(conflict.severity || "moderate");
      const label = escapeHtml(conflict.severity_label || "Warning");
      const involved = (conflict.medicines || []).map(escapeHtml).join(" and ");
      parts.push(
        '<article class="conflict-alert severity-' + severity + '">' +
          '<div class="conflict-alert-head">' +
            '<span class="severity-badge">' + label + "</span>" +
            '<h4 class="conflict-alert-title">Potential conflict detected</h4>' +
          "</div>" +
          '<p class="conflict-medicines"><strong>Medicines involved:</strong> ' + involved + "</p>" +
          '<p class="conflict-description">' + escapeHtml(conflict.description || "") + "</p>" +
        "</article>"
      );
    });

    if (unknown.length > 0) {
      parts.push(
        '<p class="checker-unknown">' +
          "<strong>Not in our reference data:</strong> " +
          unknown.map(escapeHtml).join(", ") +
          ". We cannot check interactions for these medicines yet. Please ask a pharmacist or doctor." +
        "</p>"
      );
    }

    if (conflicts.length === 0 && allergyAlerts.length === 0 && unknown.length === 0) {
      parts.push(
        '<p class="conflict-safe">No known interactions were found among these medicines and your active prescriptions.</p>'
      );
    }

    if (data.advisory) {
      parts.push(
        '<p class="consult-advisory">' +
          '<i data-lucide="stethoscope" class="icon-xs" aria-hidden="true"></i>' +
          "<span>" + escapeHtml(data.advisory) + "</span>" +
        "</p>"
      );
    }

    checkResults.innerHTML = parts.join("");
    refreshIcons();

    const alertCount = conflicts.length + allergyAlerts.length;
    if (alertCount > 0) {
      setStatus(
        alertCount === 1
          ? "1 potential conflict needs attention."
          : alertCount + " potential conflicts need attention.",
        "error"
      );
    } else {
      setStatus("", "");
    }
  }

  async function runCheck() {
    if (!checkResults || !checkStatus) return;

    const names = medicineNames();
    const sequence = ++requestSequence;
    if (!names.length) {
      checkResults.innerHTML = "";
      setStatus("", "");
      return;
    }

    setStatus("Checking for potential interactions...", "loading");

    try {
      const response = await fetch("/api/prescriptions/check", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
        },
        body: JSON.stringify({ medicines: names }),
      });

      const data = await response.json().catch(function () {
        return {};
      });

      if (sequence !== requestSequence) return;

      if (!response.ok) {
        checkResults.innerHTML = "";
        setStatus(
          data.error || "Could not check interactions right now. Please try again.",
          "error"
        );
        return;
      }

      renderCheck(data);
    } catch (error) {
      if (sequence !== requestSequence) return;
      checkResults.innerHTML = "";
      setStatus(
        "Network error while checking interactions. You can still save the prescription.",
        "error"
      );
    }
  }

  function scheduleCheck() {
    if (!checkResults || !checkStatus) return;

    clearTimeout(checkTimer);
    if (!medicineNames().length) {
      requestSequence += 1;
      checkResults.innerHTML = "";
      setStatus("", "");
      return;
    }
    checkTimer = setTimeout(runCheck, 500);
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
    scheduleCheck();
  });

  rows.addEventListener("input", function (event) {
    if (event.target.matches("input[name='medicine_name']")) {
      scheduleCheck();
    }
  });

  refresh();
  if (medicineNames().length) scheduleCheck();
})();

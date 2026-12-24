(function () {
  const form = document.getElementById("conflictCheckForm");
  if (!form) return;

  const input = document.getElementById("medicineName");
  const inputB = document.getElementById("medicineNameB");
  const checkButton = document.getElementById("checkButton");
  const checkActiveButton = document.getElementById("checkActiveButton");
  const statusEl = document.getElementById("checkerStatus");
  const resultsEl = document.getElementById("conflictResults");
  let lastCheck = null;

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

  function refreshIcons() {
    if (window.MediLink && window.MediLink.initIcons) {
      window.MediLink.initIcons();
    } else if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }

  function setStatus(message, kind) {
    statusEl.textContent = message || "";
    statusEl.className = "checker-status" + (kind ? " is-" + kind : "");
  }

  function setBusy(busy) {
    if (window.MediLink && window.MediLink.setLoading) {
      window.MediLink.setLoading(checkButton, busy);
      if (checkActiveButton) window.MediLink.setLoading(checkActiveButton, busy);
      return;
    }
    checkButton.disabled = busy;
    if (checkActiveButton) checkActiveButton.disabled = busy;
  }

  function renderConflicts(data) {
    const parts = [];
    const conflictCount = Array.isArray(data.conflicts) ? data.conflicts.length : 0;
    const allergyAlerts = Array.isArray(data.allergy_alerts) ? data.allergy_alerts : [];
    const unknown = Array.isArray(data.unknown_medicines) ? data.unknown_medicines : [];

    allergyAlerts.forEach(function (alert) {
      const severity = escapeHtml(alert.severity || "high");
      const label = escapeHtml(alert.severity_label || "Allergy alert");
      parts.push(
        '<article class="conflict-alert severity-' + severity + ' allergy-alert">' +
          '<div class="conflict-alert-head">' +
            '<span class="severity-badge">' + label + "</span>" +
            '<h3 class="conflict-alert-title">Recorded allergy match</h3>' +
          "</div>" +
          '<p class="conflict-medicines"><strong>Medicine:</strong> ' + escapeHtml(alert.medicine || "") + "</p>" +
          '<p class="conflict-description">' + escapeHtml(alert.description || "") + "</p>" +
        "</article>"
      );
    });

    if (conflictCount > 0) {
      data.conflicts.forEach(function (conflict) {
        const severity = escapeHtml(conflict.severity || "moderate");
        const label = escapeHtml(conflict.severity_label || "Warning");
        const involved = (conflict.medicines || []).map(escapeHtml).join(" and ");
        parts.push(
          '<article class="conflict-alert severity-' + severity + '">' +
            '<div class="conflict-alert-head">' +
              '<span class="severity-badge">' + label + "</span>" +
              '<h3 class="conflict-alert-title">Potential conflict detected</h3>' +
            "</div>" +
            '<p class="conflict-medicines"><strong>Medicines involved:</strong> ' + involved + "</p>" +
            '<p class="conflict-description">' + escapeHtml(conflict.description || "") + "</p>" +
          "</article>"
        );
      });
    }

    if (unknown.length > 0) {
      const names = unknown.map(escapeHtml).join(", ");
      parts.push(
        '<p class="checker-unknown">' +
          "<strong>Not in our reference data:</strong> " + names + ". " +
          "We cannot check interactions for these medicines yet. Please ask a pharmacist or doctor." +
        "</p>"
      );
    }

    if (conflictCount === 0 && allergyAlerts.length === 0 && unknown.length === 0) {
      const typed = [data.checked_medicine, data.checked_medicine_b]
        .filter(Boolean)
        .map(function (name) {
          return escapeHtml(name);
        });
      const hasActive = Array.isArray(data.active_prescriptions) && data.active_prescriptions.length > 0;

      if (data.message) {
        parts.push('<p class="conflict-safe">' + escapeHtml(data.message) + "</p>");
      } else {
        let message;
        if (typed.length && hasActive) {
          message = "No known conflicts were found between " + typed.join(" and ") + " and your active prescriptions.";
        } else if (typed.length === 1) {
          message = "No known conflicts were found for " + typed[0] + ".";
        } else if (typed.length > 1) {
          message = "No known conflicts were found between " + typed.join(" and ") + ".";
        } else {
          message = "No known conflicts were found among your active prescriptions.";
        }
        parts.push('<p class="conflict-safe">' + message + "</p>");
      }
    }

    if (data.advisory) {
      parts.push(
        '<p class="consult-advisory">' +
          '<i data-lucide="stethoscope" class="icon-xs" aria-hidden="true"></i>' +
          "<span>" + escapeHtml(data.advisory) + "</span>" +
        "</p>"
      );
    }

    if (conflictCount + allergyAlerts.length > 0) {
      if (window.CAN_OVERRIDE) {
        parts.push(
          '<form class="override-form" id="overrideForm">' +
            '<h3 class="override-title">Authorized practitioner override</h3>' +
            '<p class="override-hint">Document the clinical reasoning for proceeding despite the alert above.</p>' +
            '<label class="override-label" for="overrideJustification">Clinical justification</label>' +
            '<textarea id="overrideJustification" name="justification" rows="3" maxlength="500" required placeholder="Explain why this medicine is still appropriate..."></textarea>' +
            '<div class="override-actions">' +
              '<button type="submit" class="btn-primary-sm" id="overrideButton">Record override</button>' +
            "</div>" +
            '<p id="overrideStatus" class="checker-status" role="status" aria-live="polite"></p>' +
          "</form>"
        );
      } else {
        parts.push(
          '<p class="override-restricted">Only an authorized practitioner can override a detected conflict or allergy alert. Please consult your doctor or pharmacist.</p>'
        );
      }
    }

    resultsEl.innerHTML = parts.join("");
    refreshIcons();
  }

  async function runCheck(medicine, medicineB) {
    setBusy(true);
    setStatus("Checking for potential conflicts...", "loading");

    try {
      const response = await fetch("/api/prescriptions/check", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": window.CSRF_TOKEN || "",
        },
        body: JSON.stringify({ medicine: medicine, medicine_b: medicineB || "" }),
      });

      const data = await response.json().catch(function () {
        return {};
      });

      if (!response.ok) {
        resultsEl.innerHTML = "";
        setStatus(data.error || "Could not check your prescriptions. Please try again.", "error");
        return;
      }

      lastCheck = { medicine: medicine, medicine_b: medicineB || "" };

      const conflictCount = Array.isArray(data.conflicts) ? data.conflicts.length : 0;
      const allergyCount = Array.isArray(data.allergy_alerts) ? data.allergy_alerts.length : 0;
      const alertCount = conflictCount + allergyCount;
      if (alertCount > 0) {
        setStatus(
          alertCount === 1
            ? "1 potential conflict needs attention."
            : alertCount + " potential conflicts need attention.",
          "error"
        );
      } else {
        setStatus("");
      }

      renderConflicts(data);
    } catch (error) {
      resultsEl.innerHTML = "";
      setStatus("Network error while checking prescriptions. Please try again.", "error");
    } finally {
      setBusy(false);
    }
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    const medicine = (input.value || "").trim();
    const medicineB = inputB ? (inputB.value || "").trim() : "";

    if (!medicine && !medicineB) {
      setStatus("Enter at least one medicine name to check.", "error");
      input.setAttribute("aria-invalid", "true");
      input.focus();
      return;
    }
    input.removeAttribute("aria-invalid");
    if (inputB) inputB.removeAttribute("aria-invalid");

    runCheck(medicine, medicineB);
  });

  if (checkActiveButton) {
    checkActiveButton.addEventListener("click", function () {
      runCheck("", "");
    });
  }

  resultsEl.addEventListener("submit", async function (event) {
    if (!event.target || event.target.id !== "overrideForm") return;
    event.preventDefault();
    if (!lastCheck) return;

    const textarea = document.getElementById("overrideJustification");
    const button = document.getElementById("overrideButton");
    const overrideStatus = document.getElementById("overrideStatus");
    const justification = (textarea.value || "").trim();

    if (!justification) {
      overrideStatus.textContent = "Enter a clinical justification before recording an override.";
      overrideStatus.className = "checker-status is-error";
      textarea.setAttribute("aria-invalid", "true");
      textarea.focus();
      return;
    }
    textarea.removeAttribute("aria-invalid");

    if (window.MediLink && window.MediLink.setLoading) {
      window.MediLink.setLoading(button, true);
    } else {
      button.disabled = true;
    }
    overrideStatus.textContent = "Recording override...";
    overrideStatus.className = "checker-status is-loading";

    try {
      const response = await fetch("/api/prescriptions/check/override", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": window.CSRF_TOKEN || "",
        },
        body: JSON.stringify({
          medicine: lastCheck.medicine,
          medicine_b: lastCheck.medicine_b,
          justification: justification,
        }),
      });

      const data = await response.json().catch(function () {
        return {};
      });

      if (!response.ok) {
        overrideStatus.textContent = data.error || "Could not record the override. Please try again.";
        overrideStatus.className = "checker-status is-error";
        if (window.MediLink && window.MediLink.setLoading) {
          window.MediLink.setLoading(button, false);
        } else {
          button.disabled = false;
        }
        return;
      }

      overrideStatus.textContent = data.message || "Override recorded with documented clinical justification.";
      overrideStatus.className = "checker-status is-success";
      textarea.disabled = true;
      if (window.MediLink && window.MediLink.setLoading) {
        window.MediLink.setLoading(button, false);
      }
      button.disabled = true;
    } catch (error) {
      overrideStatus.textContent = "Network error while recording the override. Please try again.";
      overrideStatus.className = "checker-status is-error";
      if (window.MediLink && window.MediLink.setLoading) {
        window.MediLink.setLoading(button, false);
      } else {
        button.disabled = false;
      }
    }
  });
})();

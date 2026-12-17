(function () {
  const form = document.getElementById("conflictCheckForm");
  if (!form) return;

  const input = document.getElementById("medicineName");
  const checkButton = document.getElementById("checkButton");
  const checkActiveButton = document.getElementById("checkActiveButton");
  const statusEl = document.getElementById("checkerStatus");
  const resultsEl = document.getElementById("conflictResults");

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
    checkButton.disabled = busy;
    if (checkActiveButton) checkActiveButton.disabled = busy;
  }

  function renderConflicts(data) {
    const parts = [];
    const conflictCount = Array.isArray(data.conflicts) ? data.conflicts.length : 0;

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
    } else if (data.message) {
      parts.push('<p class="conflict-safe">' + escapeHtml(data.message) + "</p>");
    } else {
      const checked = escapeHtml(data.checked_medicine || "");
      const message = checked
        ? "No known conflicts were found between " + checked + " and your active prescriptions."
        : "No known conflicts were found among your active prescriptions.";
      parts.push('<p class="conflict-safe">' + message + "</p>");
    }

    if (data.advisory) {
      parts.push(
        '<p class="consult-advisory">' +
          '<i data-lucide="stethoscope" class="icon-xs" aria-hidden="true"></i>' +
          "<span>" + escapeHtml(data.advisory) + "</span>" +
        "</p>"
      );
    }

    resultsEl.innerHTML = parts.join("");
    refreshIcons();
  }

  async function runCheck(medicine) {
    setBusy(true);
    setStatus("Checking for potential conflicts...", "loading");

    try {
      const response = await fetch("/api/prescriptions/check", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": window.CSRF_TOKEN || "",
        },
        body: JSON.stringify({ medicine: medicine }),
      });

      const data = await response.json().catch(function () {
        return {};
      });

      if (!response.ok) {
        resultsEl.innerHTML = "";
        setStatus(data.error || "Could not check your prescriptions. Please try again.", "error");
        return;
      }

      const count = Array.isArray(data.conflicts) ? data.conflicts.length : 0;
      if (count > 0) {
        setStatus(
          count === 1
            ? "1 potential conflict needs attention."
            : count + " potential conflicts need attention.",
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

    if (!medicine) {
      setStatus("Enter a medicine name to check.", "error");
      input.focus();
      return;
    }

    runCheck(medicine);
  });

  if (checkActiveButton) {
    checkActiveButton.addEventListener("click", function () {
      runCheck("");
    });
  }
})();

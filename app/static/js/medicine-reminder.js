(function () {
  "use strict";

  const MAX_REMINDERS = 30;
  const TIME_PATTERN = /^([01]\d|2[0-3]):[0-5]\d$/;
  const ACTIONS = ["taken", "skipped"];
  const STATUS_LABELS = {
    pending: "Pending",
    taken: "Taken",
    skipped: "Skipped",
  };

  const list = document.getElementById("reminderList");
  const form = document.getElementById("medicineReminderForm");
  if (!list || !form) return;

  const escapeHtml = (value) =>
    window.MediLink && typeof window.MediLink.escapeHtml === "function"
      ? window.MediLink.escapeHtml(value)
      : String(value)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");

  const refreshIcons = () => {
    if (window.MediLink && typeof window.MediLink.initIcons === "function") {
      window.MediLink.initIcons();
    } else if (window.lucide) {
      window.lucide.createIcons();
    }
  };

  function pad2(value) {
    return String(value).padStart(2, "0");
  }

  function localDateKey(date) {
    return (
      date.getFullYear() +
      "-" +
      pad2(date.getMonth() + 1) +
      "-" +
      pad2(date.getDate())
    );
  }

  function todayKey() {
    return localDateKey(new Date());
  }

  let reminders = Array.isArray(window.INITIAL_MEDICINE_REMINDERS)
    ? window.INITIAL_MEDICINE_REMINDERS
    : [];
  let historyLog = Array.isArray(window.INITIAL_MEDICINE_HISTORY)
    ? window.INITIAL_MEDICINE_HISTORY
    : [];
  const notifiedKeys = new Set();
  let notificationTimer = null;
  let requestInFlight = false;

  async function apiRequest(url, method, body) {
    const options = {
      method: method || "GET",
      headers: { Accept: "application/json" },
    };
    if (method && method !== "GET") {
      options.headers["Content-Type"] = "application/json";
      options.headers["X-CSRFToken"] = window.CSRF_TOKEN || "";
      options.body = JSON.stringify(body || {});
    }

    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.error || "Request failed. Please try again.");
    }
    return data;
  }

  function applyState(data) {
    if (!data || typeof data !== "object") return;
    if (Array.isArray(data.reminders)) reminders = data.reminders;
    if (Array.isArray(data.history)) historyLog = data.history;
    render();
  }

  function formatTime(time24) {
    const parts = String(time24).split(":");
    const hours = Number(parts[0]);
    const minutes = parts[1] || "00";
    if (!Number.isFinite(hours)) return time24;
    const suffix = hours >= 12 ? "PM" : "AM";
    const hour12 = hours % 12 === 0 ? 12 : hours % 12;
    return hour12 + ":" + minutes + " " + suffix;
  }

  function formatDateLabel(dateKey) {
    if (dateKey === todayKey()) return "Today";
    const parts = dateKey.split("-").map(Number);
    const date = new Date(parts[0], parts[1] - 1, parts[2]);
    if (Number.isNaN(date.getTime())) return dateKey;
    try {
      return new Intl.DateTimeFormat(undefined, {
        weekday: "short",
        day: "numeric",
        month: "short",
        year: "numeric",
      }).format(date);
    } catch (error) {
      return dateKey;
    }
  }

  function formatRecordedAt(iso) {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return iso;
    try {
      return new Intl.DateTimeFormat(undefined, {
        day: "numeric",
        month: "short",
        hour: "numeric",
        minute: "2-digit",
      }).format(date);
    } catch (error) {
      return iso;
    }
  }

  function setStatus(element, message, kind) {
    if (!element) return;
    element.textContent = message || "";
    element.classList.toggle("is-success", kind === "success");
    element.classList.toggle("is-error", kind === "error");
  }

  function renderTodayLabel() {
    const label = document.getElementById("reminderTodayLabel");
    if (!label) return;
    try {
      label.textContent = new Intl.DateTimeFormat(undefined, {
        weekday: "short",
        day: "numeric",
        month: "short",
      }).format(new Date());
    } catch (error) {
      label.textContent = "Today";
    }
  }

  function renderSummary() {
    const total = reminders.length;
    const taken = reminders.filter((item) => item.status === "taken").length;
    const skipped = reminders.filter((item) => item.status === "skipped").length;
    const pending = total - taken - skipped;
    const adherence = total ? Math.round((taken / total) * 100) : 0;

    const totalEl = document.getElementById("reminderTotal");
    const takenEl = document.getElementById("reminderTaken");
    const pendingEl = document.getElementById("reminderPending");
    const skippedMeta = document.getElementById("reminderSkippedMeta");
    const adherenceEl = document.getElementById("reminderAdherence");
    const progressBar = document.getElementById("reminderProgressBar");

    if (totalEl) totalEl.textContent = String(total);
    if (takenEl) takenEl.textContent = String(taken);
    if (pendingEl) pendingEl.textContent = String(pending);
    if (skippedMeta) skippedMeta.textContent = skipped + " skipped";
    if (adherenceEl) adherenceEl.textContent = adherence + "%";
    if (progressBar) progressBar.style.transform = `scaleX(${adherence / 100})`;
  }

  function reminderMarkup(item) {
    const safeId = escapeHtml(String(item.id));
    const status = STATUS_LABELS[item.status] ? item.status : "pending";
    let actions = "";

    if (status === "pending") {
      actions =
        '<button type="button" class="reminder-action-btn action-take" data-action="take" data-id="' +
        safeId +
        '" aria-label="Mark ' +
        escapeHtml(item.medicine) +
        ' as taken" title="Mark taken">' +
        '<i data-lucide="check" aria-hidden="true"></i></button>' +
        '<button type="button" class="reminder-action-btn action-skip" data-action="skip" data-id="' +
        safeId +
        '" aria-label="Skip ' +
        escapeHtml(item.medicine) +
        '" title="Skip">' +
        '<i data-lucide="minus" aria-hidden="true"></i></button>';
    } else {
      actions =
        '<button type="button" class="reminder-action-btn" data-action="undo" data-id="' +
        safeId +
        '" aria-label="Undo status for ' +
        escapeHtml(item.medicine) +
        '" title="Undo">' +
        '<i data-lucide="rotate-ccw" aria-hidden="true"></i></button>';
    }

    actions +=
      '<button type="button" class="reminder-action-btn action-remove" data-action="remove" data-id="' +
      safeId +
      '" aria-label="Remove ' +
      escapeHtml(item.medicine) +
      '" title="Remove">' +
      '<i data-lucide="trash-2" aria-hidden="true"></i></button>';

    return (
      '<li class="reminder-item is-' +
      status +
      '">' +
      '<time class="reminder-time" datetime="' +
      escapeHtml(item.time) +
      '">' +
      escapeHtml(formatTime(item.time)) +
      "</time>" +
      '<div class="reminder-main">' +
      '<div class="reminder-name">' +
      escapeHtml(item.medicine) +
      ' <span class="reminder-dose">· ' +
      escapeHtml(item.dose) +
      "</span></div>" +
      '<div class="reminder-instruction">' +
      escapeHtml(item.instruction) +
      "</div>" +
      "</div>" +
      '<div class="reminder-item-right">' +
      '<span class="reminder-pill pill-' +
      status +
      '">' +
      STATUS_LABELS[status] +
      "</span>" +
      '<div class="reminder-actions">' +
      actions +
      "</div>" +
      "</div>" +
      "</li>"
    );
  }

  function historyMarkup(entry) {
    const action = ACTIONS.includes(entry.action) ? entry.action : "skipped";
    return (
      '<li class="reminder-history-item">' +
      '<span class="reminder-pill pill-' +
      action +
      '">' +
      STATUS_LABELS[action] +
      "</span>" +
      '<div class="reminder-history-main">' +
      '<div class="reminder-name">' +
      escapeHtml(entry.medicine) +
      ' <span class="reminder-dose">· ' +
      escapeHtml(entry.dose) +
      "</span></div>" +
      '<div class="reminder-history-meta">' +
      escapeHtml(formatDateLabel(entry.date)) +
      " · Scheduled " +
      escapeHtml(formatTime(entry.scheduled_time)) +
      ' · Logged <time datetime="' +
      escapeHtml(entry.recorded_at) +
      '">' +
      escapeHtml(formatRecordedAt(entry.recorded_at)) +
      "</time>" +
      "</div>" +
      "</div>" +
      "</li>"
    );
  }

  function renderHistory() {
    const historyList = document.getElementById("reminderHistoryList");
    if (historyList) {
      const sorted = historyLog.slice().sort((a, b) => {
        return Date.parse(b.recorded_at) - Date.parse(a.recorded_at);
      });
      if (!sorted.length) {
        historyList.innerHTML =
          '<li class="reminder-empty"><strong>No history yet</strong>' +
          "Mark a dose as taken or skipped to start your demo adherence log.</li>";
      } else {
        historyList.innerHTML = sorted.map(historyMarkup).join("");
      }
    }

    const total = historyLog.length;
    const taken = historyLog.filter((entry) => entry.action === "taken").length;
    const skipped = total - taken;
    const adherence = total ? Math.round((taken / total) * 100) : 0;

    const totalEl = document.getElementById("historyTotal");
    const takenEl = document.getElementById("historyTaken");
    const skippedEl = document.getElementById("historySkipped");
    const adherenceEl = document.getElementById("historyAdherence");

    if (totalEl) totalEl.textContent = String(total);
    if (takenEl) takenEl.textContent = String(taken);
    if (skippedEl) skippedEl.textContent = String(skipped);
    if (adherenceEl) adherenceEl.textContent = adherence + "%";
  }

  function render() {
    const sorted = reminders.slice().sort((a, b) => {
      if (a.time !== b.time) return a.time.localeCompare(b.time);
      return a.medicine.localeCompare(b.medicine);
    });

    if (!sorted.length) {
      list.innerHTML =
        '<li class="reminder-empty"><strong>No reminders yet</strong>' +
        "Add a medicine on the right to create a reminder.</li>";
    } else {
      list.innerHTML = sorted.map(reminderMarkup).join("");
    }

    renderSummary();
    renderHistory();
    refreshIcons();
  }

  function notificationSupported() {
    return "Notification" in window && typeof window.Notification === "function";
  }

  function setNotificationStatus(message, kind) {
    setStatus(document.getElementById("notificationStatus"), message, kind);
  }

  function showBrowserNotification(title, body, tag) {
    if (
      !notificationSupported() ||
      window.Notification.permission !== "granted"
    ) {
      return false;
    }
    try {
      const notification = new window.Notification(title, {
        body: body,
        tag: tag,
      });
      notification.onclick = function () {
        if (typeof window.focus === "function") window.focus();
        notification.close();
      };
      return true;
    } catch (error) {
      return false;
    }
  }

  function checkDueReminders() {
    if (
      !notificationSupported() ||
      window.Notification.permission !== "granted"
    ) {
      return;
    }
    const now = new Date();
    const currentTime = pad2(now.getHours()) + ":" + pad2(now.getMinutes());
    const date = localDateKey(now);
    reminders.forEach((item) => {
      if (item.status !== "pending" || item.time !== currentTime) return;
      const key = date + "|" + item.id + "|" + item.time;
      if (notifiedKeys.has(key)) return;
      notifiedKeys.add(key);
      const sent = showBrowserNotification(
        "Medicine reminder (Demo)",
        item.medicine +
          " " +
          item.dose +
          " — " +
          item.instruction +
          " (scheduled " +
          formatTime(item.time) +
          ")",
        "medilink-demo-" + item.id + "-" + date + "-" + item.time
      );
      if (sent) {
        setNotificationStatus(
          "Demo notification sent for " +
            item.medicine +
            " at " +
            formatTime(item.time) +
            ".",
          "success"
        );
      } else {
        setNotificationStatus(
          "Could not show a browser notification for " + item.medicine + ".",
          "error"
        );
      }
    });
  }

  function updateNotificationUI() {
    const enableBtn = document.getElementById("enableNotificationsBtn");
    const testBtn = document.getElementById("testNotificationBtn");
    if (!enableBtn) return;
    const label = enableBtn.querySelector("span");

    if (!notificationSupported()) {
      enableBtn.disabled = true;
      if (testBtn) testBtn.disabled = true;
      if (label) label.textContent = "Notifications unavailable";
      setNotificationStatus(
        "Browser notifications are not supported in this browser.",
        "error"
      );
      return;
    }

    const permission = window.Notification.permission;
    if (permission === "granted") {
      enableBtn.disabled = true;
      if (label) label.textContent = "Demo notifications enabled";
      if (testBtn) testBtn.disabled = false;
      if (!notificationTimer) {
        notificationTimer = setInterval(checkDueReminders, 5000);
      }
      setNotificationStatus(
        "Demo notifications are on while this page stays open.",
        "success"
      );
    } else if (permission === "denied") {
      enableBtn.disabled = true;
      if (testBtn) testBtn.disabled = true;
      if (label) label.textContent = "Notifications blocked";
      setNotificationStatus(
        "Notifications are blocked in this browser. Allow them in site settings to use the demo.",
        "error"
      );
    } else {
      enableBtn.disabled = false;
      if (testBtn) testBtn.disabled = true;
      if (label) label.textContent = "Enable demo notifications";
      setNotificationStatus(
        "Browser notifications are off. Enable them for demo alerts while this page is open.",
        ""
      );
    }
  }

  list.addEventListener("click", async (event) => {
    const button = event.target.closest("button[data-action][data-id]");
    if (!button || requestInFlight) return;
    const id = button.getAttribute("data-id");
    const action = button.getAttribute("data-action");
    const item = reminders.find((entry) => String(entry.id) === String(id));
    const statusEl = document.getElementById("reminderListStatus");
    if (!item) return;

    let request;
    let successMessage;
    if (action === "take") {
      request = {
        url: "/api/medicine-reminders/" + encodeURIComponent(id) + "/status",
        method: "POST",
        body: { action: "taken" },
      };
      successMessage =
        "Marked " + item.medicine + " as taken and logged it in history.";
    } else if (action === "skip") {
      request = {
        url: "/api/medicine-reminders/" + encodeURIComponent(id) + "/status",
        method: "POST",
        body: { action: "skipped" },
      };
      successMessage =
        "Marked " + item.medicine + " as skipped and logged it in history.";
    } else if (action === "undo") {
      request = {
        url: "/api/medicine-reminders/" + encodeURIComponent(id) + "/status",
        method: "POST",
        body: { action: "pending" },
      };
      successMessage =
        "Reset " + item.medicine + " to pending and removed today's log entry.";
    } else if (action === "remove") {
      request = {
        url: "/api/medicine-reminders/" + encodeURIComponent(id),
        method: "DELETE",
        body: {},
      };
      successMessage = "Removed " + item.medicine + " from your schedule.";
    } else {
      return;
    }

    requestInFlight = true;
    button.disabled = true;
    try {
      const data = await apiRequest(request.url, request.method, request.body);
      applyState(data);
      setStatus(statusEl, successMessage, "success");
    } catch (error) {
      setStatus(statusEl, error.message, "error");
    } finally {
      requestInFlight = false;
      button.disabled = false;
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (requestInFlight) return;
    const nameInput = document.getElementById("medicineName");
    const doseInput = document.getElementById("medicineDose");
    const timeInput = document.getElementById("medicineTime");
    const instructionInput = document.getElementById("medicineInstruction");
    const statusEl = document.getElementById("reminderFormStatus");
    const submitBtn = form.querySelector('button[type="submit"]');

    const medicine = nameInput ? nameInput.value.trim() : "";
    const dose = doseInput ? doseInput.value.trim() : "";
    const time = timeInput ? timeInput.value.trim() : "";
    const instruction = instructionInput
      ? instructionInput.value.trim()
      : "With food";

    if (!medicine || !dose) {
      setStatus(statusEl, "Enter both a medicine name and dose.", "error");
      return;
    }
    if (!TIME_PATTERN.test(time)) {
      setStatus(statusEl, "Choose a valid reminder time.", "error");
      return;
    }
    if (reminders.length >= MAX_REMINDERS) {
      setStatus(statusEl, "This demo keeps up to 30 reminders.", "error");
      return;
    }

    requestInFlight = true;
    if (submitBtn) submitBtn.disabled = true;
    try {
      const data = await apiRequest("/api/medicine-reminders", "POST", {
        medicine: medicine,
        dose: dose,
        time: time,
        instruction: instruction || "With food",
      });
      applyState(data);
      checkDueReminders();
      form.reset();
      setStatus(
        statusEl,
        "Added reminder for " + medicine + " at " + formatTime(time) + ".",
        "success"
      );
      if (nameInput) nameInput.focus();
    } catch (error) {
      setStatus(statusEl, error.message, "error");
    } finally {
      requestInFlight = false;
      if (submitBtn) submitBtn.disabled = false;
    }
  });

  const enableBtn = document.getElementById("enableNotificationsBtn");
  if (enableBtn) {
    enableBtn.addEventListener("click", () => {
      if (!notificationSupported()) {
        updateNotificationUI();
        return;
      }
      let handled = false;
      const handlePermission = (permission) => {
        if (handled) return;
        handled = true;
        updateNotificationUI();
        if (permission === "granted") {
          setNotificationStatus(
            "Demo notifications enabled. Keep this page open for scheduled alerts.",
            "success"
          );
          checkDueReminders();
        } else if (permission === "denied") {
          setNotificationStatus(
            "Notifications are blocked in this browser. Allow them in site settings to use the demo.",
            "error"
          );
        } else {
          setNotificationStatus("Browser notifications are still off.", "");
        }
      };
      try {
        const result = window.Notification.requestPermission(handlePermission);
        if (typeof result === "string") {
          handlePermission(result);
        } else if (result && typeof result.then === "function") {
          result.then(handlePermission).catch(() => {
            setNotificationStatus(
              "Could not enable browser notifications.",
              "error"
            );
          });
        }
      } catch (error) {
        setNotificationStatus(
          "Could not enable browser notifications.",
          "error"
        );
      }
    });
  }

  const testBtn = document.getElementById("testNotificationBtn");
  if (testBtn) {
    testBtn.addEventListener("click", () => {
      const sent = showBrowserNotification(
        "Medicine reminder (Demo test)",
        "This is a test notification from the MediLink medicine reminder demo.",
        "medilink-demo-test-" + Date.now()
      );
      if (sent) {
        setNotificationStatus(
          "Test notification sent to your browser.",
          "success"
        );
      } else {
        setNotificationStatus("Enable browser notifications first.", "error");
      }
    });
  }

  const resetBtn = document.getElementById("resetDemoBtn");
  if (resetBtn) {
    resetBtn.addEventListener("click", async () => {
      if (requestInFlight) return;
      requestInFlight = true;
      resetBtn.disabled = true;
      try {
        const data = await apiRequest("/api/medicine-reminders/reset", "POST", {});
        notifiedKeys.clear();
        applyState(data);
        setStatus(
          document.getElementById("reminderListStatus"),
          "Demo reminders and history reset to sample data.",
          "success"
        );
        setStatus(
          document.getElementById("reminderHistoryStatus"),
          "Demo history cleared.",
          "success"
        );
      } catch (error) {
        setStatus(
          document.getElementById("reminderListStatus"),
          error.message,
          "error"
        );
      } finally {
        requestInFlight = false;
        resetBtn.disabled = false;
      }
    });
  }

  renderTodayLabel();
  updateNotificationUI();
  render();
})();

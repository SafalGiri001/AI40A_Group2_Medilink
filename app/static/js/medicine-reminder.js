(function () {
  "use strict";

  const STORAGE_KEY = "medilink.medicineReminder.demo.v1";
  const HISTORY_KEY = "medilink.medicineReminder.demo.history.v1";
  const MAX_REMINDERS = 30;
  const MAX_HISTORY = 200;
  const TIME_PATTERN = /^([01]\d|2[0-3]):[0-5]\d$/;
  const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
  const STATUSES = ["pending", "taken", "skipped"];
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

  function makeId(prefix) {
    return (
      (prefix || "reminder") +
      "-" +
      Date.now() +
      "-" +
      Math.random().toString(36).slice(2, 8)
    );
  }

  const sampleReminders = () => {
    const source = Array.isArray(window.MEDICINE_REMINDER_SAMPLES)
      ? window.MEDICINE_REMINDER_SAMPLES
      : [];
    return source.map((item) => ({
      id: String(item.id || makeId("reminder")),
      medicine: String(item.medicine || "Medicine"),
      dose: String(item.dose || ""),
      time: TIME_PATTERN.test(String(item.time)) ? String(item.time) : "08:00",
      instruction: String(item.instruction || "With food"),
      status: STATUSES.includes(item.status) ? item.status : "pending",
    }));
  };

  function sanitizeReminder(item) {
    if (!item || typeof item !== "object") return null;
    const medicine = String(item.medicine || "").trim().slice(0, 80);
    const dose = String(item.dose || "").trim().slice(0, 40);
    const time = String(item.time || "").trim();
    const instruction = String(item.instruction || "With food").trim().slice(0, 60);
    if (!medicine || !dose || !TIME_PATTERN.test(time)) return null;
    return {
      id: String(item.id || makeId("reminder")).slice(0, 80),
      medicine: medicine,
      dose: dose,
      time: time,
      instruction: instruction || "With food",
      status: STATUSES.includes(item.status) ? item.status : "pending",
    };
  }

  function loadReminders() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return sampleReminders();
      const parsed = JSON.parse(raw);
      const storedList = Array.isArray(parsed)
        ? parsed
        : parsed && typeof parsed === "object" && Array.isArray(parsed.reminders)
          ? parsed.reminders
          : null;
      if (!storedList) return sampleReminders();

      const storedDate =
        !Array.isArray(parsed) && parsed ? String(parsed.date || "") : "";
      const cleaned = storedList
        .map(sanitizeReminder)
        .filter(Boolean)
        .slice(0, MAX_REMINDERS);
      if (storedDate && storedDate !== todayKey()) {
        cleaned.forEach((item) => {
          item.status = "pending";
        });
      }
      return cleaned;
    } catch (error) {
      return sampleReminders();
    }
  }

  function saveReminders() {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ date: todayKey(), reminders: reminders })
      );
      return true;
    } catch (error) {
      return false;
    }
  }

  function sanitizeHistoryEntry(item) {
    if (!item || typeof item !== "object") return null;
    const date = String(item.date || "").trim();
    const action = String(item.action || "").trim();
    const medicine = String(item.medicine || "").trim().slice(0, 80);
    const dose = String(item.dose || "").trim().slice(0, 40);
    const scheduledTime = String(item.scheduledTime || "").trim();
    if (
      !DATE_PATTERN.test(date) ||
      !ACTIONS.includes(action) ||
      !medicine ||
      !dose ||
      !TIME_PATTERN.test(scheduledTime)
    ) {
      return null;
    }
    let recordedAt = String(item.recordedAt || "");
    if (!recordedAt || Number.isNaN(Date.parse(recordedAt))) {
      recordedAt = new Date().toISOString();
    }
    return {
      id: String(item.id || makeId("log")).slice(0, 80),
      reminderId: String(item.reminderId || "").slice(0, 80),
      date: date,
      medicine: medicine,
      dose: dose,
      scheduledTime: scheduledTime,
      action: action,
      recordedAt: recordedAt,
    };
  }

  function loadHistory() {
    try {
      const raw = localStorage.getItem(HISTORY_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];
      return parsed
        .map(sanitizeHistoryEntry)
        .filter(Boolean)
        .slice(0, MAX_HISTORY);
    } catch (error) {
      return [];
    }
  }

  function saveHistory() {
    try {
      localStorage.setItem(HISTORY_KEY, JSON.stringify(historyLog));
      return true;
    } catch (error) {
      return false;
    }
  }

  function recordHistory(item, action) {
    const date = todayKey();
    historyLog = historyLog.filter(
      (entry) => !(entry.reminderId === item.id && entry.date === date)
    );
    historyLog.unshift({
      id: makeId("log"),
      reminderId: item.id,
      date: date,
      medicine: item.medicine,
      dose: item.dose,
      scheduledTime: item.time,
      action: action,
      recordedAt: new Date().toISOString(),
    });
    if (historyLog.length > MAX_HISTORY) {
      historyLog = historyLog.slice(0, MAX_HISTORY);
    }
    saveHistory();
  }

  function removeTodayHistory(reminderId) {
    const date = todayKey();
    const before = historyLog.length;
    historyLog = historyLog.filter(
      (entry) => !(entry.reminderId === reminderId && entry.date === date)
    );
    if (historyLog.length !== before) {
      saveHistory();
    }
  }

  let reminders = loadReminders();
  let historyLog = loadHistory();
  const notifiedKeys = new Set();
  let notificationTimer = null;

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
    if (progressBar) progressBar.style.width = adherence + "%";
  }

  function reminderMarkup(item) {
    const safeId = escapeHtml(item.id);
    const status = item.status;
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
    const action = entry.action;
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
      escapeHtml(formatTime(entry.scheduledTime)) +
      ' · Logged <time datetime="' +
      escapeHtml(entry.recordedAt) +
      '">' +
      escapeHtml(formatRecordedAt(entry.recordedAt)) +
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
        return Date.parse(b.recordedAt) - Date.parse(a.recordedAt);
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
        '<li class="reminder-empty"><strong>No sample reminders yet</strong>' +
        "Add a medicine on the right to create a demo reminder.</li>";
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

  list.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action][data-id]");
    if (!button) return;
    const id = button.getAttribute("data-id");
    const action = button.getAttribute("data-action");
    const item = reminders.find((entry) => entry.id === id);
    const statusEl = document.getElementById("reminderListStatus");
    if (!item) return;

    if (action === "take") {
      item.status = "taken";
      recordHistory(item, "taken");
      setStatus(
        statusEl,
        "Marked " + item.medicine + " as taken and logged it in history (demo).",
        "success"
      );
    } else if (action === "skip") {
      item.status = "skipped";
      recordHistory(item, "skipped");
      setStatus(
        statusEl,
        "Marked " + item.medicine + " as skipped and logged it in history (demo).",
        "success"
      );
    } else if (action === "undo") {
      item.status = "pending";
      removeTodayHistory(item.id);
      setStatus(
        statusEl,
        "Reset " + item.medicine + " to pending and removed today's log entry.",
        "success"
      );
    } else if (action === "remove") {
      reminders = reminders.filter((entry) => entry.id !== id);
      setStatus(
        statusEl,
        "Removed " + item.medicine + " from the demo schedule.",
        "success"
      );
    } else {
      return;
    }

    saveReminders();
    render();
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const nameInput = document.getElementById("medicineName");
    const doseInput = document.getElementById("medicineDose");
    const timeInput = document.getElementById("medicineTime");
    const instructionInput = document.getElementById("medicineInstruction");
    const statusEl = document.getElementById("reminderFormStatus");

    const medicine = nameInput ? nameInput.value.trim() : "";
    const dose = doseInput ? doseInput.value.trim() : "";
    const time = timeInput ? timeInput.value.trim() : "";
    const instruction = instructionInput ? instructionInput.value.trim() : "With food";

    if (!medicine || !dose) {
      setStatus(statusEl, "Enter both a medicine name and dose.", "error");
      return;
    }
    if (!TIME_PATTERN.test(time)) {
      setStatus(statusEl, "Choose a valid reminder time.", "error");
      return;
    }
    if (reminders.length >= MAX_REMINDERS) {
      setStatus(statusEl, "This demo keeps up to " + MAX_REMINDERS + " reminders.", "error");
      return;
    }

    const entry = {
      id: makeId("reminder"),
      medicine: medicine.slice(0, 80),
      dose: dose.slice(0, 40),
      time: time,
      instruction: (instruction || "With food").slice(0, 60),
      status: "pending",
    };

    reminders.push(entry);
    saveReminders();
    render();
    checkDueReminders();
    form.reset();
    setStatus(statusEl, "Added sample reminder for " + entry.medicine + " at " + formatTime(entry.time) + ".", "success");
    if (nameInput) nameInput.focus();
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
            setNotificationStatus("Could not enable browser notifications.", "error");
          });
        }
      } catch (error) {
        setNotificationStatus("Could not enable browser notifications.", "error");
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
        setNotificationStatus("Test notification sent to your browser.", "success");
      } else {
        setNotificationStatus("Enable browser notifications first.", "error");
      }
    });
  }

  const resetBtn = document.getElementById("resetDemoBtn");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      reminders = sampleReminders();
      historyLog = [];
      notifiedKeys.clear();
      saveReminders();
      saveHistory();
      render();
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
    });
  }

  renderTodayLabel();
  updateNotificationUI();
  render();
})();

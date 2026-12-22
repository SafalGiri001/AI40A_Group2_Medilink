(function () {
  "use strict";

  const STORAGE_KEY = "medilink.medicineReminder.demo.v1";
  const MAX_REMINDERS = 30;
  const TIME_PATTERN = /^([01]\d|2[0-3]):[0-5]\d$/;
  const STATUSES = ["pending", "taken", "skipped"];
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

  const sampleReminders = () => {
    const source = Array.isArray(window.MEDICINE_REMINDER_SAMPLES)
      ? window.MEDICINE_REMINDER_SAMPLES
      : [];
    return source.map((item) => ({
      id: String(item.id || makeId()),
      medicine: String(item.medicine || "Medicine"),
      dose: String(item.dose || ""),
      time: TIME_PATTERN.test(String(item.time)) ? String(item.time) : "08:00",
      instruction: String(item.instruction || "With food"),
      status: STATUSES.includes(item.status) ? item.status : "pending",
    }));
  };

  let reminders = loadReminders();

  function makeId() {
    return "reminder-" + Date.now() + "-" + Math.random().toString(36).slice(2, 8);
  }

  function sanitizeReminder(item) {
    if (!item || typeof item !== "object") return null;
    const medicine = String(item.medicine || "").trim().slice(0, 80);
    const dose = String(item.dose || "").trim().slice(0, 40);
    const time = String(item.time || "").trim();
    const instruction = String(item.instruction || "With food").trim().slice(0, 60);
    if (!medicine || !dose || !TIME_PATTERN.test(time)) return null;
    return {
      id: String(item.id || makeId()).slice(0, 80),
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
      if (!Array.isArray(parsed)) return sampleReminders();
      const cleaned = parsed
        .map(sanitizeReminder)
        .filter(Boolean)
        .slice(0, MAX_REMINDERS);
      return cleaned;
    } catch (error) {
      return sampleReminders();
    }
  }

  function saveReminders() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(reminders));
      return true;
    } catch (error) {
      return false;
    }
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
    refreshIcons();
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
      setStatus(statusEl, "Marked " + item.medicine + " as taken (demo).", "success");
    } else if (action === "skip") {
      item.status = "skipped";
      setStatus(statusEl, "Marked " + item.medicine + " as skipped (demo).", "success");
    } else if (action === "undo") {
      item.status = "pending";
      setStatus(statusEl, "Reset " + item.medicine + " to pending.", "success");
    } else if (action === "remove") {
      reminders = reminders.filter((entry) => entry.id !== id);
      setStatus(statusEl, "Removed " + item.medicine + " from the demo schedule.", "success");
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
      id: makeId(),
      medicine: medicine.slice(0, 80),
      dose: dose.slice(0, 40),
      time: time,
      instruction: (instruction || "With food").slice(0, 60),
      status: "pending",
    };

    reminders.push(entry);
    saveReminders();
    render();
    form.reset();
    setStatus(statusEl, "Added sample reminder for " + entry.medicine + " at " + formatTime(entry.time) + ".", "success");
    if (nameInput) nameInput.focus();
  });

  const resetBtn = document.getElementById("resetDemoBtn");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      reminders = sampleReminders();
      saveReminders();
      render();
      setStatus(
        document.getElementById("reminderListStatus"),
        "Demo reminders reset to sample data.",
        "success"
      );
    });
  }

  renderTodayLabel();
  render();
})();

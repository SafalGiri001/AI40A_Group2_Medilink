/* Smart Reminders page: add and edit follow-up reminders in place.
   Uses the same calendar events API/database as the full calendar page. */
(function () {
  "use strict";

  const EVENTS_ENDPOINT = "/api/calendar/events";
  const FOLLOW_UP_CATEGORIES = [
    "Follow-up", "Check-up", "Lab test", "Imaging", "Therapy", "Other",
  ];
  const MONTHS_SHORT = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];

  const els = {
    content: document.getElementById("followUpPageContent"),
    formModal: document.getElementById("formModal"),
    form: document.getElementById("eventForm"),
    formTitle: document.getElementById("formModalTitle"),
    formEyebrow: document.getElementById("formModalEyebrow"),
    formError: document.getElementById("formError"),
    saveBtn: document.getElementById("saveEventBtn"),
    type: document.getElementById("eventType"),
    category: document.getElementById("eventCategory"),
    title: document.getElementById("eventTitle"),
    date: document.getElementById("eventDate"),
    reminder: document.getElementById("eventReminder"),
    start: document.getElementById("eventStart"),
    end: document.getElementById("eventEnd"),
    provider: document.getElementById("eventProvider"),
    providerLabel: document.getElementById("eventProviderLabel"),
    providerRequired: document.getElementById("eventProviderRequired"),
    location: document.getElementById("eventLocation"),
    locationLabel: document.getElementById("eventLocationLabel"),
    followUpHint: document.getElementById("eventFollowUpHint"),
    notes: document.getElementById("eventNotes"),
    toast: document.getElementById("followUpPageToast"),
  };

  if (!els.content || !els.form || !els.formModal) return;

  const state = {
    reminders: [],
    editingRecordId: null,
    lastFocused: null,
    toastTimer: null,
  };

  function pad(value) {
    return String(value).padStart(2, "0");
  }

  function escapeHtml(value) {
    if (window.MediLink && typeof window.MediLink.escapeHtml === "function") {
      return window.MediLink.escapeHtml(value == null ? "" : value);
    }
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function initIcons() {
    if (window.MediLink && typeof window.MediLink.initIcons === "function") {
      window.MediLink.initIcons();
    } else if (window.lucide) {
      window.lucide.createIcons();
    }
  }

  function normalizeTime(value) {
    const match = /^(\d{1,2}):(\d{2})$/.exec(String(value || "").trim());
    if (!match) return null;
    const hours = Number(match[1]);
    const minutes = Number(match[2]);
    if (hours > 23 || minutes > 59) return null;
    return `${pad(hours)}:${pad(minutes)}`;
  }

  function parseTime(value) {
    const normalized = normalizeTime(value);
    if (!normalized) return null;
    const parts = normalized.split(":");
    return Number(parts[0]) * 60 + Number(parts[1]);
  }

  function minutesToTime(totalMinutes) {
    const clamped = Math.max(0, Math.min(1439, totalMinutes));
    return `${pad(Math.floor(clamped / 60))}:${pad(clamped % 60)}`;
  }

  function formatClock(value) {
    const minutes = parseTime(value);
    if (minutes === null) return "";
    const hours24 = Math.floor(minutes / 60);
    const suffix = hours24 >= 12 ? "PM" : "AM";
    const hours12 = hours24 % 12 || 12;
    return `${hours12}:${pad(minutes % 60)} ${suffix}`;
  }

  function formatDateLabel(value) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ""));
    if (!match) return String(value || "");
    const month = MONTHS_SHORT[Number(match[2]) - 1];
    if (!month) return String(value || "");
    return `${match[3]} ${month} ${match[1]}`;
  }

  function formatTimeLabel(start, end) {
    const startClock = formatClock(start) || "9:00 AM";
    const endClock = formatClock(end);
    return endClock ? `${startClock} – ${endClock}` : startClock;
  }

  function todayISODate() {
    const now = new Date();
    return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
  }

  function toSummary(raw) {
    const value = raw && typeof raw === "object" ? raw : {};
    const numericId =
      value.record_id === null || value.record_id === undefined
        ? null
        : Number(value.record_id);
    const recordId = Number.isFinite(numericId) ? numericId : null;
    const date = String(value.date || "");
    const start = normalizeTime(value.start) || "09:00";
    const end = normalizeTime(value.end) || "";
    const title = String(value.title || value.what || "").trim();
    const location = String(value.location || "").trim();
    const notes = String(value.notes || "").trim();
    return {
      id: String(
        value.id ||
          (recordId !== null ? `custom-${recordId}` : `evt-${Date.now()}`)
      ),
      record_id: recordId,
      type: "follow_up",
      title: title || "Follow-up reminder",
      category: String(value.category || "Follow-up").trim() || "Follow-up",
      date,
      start,
      end,
      provider: String(value.provider || "").trim(),
      location,
      reminder: String(value.reminder || "At time").trim() || "At time",
      notes,
      status: String(value.status || "Active").trim() || "Active",
      editable: value.editable !== false && recordId !== null,
      date_label: formatDateLabel(date),
      time_label: formatTimeLabel(start, end),
      when_iso: `${date}T${start}`,
      what: title || "Follow-up reminder",
      where: location || "Not specified",
      how: notes || "Not specified",
    };
  }

  function compareReminders(first, second) {
    const byDate = first.date.localeCompare(second.date);
    if (byDate !== 0) return byDate;
    const byStart = first.start.localeCompare(second.start);
    if (byStart !== 0) return byStart;
    return first.title.localeCompare(second.title);
  }

  function loadInitialReminders() {
    const initial = Array.isArray(window.INITIAL_FOLLOW_UP_REMINDERS)
      ? window.INITIAL_FOLLOW_UP_REMINDERS
      : [];
    return initial.map(toSummary).filter((item) => item.date);
  }

  function cardHtml(item) {
    const provider = item.provider
      ? `<span class="followup-reminder-sub">${escapeHtml(item.provider)}</span>`
      : "";
    return (
      `<article class="card followup-reminder-card" data-followup-item data-reminder-id="${escapeHtml(String(item.record_id))}" data-followup-date="${escapeHtml(item.date)}">` +
        '<div class="followup-reminder-head">' +
          '<span class="followup-reminder-icon" aria-hidden="true"><i data-lucide="bell-plus"></i></span>' +
          '<p class="followup-reminder-kicker">Follow-up reminder</p>' +
          `<button type="button" class="btn-outline-sm followup-edit-btn" data-edit-followup="${escapeHtml(String(item.record_id))}" aria-label="Edit ${escapeHtml(item.what)}">` +
            '<i data-lucide="pencil" class="icon-xs" aria-hidden="true"></i><span>Edit</span>' +
          "</button>" +
        "</div>" +
        '<dl class="followup-reminder-details">' +
          '<div class="followup-reminder-detail">' +
            '<dt><i data-lucide="calendar-clock" aria-hidden="true"></i><span>Date and time</span></dt>' +
            `<dd><time datetime="${escapeHtml(item.when_iso)}">${escapeHtml(item.date_label)} · ${escapeHtml(item.time_label)}</time></dd>` +
          "</div>" +
          '<div class="followup-reminder-detail">' +
            '<dt><i data-lucide="clipboard-list" aria-hidden="true"></i><span>What</span></dt>' +
            `<dd>${escapeHtml(item.what)}${provider}</dd>` +
          "</div>" +
          '<div class="followup-reminder-detail">' +
            '<dt><i data-lucide="map-pin" aria-hidden="true"></i><span>Where</span></dt>' +
            `<dd>${escapeHtml(item.where)}</dd>` +
          "</div>" +
          '<div class="followup-reminder-detail">' +
            '<dt><i data-lucide="list-checks" aria-hidden="true"></i><span>How</span></dt>' +
            `<dd>${escapeHtml(item.how)}</dd>` +
          "</div>" +
        "</dl>" +
      "</article>"
    );
  }

  function emptyStateHtml() {
    return (
      '<section class="card followup-empty-state" data-followup-empty aria-labelledby="followupEmptyTitle">' +
        '<span class="followup-empty-icon" aria-hidden="true"><i data-lucide="calendar-x"></i></span>' +
        '<h2 id="followupEmptyTitle">No follow-up</h2>' +
        "<p>No follow-up reminders have been added yet. Add one here and its date and time, what, where, and how will appear here and in your calendar.</p>" +
        '<button type="button" class="btn-primary-sm" data-open-followup-form>' +
          '<i data-lucide="bell-plus" class="icon-xs" aria-hidden="true"></i><span>Add follow-up</span>' +
        "</button>" +
      "</section>"
    );
  }

  function renderList() {
    if (!state.reminders.length) {
      els.content.innerHTML = emptyStateHtml();
    } else {
      els.content.innerHTML =
        '<section class="followup-reminder-list" aria-label="Your follow-up reminders" data-followup-list>' +
        state.reminders.map(cardHtml).join("") +
        "</section>";
    }
    initIcons();
  }

  function updateCategoryOptions(preferred) {
    const current = preferred || els.category.value;
    els.category.innerHTML = FOLLOW_UP_CATEGORIES.map(
      (option) =>
        `<option value="${escapeHtml(option)}">${escapeHtml(option)}</option>`
    ).join("");
    if (current && !FOLLOW_UP_CATEGORIES.includes(current)) {
      const custom = document.createElement("option");
      custom.value = current;
      custom.textContent = current;
      els.category.appendChild(custom);
    }
    els.category.value =
      current && Array.from(els.category.options).some((opt) => opt.value === current)
        ? current
        : FOLLOW_UP_CATEGORIES[0];
  }

  function syncTypeFields() {
    if (els.providerLabel) els.providerLabel.textContent = "Doctor name";
    if (els.providerRequired) els.providerRequired.hidden = false;
    els.provider.required = true;
    if (els.locationLabel) els.locationLabel.textContent = "Clinic / Hospital";
    if (els.followUpHint) els.followUpHint.hidden = false;
    const noReminder = els.reminder.querySelector('option[value=""]');
    if (noReminder) noReminder.disabled = true;
    if (!els.reminder.value) els.reminder.value = "At time";
  }

  function restrictTypeToFollowUp() {
    Array.from(els.type.options).forEach((option) => {
      if (option.value !== "follow_up") option.remove();
    });
    els.type.value = "follow_up";
  }

  function clearFormError() {
    els.formError.hidden = true;
    els.formError.textContent = "";
    els.form.querySelectorAll(".is-invalid").forEach((field) => {
      field.classList.remove("is-invalid");
    });
  }

  function showFormError(message, field) {
    els.form.querySelectorAll(".is-invalid").forEach((input) => {
      input.classList.remove("is-invalid");
    });
    els.formError.textContent = message;
    els.formError.hidden = false;
    if (field) {
      field.classList.add("is-invalid");
      field.focus();
    }
  }

  function visibleModal() {
    return els.formModal.hidden ? null : els.formModal;
  }

  function openModal(focusSelector) {
    if (!state.lastFocused) state.lastFocused = document.activeElement;
    els.formModal.hidden = false;
    document.body.classList.add("cal-modal-open");
    initIcons();
    window.requestAnimationFrame(() => {
      const target =
        (focusSelector && els.formModal.querySelector(focusSelector)) ||
        els.formModal.querySelector(".cal-modal-close") ||
        els.formModal;
      if (target) target.focus();
    });
  }

  function closeModal() {
    const restore = state.lastFocused;
    els.formModal.hidden = true;
    document.body.classList.remove("cal-modal-open");
    state.editingRecordId = null;
    state.lastFocused = null;
    if (restore && document.contains(restore)) restore.focus();
  }

  function fillForm(reminder) {
    state.editingRecordId = reminder ? reminder.record_id : null;
    els.form.reset();
    clearFormError();
    els.type.value = "follow_up";
    updateCategoryOptions(reminder ? reminder.category : "Follow-up");
    syncTypeFields();
    els.title.value = reminder ? reminder.title : "";
    els.date.value = reminder ? reminder.date : todayISODate();
    els.start.value = reminder ? reminder.start : "09:00";
    els.end.value = reminder ? reminder.end : "";
    els.reminder.value = reminder ? reminder.reminder || "At time" : "At time";
    els.provider.value = reminder ? reminder.provider : "";
    els.location.value = reminder ? reminder.location : "";
    els.notes.value = reminder ? reminder.notes : "";
    syncTypeFields();

    els.formEyebrow.textContent = reminder
      ? "Edit follow-up reminder"
      : "New follow-up reminder";
    els.formTitle.textContent = reminder
      ? "Edit follow-up reminder"
      : "Add follow-up reminder";
    els.saveBtn.querySelector("span").textContent = reminder
      ? "Save changes"
      : "Save event";
    openModal("#eventTitle");
  }

  async function apiRequest(url, options) {
    const config = Object.assign({ headers: {} }, options || {});
    config.headers = Object.assign(
      { Accept: "application/json" },
      config.headers
    );
    if (config.body !== undefined) {
      config.headers["Content-Type"] = "application/json";
    }
    if (window.CSRF_TOKEN) {
      config.headers["X-CSRFToken"] = window.CSRF_TOKEN;
    }

    const response = await window.fetch(url, config);
    let payload = null;
    try {
      payload = await response.json();
    } catch (error) {
      payload = null;
    }
    if (!response.ok) {
      const message =
        payload && (payload.error || payload.message)
          ? payload.error || payload.message
          : "The follow-up reminder could not be saved. Please try again.";
      throw new Error(message);
    }
    return payload || {};
  }

  function showToast(message) {
    if (!els.toast) return;
    els.toast.textContent = message;
    els.toast.hidden = false;
    window.clearTimeout(state.toastTimer);
    state.toastTimer = window.setTimeout(() => {
      els.toast.hidden = true;
    }, 3200);
  }

  document.addEventListener("click", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;

    const openButton = target.closest("[data-open-followup-form]");
    if (openButton) {
      event.preventDefault();
      fillForm(null);
      return;
    }

    const editButton = target.closest("[data-edit-followup]");
    if (editButton) {
      event.preventDefault();
      const id = Number(editButton.dataset.editFollowup);
      const item = state.reminders.find(
        (reminder) => Number(reminder.record_id) === id
      );
      if (item) fillForm(item);
      return;
    }

    if (target.closest("[data-close-modal]")) {
      closeModal();
      return;
    }

    if (target === els.formModal) closeModal();
  });

  document.addEventListener("keydown", (event) => {
    const modal = visibleModal();
    if (!modal) return;

    if (event.key === "Escape") {
      event.preventDefault();
      closeModal();
      return;
    }

    if (event.key !== "Tab") return;
    const focusable = Array.from(
      modal.querySelectorAll(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
      )
    ).filter((element) => element.offsetParent !== null);
    if (!focusable.length) {
      event.preventDefault();
      modal.focus();
      return;
    }
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (
      event.shiftKey &&
      (document.activeElement === first || document.activeElement === modal)
    ) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });

  els.type.addEventListener("change", syncTypeFields);
  els.form.addEventListener("input", (event) => {
    if (event.target.classList) event.target.classList.remove("is-invalid");
    if (!els.formError.hidden) {
      els.formError.hidden = true;
      els.formError.textContent = "";
    }
  });

  els.form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearFormError();

    const data = new FormData(els.form);
    const title = String(data.get("title") || "").trim();
    const category = String(data.get("category") || "").trim();
    const date = String(data.get("date") || "");
    const start = String(data.get("start") || "");
    const end = String(data.get("end") || "");
    const provider = String(data.get("provider") || "").trim();
    const reminderChoice = String(data.get("reminder") || "").trim();

    if (!title) {
      showFormError("Add a title so you can recognise this event.", els.title);
      return;
    }
    if (!provider) {
      showFormError(
        "Add the doctor's name for this follow-up reminder.",
        els.provider
      );
      return;
    }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) {
      showFormError("Choose a valid date for this event.", els.date);
      return;
    }
    const startMinutes = parseTime(start);
    if (startMinutes === null) {
      showFormError("Choose a start time for this event.", els.start);
      return;
    }

    let normalizedEnd = "";
    if (end) {
      const endMinutes = parseTime(end);
      if (endMinutes === null) {
        showFormError("Choose a valid end time or leave it blank.", els.end);
        return;
      }
      if (endMinutes <= startMinutes) {
        showFormError("End time must be after the start time.", els.end);
        return;
      }
      normalizedEnd = minutesToTime(endMinutes);
    }

    const existing =
      state.editingRecordId !== null
        ? state.reminders.find(
            (item) => Number(item.record_id) === Number(state.editingRecordId)
          )
        : null;

    const payload = {
      type: "follow_up",
      title,
      category: category || "Follow-up",
      date,
      start: minutesToTime(startMinutes),
      end: normalizedEnd,
      provider,
      location: String(data.get("location") || ""),
      reminder: reminderChoice || "At time",
      notes: String(data.get("notes") || ""),
      status: existing ? existing.status : "",
    };

    els.saveBtn.disabled = true;
    els.saveBtn.querySelector("span").textContent = "Saving...";

    try {
      const result = existing
        ? await apiRequest(`${EVENTS_ENDPOINT}/${existing.record_id}`, {
            method: "PUT",
            body: JSON.stringify(payload),
          })
        : await apiRequest(EVENTS_ENDPOINT, {
            method: "POST",
            body: JSON.stringify(payload),
          });
      const saved = toSummary(result.event);
      if (saved.record_id === null) {
        throw new Error(
          "The follow-up reminder could not be saved. Please try again."
        );
      }

      if (existing) {
        state.reminders = state.reminders.map((item) =>
          Number(item.record_id) === saved.record_id ? saved : item
        );
      } else {
        state.reminders.push(saved);
      }
      state.reminders.sort(compareReminders);
      closeModal();
      renderList();
      if (window.MediLinkReminders && window.MediLinkReminders.refresh) {
        window.MediLinkReminders.refresh();
      }
      showToast(
        existing
          ? "Follow-up reminder updated."
          : "Follow-up reminder added to your calendar."
      );
    } catch (error) {
      showFormError(
        error.message ||
          "The follow-up reminder could not be saved. Please try again."
      );
    } finally {
      els.saveBtn.disabled = false;
      els.saveBtn.querySelector("span").textContent =
        state.editingRecordId !== null ? "Save changes" : "Save event";
    }
  });

  restrictTypeToFollowUp();
  updateCategoryOptions("Follow-up");
  syncTypeFields();
  state.reminders = loadInitialReminders();
  state.reminders.sort(compareReminders);
})();

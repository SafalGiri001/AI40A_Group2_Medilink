/* Shared follow-up reminder notifications.
   Polls active reminders, shows in-app and browser alerts at the scheduled
   notification time, and persists snooze/dismiss actions through the API. */
(function () {
  "use strict";

  const ACTIVE_ENDPOINT = "/api/calendar/reminders/active";
  const REFRESH_INTERVAL = 30000;
  const MAX_TIMEOUT = 2147483647;
  const SNOOZE_OPTIONS = [5, 10, 15, 30, 60];
  const MONTHS_SHORT = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];

  const state = {
    reminders: [],
    timers: new Map(),
    visibleAlerts: new Map(),
    shownKeys: new Set(),
    busy: new Set(),
    loading: false,
    started: false,
    pollTimer: null,
    toastTimer: null,
  };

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

  function csrfToken() {
    if (window.CSRF_TOKEN) return window.CSRF_TOKEN;
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function pad(value) {
    return String(value).padStart(2, "0");
  }

  function parseISODate(value) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ""));
    if (!match) return null;
    const date = new Date(
      Number(match[1]),
      Number(match[2]) - 1,
      Number(match[3])
    );
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function parseLocalDateTime(value) {
    const match =
      /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?/.exec(
        String(value || "")
      );
    if (!match) return null;
    const date = new Date(
      Number(match[1]),
      Number(match[2]) - 1,
      Number(match[3]),
      Number(match[4]),
      Number(match[5]),
      Number(match[6] || 0)
    );
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function formatTime(value) {
    const match = /^(\d{1,2}):(\d{2})/.exec(String(value || ""));
    if (!match) return "";
    const hours = Number(match[1]);
    const minutes = Number(match[2]);
    if (hours > 23 || minutes > 59) return "";
    const suffix = hours >= 12 ? "PM" : "AM";
    const hour12 = hours % 12 || 12;
    return `${hour12}:${pad(minutes)} ${suffix}`;
  }

  function formatWhen(reminder) {
    const date = parseISODate(reminder && reminder.date);
    const time = formatTime(reminder && reminder.start);
    if (!date) return time;
    const label = `${date.getDate()} ${MONTHS_SHORT[date.getMonth()]} ${date.getFullYear()}`;
    return time ? `${label} · ${time}` : label;
  }

  function alertKey(reminder) {
    return `${reminder.record_id}:${reminder.notify_at || ""}`;
  }

  function showToast(message) {
    const toast = document.getElementById("reminderActionToast");
    if (!toast) return;
    toast.textContent = message;
    toast.hidden = false;
    window.clearTimeout(state.toastTimer);
    state.toastTimer = window.setTimeout(() => {
      toast.hidden = true;
    }, 3200);
  }

  function snoozeOptionsMarkup(selected) {
    return SNOOZE_OPTIONS.map((minutes) => {
      const label = minutes === 60 ? "1 hour" : `${minutes} min`;
      return `<option value="${minutes}"${minutes === selected ? " selected" : ""}>${label}</option>`;
    }).join("");
  }

  function reminderMeta(reminder) {
    return [reminder.provider, reminder.location, formatWhen(reminder)]
      .filter((part) => part && String(part).trim())
      .join(" · ");
  }

  function badgeFor(reminder) {
    if (reminder.due) return "Due now";
    if (reminder.is_snoozed) return "Snoozed";
    return "Active";
  }

  function buildAlertMarkup(reminder) {
    const meta = reminderMeta(reminder);
    return (
      `<article class="reminder-alert-card" data-reminder-alert data-reminder-id="${escapeHtml(String(reminder.record_id))}">` +
        '<div class="reminder-alert-head">' +
          '<span class="reminder-alert-icon" aria-hidden="true"><i data-lucide="bell-ring"></i></span>' +
          '<div class="reminder-alert-copy">' +
            '<p class="reminder-alert-eyebrow">Follow-up reminder due</p>' +
            `<h2 class="reminder-alert-title">${escapeHtml(reminder.title || "Follow-up reminder")}</h2>` +
            `<p class="reminder-alert-meta">${escapeHtml(meta)}</p>` +
          "</div>" +
        "</div>" +
        '<div class="reminder-alert-actions">' +
          '<label class="reminder-alert-snooze">' +
            "<span>Snooze for</span>" +
            `<select data-reminder-snooze-minutes aria-label="Snooze duration">${snoozeOptionsMarkup(10)}</select>` +
          "</label>" +
          '<button type="button" class="btn-outline-sm" data-reminder-action="snooze">' +
            '<i data-lucide="clock" class="icon-xs" aria-hidden="true"></i><span>Snooze</span>' +
          "</button>" +
          '<button type="button" class="btn-primary-sm reminder-dismiss-btn" data-reminder-action="dismiss">' +
            '<i data-lucide="bell-off" class="icon-xs" aria-hidden="true"></i><span>Dismiss</span>' +
          "</button>" +
        "</div>" +
      "</article>"
    );
  }

  function buildDashboardRow(reminder) {
    const id = escapeHtml(String(reminder.record_id));
    const badge = badgeFor(reminder);
    const pillClass = reminder.due ? "pill-amber" : "pill-blue";
    const snoozedText =
      reminder.is_snoozed && reminder.snoozed_label
        ? `Snoozed until ${reminder.snoozed_label}`
        : "";
    return (
      `<article class="reminder-item followup-item" data-followup-item data-reminder-id="${id}">` +
        '<div class="followup-item-main">' +
          `<span class="status-pill ${pillClass}" data-followup-badge>${escapeHtml(badge)}</span>` +
          `<div class="reminder-title">${escapeHtml(reminder.title || "Follow-up reminder")}</div>` +
          `<div class="reminder-meta">${escapeHtml(reminderMeta(reminder))}</div>` +
          `<div class="followup-snoozed" data-followup-snoozed${snoozedText ? "" : " hidden"}>${escapeHtml(snoozedText)}</div>` +
        "</div>" +
        '<div class="followup-actions">' +
          `<select class="followup-snooze-select" data-reminder-snooze-minutes aria-label="Snooze duration for ${escapeHtml(reminder.title || "follow-up reminder")}">${snoozeOptionsMarkup(10)}</select>` +
          '<button type="button" class="btn-outline-sm" data-reminder-action="snooze">' +
            '<i data-lucide="clock" class="icon-xs" aria-hidden="true"></i><span>Snooze</span>' +
          "</button>" +
          '<button type="button" class="btn-outline-sm followup-dismiss-btn" data-reminder-action="dismiss">' +
            '<i data-lucide="bell-off" class="icon-xs" aria-hidden="true"></i><span>Dismiss</span>' +
          "</button>" +
        "</div>" +
      "</article>"
    );
  }

  function renderAlerts() {
    const stack = document.getElementById("reminderAlertStack");
    if (!stack) return;
    if (!state.visibleAlerts.size) {
      stack.innerHTML = "";
      stack.dataset.signature = "";
      return;
    }
    const signature = JSON.stringify(
      Array.from(state.visibleAlerts.values()).map((reminder) => [
        reminder.record_id,
        reminder.title,
        reminder.provider,
        reminder.location,
        formatWhen(reminder),
      ])
    );
    if (stack.dataset.signature === signature) return;
    stack.dataset.signature = signature;
    stack.innerHTML = Array.from(state.visibleAlerts.values())
      .map(buildAlertMarkup)
      .join("");
    initIcons();
  }

  function syncDashboard(reminders) {
    const list = document.getElementById("activeFollowUpList");
    if (!list) return;

    const byId = new Map(
      reminders.map((reminder) => [String(reminder.record_id), reminder])
    );
    list.querySelectorAll("[data-followup-item]").forEach((row) => {
      const reminder = byId.get(row.dataset.reminderId);
      if (!reminder) {
        row.remove();
        return;
      }
      const badge = row.querySelector("[data-followup-badge]");
      if (badge) {
        badge.textContent = badgeFor(reminder);
        badge.classList.toggle("pill-amber", Boolean(reminder.due));
        badge.classList.toggle("pill-blue", !reminder.due);
      }
      const snoozed = row.querySelector("[data-followup-snoozed]");
      if (snoozed) {
        const text =
          reminder.is_snoozed && reminder.snoozed_label
            ? `Snoozed until ${reminder.snoozed_label}`
            : "";
        snoozed.textContent = text;
        snoozed.hidden = !text;
      }
    });

    const present = new Set(
      Array.from(list.querySelectorAll("[data-followup-item]")).map(
        (row) => row.dataset.reminderId
      )
    );
    reminders.forEach((reminder) => {
      const id = String(reminder.record_id);
      if (!present.has(id)) {
        list.insertAdjacentHTML("beforeend", buildDashboardRow(reminder));
      }
    });

    const count = document.querySelector("[data-followup-count]");
    if (count) count.textContent = String(reminders.length);
    const empty = document.querySelector("[data-followup-empty]");
    if (empty) empty.hidden = reminders.length > 0;
    list.hidden = reminders.length === 0;
    initIcons();
  }

  function renderPermissionControls() {
    const slots = document.querySelectorAll("[data-reminder-permission]");
    if (!slots.length) return;
    let markup = "";
    if (!("Notification" in window)) {
      markup =
        '<p class="reminder-permission-note">Browser alerts are not supported here. Follow-up alerts still appear in MediLink while it is open.</p>';
    } else if (window.Notification.permission === "granted") {
      markup =
        '<p class="reminder-permission-note is-enabled"><i data-lucide="bell-ring" class="icon-xs" aria-hidden="true"></i><span>Browser alerts are on for follow-up reminders.</span></p>';
    } else if (window.Notification.permission === "denied") {
      markup =
        '<p class="reminder-permission-note">Browser alerts are blocked in your browser settings. Follow-up alerts still appear in MediLink while it is open.</p>';
    } else {
      markup =
        '<div class="reminder-permission-row">' +
          '<p class="reminder-permission-note">Turn on browser alerts to see follow-up reminders at the scheduled time.</p>' +
          '<button type="button" class="btn-outline-sm" data-enable-notifications>' +
            '<i data-lucide="bell-ring" class="icon-xs" aria-hidden="true"></i><span>Enable browser alerts</span>' +
          "</button>" +
        "</div>";
    }
    slots.forEach((slot) => {
      slot.innerHTML = markup;
    });
    initIcons();
  }

  async function requestPermission() {
    if (!("Notification" in window)) return;
    try {
      await window.Notification.requestPermission();
    } catch (error) {
      // The browser can reject the prompt; in-app alerts still work.
    }
    renderPermissionControls();
  }

  function notifyNative(reminder) {
    if (
      !("Notification" in window) ||
      window.Notification.permission !== "granted"
    ) {
      return;
    }
    const meta = reminderMeta(reminder);
    try {
      const notification = new window.Notification(
        reminder.title || "Follow-up reminder",
        {
          body: meta || "Your follow-up reminder is due.",
          tag: `medilink-followup-${reminder.record_id}`,
        }
      );
      notification.onclick = () => {
        window.focus();
        notification.close();
      };
    } catch (error) {
      // Native notification failures fall back to the in-app alert card.
    }
  }

  function showDueReminder(reminder) {
    const id = String(reminder.record_id);
    const key = alertKey(reminder);
    if (!state.shownKeys.has(key)) {
      state.shownKeys.add(key);
      notifyNative(reminder);
    }
    state.visibleAlerts.set(id, reminder);
  }

  function renderAll() {
    renderAlerts();
    scheduleTimers();
    syncDashboard(state.reminders);
  }

  function scheduleTimers() {
    state.timers.forEach((timer) => window.clearTimeout(timer));
    state.timers.clear();
    const now = Date.now();

    state.reminders.forEach((reminder) => {
      if (!reminder || !reminder.active) return;
      if (reminder.record_id === null || reminder.record_id === undefined) return;
      const notifyAt = parseLocalDateTime(reminder.notify_at);
      if (!notifyAt) return;
      const id = String(reminder.record_id);
      const delay = notifyAt.getTime() - now;
      if (delay <= 0) {
        if (reminder.due) showDueReminder(reminder);
        return;
      }
      const timer = window.setTimeout(() => {
        state.timers.delete(id);
        const current = state.reminders.find(
          (item) => String(item.record_id) === id
        );
        if (!current || !current.active) return;
        upsertReminder(Object.assign({}, current, { due: true }));
      }, Math.min(delay, MAX_TIMEOUT));
      state.timers.set(id, timer);
    });
  }

  function applyActiveList(reminders) {
    state.reminders = reminders.filter(
      (reminder) =>
        reminder &&
        reminder.record_id !== null &&
        reminder.record_id !== undefined
    );
    const activeIds = new Set(
      state.reminders.map((reminder) => String(reminder.record_id))
    );
    state.reminders.forEach((reminder) => {
      const id = String(reminder.record_id);
      if (reminder.due) {
        showDueReminder(reminder);
      } else {
        state.visibleAlerts.delete(id);
      }
    });
    Array.from(state.visibleAlerts.keys()).forEach((id) => {
      if (!activeIds.has(id)) state.visibleAlerts.delete(id);
    });
    renderAll();
  }

  function upsertReminder(reminder) {
    if (!reminder) return;
    const id = String(reminder.record_id);
    const index = state.reminders.findIndex(
      (item) => String(item.record_id) === id
    );
    if (reminder.active) {
      if (index === -1) state.reminders.push(reminder);
      else state.reminders[index] = reminder;
      if (reminder.due) showDueReminder(reminder);
      else state.visibleAlerts.delete(id);
    } else {
      if (index !== -1) state.reminders.splice(index, 1);
      state.visibleAlerts.delete(id);
    }
    renderAll();
  }

  async function requestJson(url, options) {
    const config = Object.assign({ method: "GET", headers: {} }, options || {});
    config.headers = Object.assign(
      { Accept: "application/json" },
      config.headers
    );
    if (config.body !== undefined) {
      config.headers["Content-Type"] = "application/json";
    }
    const token = csrfToken();
    if (token) config.headers["X-CSRFToken"] = token;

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
          : "Could not update this follow-up reminder. Please try again.";
      throw new Error(message);
    }
    return payload || {};
  }

  async function loadActive() {
    if (state.loading) return;
    state.loading = true;
    try {
      const response = await window.fetch(ACTIVE_ENDPOINT, {
        method: "GET",
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      if (!response.ok) return;
      const payload = await response.json();
      if (payload && Array.isArray(payload.reminders)) {
        applyActiveList(payload.reminders);
      }
    } catch (error) {
      // Keep the current reminders when a background refresh fails.
    } finally {
      state.loading = false;
    }
  }

  function dispatchReminderUpdated(reminder) {
    document.dispatchEvent(
      new CustomEvent("medilink:reminder-updated", {
        detail: { reminder: reminder },
      })
    );
  }

  async function snooze(recordId, minutes, options) {
    const opts = options || {};
    const payload = await requestJson(
      `/api/calendar/reminders/${encodeURIComponent(recordId)}/snooze`,
      {
        method: "POST",
        body: JSON.stringify({ minutes: Number(minutes) || 10 }),
      }
    );
    const reminder = payload.reminder;
    if (!reminder) return null;
    state.visibleAlerts.delete(String(reminder.record_id));
    upsertReminder(reminder);
    dispatchReminderUpdated(reminder);
    if (!opts.silent) {
      const until = reminder.snoozed_label
        ? ` until ${reminder.snoozed_label}`
        : "";
      showToast(`Follow-up reminder snoozed${until}.`);
    }
    return reminder;
  }

  async function dismiss(recordId, options) {
    const opts = options || {};
    const payload = await requestJson(
      `/api/calendar/reminders/${encodeURIComponent(recordId)}/dismiss`,
      {
        method: "POST",
        body: JSON.stringify({}),
      }
    );
    const reminder = payload.reminder;
    if (!reminder) return null;
    state.visibleAlerts.delete(String(reminder.record_id));
    upsertReminder(reminder);
    dispatchReminderUpdated(reminder);
    if (!opts.silent) showToast("Follow-up reminder dismissed.");
    return reminder;
  }

  function handleReminderAction(event) {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;

    const enableButton = target.closest("[data-enable-notifications]");
    if (enableButton) {
      requestPermission();
      return;
    }

    const button = target.closest("[data-reminder-action]");
    if (!button) return;
    const container = button.closest(
      "[data-followup-item], [data-reminder-alert]"
    );
    if (!container) return;
    const recordId = String(container.dataset.reminderId || "");
    if (!recordId || state.busy.has(recordId)) return;
    const action = button.dataset.reminderAction;
    const select = container.querySelector("[data-reminder-snooze-minutes]");
    const minutes = select ? Number(select.value) : 10;

    state.busy.add(recordId);
    container
      .querySelectorAll("[data-reminder-action]")
      .forEach((actionButton) => {
        actionButton.disabled = true;
      });

    const run =
      action === "snooze"
        ? snooze(recordId, minutes)
        : action === "dismiss"
          ? dismiss(recordId)
          : Promise.resolve(null);

    run
      .catch((error) => {
        showToast(
          (error && error.message) ||
            "Could not update this follow-up reminder."
        );
      })
      .finally(() => {
        state.busy.delete(recordId);
        if (document.contains(container)) {
          container
            .querySelectorAll("[data-reminder-action]")
            .forEach((actionButton) => {
              actionButton.disabled = false;
            });
        }
      });
  }

  function init() {
    if (state.started) return;
    state.started = true;
    renderPermissionControls();
    document.addEventListener("click", handleReminderAction);
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) loadActive();
    });
    loadActive();
    state.pollTimer = window.setInterval(loadActive, REFRESH_INTERVAL);
  }

  window.MediLinkReminders = {
    refresh: loadActive,
    load: loadActive,
    snooze: snooze,
    dismiss: dismiss,
    requestPermission: requestPermission,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

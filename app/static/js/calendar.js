/* Interactive calendar backed by database records.
   Booked appointments and saved events/reminders are provided by the server. */
(function () {
  "use strict";

  const EVENTS_ENDPOINT = "/api/calendar/events";
  const HOUR_HEIGHT = 56;
  const MAX_MONTH_EVENTS = 3;

  const MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
  ];
  const MONTHS_SHORT = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];
  const WEEKDAYS = [
    "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
  ];
  const WEEKDAYS_SHORT = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

  const APPOINTMENT_CATEGORIES = [
    "Consultation", "Follow-up", "Check-up", "Lab test",
    "Dental", "Vaccination", "Therapy", "Other",
  ];
  const REMINDER_CATEGORIES = [
    "Medicine", "Refill", "Monitoring", "Exercise", "Other",
  ];
  const FOLLOW_UP_CATEGORIES = [
    "Follow-up", "Check-up", "Lab test", "Imaging", "Therapy", "Other",
  ];

  const TONE_BY_CATEGORY = {
    "Consultation": "blue",
    "Follow-up": "blue",
    "Check-up": "teal",
    "Lab test": "violet",
    "Dental": "teal",
    "Vaccination": "violet",
    "Therapy": "green",
    "Medicine": "amber",
    "Refill": "amber",
    "Monitoring": "rose",
    "Exercise": "green",
    "Other": "slate",
  };

  const ICON_BY_CATEGORY = {
    "Consultation": "stethoscope",
    "Follow-up": "stethoscope",
    "Check-up": "heart-pulse",
    "Lab test": "flask-conical",
    "Dental": "smile",
    "Vaccination": "syringe",
    "Therapy": "activity",
    "Medicine": "pill",
    "Refill": "package",
    "Monitoring": "heart-pulse",
    "Exercise": "dumbbell",
    "Other": "calendar-days",
  };

  const els = {
    view: document.getElementById("calendarView"),
    rangeTitle: document.getElementById("rangeTitle"),
    prevBtn: document.getElementById("prevBtn"),
    nextBtn: document.getElementById("nextBtn"),
    todayBtn: document.getElementById("todayBtn"),
    addEventBtn: document.getElementById("addEventBtn"),
    nextUp: document.getElementById("nextUpCard"),
    comingUp: document.getElementById("comingUpCard"),
    detailModal: document.getElementById("detailModal"),
    detailBody: document.getElementById("detailModalBody"),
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
    toast: document.getElementById("calendarToast"),
  };

  if (!els.view || !els.form || !els.detailModal || !els.formModal) return;

  const viewTabs = Array.from(document.querySelectorAll("[data-view]"));
  let lastFocused = null;
  let toastTimer = null;

  /* ---------- Small helpers ---------- */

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

  /* ---------- Date and time helpers (all local time) ---------- */

  function startOfDay(date) {
    return new Date(date.getFullYear(), date.getMonth(), date.getDate());
  }

  function addDays(date, days) {
    return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
  }

  function toISODate(date) {
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
  }

  function parseISODate(value) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ""));
    if (!match) return null;
    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const date = new Date(year, month - 1, day);
    if (
      date.getFullYear() !== year ||
      date.getMonth() !== month - 1 ||
      date.getDate() !== day
    ) {
      return null;
    }
    return date;
  }

  function isSameDay(first, second) {
    return (
      first.getFullYear() === second.getFullYear() &&
      first.getMonth() === second.getMonth() &&
      first.getDate() === second.getDate()
    );
  }

  function startOfWeek(date) {
    return addDays(startOfDay(date), -date.getDay());
  }

  function dayDifference(first, second) {
    const a = Date.UTC(first.getFullYear(), first.getMonth(), first.getDate());
    const b = Date.UTC(second.getFullYear(), second.getMonth(), second.getDate());
    return Math.round((a - b) / 86400000);
  }

  function formatLongDate(date) {
    return `${WEEKDAYS[date.getDay()]}, ${MONTHS[date.getMonth()]} ${date.getDate()}, ${date.getFullYear()}`;
  }

  function formatWeekRange(start, end) {
    const startMonth = MONTHS[start.getMonth()];
    const endMonth = MONTHS[end.getMonth()];
    if (start.getFullYear() !== end.getFullYear()) {
      return `${startMonth} ${start.getDate()}, ${start.getFullYear()} – ${endMonth} ${end.getDate()}, ${end.getFullYear()}`;
    }
    if (start.getMonth() !== end.getMonth()) {
      return `${startMonth} ${start.getDate()} – ${endMonth} ${end.getDate()}, ${end.getFullYear()}`;
    }
    return `${startMonth} ${start.getDate()} – ${end.getDate()}, ${start.getFullYear()}`;
  }

  function parseTime(value) {
    const match = /^(\d{1,2}):(\d{2})$/.exec(String(value || ""));
    if (!match) return null;
    const hours = Number(match[1]);
    const minutes = Number(match[2]);
    if (hours > 23 || minutes > 59) return null;
    return hours * 60 + minutes;
  }

  function minutesToTime(totalMinutes) {
    const clamped = Math.max(0, Math.min(1439, totalMinutes));
    return `${pad(Math.floor(clamped / 60))}:${pad(clamped % 60)}`;
  }

  function formatTime(value) {
    const minutes = parseTime(value);
    if (minutes === null) return "";
    const hours24 = Math.floor(minutes / 60);
    const mins = minutes % 60;
    const suffix = hours24 >= 12 ? "PM" : "AM";
    const hours12 = hours24 % 12 || 12;
    return `${hours12}:${pad(mins)} ${suffix}`;
  }

  function formatHour(hour) {
    const suffix = hour >= 12 ? "PM" : "AM";
    return `${hour % 12 || 12} ${suffix}`;
  }

  function getEndMinutes(event) {
    const start = parseTime(event.start);
    const startMinutes = start === null ? 9 * 60 : start;
    const end = parseTime(event.end);
    if (end !== null && end > startMinutes) return end;
    return Math.min(startMinutes + 30, 1439);
  }

  function formatTimeRange(event) {
    if (event.end && parseTime(event.end) !== null) {
      return `${formatTime(event.start)} – ${formatTime(event.end)}`;
    }
    return formatTime(event.start);
  }

  /* ---------- Event helpers ---------- */

  function eventTypeOf(value) {
    if (value === "follow_up") return "follow_up";
    return value === "reminder" ? "reminder" : "appointment";
  }

  function toneFor(event) {
    if (event.type === "follow_up") return "teal";
    return (
      TONE_BY_CATEGORY[event.category] ||
      (event.type === "reminder" ? "amber" : "blue")
    );
  }

  function iconFor(event) {
    if (event.type === "follow_up") return "bell-plus";
    return (
      ICON_BY_CATEGORY[event.category] ||
      (event.type === "reminder" ? "bell-ring" : "stethoscope")
    );
  }

  function typeLabel(event) {
    if (event.type === "follow_up") return "Follow-up";
    return event.type === "reminder" ? "Reminder" : "Appointment";
  }

  function defaultStatus(type) {
    return type === "reminder" || type === "follow_up" ? "Active" : "Confirmed";
  }

  function isClosedStatus(status) {
    return ["dismissed", "completed", "cancelled", "canceled"].includes(
      String(status || "").trim().toLowerCase()
    );
  }

  function isOpenFollowUp(event) {
    return (
      event.type === "follow_up" &&
      event.active &&
      !isClosedStatus(event.status)
    );
  }

  function isEventPast(event, now) {
    const date = parseISODate(event.date);
    if (!date) return false;
    const endMinutes = getEndMinutes(event);
    const endAt = new Date(
      date.getFullYear(),
      date.getMonth(),
      date.getDate(),
      0,
      endMinutes,
      0,
      0
    );
    return endAt < (now || new Date());
  }

  function eventStartAt(event) {
    const date = parseISODate(event.date) || new Date();
    const minutes = parseTime(event.start);
    const startMinutes = minutes === null ? 9 * 60 : minutes;
    return new Date(
      date.getFullYear(),
      date.getMonth(),
      date.getDate(),
      Math.floor(startMinutes / 60),
      startMinutes % 60,
      0,
      0
    );
  }

  function sortEvents(events) {
    return events.slice().sort((first, second) => {
      const byDate = first.date.localeCompare(second.date);
      if (byDate !== 0) return byDate;
      const firstStart = parseTime(first.start);
      const secondStart = parseTime(second.start);
      const byTime =
        (firstStart === null ? 0 : firstStart) -
        (secondStart === null ? 0 : secondStart);
      if (byTime !== 0) return byTime;
      return first.title.localeCompare(second.title);
    });
  }

  function eventsForDate(isoDate) {
    return sortEvents(state.events.filter((event) => event.date === isoDate));
  }

  function generateId() {
    return `evt-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
  }

  function normalizeTime(value) {
    const minutes = parseTime(value);
    return minutes === null ? null : minutesToTime(minutes);
  }

  function normalizeEvent(raw) {
    if (!raw || typeof raw !== "object") return null;
    const title = String(raw.title || "").trim();
    const date = String(raw.date || "");
    if (!title || !parseISODate(date)) return null;

    const type =
      raw.type === "reminder"
        ? "reminder"
        : raw.type === "follow_up"
          ? "follow_up"
          : "appointment";
    const start = normalizeTime(raw.start) || "09:00";
    let end = normalizeTime(raw.end) || "";
    if (end && (parseTime(end) || 0) <= (parseTime(start) || 0)) end = "";

    const recordId =
      raw.record_id === null || raw.record_id === undefined
        ? null
        : Number(raw.record_id);
    const source = raw.source === "appointment" ? "appointment" : "custom";

    return {
      id: String(raw.id || generateId()),
      recordId: Number.isFinite(recordId) ? recordId : null,
      type,
      title: title.slice(0, 80),
      category:
        String(raw.category || "").trim().slice(0, 40) ||
        (type === "reminder"
          ? "Medicine"
          : type === "follow_up"
            ? "Follow-up"
            : "Consultation"),
      date,
      start,
      end,
      provider: String(raw.provider || "").trim().slice(0, 80),
      location: String(raw.location || "").trim().slice(0, 120),
      reminder: String(raw.reminder || "").trim().slice(0, 40),
      notes: String(raw.notes || "").trim().slice(0, 600),
      status:
        String(raw.status || "").trim().slice(0, 30) || defaultStatus(type),
      snoozedUntil: String(raw.snoozed_until || "").slice(0, 19),
      dismissedAt: String(raw.dismissed_at || "").slice(0, 19),
      notifyAt: String(raw.notify_at || "").slice(0, 19),
      due: Boolean(raw.due),
      active: Boolean(raw.active),
      isSnoozed: Boolean(raw.is_snoozed),
      snoozedLabel: String(raw.snoozed_label || "").slice(0, 60),
      source,
      editable:
        source !== "appointment" &&
        raw.editable !== false &&
        Number.isFinite(recordId),
    };
  }

  /* ---------- Database-backed events ---------- */

  function loadInitialEvents() {
    const initial = Array.isArray(window.INITIAL_CALENDAR_EVENTS)
      ? window.INITIAL_CALENDAR_EVENTS
      : [];
    return initial.map(normalizeEvent).filter(Boolean);
  }

  async function apiRequest(url, options) {
    const config = Object.assign({ headers: {} }, options || {});
    config.headers = Object.assign({ Accept: "application/json" }, config.headers);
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
          : "The calendar could not be updated. Please try again.";
      throw new Error(message);
    }
    return payload || {};
  }

  const state = {
    view: "month",
    cursor: startOfDay(new Date()),
    events: loadInitialEvents(),
    activeEventId: null,
    editingId: null,
  };

  /* ---------- Calendar view rendering ---------- */

  function periodLabel() {
    return state.view === "day" ? "day" : state.view;
  }

  function rangeTitle() {
    const cursor = state.cursor;
    if (state.view === "month") {
      return `${MONTHS[cursor.getMonth()]} ${cursor.getFullYear()}`;
    }
    if (state.view === "week") {
      const start = startOfWeek(cursor);
      return formatWeekRange(start, addDays(start, 6));
    }
    return formatLongDate(cursor);
  }

  function monthHtml(now) {
    const year = state.cursor.getFullYear();
    const month = state.cursor.getMonth();
    const firstOfMonth = new Date(year, month, 1);
    const gridStart = addDays(firstOfMonth, -firstOfMonth.getDay());
    const todayIso = toISODate(now);
    const cursorIso = toISODate(state.cursor);

    const parts = ['<div class="month-scroll"><div class="month-grid" role="grid" aria-label="Month calendar">'];
    WEEKDAYS_SHORT.forEach((weekday) => {
      parts.push(`<div class="month-weekday" role="columnheader">${weekday}</div>`);
    });

    for (let index = 0; index < 42; index += 1) {
      const date = addDays(gridStart, index);
      const isoDate = toISODate(date);
      const outside = date.getMonth() !== month;
      const isToday = isoDate === todayIso;
      const dayEvents = eventsForDate(isoDate);
      const cellClasses = ["month-cell"];
      if (outside) cellClasses.push("is-outside");
      if (isToday) cellClasses.push("is-today");
      if (isoDate === cursorIso) cellClasses.push("is-selected");

      parts.push(
        `<div class="${cellClasses.join(" ")}" data-day-cell="${isoDate}" role="gridcell">` +
          '<div class="month-cell-head">' +
            `<button type="button" class="month-day-btn" data-open-day="${isoDate}" aria-label="Open ${escapeHtml(formatLongDate(date))} in day view">${date.getDate()}</button>` +
          "</div>" +
          '<div class="month-events">'
      );

      dayEvents.slice(0, MAX_MONTH_EVENTS).forEach((event) => {
        const past = isEventPast(event, now);
        const classes = [
          "month-event-chip",
          `tone-${toneFor(event)}`,
          past ? "is-past" : "",
        ].filter(Boolean).join(" ");
        const timeLabel = formatTimeRange(event);
        const accessible = `${event.title}, ${timeLabel}, ${past ? "past" : "upcoming"} ${typeLabel(event).toLowerCase()}`;
        parts.push(
          `<button type="button" class="${classes}" data-event-id="${escapeHtml(event.id)}" aria-label="${escapeHtml(accessible)}" title="${escapeHtml(`${typeLabel(event)} · ${timeLabel}${past ? " · Past" : ""}`)}">` +
            '<span class="chip-dot" aria-hidden="true"></span>' +
            `<span class="chip-time">${escapeHtml(formatTime(event.start))}</span>` +
            `<span class="chip-title">${escapeHtml(event.title)}</span>` +
          "</button>"
        );
      });

      if (dayEvents.length > MAX_MONTH_EVENTS) {
        const hiddenCount = dayEvents.length - MAX_MONTH_EVENTS;
        parts.push(
          `<button type="button" class="month-more" data-more-date="${isoDate}" aria-label="Show all ${dayEvents.length} events on ${escapeHtml(formatLongDate(date))}">+${hiddenCount} more</button>`
        );
      }

      parts.push("</div></div>");
    }

    parts.push("</div></div>");
    return parts.join("");
  }

  function getTimelineRange(days, events) {
    let startHour = 6;
    let endHour = 22;
    const visibleDates = new Set(days.map((date) => toISODate(date)));

    events.forEach((event) => {
      if (!visibleDates.has(event.date)) return;
      const start = parseTime(event.start);
      if (start === null) return;
      const end = getEndMinutes(event);
      startHour = Math.min(startHour, Math.floor(start / 60));
      endHour = Math.max(endHour, Math.ceil(end / 60));
    });

    startHour = Math.max(0, startHour);
    endHour = Math.min(24, Math.max(endHour, startHour + 1));
    return { startHour, endHour };
  }

  function layoutDayEvents(events) {
    const items = events
      .map((event) => {
        const start = parseTime(event.start);
        const startMinutes = start === null ? 9 * 60 : start;
        return { event, start: startMinutes, end: getEndMinutes(event) };
      })
      .sort((first, second) => first.start - second.start || first.end - second.end);

    const laidOut = [];
    let cluster = [];
    let clusterEnd = -1;
    let laneEnds = [];

    function flushCluster() {
      const laneCount = Math.max(1, laneEnds.length);
      cluster.forEach((item) => {
        laidOut.push({ event: item.event, lane: item.lane, lanes: laneCount });
      });
      cluster = [];
      laneEnds = [];
      clusterEnd = -1;
    }

    items.forEach((item) => {
      if (cluster.length && item.start >= clusterEnd) flushCluster();
      let lane = laneEnds.findIndex((laneEnd) => laneEnd <= item.start);
      if (lane === -1) {
        lane = laneEnds.length;
        laneEnds.push(item.end);
      } else {
        laneEnds[lane] = item.end;
      }
      item.lane = lane;
      cluster.push(item);
      clusterEnd = Math.max(clusterEnd, item.end);
    });

    flushCluster();
    return laidOut;
  }

  function weekHtml(now) {
    const weekStart = startOfWeek(state.cursor);
    const days = Array.from({ length: 7 }, (_, index) => addDays(weekStart, index));
    const range = getTimelineRange(days, state.events);
    const timelineHeight = (range.endHour - range.startHour) * HOUR_HEIGHT;
    const parts = [
      '<div class="week-scroll">' +
        `<div class="week-board" data-hour-height="${HOUR_HEIGHT}" data-timeline-height="${timelineHeight}">` +
        '<div class="week-corner" aria-hidden="true"></div>',
    ];

    days.forEach((date) => {
      const isoDate = toISODate(date);
      const count = eventsForDate(isoDate).length;
      const isToday = isSameDay(date, now);
      const countLabel = count === 0 ? "No events" : `${count} ${count === 1 ? "event" : "events"}`;
      parts.push(
        `<div class="week-day-head${isToday ? " is-today" : ""}">` +
          `<button type="button" class="week-day-btn" data-open-day="${isoDate}" aria-label="Open ${escapeHtml(formatLongDate(date))} in day view">` +
            `<span class="week-day-name">${WEEKDAYS_SHORT[date.getDay()]}</span>` +
            `<span class="week-day-num">${date.getDate()}</span>` +
          "</button>" +
          `<span class="week-day-count">${countLabel}</span>` +
        "</div>"
      );
    });

    parts.push('<div class="week-times" aria-hidden="true">');
    for (let hour = range.startHour; hour < range.endHour; hour += 1) {
      const top = (hour - range.startHour) * HOUR_HEIGHT;
      parts.push(
        `<span class="week-time-label" data-top="${top}">${formatHour(hour)}</span>`
      );
    }
    parts.push("</div>");

    days.forEach((date) => {
      const isoDate = toISODate(date);
      const isToday = isSameDay(date, now);
      const isWeekend = date.getDay() === 0 || date.getDay() === 6;
      const columnClasses = ["week-day-col"];
      if (isWeekend) columnClasses.push("is-weekend");
      if (isToday) columnClasses.push("is-today");
      parts.push(`<div class="${columnClasses.join(" ")}" data-week-day="${isoDate}">`);

      layoutDayEvents(eventsForDate(isoDate)).forEach(({ event, lane, lanes }) => {
        const start = parseTime(event.start);
        const startMinutes = start === null ? 9 * 60 : start;
        const endMinutes = getEndMinutes(event);
        const top = ((startMinutes - range.startHour * 60) / 60) * HOUR_HEIGHT;
        const maxHeight = Math.max(timelineHeight - top, 18);
        const height = Math.min(
          Math.max(((endMinutes - startMinutes) / 60) * HOUR_HEIGHT - 4, 26),
          maxHeight
        );
        const widthPercent = 100 / lanes;
        const leftPercent = lane * widthPercent;
        const past = isEventPast(event, now);
        const classes = [
          "week-event",
          `tone-${toneFor(event)}`,
          past ? "is-past" : "",
        ].filter(Boolean).join(" ");
        const accessible = `${event.title}, ${formatTimeRange(event)}, ${past ? "past" : "upcoming"} ${typeLabel(event).toLowerCase()}`;

        parts.push(
          `<button type="button" class="${classes}" data-event-id="${escapeHtml(event.id)}" ` +
            `data-top="${top.toFixed(1)}" data-height="${height.toFixed(1)}" ` +
            `data-left="${leftPercent.toFixed(2)}" data-width="${widthPercent.toFixed(2)}" ` +
            `aria-label="${escapeHtml(accessible)}">` +
            `<span class="week-event-time">${escapeHtml(formatTime(event.start))}</span>` +
            `<span class="week-event-title">${escapeHtml(event.title)}</span>` +
          "</button>"
        );
      });

      parts.push("</div>");
    });

    parts.push("</div></div>");
    return parts.join("");
  }

  function applyWeekLayout() {
    const board = els.view.querySelector(".week-board");
    if (!board) return;
    board.style.setProperty("--hour-h", `${board.dataset.hourHeight}px`);
    board.style.setProperty("--timeline-height", `${board.dataset.timelineHeight}px`);
    els.view.querySelectorAll(".week-time-label[data-top]").forEach((label) => {
      label.style.top = `${label.dataset.top}px`;
    });
    els.view.querySelectorAll(".week-event").forEach((eventEl) => {
      const { top, height, left, width } = eventEl.dataset;
      if (!top || !height || !left || !width) return;
      eventEl.style.top = `${top}px`;
      eventEl.style.height = `${height}px`;
      eventEl.style.left = `calc(${left}% + 3px)`;
      eventEl.style.width = `calc(${width}% - 6px)`;
    });
  }

  function dayCardHtml(event, now, isToday) {
    const past = isEventPast(event, now);
    const stateText = past ? "Past" : isToday ? "Today" : "Upcoming";
    const tone = toneFor(event);
    const classes = [
      "day-agenda-item",
      `tone-${tone}`,
      past ? "is-past" : "",
    ].filter(Boolean).join(" ");
    const cardClasses = [
      "day-event-card",
      `tone-${tone}`,
      past ? "is-past" : "",
    ].filter(Boolean).join(" ");
    const meta = [];

    if (event.provider) {
      meta.push(
        `<span><i data-lucide="user-round" aria-hidden="true"></i>${escapeHtml(event.provider)}</span>`
      );
    }
    if (event.location) {
      meta.push(
        `<span><i data-lucide="map-pin" aria-hidden="true"></i>${escapeHtml(event.location)}</span>`
      );
    }

    return (
      `<li class="${classes}">` +
        '<div class="day-time-col">' +
          `<span class="day-start">${escapeHtml(formatTime(event.start))}</span>` +
          `<span class="day-end">${escapeHtml(formatTime(minutesToTime(getEndMinutes(event))))}</span>` +
        "</div>" +
        `<span class="day-timeline-dot" aria-hidden="true"></span>` +
        `<button type="button" class="${cardClasses}" data-event-id="${escapeHtml(event.id)}" aria-label="View details for ${escapeHtml(event.title)}, ${past ? "past" : "upcoming"} ${typeLabel(event).toLowerCase()}">` +
          `<span class="day-event-icon"><i data-lucide="${iconFor(event)}" aria-hidden="true"></i></span>` +
          '<span class="day-event-main">' +
            '<span class="day-event-tags">' +
              `<span class="cal-tag type-tag">${typeLabel(event)}</span>` +
              `<span class="cal-tag">${escapeHtml(event.category)}</span>` +
              `<span class="cal-tag state-tag ${past ? "past" : "upcoming"}">${stateText}</span>` +
            "</span>" +
            `<span class="day-event-title">${escapeHtml(event.title)}</span>` +
            `<span class="day-event-meta">${meta.join("")}</span>` +
          "</span>" +
          `<span class="day-event-chevron"><i data-lucide="chevron-right" aria-hidden="true"></i></span>` +
        "</button>" +
      "</li>"
    );
  }

  function dayHtml(now) {
    const isoDate = toISODate(state.cursor);
    const isToday = isSameDay(state.cursor, now);
    const dayEvents = eventsForDate(isoDate);
    const pastCount = dayEvents.filter((event) => isEventPast(event, now)).length;
    const upcomingCount = dayEvents.length - pastCount;
    const pills = [];

    if (isToday) pills.push('<span class="day-today-pill">Today</span>');
    pills.push(
      `<span class="day-count-pill">${dayEvents.length} scheduled</span>`
    );
    if (pastCount) {
      pills.push(`<span class="day-count-pill is-past">${pastCount} past</span>`);
    }
    if (upcomingCount) {
      pills.push(
        `<span class="day-count-pill is-upcoming">${upcomingCount} upcoming</span>`
      );
    }

    const body = dayEvents.length
      ? `<ol class="day-agenda">${dayEvents.map((event) => dayCardHtml(event, now, isToday)).join("")}</ol>`
      : '<div class="day-empty">' +
          '<span class="day-empty-icon"><i data-lucide="calendar-days" aria-hidden="true"></i></span>' +
          "<h3>Nothing scheduled for this day</h3>" +
          "<p>Enjoy the free time, or add an appointment or reminder to keep your health schedule on track.</p>" +
          `<button type="button" class="btn-primary-sm" data-add-date="${isoDate}">` +
            '<i data-lucide="plus" class="icon-xs" aria-hidden="true"></i>' +
            "<span>Add event on this day</span>" +
          "</button>" +
          `<button type="button" class="btn-outline-sm" data-add-followup-date="${isoDate}">` +
            '<i data-lucide="plus" class="icon-xs" aria-hidden="true"></i>' +
            "<span>Add follow-up on this day</span>" +
          "</button>" +
        "</div>";

    return (
      '<div class="day-view">' +
        '<div class="day-view-head">' +
          "<div>" +
            `<span class="day-date-weekday">${WEEKDAYS[state.cursor.getDay()]}</span>` +
            `<h3 class="day-date-title">${MONTHS[state.cursor.getMonth()]} ${state.cursor.getDate()}, ${state.cursor.getFullYear()}</h3>` +
          "</div>" +
          '<div class="day-summary-pills">' +
            '<button type="button" class="day-back-btn" data-back-to-calendar>' +
              '<i data-lucide="chevron-left" aria-hidden="true"></i>' +
              "<span>Back to calendar</span>" +
            "</button>" +
            pills.join("") +
          "</div>" +
        "</div>" +
        body +
      "</div>"
    );
  }

  function renderSidebar(now) {
    const upcoming = state.events
      .filter(
        (event) =>
          !isEventPast(event, now) && !isClosedStatus(event.status)
      )
      .sort((first, second) => {
        const byStart = eventStartAt(first) - eventStartAt(second);
        return byStart !== 0 ? byStart : first.title.localeCompare(second.title);
      });

    const next = upcoming[0];
    if (!next) {
      els.nextUp.innerHTML =
        '<article class="card cal-side-card nextup-card">' +
          '<div class="nextup-head"><span class="cal-side-eyebrow">Next up</span></div>' +
          '<div class="nextup-empty">' +
            '<i data-lucide="check" aria-hidden="true"></i>' +
            "<p>You are all caught up. Add an event to plan your next appointment or reminder.</p>" +
          "</div>" +
        "</article>";
    } else {
      const nextDate = parseISODate(next.date);
      const diff = dayDifference(nextDate, startOfDay(now));
      let whenLabel = `${WEEKDAYS_SHORT[nextDate.getDay()]}, ${MONTHS_SHORT[nextDate.getMonth()]} ${nextDate.getDate()}`;
      if (diff === 0) whenLabel = "Today";
      else if (diff === 1) whenLabel = "Tomorrow";
      else if (diff > 1 && diff < 7) whenLabel = `In ${diff} days`;

      const meta = [];
      meta.push(
        `<div class="nextup-meta"><i data-lucide="clock" aria-hidden="true"></i><span>${escapeHtml(formatTimeRange(next))}</span></div>`
      );
      if (next.location) {
        meta.push(
          `<div class="nextup-meta"><i data-lucide="map-pin" aria-hidden="true"></i><span>${escapeHtml(next.location)}</span></div>`
        );
      }

      els.nextUp.innerHTML =
        '<article class="card cal-side-card nextup-card">' +
          '<div class="nextup-head">' +
            '<span class="cal-side-eyebrow">Next up</span>' +
            `<span class="nextup-when">${escapeHtml(whenLabel)}</span>` +
          "</div>" +
          `<button type="button" class="nextup-body tone-${toneFor(next)}" data-event-id="${escapeHtml(next.id)}" aria-label="View details for ${escapeHtml(next.title)}">` +
            '<span class="nextup-date">' +
              `<span class="nextup-month">${MONTHS_SHORT[nextDate.getMonth()]}</span>` +
              `<span class="nextup-day">${nextDate.getDate()}</span>` +
            "</span>" +
            '<span class="nextup-info">' +
              `<span class="nextup-title">${escapeHtml(next.title)}</span>` +
              meta.join("") +
            "</span>" +
            '<span class="nextup-arrow"><i data-lucide="chevron-right" aria-hidden="true"></i></span>' +
          "</button>" +
        "</article>";
    }

    const later = upcoming.slice(1, 4);
    if (!later.length) {
      els.comingUp.innerHTML = "";
      els.comingUp.hidden = true;
    } else {
      els.comingUp.hidden = false;
      els.comingUp.innerHTML =
        '<article class="card cal-side-card">' +
          '<h2 class="cal-side-title">Coming up</h2>' +
          '<div class="coming-list">' +
            later.map((event) => {
              const date = parseISODate(event.date);
              const metaParts = [formatTime(event.start)];
              if (event.location) metaParts.push(event.location);
              return (
                `<button type="button" class="coming-item tone-${toneFor(event)}" data-event-id="${escapeHtml(event.id)}" aria-label="View details for ${escapeHtml(event.title)}">` +
                  '<span class="coming-date">' +
                    `<span class="coming-month">${MONTHS_SHORT[date.getMonth()]}</span>` +
                    `<span class="coming-day">${date.getDate()}</span>` +
                  "</span>" +
                  '<span class="coming-info">' +
                    `<span class="coming-title">${escapeHtml(event.title)}</span>` +
                    `<span class="coming-meta">${escapeHtml(metaParts.join(" · "))}</span>` +
                  "</span>" +
                  '<span class="coming-dot" aria-hidden="true"></span>' +
                "</button>"
              );
            }).join("") +
          "</div>" +
        "</article>";
    }
  }

  function render() {
    const now = new Date();
    els.rangeTitle.textContent = rangeTitle();
    const unit = periodLabel();
    els.prevBtn.setAttribute("aria-label", `Previous ${unit}`);
    els.nextBtn.setAttribute("aria-label", `Next ${unit}`);

    viewTabs.forEach((tab) => {
      const active = tab.dataset.view === state.view;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
    });
    els.view.setAttribute("aria-labelledby", `tab-${state.view}`);

    if (state.view === "week") {
      els.view.innerHTML = weekHtml(now);
      applyWeekLayout();
    } else if (state.view === "day") {
      els.view.innerHTML = dayHtml(now);
    } else {
      els.view.innerHTML = monthHtml(now);
    }

    renderSidebar(now);
    initIcons();
  }

  /* ---------- Navigation ---------- */

  function setView(view) {
    if (!["month", "week", "day"].includes(view)) return;
    state.view = view;
    render();
  }

  function shiftPeriod(direction) {
    const cursor = state.cursor;
    if (state.view === "month") {
      state.cursor = new Date(cursor.getFullYear(), cursor.getMonth() + direction, 1);
    } else if (state.view === "week") {
      state.cursor = addDays(cursor, 7 * direction);
    } else {
      state.cursor = addDays(cursor, direction);
    }
    render();
  }

  viewTabs.forEach((tab) => {
    tab.addEventListener("click", () => setView(tab.dataset.view));
    tab.addEventListener("keydown", (event) => {
      const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
      if (!keys.includes(event.key)) return;
      event.preventDefault();
      const currentIndex = viewTabs.indexOf(tab);
      let nextIndex = currentIndex;
      if (event.key === "ArrowLeft") {
        nextIndex = (currentIndex - 1 + viewTabs.length) % viewTabs.length;
      } else if (event.key === "ArrowRight") {
        nextIndex = (currentIndex + 1) % viewTabs.length;
      } else if (event.key === "Home") {
        nextIndex = 0;
      } else if (event.key === "End") {
        nextIndex = viewTabs.length - 1;
      }
      setView(viewTabs[nextIndex].dataset.view);
      viewTabs[nextIndex].focus();
    });
  });

  els.prevBtn.addEventListener("click", () => shiftPeriod(-1));
  els.nextBtn.addEventListener("click", () => shiftPeriod(1));
  els.todayBtn.addEventListener("click", () => {
    state.cursor = startOfDay(new Date());
    render();
  });

  /* ---------- Modals and focus handling ---------- */

  function visibleModal() {
    if (!els.detailModal.hidden) return els.detailModal;
    if (!els.formModal.hidden) return els.formModal;
    return null;
  }

  function openModal(modal, focusSelector) {
    if (!lastFocused) lastFocused = document.activeElement;
    els.detailModal.hidden = true;
    els.formModal.hidden = true;
    modal.hidden = false;
    document.body.classList.add("cal-modal-open");
    initIcons();
    window.requestAnimationFrame(() => {
      const target =
        (focusSelector && modal.querySelector(focusSelector)) ||
        modal.querySelector(".cal-modal-close") ||
        modal;
      if (target) target.focus();
    });
  }

  function closeModals() {
    const restore = lastFocused;
    els.detailModal.hidden = true;
    els.formModal.hidden = true;
    document.body.classList.remove("cal-modal-open");
    state.activeEventId = null;
    state.editingId = null;
    lastFocused = null;
    if (restore && document.contains(restore)) restore.focus();
  }

  document.addEventListener("keydown", (event) => {
    const modal = visibleModal();
    if (!modal) return;

    if (event.key === "Escape") {
      event.preventDefault();
      closeModals();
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
    if (event.shiftKey && (document.activeElement === first || document.activeElement === modal)) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });

  els.detailModal.addEventListener("click", (event) => {
    if (event.target === els.detailModal) closeModals();
  });
  els.formModal.addEventListener("click", (event) => {
    if (event.target === els.formModal) closeModals();
  });

  /* ---------- Event details ---------- */

  function followUpStatusText(event) {
    if (event.type !== "follow_up") {
      return event.status || defaultStatus(event.type);
    }
    if (event.isSnoozed && event.snoozedLabel) {
      return `Snoozed until ${event.snoozedLabel}`;
    }
    if (event.due) return `Due now · ${event.status || "Active"}`;
    return event.status || "Active";
  }

  function reminderDetailText(event) {
    if (event.type !== "follow_up") {
      return event.reminder || "No reminder set";
    }
    if (event.isSnoozed && event.snoozedLabel) {
      return `Snoozed until ${event.snoozedLabel}`;
    }
    if (event.due) return "Alerting now";
    return event.reminder || "At time";
  }

  function detailHtml(event, now) {
    const date = parseISODate(event.date);
    const past = isEventPast(event, now);
    const isToday = date && isSameDay(date, now);
    const stateText = past ? "Past" : isToday ? "Today" : "Upcoming";
    const tone = toneFor(event);
    const timeText = event.end
      ? formatTimeRange(event)
      : `${formatTime(event.start)} · approx. 30 min`;
    const notes = event.notes
      ? escapeHtml(event.notes).replace(/\n/g, "<br>")
      : "No additional notes.";
    const providerLabel =
      event.type === "follow_up" ? "Doctor" : "Provider / Contact";
    const followUpActions = isOpenFollowUp(event)
      ? '<div class="detail-reminder-actions" role="group" aria-label="Follow-up reminder actions">' +
          '<button type="button" class="btn-outline-sm" data-detail-action="snooze" data-snooze-minutes="10">' +
            '<i data-lucide="clock" class="icon-xs" aria-hidden="true"></i><span>Snooze 10 min</span>' +
          "</button>" +
          '<button type="button" class="btn-outline-sm reminder-dismiss-btn" data-detail-action="dismiss">' +
            '<i data-lucide="bell-off" class="icon-xs" aria-hidden="true"></i><span>Dismiss</span>' +
          "</button>" +
        "</div>"
      : "";

    return (
      `<div class="detail-hero tone-${tone}${past ? " is-past" : ""}">` +
        `<span class="detail-icon"><i data-lucide="${iconFor(event)}" aria-hidden="true"></i></span>` +
        '<div class="detail-hero-copy">' +
          '<div class="detail-tags">' +
            `<span class="cal-tag type-tag">${typeLabel(event)}</span>` +
            `<span class="cal-tag">${escapeHtml(event.category)}</span>` +
            `<span class="cal-tag state-tag ${past ? "past" : "upcoming"}">${stateText}</span>` +
          "</div>" +
          `<h2 id="detailModalTitle">${escapeHtml(event.title)}</h2>` +
          `<p class="detail-sub">Status: ${escapeHtml(followUpStatusText(event))}</p>` +
        "</div>" +
      "</div>" +
      '<div class="detail-body">' +
        '<dl class="detail-grid">' +
          "<div>" +
            '<dt><i data-lucide="calendar-days" aria-hidden="true"></i>Date</dt>' +
            `<dd>${escapeHtml(date ? formatLongDate(date) : event.date)}</dd>` +
          "</div>" +
          "<div>" +
            '<dt><i data-lucide="clock" aria-hidden="true"></i>Time</dt>' +
            `<dd>${escapeHtml(timeText)}</dd>` +
          "</div>" +
          "<div>" +
            '<dt><i data-lucide="tag" aria-hidden="true"></i>Category</dt>' +
            `<dd>${escapeHtml(event.category)}</dd>` +
          "</div>" +
          "<div>" +
            `<dt><i data-lucide="user-round" aria-hidden="true"></i>${providerLabel}</dt>` +
            `<dd>${escapeHtml(event.provider || "Not specified")}</dd>` +
          "</div>" +
          '<div class="detail-grid-wide">' +
            '<dt><i data-lucide="map-pin" aria-hidden="true"></i>Location</dt>' +
            `<dd>${escapeHtml(event.location || "Not specified")}</dd>` +
          "</div>" +
          '<div class="detail-grid-wide">' +
            '<dt><i data-lucide="bell" aria-hidden="true"></i>Reminder</dt>' +
            `<dd>${escapeHtml(reminderDetailText(event))}</dd>` +
          "</div>" +
        "</dl>" +
        '<div class="detail-notes">' +
          "<h3>Notes</h3>" +
          `<p>${notes}</p>` +
        "</div>" +
        followUpActions +
        '<div class="detail-actions">' +
          (event.editable
            ? '<button type="button" class="btn-outline-sm detail-delete" data-detail-action="delete">' +
                '<i data-lucide="trash-2" class="icon-xs" aria-hidden="true"></i><span>Delete</span>' +
              "</button>" +
              '<span class="detail-actions-spacer"></span>' +
              '<button type="button" class="btn-outline-sm" data-detail-action="edit">' +
                '<i data-lucide="pencil" class="icon-xs" aria-hidden="true"></i><span>Edit event</span>' +
              "</button>"
            : '<span class="detail-actions-note">Booked appointment · manage in Find a Doctor</span>' +
              '<span class="detail-actions-spacer"></span>') +
          '<button type="button" class="btn-primary-sm" data-close-modal><span>Close</span></button>' +
        "</div>" +
      "</div>"
    );
  }

  function openDetail(eventId) {
    const event = state.events.find((item) => item.id === eventId);
    if (!event) return;
    state.activeEventId = event.id;
    els.detailBody.innerHTML = detailHtml(event, new Date());
    openModal(els.detailModal);
  }

  function refreshOpenDetail() {
    if (els.detailModal.hidden || !state.activeEventId) return;
    const current = state.events.find((item) => item.id === state.activeEventId);
    if (!current) return;
    els.detailBody.innerHTML = detailHtml(current, new Date());
    initIcons();
  }

  function applyReminderUpdate(reminder) {
    const saved = normalizeEvent(reminder);
    if (!saved || saved.recordId === null) return;
    state.events = state.events.map((item) =>
      item.id === saved.id ? saved : item
    );
    render();
    refreshOpenDetail();
  }

  async function handleDetailAction(action, trigger) {
    const event = state.events.find((item) => item.id === state.activeEventId);
    if (!event) return;
    if (action === "edit") {
      if (!event.editable) {
        showToast("Booked appointments are managed in Find a Doctor.");
        return;
      }
      fillForm(event);
      return;
    }
    if (action === "delete") {
      if (!event.editable) {
        showToast("Booked appointments are managed in Find a Doctor.");
        return;
      }
      const confirmed = window.confirm(
        `Delete "${event.title}" from your calendar?`
      );
      if (!confirmed) return;
      try {
        await apiRequest(`${EVENTS_ENDPOINT}/${event.recordId}`, {
          method: "DELETE",
        });
      } catch (error) {
        showToast(error.message || "Could not delete this event.");
        return;
      }
      state.events = state.events.filter((item) => item.id !== event.id);
      closeModals();
      render();
      if (window.MediLinkReminders && window.MediLinkReminders.refresh) {
        window.MediLinkReminders.refresh();
      }
      showToast("Event deleted.");
      return;
    }
    if (action === "snooze" || action === "dismiss") {
      if (event.type !== "follow_up" || !event.editable) {
        showToast("Only follow-up reminders can be snoozed or dismissed.");
        return;
      }
      const minutes =
        action === "snooze" && trigger && trigger.dataset.snoozeMinutes
          ? Number(trigger.dataset.snoozeMinutes)
          : 10;
      const bridge = window.MediLinkReminders;
      let reminder = null;
      try {
        if (action === "snooze") {
          reminder =
            bridge && typeof bridge.snooze === "function"
              ? await bridge.snooze(event.recordId, minutes, { silent: true })
              : (
                  await apiRequest(
                    `/api/calendar/reminders/${event.recordId}/snooze`,
                    { method: "POST", body: JSON.stringify({ minutes }) }
                  )
                ).reminder;
        } else {
          reminder =
            bridge && typeof bridge.dismiss === "function"
              ? await bridge.dismiss(event.recordId, { silent: true })
              : (
                  await apiRequest(
                    `/api/calendar/reminders/${event.recordId}/dismiss`,
                    { method: "POST", body: JSON.stringify({}) }
                  )
                ).reminder;
        }
      } catch (error) {
        showToast(
          error.message || "Could not update this follow-up reminder."
        );
        return;
      }
      applyReminderUpdate(reminder);
      if (action === "dismiss") {
        closeModals();
        showToast("Follow-up reminder dismissed.");
      } else {
        const until = reminder && reminder.snoozed_label
          ? `until ${reminder.snoozed_label}`
          : "for later";
        showToast(`Follow-up reminder snoozed ${until}.`);
      }
    }
  }

  /* ---------- Add and edit form ---------- */

  function updateCategoryOptions(preferred) {
    const type = eventTypeOf(els.type.value);
    const options =
      type === "follow_up"
        ? FOLLOW_UP_CATEGORIES
        : type === "reminder"
          ? REMINDER_CATEGORIES
          : APPOINTMENT_CATEGORIES;
    const current = preferred || els.category.value;
    els.category.innerHTML = options
      .map((option) => `<option value="${escapeHtml(option)}">${escapeHtml(option)}</option>`)
      .join("");
    els.category.value = options.includes(current) ? current : options[0];
  }

  function syncTypeFields() {
    const isFollowUp = els.type.value === "follow_up";
    if (els.providerLabel) {
      els.providerLabel.textContent = isFollowUp ? "Doctor name" : "Doctor / Provider";
    }
    if (els.providerRequired) els.providerRequired.hidden = !isFollowUp;
    els.provider.required = isFollowUp;
    els.provider.placeholder = "e.g. Dr. Sunita Maharjan";
    if (els.locationLabel) {
      els.locationLabel.textContent = isFollowUp ? "Clinic / Hospital" : "Location";
    }
    els.location.placeholder = "e.g. City Care Hospital";
    if (els.followUpHint) els.followUpHint.hidden = !isFollowUp;

    const noReminder = els.reminder.querySelector('option[value=""]');
    if (noReminder) noReminder.disabled = isFollowUp;
    if (isFollowUp && !els.reminder.value) els.reminder.value = "At time";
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

  function fillForm(event, presetType) {
    state.editingId = event ? event.id : null;
    els.form.reset();
    clearFormError();

    const type = event ? event.type : eventTypeOf(presetType);
    els.type.value = type;
    updateCategoryOptions(
      event ? event.category : type === "follow_up" ? "Follow-up" : null
    );
    syncTypeFields();
    els.title.value = event ? event.title : "";
    els.date.value = event ? event.date : toISODate(state.cursor);
    els.start.value = event ? event.start : "09:00";
    els.end.value = event ? event.end : type === "follow_up" ? "" : "09:45";
    els.reminder.value = event
      ? event.reminder || ""
      : type === "follow_up"
        ? "At time"
        : "30 minutes before";
    els.provider.value = event ? event.provider : "";
    els.location.value = event ? event.location : "";
    els.notes.value = event ? event.notes : "";

    if (!event && type !== "follow_up") updateCategoryOptions("Consultation");
    syncTypeFields();
    if (event && els.reminder.value !== (event.reminder || "")) {
      els.reminder.value = type === "follow_up" ? "At time" : "";
    }

    els.formEyebrow.textContent = event
      ? "Edit schedule item"
      : type === "follow_up"
        ? "New follow-up reminder"
        : "New schedule item";
    els.formTitle.textContent = event
      ? "Edit event"
      : type === "follow_up"
        ? "Add follow-up reminder"
        : "Add to calendar";
    els.saveBtn.querySelector("span").textContent = event ? "Save changes" : "Save event";
    openModal(els.formModal, "#eventTitle");
  }

  function focusDayView() {
    const target = els.view.querySelector("[data-back-to-calendar]");
    if (target) target.focus();
  }

  function openFormForDate(isoDate, presetType) {
    state.cursor = parseISODate(isoDate) || state.cursor;
    fillForm(null, presetType);
    els.date.value = isoDate;
  }

  els.addEventBtn.addEventListener("click", () => fillForm(null));
  els.type.addEventListener("change", () => {
    updateCategoryOptions();
    syncTypeFields();
  });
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
    const type = eventTypeOf(String(data.get("type") || ""));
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
    if (type === "follow_up" && !provider) {
      showFormError(
        "Add the doctor's name for this follow-up reminder.",
        els.provider
      );
      return;
    }
    if (!parseISODate(date)) {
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

    const existing = state.editingId
      ? state.events.find((item) => item.id === state.editingId)
      : null;
    if (existing && !existing.editable) {
      showFormError("Booked appointments are managed in Find a Doctor.");
      return;
    }

    const payload = {
      type,
      title,
      category,
      date,
      start: minutesToTime(startMinutes),
      end: normalizedEnd,
      provider,
      location: String(data.get("location") || ""),
      reminder:
        type === "follow_up"
          ? reminderChoice || "At time"
          : reminderChoice,
      notes: String(data.get("notes") || ""),
      status: existing ? existing.status : "",
    };

    els.saveBtn.disabled = true;
    els.saveBtn.querySelector("span").textContent = "Saving...";

    try {
      const result = existing
        ? await apiRequest(`${EVENTS_ENDPOINT}/${existing.recordId}`, {
            method: "PUT",
            body: JSON.stringify(payload),
          })
        : await apiRequest(EVENTS_ENDPOINT, {
            method: "POST",
            body: JSON.stringify(payload),
          });
      const saved = normalizeEvent(result.event);
      if (!saved) {
        throw new Error("Could not save this event. Check the details and try again.");
      }

      if (existing) {
        state.events = state.events.map((item) =>
          item.id === existing.id ? saved : item
        );
      } else {
        state.events.push(saved);
      }

      state.cursor = parseISODate(saved.date);
      closeModals();
      render();
      if (window.MediLinkReminders && window.MediLinkReminders.refresh) {
        window.MediLinkReminders.refresh();
      }
      showToast(
        existing
          ? "Event updated."
          : saved.type === "follow_up"
            ? "Follow-up reminder added to your calendar."
            : "Event added to your calendar."
      );
    } catch (error) {
      showFormError(
        error.message || "Could not save this event. Check the details and try again."
      );
    } finally {
      els.saveBtn.disabled = false;
      els.saveBtn.querySelector("span").textContent = state.editingId
        ? "Save changes"
        : "Save event";
    }
  });

  /* ---------- Delegated clicks inside the calendar view ---------- */

  els.view.addEventListener("click", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;

    /* Event buttons are handled by the shared document listener. */
    if (target.closest("[data-event-id]")) return;

    const backButton = target.closest("[data-back-to-calendar]");
    if (backButton) {
      setView("month");
      return;
    }

    const addButton = target.closest("[data-add-date]");
    if (addButton) {
      openFormForDate(addButton.dataset.addDate);
      return;
    }

    const addFollowUpButton = target.closest("[data-add-followup-date]");
    if (addFollowUpButton) {
      openFormForDate(
        addFollowUpButton.dataset.addFollowupDate,
        "follow_up"
      );
      return;
    }

    const moreButton = target.closest("[data-more-date]");
    if (moreButton) {
      const date = parseISODate(moreButton.dataset.moreDate);
      if (date) {
        state.cursor = date;
        state.view = "day";
        render();
        focusDayView();
      }
      return;
    }

    const dayButton = target.closest("[data-open-day]");
    if (dayButton) {
      const date = parseISODate(dayButton.dataset.openDay);
      if (date) {
        state.cursor = date;
        state.view = "day";
        render();
        focusDayView();
      }
      return;
    }

    const cell = target.closest("[data-day-cell]");
    if (cell) {
      const date = parseISODate(cell.dataset.dayCell);
      if (date) {
        state.cursor = date;
        state.view = "day";
        render();
      }
    }
  });

  document.addEventListener("click", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;

    if (target.closest("[data-close-modal]")) {
      closeModals();
      return;
    }

    const detailAction = target.closest("[data-detail-action]");
    if (detailAction) {
      handleDetailAction(detailAction.dataset.detailAction, detailAction);
      return;
    }

    const eventTrigger = target.closest("[data-event-id]");
    if (eventTrigger) openDetail(eventTrigger.dataset.eventId);
  });

  document.addEventListener("medilink:reminder-updated", (event) => {
    const reminder = event.detail && event.detail.reminder;
    if (reminder) applyReminderUpdate(reminder);
  });

  function showToast(message) {
    els.toast.textContent = message;
    els.toast.hidden = false;
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
      els.toast.hidden = true;
    }, 3200);
  }

  render();
  if (new URLSearchParams(window.location.search).get("add") === "follow-up") {
    fillForm(null, "follow_up");
  }
})();

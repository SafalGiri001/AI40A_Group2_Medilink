(function () {
  "use strict";

  var center = document.getElementById("notificationCenter");
  if (!center) {
    return;
  }

  var bell = document.getElementById("notificationBell");
  var badge = document.getElementById("notificationBadge");
  var panel = document.getElementById("notificationPanel");
  var bannerRegion = document.getElementById("notificationBannerRegion");
  var summary = document.getElementById("notificationSummary");
  var readAll = document.getElementById("notificationReadAll");
  var clearAll = document.getElementById("notificationClearAll");
  var list = document.getElementById("notificationList");
  var tabs = document.querySelectorAll("[data-notification-tab]");
  var directCount = document.getElementById("notificationDirectCount");
  var watchingCount = document.getElementById("notificationWatchingCount");
  var alertToggle = document.getElementById("notificationAlertsToggle");
  var alertsLabel = document.getElementById("notificationAlertsLabel");
  var permissionNote = document.getElementById("notificationPermissionNote");
  var liveLabel = document.getElementById("notificationLiveLabel");

  if (!bell || !panel || !list) {
    return;
  }

  var API_URL = "/api/notifications";
  var STREAM_URL = "/api/notifications/stream";
  var READ_ALL_URL = "/api/notifications/read-all";
  var CLEAR_ALL_URL = "/api/notifications/clear-all";
  var ALERTS_KEY = "medilink.notification.alerts";
  var POLL_MS = 5000;
  var supportsDesktopAlerts = "Notification" in window;

  var WEEKDAYS = [
    "Sunday", "Monday", "Tuesday", "Wednesday",
    "Thursday", "Friday", "Saturday"
  ];
  var MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
  ];

  function readStoredPreference() {
    try {
      return window.localStorage.getItem(ALERTS_KEY) !== "off";
    } catch (error) {
      return true;
    }
  }

  function storePreference(enabled) {
    try {
      window.localStorage.setItem(ALERTS_KEY, enabled ? "on" : "off");
    } catch (error) {
      /* Private mode can throw; preference still applies for this page. */
    }
  }

  var state = {
    enabled: readStoredPreference(),
    notifications: [],
    unread: 0,
    counts: { direct: 0, watching: 0 },
    activeTab: "direct",
    expandedGroups: {},
    knownIds: {},
    initialized: false,
    loading: true,
    error: false,
    busy: false,
    permissionRequested: false,
    stream: null,
    pollTimer: null
  };

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  function requestJson(url, options) {
    var settings = options || {};
    settings.method = settings.method || "POST";
    settings.credentials = "same-origin";
    settings.headers = Object.assign(
      {
        "Accept": "application/json",
        "X-CSRFToken": csrfToken()
      },
      settings.headers || {}
    );
    return fetch(url, settings).then(function (response) {
      return response.json().catch(function () {
        return {};
      }).then(function (data) {
        if (!response.ok) {
          throw new Error(data.error || "Request failed");
        }
        return data;
      });
    });
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = text;
    }
    return node;
  }

  function icon(name) {
    var node = document.createElement("i");
    node.setAttribute("data-lucide", name);
    node.setAttribute("aria-hidden", "true");
    return node;
  }

  function refreshIcons() {
    if (window.lucide && typeof window.lucide.createIcons === "function") {
      window.lucide.createIcons();
    }
  }

  function statusClass(status) {
    var value = String(status || "").toLowerCase();
    if (value.indexOf("action") !== -1) {
      return "status-action";
    }
    if (value.indexOf("complete") !== -1) {
      return "status-complete";
    }
    return "status-progress";
  }

  function safeLink(link) {
    var value = String(link || "").trim();
    if (value.charAt(0) === "/" && value.charAt(1) !== "/") {
      return value;
    }
    return "";
  }

  function pad(value) {
    return value < 10 ? "0" + value : String(value);
  }

  function formatTimestamp(iso) {
    if (!iso) {
      return "";
    }
    var date = new Date(iso);
    if (isNaN(date.getTime())) {
      return "";
    }
    return (
      WEEKDAYS[date.getDay()] + " " + date.getDate() + " " +
      MONTHS[date.getMonth()] + ", " +
      pad(date.getHours()) + ":" + pad(date.getMinutes())
    );
  }

  function countUnread(items) {
    var counts = { direct: 0, watching: 0 };
    items.forEach(function (item) {
      if (!item.is_read && counts[item.category] !== undefined) {
        counts[item.category] += 1;
      }
    });
    return counts;
  }

  function renderPermissionNote() {
    if (!permissionNote) {
      return;
    }
    permissionNote.textContent = "";
    if (!state.enabled) {
      permissionNote.hidden = true;
      return;
    }
    if (!supportsDesktopAlerts) {
      permissionNote.appendChild(
        el("span", "", "This browser does not support device alerts.")
      );
      permissionNote.hidden = false;
      return;
    }
    if (window.Notification.permission === "default") {
      permissionNote.appendChild(
        el("span", "", "Allow browser alerts to get MediLink messages on this device.")
      );
      var allowButton = el("button", "", "Allow alerts");
      allowButton.type = "button";
      allowButton.addEventListener("click", requestAlertPermission);
      permissionNote.appendChild(allowButton);
      permissionNote.hidden = false;
      return;
    }
    if (window.Notification.permission === "denied") {
      permissionNote.appendChild(
        el("span", "", "Device alerts are blocked in your browser settings.")
      );
      permissionNote.hidden = false;
      return;
    }
    permissionNote.hidden = true;
  }

  function requestAlertPermission() {
    if (!supportsDesktopAlerts) {
      renderPermissionNote();
      return;
    }
    if (window.Notification.permission !== "default") {
      renderPermissionNote();
      return;
    }
    try {
      var result = window.Notification.requestPermission(function () {
        renderPermissionNote();
      });
      if (result && typeof result.then === "function") {
        result.then(function () {
          renderPermissionNote();
        });
      }
    } catch (error) {
      renderPermissionNote();
    }
  }

  function showDeviceAlert(item) {
    if (
      !state.enabled ||
      !supportsDesktopAlerts ||
      window.Notification.permission !== "granted"
    ) {
      return;
    }
    try {
      var title = "MediLink · " + (item.group_code || "Update");
      var desktopAlert = new window.Notification(title, {
        body: item.message || "You have a new MediLink notification.",
        icon: "/static/images/logo.png",
        tag: "medilink-" + (item.group_code || item.id),
        renotify: true,
        data: { id: item.id, link: safeLink(item.link) }
      });
      desktopAlert.onclick = function (event) {
        if (event && event.preventDefault) {
          event.preventDefault();
        }
        window.focus();
        desktopAlert.close();
        markRead(item.id, { silent: true }).then(function () {
          var link = safeLink(item.link);
          if (link) {
            window.location.href = link;
          }
        });
      };
    } catch (error) {
      /* Device notifications can fail on unsupported browsers. */
    }
  }

  function dismissBanner(banner) {
    if (!banner || !banner.parentNode) {
      return;
    }
    if (banner._medilinkTimer) {
      window.clearTimeout(banner._medilinkTimer);
      banner._medilinkTimer = null;
    }
    banner.parentNode.removeChild(banner);
  }

  function showBanner(item) {
    if (!bannerRegion || !state.enabled) {
      return;
    }
    var code = item.group_code || "UPDATE";
    var link = safeLink(item.link);
    var banner = el("article", "notification-banner");
    banner.setAttribute("role", "alert");
    var main = el("button", "notification-banner-main");
    main.type = "button";
    main.appendChild(el("span", "notification-banner-code", code));
    main.appendChild(
      el(
        "span",
        "notification-banner-message",
        item.message || "You have a new MediLink update."
      )
    );
    main.addEventListener("click", function () {
      dismissBanner(banner);
      markRead(item.id, { silent: true }).then(function () {
        if (link) {
          window.location.href = link;
        }
      });
    });
    banner.appendChild(main);

    var close = el("button", "notification-banner-close");
    close.type = "button";
    close.setAttribute("aria-label", "Dismiss " + code + " alert");
    close.appendChild(icon("x"));
    close.addEventListener("click", function (event) {
      event.stopPropagation();
      dismissBanner(banner);
    });
    banner.appendChild(close);

    while (bannerRegion.children.length >= 3) {
      dismissBanner(bannerRegion.firstElementChild);
    }
    bannerRegion.appendChild(banner);
    refreshIcons();
    banner._medilinkTimer = window.setTimeout(function () {
      dismissBanner(banner);
    }, 8000);
  }

  function renderChrome() {
    center.classList.toggle("is-disabled", !state.enabled);
    if (alertToggle) {
      alertToggle.checked = state.enabled;
    }
    if (alertsLabel) {
      alertsLabel.textContent = state.enabled ? "Alerts on" : "Alerts off";
    }
    if (liveLabel) {
      liveLabel.textContent = state.enabled
        ? "Live updates from MediLink"
        : "Notifications are paused";
    }
    if (directCount) {
      directCount.textContent = String(state.counts.direct || 0);
    }
    if (watchingCount) {
      watchingCount.textContent = String(state.counts.watching || 0);
    }

    Array.prototype.forEach.call(tabs, function (tab) {
      var active = tab.getAttribute("data-notification-tab") === state.activeTab;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", active ? "true" : "false");
    });

    if (badge) {
      if (state.enabled && state.unread > 0) {
        badge.textContent = state.unread > 99 ? "99+" : String(state.unread);
        badge.hidden = false;
      } else {
        badge.hidden = true;
      }
    }

    var bellLabel = "Open notifications";
    if (state.unread > 0) {
      bellLabel += " (" + state.unread + " unread)";
    }
    bell.setAttribute("aria-label", bellLabel);

    if (readAll) {
      readAll.disabled = state.busy || state.unread === 0;
    }
    if (clearAll) {
      clearAll.disabled = state.busy || state.notifications.length === 0;
    }

    if (summary) {
      if (!state.enabled) {
        summary.textContent = "Notifications are paused.";
      } else if (state.loading) {
        summary.textContent = "Loading updates…";
      } else if (state.error && !state.notifications.length) {
        summary.textContent = "Could not load updates.";
      } else if (state.unread > 0) {
        summary.textContent = state.unread + (
          state.unread === 1 ? " unread update" : " unread updates"
        );
      } else {
        summary.textContent = "You're all caught up.";
      }
    }
    renderPermissionNote();
  }

  function groupNotifications(items) {
    var order = [];
    var groups = {};
    items.forEach(function (item) {
      var key = item.category + ":" + (item.group_code || "UPDATE");
      if (!groups[key]) {
        groups[key] = {
          key: key,
          items: []
        };
        order.push(groups[key]);
      }
      groups[key].items.push(item);
    });
    return order;
  }

  function buildCard(item) {
    var link = safeLink(item.link);
    var card = el(
      "article",
      "notification-card " + (item.is_read ? "is-read" : "is-unread")
    );
    card.setAttribute("data-notification-id", String(item.id));
    card.setAttribute("data-has-link", link ? "true" : "false");

    var top = el("div", "notification-card-top");
    var codeWrap = el("span", "notification-code-wrap");
    codeWrap.appendChild(el("span", "notification-unread-dot"));
    codeWrap.appendChild(
      el("span", "notification-code", item.group_code || "UPDATE")
    );
    top.appendChild(codeWrap);
    top.appendChild(
      el(
        "span",
        "notification-status " + statusClass(item.status),
        item.status || "In progress"
      )
    );
    card.appendChild(top);

    card.appendChild(
      el("p", "notification-message", item.message || "You have a new update.")
    );

    var meta = el("div", "notification-meta");
    var time = el("time", "", formatTimestamp(item.created_at));
    if (item.created_at) {
      time.setAttribute("datetime", item.created_at);
    }
    meta.appendChild(time);

    var actions = el("div", "notification-card-actions");
    var markButton = el("button", "notification-mark-read");
    markButton.type = "button";
    markButton.title = "Mark as read";
    markButton.setAttribute(
      "aria-label",
      "Mark " + (item.group_code || "notification") + " as read"
    );
    markButton.appendChild(icon("check"));
    markButton.addEventListener("click", function (event) {
      event.stopPropagation();
      markRead(item.id, { silent: true });
    });
    actions.appendChild(markButton);

    var clearButton = el("button", "notification-clear");
    clearButton.type = "button";
    clearButton.title = "Clear notification";
    clearButton.setAttribute(
      "aria-label",
      "Clear " + (item.group_code || "notification")
    );
    clearButton.appendChild(icon("trash-2"));
    clearButton.addEventListener("click", function (event) {
      event.stopPropagation();
      clearNotification(item.id);
    });
    actions.appendChild(clearButton);

    if (link) {
      var openLink = el("a", "notification-open");
      openLink.href = link;
      openLink.appendChild(document.createTextNode("Open"));
      openLink.appendChild(icon("arrow-up-right"));
      openLink.addEventListener("click", function (event) {
        event.preventDefault();
        event.stopPropagation();
        markRead(item.id, { silent: true }).then(function () {
          window.location.href = link;
        });
      });
      actions.appendChild(openLink);
    }
    meta.appendChild(actions);
    card.appendChild(meta);

    var openCard = function () {
      markRead(item.id, { silent: true }).then(function () {
        if (link) {
          window.location.href = link;
        }
      });
    };

    if (link) {
      card.setAttribute("role", "link");
      card.setAttribute("tabindex", "0");
      card.setAttribute(
        "aria-label",
        "Open " + (item.group_code || "notification")
      );
      card.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          openCard();
        }
      });
    }

    card.addEventListener("click", function (event) {
      if (event.target.closest && event.target.closest("button, a")) {
        return;
      }
      openCard();
    });
    return card;
  }

  function renderList() {
    list.setAttribute("aria-busy", state.loading ? "true" : "false");
    list.textContent = "";

    if (state.loading) {
      list.appendChild(el("div", "notification-state", "Loading notifications…"));
      return;
    }

    if (state.error && !state.notifications.length) {
      var errorState = el("div", "notification-state");
      errorState.appendChild(el("strong", "", "Unable to load notifications"));
      errorState.appendChild(
        document.createTextNode("Check your connection and try again.")
      );
      list.appendChild(errorState);
      return;
    }

    var items = state.notifications.filter(function (item) {
      return item.category === state.activeTab;
    });

    if (!items.length) {
      var empty = el("div", "notification-state");
      empty.appendChild(el("strong", "", "No " + state.activeTab + " notifications"));
      empty.appendChild(
        document.createTextNode(
          state.activeTab === "direct"
            ? "Updates about your health records will appear here."
            : "Updates about places and guides you follow will appear here."
        )
      );
      list.appendChild(empty);
      return;
    }

    var groups = groupNotifications(items);
    groups.forEach(function (group) {
      var groupEl = el("div", "notification-group");
      groupEl.setAttribute("data-group", group.key);
      var expanded = !!state.expandedGroups[group.key];
      var shown = expanded ? group.items : group.items.slice(0, 1);

      shown.forEach(function (item) {
        groupEl.appendChild(buildCard(item));
      });

      if (group.items.length > 1) {
        var hiddenCount = expanded ? 0 : group.items.length - shown.length;
        var toggle = el("button", "notification-group-toggle");
        toggle.type = "button";
        toggle.setAttribute("aria-expanded", expanded ? "true" : "false");
        toggle.appendChild(icon(expanded ? "chevron-up" : "chevron-down"));
        toggle.appendChild(
          document.createTextNode(
            expanded
              ? "Show fewer notifications"
              : (hiddenCount === 1
                ? "Show 1 more notification"
                : "Show " + hiddenCount + " more notifications")
          )
        );
        toggle.addEventListener("click", function (event) {
          event.stopPropagation();
          if (state.expandedGroups[group.key]) {
            delete state.expandedGroups[group.key];
          } else {
            state.expandedGroups[group.key] = true;
          }
          renderList();
          refreshIcons();
        });
        groupEl.appendChild(toggle);
      }

      list.appendChild(groupEl);
    });
    refreshIcons();
  }

  function renderAll() {
    renderChrome();
    renderList();
  }

  function applyPayload(payload, options) {
    if (!payload || typeof payload !== "object") {
      return;
    }

    var items = Array.isArray(payload.notifications)
      ? payload.notifications
      : [];
    var newUnread = [];
    if (state.initialized) {
      items.forEach(function (item) {
        if (!state.knownIds[item.id] && !item.is_read) {
          newUnread.push(item);
        }
      });
    }

    var nextKnown = {};
    items.forEach(function (item) {
      nextKnown[item.id] = true;
    });
    state.knownIds = nextKnown;
    state.notifications = items;
    state.unread = Number(payload.unread) || 0;
    var counts = payload.counts || {};
    state.counts = {
      direct: Number(counts.direct) || 0,
      watching: Number(counts.watching) || 0
    };
    state.loading = false;
    state.error = false;
    state.initialized = true;

    if (
      state.enabled &&
      newUnread.length &&
      !(options && options.silentAlerts)
    ) {
      var seenGroups = {};
      newUnread.forEach(function (item) {
        var key = item.category + ":" + (item.group_code || "UPDATE");
        if (seenGroups[key]) {
          return;
        }
        seenGroups[key] = true;
        showDeviceAlert(item);
        showBanner(item);
      });
    }

    renderAll();
  }

  function fetchSnapshot() {
    return fetch(API_URL, {
      method: "GET",
      credentials: "same-origin",
      cache: "no-store",
      headers: { "Accept": "application/json" }
    }).then(function (response) {
      if (!response.ok) {
        throw new Error("Could not load notifications");
      }
      return response.json();
    }).then(function (payload) {
      applyPayload(payload);
    }).catch(function () {
      state.loading = false;
      state.error = true;
      renderAll();
    });
  }

  function optimisticMark(ids, markAll) {
    var idMap = {};
    ids.forEach(function (id) {
      idMap[id] = true;
    });
    var stamp = new Date().toISOString();
    state.notifications = state.notifications.map(function (item) {
      if (item.is_read || (!markAll && !idMap[item.id])) {
        return item;
      }
      return Object.assign({}, item, {
        is_read: true,
        read_at: item.read_at || stamp
      });
    });
    state.unread = 0;
    state.notifications.forEach(function (item) {
      if (!item.is_read) {
        state.unread += 1;
      }
    });
    state.counts = countUnread(state.notifications);
    renderAll();
  }

  function markRead(id, options) {
    var item = null;
    state.notifications.forEach(function (entry) {
      if (entry.id === id) {
        item = entry;
      }
    });
    if (!id || (item && item.is_read && !(options && options.force))) {
      return Promise.resolve();
    }
    optimisticMark([id], false);
    return requestJson(
      API_URL + "/" + encodeURIComponent(id) + "/read",
      { method: "POST" }
    ).then(function (payload) {
      applyPayload(payload);
    }).catch(function () {
      state.busy = false;
      return fetchSnapshot();
    });
  }

  function markAllRead() {
    if (state.busy || state.unread === 0) {
      return;
    }
    state.busy = true;
    var unreadIds = [];
    state.notifications.forEach(function (item) {
      if (!item.is_read) {
        unreadIds.push(item.id);
      }
    });
    optimisticMark(unreadIds, true);
    requestJson(READ_ALL_URL, { method: "POST" }).then(function (payload) {
      state.busy = false;
      applyPayload(payload);
    }).catch(function () {
      state.busy = false;
      fetchSnapshot();
    });
  }

  function optimisticRemove(ids, removeEverything) {
    var idMap = {};
    ids.forEach(function (id) {
      idMap[id] = true;
    });
    state.notifications = state.notifications.filter(function (item) {
      if (removeEverything) {
        return false;
      }
      return !idMap[item.id];
    });
    state.unread = 0;
    state.notifications.forEach(function (item) {
      if (!item.is_read) {
        state.unread += 1;
      }
    });
    state.counts = countUnread(state.notifications);
    renderAll();
  }

  function clearNotification(id) {
    if (!id) {
      return Promise.resolve();
    }
    optimisticRemove([id], false);
    return requestJson(
      API_URL + "/" + encodeURIComponent(id) + "/clear",
      { method: "POST" }
    ).then(function (payload) {
      applyPayload(payload);
    }).catch(function () {
      return fetchSnapshot();
    });
  }

  function clearAllNotifications() {
    if (state.busy || !state.notifications.length) {
      return;
    }
    state.busy = true;
    optimisticRemove([], true);
    requestJson(CLEAR_ALL_URL, { method: "POST" }).then(function (payload) {
      state.busy = false;
      applyPayload(payload);
    }).catch(function () {
      state.busy = false;
      fetchSnapshot();
    });
  }

  function stopPolling() {
    if (state.pollTimer) {
      window.clearInterval(state.pollTimer);
      state.pollTimer = null;
    }
  }

  function stopLiveUpdates() {
    if (state.stream) {
      state.stream.close();
      state.stream = null;
    }
    stopPolling();
  }

  function startPolling() {
    stopPolling();
    state.pollTimer = window.setInterval(function () {
      if (state.enabled) {
        fetchSnapshot();
      }
    }, POLL_MS);
  }

  function startLiveUpdates() {
    stopLiveUpdates();
    if (!state.enabled) {
      return;
    }
    if ("EventSource" in window) {
      try {
        var source = new EventSource(STREAM_URL);
        source.addEventListener("notifications", function (event) {
          try {
            applyPayload(JSON.parse(event.data));
          } catch (error) {
            /* Ignore a malformed frame; EventSource stays connected. */
          }
        });
        state.stream = source;
        return;
      } catch (error) {
        startPolling();
        return;
      }
    }
    startPolling();
  }

  function setEnabled(enabled) {
    state.enabled = !!enabled;
    storePreference(state.enabled);
    renderChrome();
    if (state.enabled) {
      startLiveUpdates();
      fetchSnapshot();
      if (supportsDesktopAlerts && window.Notification.permission === "default") {
        requestAlertPermission();
      }
    } else {
      stopLiveUpdates();
    }
  }

  function setPanelOpen(open) {
    panel.hidden = !open;
    bell.setAttribute("aria-expanded", open ? "true" : "false");
    if (open) {
      renderAll();
      if (
        state.enabled &&
        supportsDesktopAlerts &&
        window.Notification.permission === "default" &&
        !state.permissionRequested
      ) {
        state.permissionRequested = true;
        requestAlertPermission();
      }
    }
  }

  bell.addEventListener("click", function (event) {
    event.stopPropagation();
    setPanelOpen(panel.hidden);
  });

  if (readAll) {
    readAll.addEventListener("click", markAllRead);
  }
  if (clearAll) {
    clearAll.addEventListener("click", clearAllNotifications);
  }

  Array.prototype.forEach.call(tabs, function (tab) {
    tab.addEventListener("click", function () {
      state.activeTab = tab.getAttribute("data-notification-tab") || "direct";
      state.error = false;
      renderAll();
    });
  });

  if (alertToggle) {
    alertToggle.addEventListener("change", function () {
      setEnabled(alertToggle.checked);
    });
  }

  document.addEventListener("click", function (event) {
    if (!panel.hidden && !center.contains(event.target)) {
      setPanelOpen(false);
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !panel.hidden) {
      setPanelOpen(false);
      bell.focus();
    }
  });

  renderAll();
  fetchSnapshot();
  startLiveUpdates();
})();

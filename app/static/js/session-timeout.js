// Automatically logs out a signed-in user after a period without activity.
(function () {
  "use strict";

  const timeoutSeconds = Number(window.MEDILINK_SESSION_TIMEOUT || 0);
  const logoutUrl = window.MEDILINK_LOGOUT_URL;
  if (!timeoutSeconds || !logoutUrl) return;

  const timeoutMs = timeoutSeconds * 1000;
  let timer = null;
  let loggingOut = false;
  let lastReset = 0;

  function logoutForInactivity() {
    if (loggingOut) return;
    loggingOut = true;

    const form = document.createElement("form");
    form.method = "POST";
    form.action = logoutUrl;
    form.hidden = true;

    const fields = {
      csrf_token: window.MEDILINK_CSRF_TOKEN || "",
      timeout: "1",
    };
    Object.entries(fields).forEach(([name, value]) => {
      const input = document.createElement("input");
      input.type = "hidden";
      input.name = name;
      input.value = value;
      form.appendChild(input);
    });

    document.body.appendChild(form);
    form.submit();
  }

  function scheduleLogout() {
    if (loggingOut) return;
    window.clearTimeout(timer);
    timer = window.setTimeout(logoutForInactivity, timeoutMs);
  }

  function recordActivity() {
    const now = Date.now();
    if (now - lastReset < 1000) return;
    lastReset = now;
    scheduleLogout();
  }

  ["click", "keydown", "mousemove", "scroll", "touchstart"].forEach((eventName) => {
    window.addEventListener(eventName, recordActivity, { passive: true });
  });

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) scheduleLogout();
  });

  scheduleLogout();
})();

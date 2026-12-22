/* Live dashboard widgets: clock, greeting, KPI counters, countdown and tips. */
(function () {
  "use strict";

  const ui = window.MediLink;
  const reducedMotion = () =>
    (ui && typeof ui.prefersReducedMotion === "function" && ui.prefersReducedMotion()) ||
    (typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  const pad = (value) => String(value).padStart(2, "0");

  /* Live clock and time-of-day greeting */
  const clock = document.getElementById("liveClock");
  const heading = document.getElementById("greeting-heading");
  const userName = heading ? heading.dataset.userName || "" : "";

  function greetingFor(hour) {
    if (hour < 12) return "Good morning";
    if (hour < 17) return "Good afternoon";
    return "Good evening";
  }

  function renderClock() {
    const now = new Date();

    if (clock) {
      clock.textContent = now.toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      });
      clock.setAttribute(
        "datetime",
        `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`
      );
    }

    if (heading) {
      const nextGreeting = greetingFor(now.getHours());
      if (heading.dataset.greeting !== nextGreeting) {
        heading.dataset.greeting = nextGreeting;
        heading.textContent = userName
          ? `${nextGreeting}, ${userName}`
          : nextGreeting;
      }
    }
  }

  renderClock();
  setInterval(renderClock, 15000);

  /* Animated KPI counters */
  document.querySelectorAll("[data-count-to]").forEach((element) => {
    const target = Number(element.dataset.countTo);
    if (!Number.isFinite(target)) return;

    if (reducedMotion() || target <= 0) {
      element.textContent = String(target);
      return;
    }

    const duration = 900;
    const startedAt = performance.now();
    element.textContent = "0";

    function tick(now) {
      const progress = Math.min((now - startedAt) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = String(Math.round(target * eased));
      if (progress < 1) {
        requestAnimationFrame(tick);
      } else {
        element.textContent = String(target);
      }
    }

    requestAnimationFrame(tick);
  });

  /* Live countdown for the next upcoming appointment */
  const countdown = document.getElementById("nextAppointmentCountdown");
  if (countdown) {
    const target = new Date(countdown.dataset.nextAt || "");
    const textNode = countdown.querySelector("[data-countdown-text]");

    if (!Number.isNaN(target.getTime()) && textNode) {
      const formatCountdown = () => {
        const difference = target.getTime() - Date.now();

        if (difference <= 0) {
          const elapsed = -difference;
          return elapsed < 60 * 60 * 1000
            ? "Happening now"
            : "Appointment time passed";
        }

        const totalMinutes = Math.ceil(difference / 60000);
        if (totalMinutes <= 1) return "Starting soon";

        const days = Math.floor(totalMinutes / 1440);
        const hours = Math.floor((totalMinutes % 1440) / 60);
        const minutes = totalMinutes % 60;

        if (days > 0) return `Starts in ${days}d ${hours}h`;
        if (hours > 0) return `Starts in ${hours}h ${minutes}m`;
        return `Starts in ${minutes}m`;
      };

      const renderCountdown = () => {
        textNode.textContent = formatCountdown();
      };

      countdown.hidden = false;
      renderCountdown();
      setInterval(renderCountdown, 30000);
    }
  }
})();

/* Global quick search: jumps to any shared navigation destination and
   searches doctors and hospitals without leaving the page. */
(function () {
  "use strict";

  const overlay = document.getElementById("commandPalette");
  if (!overlay) return;

  const api = window.MediLink;
  if (!api) return;

  const input = document.getElementById("commandInput");
  const results = document.getElementById("commandResults");
  const status = document.getElementById("commandStatus");
  const dialog = overlay.querySelector(".command-dialog");
  if (!input || !results || !dialog) return;

  const authenticated = overlay.dataset.authenticated === "true";
  const escapeHtml = api.escapeHtml;

  const PAGE_KEYWORDS = {
    dashboard: "home overview summary stats",
    "find a doctor": "doctors physician specialist search appointment",
    "find hospitals": "hospital directory clinics search",
    "find hospital": "hospital directory clinics search",
    "facility map": "map pharmacy trauma nearby facilities",
    "prescription records": "prescriptions documents upload history",
    "prescription checker": "medicines interactions safety check",
    "health history": "records timeline medical history",
    "my health": "vault records health profile",
    "emergency support": "emergency hotline ambulance trauma urgent",
    emergency: "emergency hotline ambulance trauma urgent",
    "first aid": "guide cpr burns bleeding help",
    profile: "account settings user",
    "about medilink": "about information contact",
    about: "about information contact",
    "privacy policy": "privacy data",
    "terms of use": "terms legal",
    "log in": "login sign in account",
    "sign up": "register create account",
    contact: "about contact support",
  };

  const GROUP_ORDER = ["Menu", "Pages", "Emergency", "Account", "Information"];

  function cleanText(value) {
    return String(value || "").replace(/\s+/g, " ").trim();
  }

  function guessIcon(label, href) {
    const text = `${label} ${href}`.toLowerCase();
    if (text.includes("emergency")) return "siren";
    if (text.includes("doctor")) return "stethoscope";
    if (text.includes("hospital")) return "hospital";
    if (text.includes("map")) return "map-pin";
    if (text.includes("prescription checker")) return "shield-check";
    if (text.includes("prescription")) return "file-text";
    if (text.includes("history")) return "heart-pulse";
    if (text.includes("my health")) return "folder-heart";
    if (text.includes("profile")) return "user-round";
    if (text.includes("dashboard")) return "layout-dashboard";
    if (text.includes("first aid")) return "heart-handshake";
    if (text.includes("about")) return "info";
    if (text.includes("privacy") || text.includes("terms")) return "file-text";
    if (text.includes("login") || text.includes("log in")) return "user";
    if (text.includes("signup") || text.includes("sign up")) return "user-plus";
    return "arrow-right";
  }

  function collectPageCommands() {
    const seen = new Map();
    const selectors = [
      [".portal-menu .menu-link[href]", "Menu"],
      [".main-nav .nav-link[href]", "Pages"],
      [".footer-links a[href]", "Information"],
      [".header-actions a[href]", "Account"],
    ];

    selectors.forEach(([selector, group]) => {
      document.querySelectorAll(selector).forEach((element) => {
        const href = element.getAttribute("href");
        if (!href || href.startsWith("#") || href.startsWith("javascript:")) return;
        if (seen.has(href)) return;

        const label = cleanText(element.textContent);
        if (!label) return;

        const isEmergency =
          group !== "Account" &&
          (/emergency/i.test(label) || /emergency/i.test(href));
        const iconElement = element.querySelector("[data-lucide]");
        const icon =
          (iconElement && iconElement.getAttribute("data-lucide")) ||
          guessIcon(label, href);

        seen.set(href, {
          label,
          href,
          icon,
          kind: isEmergency ? "Urgent" : group === "Information" ? "Info" : "Page",
          group: isEmergency ? "Emergency" : group,
          keywords: [
            label,
            group,
            element.getAttribute("title") || "",
            PAGE_KEYWORDS[label.toLowerCase()] || "",
          ]
            .join(" ")
            .toLowerCase(),
        });
      });
    });

    return Array.from(seen.values());
  }

  const pageCommands = collectPageCommands();

  let remoteCommands = [];
  let items = [];
  let activeIndex = -1;
  let remoteTimer = null;
  let remoteController = null;
  let remoteSeq = 0;
  let remoteLoading = false;

  function scoreCommand(command, terms) {
    const label = command.label.toLowerCase();
    if (!terms.every((term) => command.keywords.includes(term))) return -1;
    if (label === terms.join(" ")) return 0;
    if (terms.every((term) => label.includes(term))) return 1;
    return 2;
  }

  function visiblePageCommands(query) {
    const terms = query.split(/\s+/).filter(Boolean);
    if (!terms.length) {
      return pageCommands.slice(0, 12);
    }
    return pageCommands
      .map((command, order) => ({
        command,
        order,
        score: scoreCommand(command, terms),
      }))
      .filter((entry) => entry.score >= 0)
      .sort(
        (a, b) =>
          a.score - b.score ||
          GROUP_ORDER.indexOf(a.command.group) -
            GROUP_ORDER.indexOf(b.command.group) ||
          a.order - b.order
      )
      .slice(0, 8)
      .map((entry) => entry.command);
  }

  function resultMarkup(item, index) {
    const active = index === activeIndex;
    return `
      <li
        id="command-option-${index}"
        class="command-item${active ? " is-active" : ""}"
        role="option"
        aria-selected="${active ? "true" : "false"}"
        data-index="${index}"
      >
        <span class="command-item-icon" aria-hidden="true">
          <i data-lucide="${escapeHtml(item.icon)}"></i>
        </span>
        <span class="command-item-copy">
          <span class="command-item-label">${escapeHtml(item.label)}</span>
          <span class="command-item-meta">${escapeHtml(item.meta || item.group || "")}</span>
        </span>
        <span class="command-item-kind">${escapeHtml(item.kind || "Page")}</span>
      </li>`;
  }

  function render() {
    const rawQuery = input.value.trim();
    const query = rawQuery.toLowerCase();
    const staticMatches = visiblePageCommands(query);
    items = staticMatches.concat(remoteCommands.slice(0, 8));

    if (!items.length) {
      activeIndex = -1;
    } else if (activeIndex < 0 || activeIndex >= items.length) {
      activeIndex = 0;
    }

    if (!items.length && remoteLoading) {
      results.innerHTML = `
        <li class="command-empty" role="presentation">
          <strong>Searching…</strong>
          <span>Looking for matching doctors and hospitals.</span>
        </li>`;
    } else if (!items.length) {
      results.innerHTML = `
        <li class="command-empty" role="presentation">
          <strong>No matches for “${escapeHtml(rawQuery)}”</strong>
          <span>Try a doctor, hospital, or page name like “map” or “profile”.</span>
        </li>`;
    } else {
      results.innerHTML = items.map(resultMarkup).join("");
    }

    if (activeIndex >= 0) {
      input.setAttribute("aria-activedescendant", `command-option-${activeIndex}`);
    } else {
      input.removeAttribute("aria-activedescendant");
    }

    if (status) {
      status.textContent = remoteLoading && rawQuery
        ? `${items.length} quick results, still searching…`
        : `${items.length} quick result${items.length === 1 ? "" : "s"} available.`;
    }

    api.initIcons();
  }

  function setActive(index) {
    if (!items.length) return;
    const nextIndex = (index + items.length) % items.length;
    activeIndex = nextIndex;
    results.querySelectorAll(".command-item").forEach((item) => {
      const active = Number(item.dataset.index) === activeIndex;
      item.classList.toggle("is-active", active);
      item.setAttribute("aria-selected", active ? "true" : "false");
    });
    input.setAttribute("aria-activedescendant", `command-option-${activeIndex}`);
    const activeItem = results.querySelector(".command-item.is-active");
    if (activeItem && activeItem.scrollIntoView) {
      activeItem.scrollIntoView({ block: "nearest" });
    }
  }

  function navigate(item) {
    if (!item || !item.href) return;
    window.location.assign(item.href);
  }

  function abortRemoteSearch() {
    if (remoteTimer) {
      clearTimeout(remoteTimer);
      remoteTimer = null;
    }
    if (remoteController) {
      remoteController.abort();
      remoteController = null;
    }
    remoteSeq += 1;
  }

  function hospitalHref(hospital) {
    const id = String(hospital.id || "");
    const traumaMatch = /^trauma-(\d+)$/.exec(id);
    if (traumaMatch) return `/hospitalprofile/trauma/${traumaMatch[1]}`;
    const hospitalMatch = /^hospital-(\d+)$/.exec(id);
    if (hospitalMatch) return `/hospitalprofile/${hospitalMatch[1]}`;
    return `/hospitalsearch?keyword=${encodeURIComponent(hospital.name || "")}`;
  }

  function doctorCommands(payload) {
    const doctors = payload && Array.isArray(payload.doctors) ? payload.doctors : [];
    return doctors.slice(0, 4).map((doctor) => ({
      label: doctor.short_name || doctor.full_name || "Doctor",
      meta: [
        doctor.specialty,
        doctor.hospital_name,
        doctor.available ? "Available" : "",
      ]
        .filter(Boolean)
        .join(" · "),
      href: `/doctors/${encodeURIComponent(doctor.id)}`,
      icon: "stethoscope",
      kind: "Doctor",
      group: "Doctors",
    }));
  }

  function hospitalCommands(payload) {
    const hospitals =
      payload && Array.isArray(payload.hospitals) ? payload.hospitals : [];
    return hospitals.slice(0, 4).map((hospital) => {
      const category = String(hospital.category || "").toLowerCase();
      return {
        label: hospital.name || "Facility",
        meta: [
          hospital.categoryLabel || hospital.specialty || "",
          hospital.city || "",
          hospital.open_24_7 ? "Open 24/7" : "",
        ]
          .filter(Boolean)
          .join(" · "),
        href: hospitalHref(hospital),
        icon:
          category === "pharmacy"
            ? "pill"
            : category === "trauma"
            ? "siren"
            : "hospital",
        kind:
          category === "pharmacy"
            ? "Pharmacy"
            : category === "trauma"
            ? "Trauma"
            : "Hospital",
        group: "Facilities",
      };
    });
  }

  async function fetchRemote(query, seq) {
    const controller = new AbortController();
    remoteController = controller;
    const encoded = encodeURIComponent(query);
    const requests = [];

    if (authenticated) {
      requests.push(
        fetch(`/api/doctors/search?q=${encoded}`, {
          headers: { Accept: "application/json" },
          signal: controller.signal,
        })
          .then((response) => (response.ok ? response.json() : { doctors: [] }))
          .then((payload) => ({ type: "doctors", payload }))
          .catch(() => null)
      );
    }

    requests.push(
      fetch(`/api/hospitals/search?q=${encoded}`, {
        headers: { Accept: "application/json" },
        signal: controller.signal,
      })
        .then((response) => (response.ok ? response.json() : { hospitals: [] }))
        .then((payload) => ({ type: "hospitals", payload }))
        .catch(() => null)
    );

    const responses = await Promise.all(requests);
    if (seq !== remoteSeq || !api.isOverlayOpen(overlay)) return;

    let next = [];
    responses.forEach((result) => {
      if (!result) return;
      if (result.type === "doctors") next = next.concat(doctorCommands(result.payload));
      if (result.type === "hospitals") {
        next = next.concat(hospitalCommands(result.payload));
      }
    });

    remoteCommands = next;
    remoteLoading = false;
    remoteController = null;
    if (input.value.trim() === query) render();
  }

  function scheduleRemoteSearch() {
    const query = input.value.trim();
    abortRemoteSearch();
    remoteCommands = [];

    if (query.length < 2) {
      remoteLoading = false;
      return;
    }

    remoteLoading = true;
    const seq = remoteSeq;
    remoteTimer = setTimeout(() => {
      remoteTimer = null;
      fetchRemote(query, seq);
    }, 180);
  }

  function openPalette() {
    if (api.isOverlayOpen(overlay)) return;
    api.openOverlay(overlay, {
      dialog,
      initialFocus: input,
    });
    document.querySelectorAll("[data-command-open]").forEach((trigger) => {
      trigger.setAttribute("aria-expanded", "true");
    });
    input.value = "";
    remoteCommands = [];
    remoteLoading = false;
    activeIndex = 0;
    if (status) status.textContent = "";
    render();
  }

  function closePalette() {
    if (!api.isOverlayOpen(overlay)) return;
    api.closeOverlay(overlay);
  }

  overlay.addEventListener("medilink:overlayclosed", () => {
    abortRemoteSearch();
    remoteCommands = [];
    remoteLoading = false;
    activeIndex = -1;
    input.value = "";
    if (status) status.textContent = "";
    document.querySelectorAll("[data-command-open]").forEach((trigger) => {
      trigger.setAttribute("aria-expanded", "false");
    });
  });

  document.querySelectorAll("[data-command-open]").forEach((trigger) => {
    trigger.addEventListener("click", openPalette);
  });

  document.addEventListener("keydown", (event) => {
    if (event.altKey) return;
    if (!(event.ctrlKey || event.metaKey)) return;
    if (String(event.key).toLowerCase() !== "k") return;
    event.preventDefault();
    if (api.isOverlayOpen(overlay)) closePalette();
    else openPalette();
  });

  input.addEventListener("input", () => {
    activeIndex = 0;
    scheduleRemoteSearch();
    render();
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive(activeIndex + 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive(activeIndex <= 0 ? items.length - 1 : activeIndex - 1);
    } else if (event.key === "Enter") {
      if (items[activeIndex]) {
        event.preventDefault();
        navigate(items[activeIndex]);
      }
    }
  });

  results.addEventListener("click", (event) => {
    const option = event.target.closest(".command-item");
    if (!option) return;
    navigate(items[Number(option.dataset.index)]);
  });

  results.addEventListener("mouseover", (event) => {
    const option = event.target.closest(".command-item");
    if (!option) return;
    const index = Number(option.dataset.index);
    if (Number.isFinite(index) && index !== activeIndex) setActive(index);
  });

  overlay.addEventListener("click", (event) => {
    if (event.target === overlay) closePalette();
  });
})();

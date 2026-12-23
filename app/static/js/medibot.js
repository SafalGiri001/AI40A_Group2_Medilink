(function () {
  "use strict";

  const root = document.getElementById("medibot");
  const launcher = document.getElementById("medibotLauncher");
  const panel = document.getElementById("medibotPanel");
  const closeButton = document.getElementById("medibotClose");
  const form = document.getElementById("medibotForm");
  const input = document.getElementById("medibotInput");
  const sendButton = document.getElementById("medibotSend");
  const csrfInput = document.getElementById("medibotCsrfToken");
  const messagesEl = document.getElementById("medibotMessages");

  if (!root || !launcher || !panel || !form || !input || !messagesEl) return;

  const MAX_MESSAGE_LENGTH = 1000;
  const STORAGE_KEY = "medilink.medibot.history";
  const MAX_STORED_MESSAGES = 40;
  const MAX_CONTEXT_MESSAGES = 8;
  const UNAVAILABLE_REPLY =
    "MediBot is temporarily unavailable. Please try again shortly. For urgent " +
    "symptoms, call your local emergency number or use Emergency Support.";
  const EMERGENCY_LINK = { label: "Emergency Support", url: "/emergency-support" };
  const EMERGENCY_PHONE_NUMBERS = [
    "4228094",
    "4221119",
    "4412505",
    "4411550",
    "4288485",
    "1142",
    "1115",
    "1166",
    "102",
  ];
  const EMERGENCY_PHONE_PATTERN = new RegExp(
    "\\b(?:" + EMERGENCY_PHONE_NUMBERS.join("|") + ")\\b",
    "g"
  );
  const scope = root.dataset.userKey || "guest";

  let history = loadHistory();
  let sending = false;
  let typing = null;

  function csrfToken() {
    return csrfInput ? csrfInput.value : "";
  }

  function normalizeLink(link) {
    if (!link || typeof link !== "object") return null;
    if (typeof link.label !== "string" || typeof link.url !== "string") return null;
    if (!link.url.startsWith("/") || link.url.startsWith("//")) return null;
    return { label: link.label, url: link.url };
  }

  function cleanMessage(message) {
    const cleaned = {
      role: message.role === "user" ? "user" : "assistant",
      text: String(message.text || ""),
    };
    const link = normalizeLink(message.link);
    if (link) cleaned.link = link;
    if (message.emergency) cleaned.emergency = true;
    if (message.error) cleaned.error = true;
    return cleaned;
  }

  function loadHistory() {
    try {
      const raw = window.sessionStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const stored = JSON.parse(raw);
      if (!stored || stored.scope !== scope || !Array.isArray(stored.messages)) {
        window.sessionStorage.removeItem(STORAGE_KEY);
        return [];
      }
      return stored.messages
        .filter(function (message) {
          return (
            message &&
            (message.role === "user" || message.role === "assistant") &&
            typeof message.text === "string"
          );
        })
        .map(cleanMessage)
        .slice(-MAX_STORED_MESSAGES);
    } catch (error) {
      return [];
    }
  }

  function saveHistory() {
    history = history.slice(-MAX_STORED_MESSAGES);
    try {
      window.sessionStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ scope: scope, messages: history })
      );
    } catch (error) {
      /* Storage can be unavailable in privacy modes; the chat still works. */
    }
  }

  function clearStoredHistory() {
    history = [];
    try {
      window.sessionStorage.removeItem(STORAGE_KEY);
    } catch (error) {
      /* Nothing else to clear if storage is unavailable. */
    }
  }

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function appendPhoneLinks(parent, text) {
    let lastIndex = 0;
    let match = EMERGENCY_PHONE_PATTERN.exec(text);
    if (!match) {
      parent.appendChild(document.createTextNode(text));
      return;
    }
    while (match) {
      if (match.index > lastIndex) {
        parent.appendChild(
          document.createTextNode(text.slice(lastIndex, match.index))
        );
      }
      const number = match[0];
      const anchor = document.createElement("a");
      anchor.className = "medibot-phone-link";
      anchor.href = "tel:" + number;
      anchor.textContent = number;
      anchor.setAttribute("aria-label", "Call " + number);
      parent.appendChild(anchor);
      lastIndex = EMERGENCY_PHONE_PATTERN.lastIndex;
      match = EMERGENCY_PHONE_PATTERN.exec(text);
    }
    if (lastIndex < text.length) {
      parent.appendChild(document.createTextNode(text.slice(lastIndex)));
    }
  }

  function appendInline(parent, text) {
    const pattern = /(\*\*[^*\n]+\*\*|\*[^*\n]+\*)/g;
    let lastIndex = 0;
    let match = pattern.exec(text);
    if (!match) {
      appendPhoneLinks(parent, text);
      return;
    }
    while (match) {
      if (match.index > lastIndex) {
        appendPhoneLinks(parent, text.slice(lastIndex, match.index));
      }
      const token = match[0];
      const bold = token.startsWith("**");
      const element = document.createElement(bold ? "strong" : "em");
      appendPhoneLinks(element, token.slice(bold ? 2 : 1, bold ? -2 : -1));
      parent.appendChild(element);
      lastIndex = pattern.lastIndex;
      match = pattern.exec(text);
    }
    if (lastIndex < text.length) {
      appendPhoneLinks(parent, text.slice(lastIndex));
    }
  }

  function renderMessageContent(container, rawText) {
    const lines = String(rawText || "")
      .replace(/\r\n?/g, "\n")
      .split("\n");
    let paragraph = [];
    let list = null;
    let listTag = "";

    function flushParagraph() {
      if (!paragraph.length) return;
      const text = document.createElement("p");
      text.className = "medibot-message-text";
      appendInline(text, paragraph.join("\n"));
      container.appendChild(text);
      paragraph = [];
    }

    function flushList() {
      list = null;
      listTag = "";
    }

    lines.forEach(function (line) {
      const trimmed = line.trim();
      if (!trimmed) {
        flushParagraph();
        flushList();
        return;
      }

      const bullet = trimmed.match(/^[*•-]\s+(.*)$/);
      const numbered = trimmed.match(/^\d+[.)]\s+(.*)$/);
      if (bullet || numbered) {
        flushParagraph();
        const tag = numbered ? "ol" : "ul";
        if (!list || listTag !== tag) {
          listTag = tag;
          list = document.createElement(tag);
          list.className = "medibot-message-list";
          container.appendChild(list);
        }
        const item = document.createElement("li");
        appendInline(item, (bullet || numbered)[1]);
        list.appendChild(item);
        return;
      }

      flushList();
      paragraph.push(trimmed);
    });

    flushParagraph();
  }

  function createMessageElement(message) {
    const item = document.createElement("div");
    item.className =
      "medibot-message medibot-message-" +
      (message.role === "user" ? "user" : "assistant");
    if (message.emergency) item.classList.add("medibot-message-emergency");
    if (message.error) item.classList.add("medibot-message-error");

    renderMessageContent(item, message.text);

    const link = normalizeLink(message.link);
    if (link) {
      const anchor = document.createElement("a");
      anchor.className = "medibot-message-link";
      anchor.href = link.url;
      anchor.textContent = link.label;
      item.appendChild(anchor);
    }

    return item;
  }

  function appendMessage(message) {
    const cleaned = cleanMessage(message);
    messagesEl.appendChild(createMessageElement(cleaned));
    history.push(cleaned);
    saveHistory();
    scrollToBottom();
  }

  function renderHistory() {
    history.forEach(function (message) {
      messagesEl.appendChild(createMessageElement(message));
    });
    scrollToBottom();
  }

  function setBusy(busy) {
    sendButton.disabled = busy;
    sendButton.setAttribute(
      "aria-label",
      busy ? "Sending message" : "Send message"
    );
    form.setAttribute("aria-busy", String(busy));
  }

  function hideTyping() {
    if (typing) {
      typing.remove();
      typing = null;
    }
  }

  function showTyping() {
    hideTyping();
    typing = document.createElement("div");
    typing.className =
      "medibot-message medibot-message-assistant medibot-typing";
    typing.setAttribute("role", "status");
    typing.setAttribute("aria-label", "MediBot is thinking");
    for (let index = 0; index < 3; index += 1) {
      const dot = document.createElement("span");
      dot.className = "medibot-typing-dot";
      typing.appendChild(dot);
    }
    messagesEl.appendChild(typing);
    scrollToBottom();
  }

  function autoResizeInput() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 110) + "px";
  }

  function isOpen() {
    return !panel.hidden;
  }

  function setOpen(open) {
    panel.hidden = !open;
    launcher.setAttribute("aria-expanded", String(open));
    launcher.setAttribute(
      "aria-label",
      open ? "Close MediBot assistant" : "Open MediBot assistant"
    );
    if (open) {
      scrollToBottom();
      window.setTimeout(function () {
        input.focus();
      }, 0);
    }
  }

  async function sendMessage(rawText) {
    const messageText = String(rawText || "").trim();
    if (!messageText || sending) return;

    if (messageText.length > MAX_MESSAGE_LENGTH) {
      appendMessage({
        role: "assistant",
        text: "Message must be " + MAX_MESSAGE_LENGTH + " characters or fewer.",
        error: true,
      });
      return;
    }

    const context = history
      .filter(function (message) {
        return !message.error;
      })
      .slice(-MAX_CONTEXT_MESSAGES)
      .map(function (message) {
        return { role: message.role, text: message.text };
      });

    sending = true;
    setBusy(true);
    appendMessage({ role: "user", text: messageText });
    input.value = "";
    autoResizeInput();
    showTyping();

    try {
      const response = await fetch("/api/medibot/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
        },
        body: JSON.stringify({ message: messageText, history: context }),
      });
      const data = await response.json().catch(function () {
        return {};
      });
      hideTyping();

      if (!response.ok) {
        const fallbackLink = response.status === 503 ? EMERGENCY_LINK : null;
        appendMessage({
          role: "assistant",
          text:
            (typeof data.reply === "string" && data.reply.trim()) ||
            data.error ||
            UNAVAILABLE_REPLY,
          link: normalizeLink(data.link) || fallbackLink,
          emergency: Boolean(data.emergency),
          error: true,
        });
        return;
      }

      appendMessage({
        role: "assistant",
        text:
          (typeof data.reply === "string" && data.reply.trim()) ||
          UNAVAILABLE_REPLY,
        link: normalizeLink(data.link),
        emergency: Boolean(data.emergency),
      });
    } catch (error) {
      hideTyping();
      appendMessage({
        role: "assistant",
        text: UNAVAILABLE_REPLY,
        link: EMERGENCY_LINK,
        error: true,
      });
    } finally {
      sending = false;
      setBusy(false);
      if (isOpen()) input.focus();
    }
  }

  launcher.addEventListener("click", function () {
    setOpen(!isOpen());
  });

  document
    .querySelectorAll("[data-medibot-open]")
    .forEach(function (trigger) {
      trigger.addEventListener("click", function (event) {
        event.preventDefault();
        setOpen(true);
      });
    });

  if (closeButton) {
    closeButton.addEventListener("click", function () {
      setOpen(false);
      launcher.focus();
    });
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && isOpen()) {
      setOpen(false);
      launcher.focus();
    }
  });

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    sendMessage(input.value);
  });

  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage(input.value);
    }
  });

  input.addEventListener("input", autoResizeInput);

  document
    .querySelectorAll('form[action*="/logout"]')
    .forEach(function (logoutForm) {
      logoutForm.addEventListener("submit", clearStoredHistory);
    });

  renderHistory();
  setOpen(false);
  setBusy(false);
})();

(function () {
  function csrfToken() {
    const input = document.getElementById("csrfToken");
    return input ? input.value : "";
  }

  function firstError(data, fallback) {
    const errors = (data && data.errors) || {};
    const messages = Object.values(errors);
    return messages[0] || fallback;
  }

  async function postJson(url, payload) {
    const res = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken(),
      },
      body: JSON.stringify(payload || {}),
    });
    let data = {};
    try {
      data = await res.json();
    } catch (err) {
      // Server returned a non-JSON page (for example a 500 error).
    }
    return { ok: res.ok, data };
  }

  // Forgot password page: ask the server to email a 6-digit code.
  const forgotForm = document.getElementById("forgotForm");
  if (forgotForm) {
    const emailInput = document.getElementById("email");
    const msg = document.getElementById("msg");
    const submit = forgotForm.querySelector(".btn-submit");

    forgotForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      msg.textContent = "";
      const email = emailInput.value.trim().toLowerCase();

      if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        msg.textContent = "Please enter a valid email address.";
        return;
      }

      submit.disabled = true;
      try {
        const { ok, data } = await postJson("/api/forgot-password", { email });
        if (ok) {
          window.location.href = data.redirect || "/reset-code";
          return;
        }
        msg.textContent = firstError(
          data,
          "Could not send the reset code. Please try again."
        );
      } catch (err) {
        msg.textContent =
          "Could not reach the server. Check your connection and try again.";
      }
      submit.disabled = false;
    });
  }

  // Reset code page: verify the emailed code or request a new one.
  const codeForm = document.getElementById("codeForm");
  if (codeForm) {
    const codeInput = document.getElementById("code");
    const msg = document.getElementById("msg");
    const submit = codeForm.querySelector(".btn-submit");
    const resend = document.getElementById("resend");

    codeInput.addEventListener("input", () => {
      codeInput.value = codeInput.value.replace(/\D/g, "").slice(0, 6);
    });

    codeForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      msg.classList.remove("success");
      msg.textContent = "";
      const code = codeInput.value.trim();

      if (!/^\d{6}$/.test(code)) {
        msg.textContent = "Enter the 6-digit code from your email.";
        return;
      }

      submit.disabled = true;
      try {
        const { ok, data } = await postJson("/api/verify-reset-code", { code });
        if (ok) {
          window.location.href = data.redirect || "/reset-password";
          return;
        }
        msg.textContent = firstError(
          data,
          "Could not verify the code. Please try again."
        );
      } catch (err) {
        msg.textContent =
          "Could not reach the server. Check your connection and try again.";
      }
      submit.disabled = false;
    });

    if (resend) {
      resend.addEventListener("click", async () => {
        msg.classList.remove("success");
        msg.textContent = "";
        resend.style.pointerEvents = "none";
        try {
          const { ok, data } = await postJson("/api/resend-reset-code");
          if (ok) {
            msg.classList.add("success");
            msg.textContent = data.message || "A new code is on its way.";
          } else {
            msg.textContent = firstError(
              data,
              "Could not send a new code. Please try again."
            );
            if (data.redirect) {
              window.location.href = data.redirect;
              return;
            }
          }
        } catch (err) {
          msg.textContent =
            "Could not reach the server. Check your connection and try again.";
        }
        resend.style.pointerEvents = "";
      });
    }
  }

  // Reset password page: live rule checklist, password toggles and submit.
  const resetForm = document.getElementById("resetForm");
  if (resetForm) {
    const passwordInput = document.getElementById("password");
    const confirmInput = document.getElementById("confirmPassword");
    const message = document.getElementById("message");
    const submit = resetForm.querySelector(".btn-submit");

    const rules = {
      length: (value) => value.length >= 8,
      uppercase: (value) => /[A-Z]/.test(value),
      lowercase: (value) => /[a-z]/.test(value),
      number: (value) => /\d/.test(value),
      special: (value) => /[^A-Za-z0-9]/.test(value),
    };

    function updateRules() {
      const value = passwordInput.value;
      Object.entries(rules).forEach(([id, test]) => {
        document.getElementById(id).classList.toggle("valid", test(value));
      });
    }
    passwordInput.addEventListener("input", updateRules);

    resetForm.querySelectorAll(".toggle-pwd").forEach((button) => {
      button.addEventListener("click", () => {
        const input = button.parentElement.querySelector("input");
        const show = input.type === "password";
        input.type = show ? "text" : "password";
        button.innerHTML =
          '<i data-lucide="' + (show ? "eye" : "eye-off") + '"></i>';
        if (window.lucide) lucide.createIcons();
      });
    });

    resetForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      message.classList.remove("success");
      message.textContent = "";
      const password = passwordInput.value;
      const confirmPassword = confirmInput.value;

      if (!Object.values(rules).every((test) => test(password))) {
        message.textContent =
          "Password must be at least 8 characters and include uppercase, lowercase, a number and a special character.";
        return;
      }
      if (password !== confirmPassword) {
        message.textContent = "Passwords do not match.";
        return;
      }

      submit.disabled = true;
      try {
        const { ok, data } = await postJson("/api/reset-password", {
          password,
          confirmPassword,
        });
        if (ok) {
          message.classList.add("success");
          message.textContent = data.message || "Password updated.";
          window.location.href = data.redirect || "/login";
          return;
        }
        message.textContent = firstError(
          data,
          "Could not reset your password. Please try again."
        );
        if (data.redirect) {
          window.location.href = data.redirect;
          return;
        }
      } catch (err) {
        message.textContent =
          "Could not reach the server. Check your connection and try again.";
      }
      submit.disabled = false;
    });
  }
})();

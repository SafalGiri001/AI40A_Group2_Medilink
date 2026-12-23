// Reset password page: live password rules, show/hide buttons and a quick check
// before submitting. The server repeats every check.
(function () {
  "use strict";

  const form = document.getElementById("resetForm");
  if (!form) return;

  const password = document.getElementById("password");
  const confirmPassword = document.getElementById("confirmPassword");
  const message = document.getElementById("message");

  const rules = {
    length: (value) => value.length >= 8,
    uppercase: (value) => /[A-Z]/.test(value),
    lowercase: (value) => /[a-z]/.test(value),
    number: (value) => /[0-9]/.test(value),
    special: (value) => /[^A-Za-z0-9\s]/.test(value),
  };

  function checkRules() {
    // The server trims surrounding spaces, so ignore them here too.
    const value = password.value.trim();
    let allPassed = true;
    Object.keys(rules).forEach((id) => {
      const passed = rules[id](value);
      document.getElementById(id).classList.toggle("valid", passed);
      allPassed = allPassed && passed;
    });
    return allPassed;
  }

  password.addEventListener("input", checkRules);

  form.querySelectorAll(".toggle-pwd").forEach((button) => {
    button.addEventListener("click", () => {
      const input = button.parentElement.querySelector("input");
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.setAttribute("aria-label", show ? "Hide password" : "Show password");
      if (window.lucide) {
        button.innerHTML =
          '<i data-lucide="' + (show ? "eye" : "eye-off") + '"></i>';
        window.lucide.createIcons();
      }
    });
  });

  form.addEventListener("submit", (event) => {
    let error = "";
    if (!checkRules()) {
      error = "Your password does not meet all the requirements yet.";
    } else if (password.value.trim() !== confirmPassword.value.trim()) {
      error = "Passwords do not match.";
    }
    message.textContent = error;
    if (error) event.preventDefault();
  });
})();

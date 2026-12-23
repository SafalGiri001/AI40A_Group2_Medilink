// Reset password page: mirrors the server's password rules while typing.
const resetForm = document.getElementById("resetForm");
if (resetForm) {
  const password = document.getElementById("password");
  const confirmPassword = document.getElementById("confirmPassword");
  const message = document.getElementById("message");

  const rules = {
    length: value => value.length >= 8,
    uppercase: value => /[A-Z]/.test(value),
    lowercase: value => /[a-z]/.test(value),
    number: value => /[0-9]/.test(value),
    special: value => /[^A-Za-z0-9\s]/.test(value),
  };

  const updateRequirements = () => {
    Object.entries(rules).forEach(([id, passes]) => {
      const item = document.getElementById(id);
      if (item) {
        item.classList.toggle("valid", passes(password.value));
      }
    });
  };

  const firstProblem = () => {
    const messages = {
      length: "Password must contain at least 8 characters.",
      uppercase: "Password must contain one uppercase letter.",
      lowercase: "Password must contain one lowercase letter.",
      number: "Password must contain one number.",
      special: "Password must contain one special character.",
    };
    for (const [id, passes] of Object.entries(rules)) {
      if (!passes(password.value)) {
        return messages[id];
      }
    }
    if (password.value.length > 128) {
      return "Password must be 128 characters or fewer.";
    }
    if (password.value !== confirmPassword.value) {
      return "Passwords do not match.";
    }
    return "";
  };

  resetForm.querySelectorAll(".toggle-pwd").forEach(button => {
    button.addEventListener("click", () => {
      const input = button.parentElement.querySelector("input");
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.classList.toggle("on", show);
      button.setAttribute("aria-label", show ? "Hide password" : "Show password");
      if (window.lucide) {
        button.innerHTML = '<i data-lucide="' + (show ? "eye" : "eye-off") + '"></i>';
        window.lucide.createIcons();
      }
    });
  });

  password.addEventListener("input", updateRequirements);
  resetForm.addEventListener("submit", event => {
    const problem = firstProblem();
    if (problem) {
      event.preventDefault();
      if (message) {
        message.textContent = problem;
      }
    } else if (message) {
      message.textContent = "";
    }
  });

  updateRequirements();
}

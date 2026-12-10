// Login page: credentials are checked by the server, this only keeps the password toggle working.
const loginForm = document.getElementById("loginForm");
if (loginForm) {
  const pw = document.getElementById("password");

  document.getElementById("toggle").onclick = e => {
    const show = pw.type === "password";
    pw.type = show ? "text" : "password";
    e.currentTarget.classList.toggle("on", show);
    if (window.lucide) {
      e.currentTarget.innerHTML = '<i data-lucide="' + (show ? "eye" : "eye-off") + '"></i>';
      lucide.createIcons();
    }
  };
}

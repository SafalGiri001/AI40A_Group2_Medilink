lucide.createIcons();

const form = document.getElementById('signupForm');
const passwordInput = document.getElementById('password');
const confirmInput = document.getElementById('c-password');
const duplicateAlert = document.getElementById('duplicateAlert');
const successAlert = document.getElementById('successAlert');

const registeredUsers = ['user@medilink.com', 'doctor@medilink.com'];

function bindToggle(input, button) {
  button.addEventListener('click', () => {
    const isPassword = input.type === 'password';
    input.type = isPassword ? 'text' : 'password';
    button.innerHTML = `<i data-lucide="${isPassword ? 'eye' : 'eye-off'}"></i>`;
    lucide.createIcons();
  });
}

bindToggle(passwordInput, document.getElementById('togglePwd'));
bindToggle(confirmInput, document.getElementById('togglePwdConfirm'));

form.addEventListener('submit', (e) => {
  e.preventDefault();

  duplicateAlert.hidden = true;
  successAlert.hidden = true;
  document.querySelectorAll('.error-msg').forEach(el => el.textContent = '');

  const fullName = document.getElementById('fullName').value.trim();
  const email = document.getElementById('email').value.trim().toLowerCase();
  const password = passwordInput.value;
  const confirmPassword = confirmInput.value;
  const termsAccepted = document.getElementById('terms').checked;

  let isValid = true;

  if (!fullName) {
    document.getElementById('nameError').textContent = 'Full name is required.';
    isValid = false;
  }

  if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    document.getElementById('emailError').textContent = 'Please enter a valid email address.';
    isValid = false;
  }

  if (!password || password.length < 8) {
    document.getElementById('passwordError').textContent = 'Password must be at least 8 characters.';
    isValid = false;
  } else if (password !== confirmPassword) {
    document.getElementById('passwordError').textContent = 'Passwords do not match.';
    isValid = false;
  }

  if (!termsAccepted) {
    document.getElementById('termsError').textContent = 'You must agree to the Terms and Privacy Policy.';
    isValid = false;
  }

  if (!isValid) return;

  if (registeredUsers.includes(email)) {
    duplicateAlert.hidden = false;
    return;
  }

  registeredUsers.push(email);
  successAlert.hidden = false;
  form.reset();
});

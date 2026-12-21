if (window.lucide) {
  lucide.createIcons();
}

const form = document.getElementById('signupForm');
const passwordInput = document.getElementById('password');
const confirmInput = document.getElementById('c-password');
const duplicateAlert = document.getElementById('duplicateAlert');
const successAlert = document.getElementById('successAlert');
const termsCheckbox = document.getElementById('terms');
const submitBtn = form.querySelector('.btn-submit');


// Maps the field names the server returns to the <small> element that shows each error
const fieldErrorIds = {
  fullName: 'nameError',
  email: 'emailError',
  password: 'passwordError',
  confirmPassword: 'confirmError',
  terms: 'termsError'
};

function syncSubmitState() {
  submitBtn.disabled = !termsCheckbox.checked;
}

termsCheckbox.addEventListener('change', syncSubmitState);
syncSubmitState();

function bindToggle(input, button) {
  button.addEventListener('click', () => {
    const isPassword = input.type === 'password';
    input.type = isPassword ? 'text' : 'password';
    button.innerHTML = `<i data-lucide="${isPassword ? 'eye' : 'eye-off'}"></i>`;
    if (window.lucide) {
      lucide.createIcons({ nodes: [button.firstElementChild] });
    }
  });
}

bindToggle(passwordInput, document.getElementById('togglePwd'));
bindToggle(confirmInput, document.getElementById('togglePwdConfirm'));

function showAlert(alertEl, message) {
  if (message) alertEl.querySelector('span').textContent = message;
  alertEl.hidden = false;
}

// Links each error message to the field it describes so assistive tech can
// announce validation feedback and the border state matches.
const errorFields = {
  nameError: 'fullName',
  emailError: 'email',
  passwordError: 'password',
  confirmError: 'c-password',
  termsError: 'terms'
};

let firstInvalidField = null;

function clearFieldError(input) {
  if (!input) return;
  input.removeAttribute('aria-invalid');
  input.removeAttribute('aria-describedby');
}

function setError(id, message) {
  const errorEl = document.getElementById(id);
  if (!errorEl) return;
  errorEl.textContent = message;
  const field = document.getElementById(errorFields[id]);
  if (!field) return;
  if (message) {
    field.setAttribute('aria-invalid', 'true');
    field.setAttribute('aria-describedby', id);
    if (!firstInvalidField) firstInvalidField = field;
  } else {
    clearFieldError(field);
  }
}

form.addEventListener('input', (e) => {
  const field = e.target;
  const entry = Object.entries(errorFields).find(([, inputId]) => inputId === field.id);
  if (!entry) return;
  clearFieldError(field);
  const errorEl = document.getElementById(entry[0]);
  if (errorEl) errorEl.textContent = '';
});

form.addEventListener('submit', async (e) => {
  e.preventDefault();

  duplicateAlert.hidden = true;
  successAlert.hidden = true;
  firstInvalidField = null;
  document.querySelectorAll('.error-msg').forEach(el => (el.textContent = ''));
  Object.values(errorFields).forEach(id => clearFieldError(document.getElementById(id)));

  const fullName = document.getElementById('fullName').value.trim();
  const email = document.getElementById('email').value.trim().toLowerCase();
  const password = passwordInput.value;
  const confirmPassword = confirmInput.value;
  const termsAccepted = document.getElementById('terms').checked;

  // Client-side checks give instant feedback. The server repeats them, so keep the rules in sync.
  let isValid = true;

  if (fullName.length < 2) {
    setError('nameError', 'Full name is required.');
    isValid = false;
  }

  if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    setError('emailError', 'Please enter a valid email address.');
    isValid = false;
  }

  if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
    setError('passwordError', 'Password must be at least 8 characters and include a letter and a number.');
    isValid = false;
  }

  if (password !== confirmPassword) {
    setError('confirmError', 'Passwords do not match.');
    isValid = false;
  }

  if (!termsAccepted) {
    setError('termsError', 'You must agree to the Terms and Privacy Policy.');
    isValid = false;
  }

  if (!isValid) {
    if (firstInvalidField) firstInvalidField.focus();
    return;
  }

  submitBtn.disabled = true;
  window.MediLink?.setLoading(submitBtn, true);

  try {
    const res = await fetch('/api/register', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': document.getElementById('csrfToken').value
      },
      body: JSON.stringify({ fullName, email, password, confirmPassword, terms: termsAccepted })
    });

    let data = {};
    try {
      data = await res.json();
    } catch (err) {
      // Server returned a non-JSON page (for example a 500 error)
    }

    if (res.ok) {
      showAlert(successAlert, data.message);
      form.reset();
      setTimeout(() => {
        window.location.href = data.redirect || '/login';
      }, 1500);
      return;
    }

    const errors = data.errors || {};

    if (res.status === 409) {
      // Email already registered
      showAlert(duplicateAlert, errors.email);
    } else if (Object.keys(errors).length > 0) {
      Object.entries(fieldErrorIds).forEach(([field, id]) => {
        if (errors[field]) setError(id, errors[field]);
      });
    } else {
      showAlert(duplicateAlert, 'Something went wrong on our side. Please try again.');
    }
  } catch (err) {
    showAlert(duplicateAlert, 'Could not reach the server. Check your connection and try again.');
  } finally {
    window.MediLink?.setLoading(submitBtn, false);
    syncSubmitState();
  }
});
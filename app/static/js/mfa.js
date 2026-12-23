// MFA page: keep the verification code input to six digits.
const mfaCode = document.getElementById("code");
if (mfaCode) {
  mfaCode.addEventListener("input", () => {
    mfaCode.value = mfaCode.value.replace(/\D/g, "").slice(0, 6);
  });
}

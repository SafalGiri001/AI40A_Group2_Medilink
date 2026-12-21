// MediLink - Feedback message character counter

(function () {
  const textarea = document.getElementById("feedbackMessage");
  const counter = document.getElementById("feedbackCharCount");
  if (!textarea || !counter) return;

  const max = Number(textarea.getAttribute("maxlength")) || 2000;
  const update = () => {
    counter.textContent = `${textarea.value.length} / ${max}`;
  };

  textarea.addEventListener("input", update);
  update();
})();

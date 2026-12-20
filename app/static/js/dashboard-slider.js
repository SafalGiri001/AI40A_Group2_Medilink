/* Dashboard highlights slider: arrows, dots, keyboard and touch. */
(function () {
  "use strict";

  const SWIPE_THRESHOLD_PX = 40;

  const slider = document.getElementById("dashboardSlider");
  if (!slider) return;

  const track = slider.querySelector(".slider-track");
  const slides = [...slider.querySelectorAll(".slider-slide")];
  const dots = [...slider.querySelectorAll("[data-slider-dot]")];
  const previous = slider.querySelector("[data-slider-prev]");
  const next = slider.querySelector("[data-slider-next]");

  if (!track || slides.length < 2 || !previous || !next) return;

  let index = 0;
  let swipeStartX = null;

  /* Off-screen slides are inert so their links never receive focus, and the
     dot row always marks the slide that is on screen. */
  function show(nextIndex) {
    index = (nextIndex + slides.length) % slides.length;
    track.style.setProperty("--slider-index", index);

    slides.forEach((slide, position) => {
      if (position === index) slide.removeAttribute("inert");
      else slide.setAttribute("inert", "");
    });

    dots.forEach((dot, position) => {
      if (position === index) dot.setAttribute("aria-current", "true");
      else dot.removeAttribute("aria-current");
    });
  }

  previous.addEventListener("click", () => show(index - 1));
  next.addEventListener("click", () => show(index + 1));

  dots.forEach((dot, position) => {
    dot.addEventListener("click", () => show(position));
  });

  slider.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      show(index - 1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      show(index + 1);
    }
  });

  /* Touch and pen drags only; a mouse drag would fight the arrow buttons. */
  slider.addEventListener("pointerdown", (event) => {
    if (event.pointerType === "mouse") return;
    swipeStartX = event.clientX;
  });

  slider.addEventListener("pointerup", (event) => {
    if (swipeStartX === null) return;
    const distance = event.clientX - swipeStartX;
    swipeStartX = null;

    if (Math.abs(distance) < SWIPE_THRESHOLD_PX) return;
    show(distance < 0 ? index + 1 : index - 1);
  });

  slider.addEventListener("pointercancel", () => {
    swipeStartX = null;
  });

  show(0);
})();

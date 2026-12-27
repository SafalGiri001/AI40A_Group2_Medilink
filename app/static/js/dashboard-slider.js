/* Dashboard highlights slider: arrows, dots, keyboard and touch. */
(function () {
  "use strict";

  const SWIPE_THRESHOLD_PX = 40;
  const SLIDE_DURATION_MS = 480;

  const slider = document.getElementById("dashboardSlider");
  if (!slider) return;

  const track = slider.querySelector(".slider-track");
  const slides = [...slider.querySelectorAll(".slider-slide")];
  const dots = [...slider.querySelectorAll("[data-slider-dot]")];
  const previous = slider.querySelector("[data-slider-prev]");
  const next = slider.querySelector("[data-slider-next]");

  if (!track || slides.length < 2 || !previous || !next) return;

  const count = slides.length;
  let index = 0;
  let trackPosition = 1;
  let pendingSnap = null;
  let swipeStartX = null;

  function createClone(slide) {
    const clone = slide.cloneNode(true);
    clone.classList.add("slider-slide-clone");
    clone.setAttribute("aria-hidden", "true");
    clone.setAttribute("inert", "");
    clone.removeAttribute("role");
    clone.removeAttribute("aria-roledescription");
    clone.removeAttribute("aria-label");

    clone.querySelectorAll("[id]").forEach((element) => {
      element.removeAttribute("id");
    });
    clone.querySelectorAll("a, button, input, select, textarea").forEach((element) => {
      element.setAttribute("tabindex", "-1");
    });

    return clone;
  }

  /* Clones on either edge let the loop wrap by one slide width instead of
     sliding the track back across every slide. */
  track.prepend(createClone(slides[count - 1]));
  track.append(createClone(slides[0]));

  /* Off-screen slides are inert so their links never receive focus, and the
     dot row always marks the slide that is on screen. */
  function markCurrentSlide() {
    slides.forEach((slide, position) => {
      if (position === index) slide.removeAttribute("inert");
      else slide.setAttribute("inert", "");
    });

    dots.forEach((dot, position) => {
      if (position === index) dot.setAttribute("aria-current", "true");
      else dot.removeAttribute("aria-current");
    });
  }

  function placeTrack(position, animate, steps = 1) {
    if (!animate) {
      track.classList.add("is-instant");
    } else {
      track.style.setProperty(
        "--slider-duration",
        `${SLIDE_DURATION_MS * steps}ms`
      );
    }
    track.style.setProperty("--slider-index", position);
    if (!animate) {
      void track.offsetWidth;
      track.classList.remove("is-instant");
    }
  }

  function normalizeTrack() {
    if (pendingSnap === null) return;
    const target = pendingSnap;
    pendingSnap = null;
    trackPosition = target;
    placeTrack(target, false);
  }

  function move(direction, steps) {
    if (steps <= 0) return;
    normalizeTrack();

    let endPosition = trackPosition + direction * steps;
    if (endPosition < 0 || endPosition > count + 1) {
      direction = -direction;
      steps = count - steps;
      endPosition = trackPosition + direction * steps;
    }

    if (endPosition === 0) {
      index = count - 1;
      pendingSnap = count;
    } else if (endPosition === count + 1) {
      index = 0;
      pendingSnap = 1;
    } else {
      index = endPosition - 1;
      pendingSnap = null;
    }

    trackPosition = endPosition;
    markCurrentSlide();
    placeTrack(trackPosition, true, steps);
  }

  function show(nextIndex) {
    const target = ((nextIndex % count) + count) % count;
    if (target === index) {
      normalizeTrack();
      return;
    }

    const forward = (target - index + count) % count;
    const backward = count - forward;
    if (forward <= backward) move(1, forward);
    else move(-1, backward);
  }

  function step(direction) {
    move(direction, 1);
  }

  track.addEventListener("transitionend", (event) => {
    if (event.target !== track || event.propertyName !== "transform") return;
    normalizeTrack();
  });

  previous.addEventListener("click", () => step(-1));
  next.addEventListener("click", () => step(1));

  dots.forEach((dot, position) => {
    dot.addEventListener("click", () => show(position));
  });

  slider.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      step(-1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      step(1);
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
    step(distance < 0 ? 1 : -1);
  });

  slider.addEventListener("pointercancel", () => {
    swipeStartX = null;
  });

  markCurrentSlide();
  placeTrack(trackPosition, false);
})();

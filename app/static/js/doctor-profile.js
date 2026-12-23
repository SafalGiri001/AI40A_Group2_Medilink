// MediLink – Doctor Search, Dynamic Profile Rendering & Appointment Booking

(function () {
  let activeProfile = window.INITIAL_DOCTOR_PROFILE || null;
  let selectedDate = null;
  let selectedSlotId = null;
  let selectedConsultationType = "In-person OPD";
  let showAllReviews = false;
  let editingReviewId = null;
  let searchDebounce = null;

  const searchInput = document.getElementById("doctorSearchInput");
  const searchDropdown = document.getElementById("doctorSearchDropdown");
  const dateCardsContainer = document.getElementById("dateCardsContainer");
  const timeSlotsContainer = document.getElementById("timeSlotsContainer");
  const bookBtn = document.getElementById("bookAppointmentBtn");
  const bookingStatusMsg = document.getElementById("bookingStatusMsg");
  const toggleAllReviewsBtn = document.getElementById("toggleAllReviewsBtn");

  const openAppointmentsBtn = document.getElementById("openAppointmentsBtn");
  const appointmentsModal = document.getElementById("appointmentsModal");
  const closeAppointmentsModal = document.getElementById("closeAppointmentsModal");
  const appointmentsModalBody = document.getElementById("appointmentsModalBody");

  const reviewsList = document.getElementById("reviewsList");
  const reviewFormWrap = document.getElementById("reviewFormWrap");
  const reviewFormTitle = document.getElementById("reviewFormTitle");
  const reviewOwnNote = document.getElementById("reviewOwnNote");
  const cancelEditBtn = document.getElementById("cancelEditBtn");
  const reviewForm = document.getElementById("reviewForm");
  const starPicker = document.getElementById("starPicker");
  const reviewComment = document.getElementById("reviewComment");
  const submitReviewBtn = document.getElementById("submitReviewBtn");
  const reviewStatus = document.getElementById("reviewStatus");

  function fallbackImage() {
    return window.DOCTOR_FALLBACK_IMAGE || "/static/images/doctors/default-doctor.svg";
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatNumber(num) {
    return Number(num || 0).toLocaleString("en-US");
  }

  // ---------- 1. Live Database Doctor Search ----------
  async function fetchSearchResults(query) {
    try {
      const res = await fetch(`/api/doctors/search?q=${encodeURIComponent(query)}`);
      if (!res.ok) throw new Error("Search failed");
      const data = await res.json();
      renderSearchDropdown(data.doctors || []);
    } catch (err) {
      searchDropdown.innerHTML = '<div class="search-empty">Unable to load doctors right now.</div>';
      searchDropdown.hidden = false;
    }
  }

  function renderSearchDropdown(doctors) {
    if (!doctors.length) {
      searchDropdown.innerHTML = '<div class="search-empty">No matching doctors, specialties, or clinics found.</div>';
      searchDropdown.hidden = false;
      return;
    }

    const activeId = activeProfile?.doctor?.id;
    searchDropdown.innerHTML = doctors
      .map(
        (doc) => `
          <button
            type="button"
            class="search-result-item${doc.id === activeId ? " active" : ""}"
            data-doctor-id="${doc.id}"
            role="option"
          >
            <img
              src="${escapeHtml(doc.image_url || fallbackImage())}"
              alt="${escapeHtml(doc.full_name)}"
              class="search-thumb"
              onerror="this.onerror=null;this.src='${escapeHtml(fallbackImage())}'"
            />
            <div class="search-result-info">
              <div class="search-result-name">${escapeHtml(doc.full_name)}</div>
              <div class="search-result-sub">${escapeHtml(doc.specialty)} &middot; ${escapeHtml(doc.hospital_name)}</div>
            </div>
            <span class="search-result-rating">&#9733; ${Number(doc.rating).toFixed(1)}</span>
          </button>
        `
      )
      .join("");

    searchDropdown.hidden = false;

    searchDropdown.querySelectorAll(".search-result-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        const doctorId = Number(btn.dataset.doctorId);
        searchDropdown.hidden = true;
        loadDoctorFromDatabase(doctorId);
      });
    });
  }

  // ---------- 2. Load Selected Doctor Data from Database ----------
  async function loadDoctorFromDatabase(doctorId) {
    try {
      const res = await fetch(`/api/doctors/${doctorId}`);
      if (!res.ok) throw new Error("Failed to load doctor");
      const profile = await res.json();
      activeProfile = profile;
      showAllReviews = false;
      editingReviewId = null;
      resetReviewForm();
      if (reviewStatus) reviewStatus.hidden = true;
      renderDoctorProfile(profile);

      if (window.history && window.history.pushState) {
        window.history.pushState({ doctorId }, "", `/doctors/${doctorId}`);
      }
    } catch (err) {
      showBookingMessage("Could not load the selected doctor's details.", "error");
    }
  }

  function renderDoctorProfile(profile) {
    if (!profile || !profile.doctor) return;
    const doc = profile.doctor;

    document.title = `${doc.short_name} — MediLink`;
    document.getElementById("breadcrumbDoctor").textContent = doc.short_name;

    const photoEl = document.getElementById("doctorPhoto");
    photoEl.onerror = () => {
      photoEl.onerror = null;
      photoEl.src = fallbackImage();
    };
    photoEl.src = doc.image_url || fallbackImage();
    photoEl.alt = doc.full_name;

    document.getElementById("doctorFullName").textContent = doc.full_name;
    document.getElementById("doctorSpecialty").textContent = doc.specialty;
    document.getElementById("doctorHospital").textContent = doc.hospital_name;
    document.getElementById("doctorRating").textContent = Number(doc.rating).toFixed(1);
    document.getElementById("doctorReviewCount").textContent = doc.review_count;
    document.getElementById("doctorExperience").textContent = doc.experience_label;
    document.getElementById("doctorNmc").textContent = doc.nmc_reg_no;
    document.getElementById("doctorLicense").textContent = doc.license_no;
    document.getElementById("doctorLanguages").textContent = doc.languages;
    document.getElementById("doctorBio").textContent = doc.bio;

    // Specialties & Expertise
    document.getElementById("specialtiesList").innerHTML = (profile.specialties || [])
      .map((tag) => `<span class="soft-chip">${escapeHtml(tag)}</span>`)
      .join("");

    // Education & Licensing
    document.getElementById("educationList").innerHTML = (profile.education || [])
      .map(
        (edu) => `
          <li class="edu-item">
            <i data-lucide="${escapeHtml(edu.icon_name)}" class="edu-icon" aria-hidden="true"></i>
            <span>${escapeHtml(edu.credential_text)}</span>
          </li>
        `
      )
      .join("");

    // Reviews
    renderReviews(profile);

    // Consultation Fees
    document.getElementById("opdFeeText").textContent =
      `OPD Consultation: $${doc.opd_fee_usd} / Rs. ${formatNumber(doc.opd_fee_npr)}`;
    document.getElementById("followupFeeText").textContent =
      `Follow-up (within ${doc.followup_days} days): $${doc.followup_fee_usd} / Rs. ${formatNumber(doc.followup_fee_npr)}`;

    // Clinic Info
    document.getElementById("clinicDepartment").innerHTML =
      `${escapeHtml(doc.hospital_name)} -<br>${escapeHtml(doc.clinic_department)}`;
    document.getElementById("clinicPhonePrimary").textContent = doc.clinic_phone_primary;
    document.getElementById("clinicPhoneLocal").textContent = doc.clinic_phone_local;
    document.getElementById("clinicHours").textContent = doc.clinic_hours;

    // Insurances Accepted
    document.getElementById("insurancesList").innerHTML = (profile.insurances || [])
      .map((ins) => `<span class="soft-chip">${escapeHtml(ins)}</span>`)
      .join("");

    // Dates & Time Slots
    bookingStatusMsg.hidden = true;
    renderDateCards(profile.dates || []);

    if (window.lucide) {
      lucide.createIcons();
    }
  }

  function updateReviewFormState(profile) {
    if (!reviewForm || !profile) return;
    const ownReview = (profile.reviews || []).find((rev) => rev.is_own);
    if (editingReviewId !== null && (!ownReview || ownReview.id !== editingReviewId)) {
      editingReviewId = null;
    }
    const editing = editingReviewId !== null;

    if (reviewFormWrap) reviewFormWrap.hidden = Boolean(ownReview) && !editing;
    if (reviewOwnNote) reviewOwnNote.hidden = !ownReview || editing;
    if (reviewFormTitle) reviewFormTitle.textContent = editing ? "Edit your review" : "Write a review";
    if (submitReviewBtn) submitReviewBtn.textContent = editing ? "Save changes" : "Submit review";
    if (cancelEditBtn) cancelEditBtn.hidden = !editing;
  }

  function renderReviews(profile) {
    const reviews = profile.reviews || [];
    const ownReview = reviews.find((rev) => rev.is_own);
    if (editingReviewId !== null && (!ownReview || ownReview.id !== editingReviewId)) {
      editingReviewId = null;
    }
    const visible = showAllReviews ? reviews : reviews.slice(0, 2);

    reviewsList.innerHTML = visible.length
      ? visible
          .map((rev) => {
            const rating = Number(rev.rating) || 0;
            const stars = "&#9733;".repeat(rating);
            const dateText = `${escapeHtml(rev.display_date || "")}${rev.edited ? " &middot; Edited" : ""}`;
            const ownClass = rev.is_own ? " own-review" : "";
            const ownAttributes = rev.is_own
              ? ' tabindex="0" aria-label="Your review. Activate to show edit and delete options." aria-expanded="false"'
              : "";
            const ownControls = rev.is_own
              ? `
                <span class="own-badge">Your review</span>
                <div class="review-actions" hidden>
                  <button type="button" class="review-action-btn" data-review-action="edit" data-review-id="${rev.id}">
                    <i data-lucide="pencil" class="review-action-icon" aria-hidden="true"></i>
                    Edit
                  </button>
                  <button type="button" class="review-action-btn review-action-danger" data-review-action="delete" data-review-id="${rev.id}">
                    <i data-lucide="trash-2" class="review-action-icon" aria-hidden="true"></i>
                    Delete
                  </button>
                </div>
              `
              : "";
            return `
              <article class="review-item${ownClass}" data-review-id="${rev.id}"${ownAttributes}>
                <div class="review-head">
                  <div class="stars-row" aria-label="${rating} out of 5 stars">
                    <span class="star-icon" aria-hidden="true">${stars}</span>
                  </div>
                  <span class="review-date">${dateText}</span>
                </div>
                <p class="review-quote">"${escapeHtml(rev.comment)}"</p>
                <div class="reviewer-row">
                  <span class="reviewer-avatar" aria-hidden="true">
                    <i data-lucide="user" class="reviewer-user-icon"></i>
                  </span>
                  <span class="reviewer-name">- ${escapeHtml(rev.patient_name)}</span>
                  ${ownControls}
                </div>
              </article>
            `;
          })
          .join("")
      : '<p class="muted-note">No patient reviews yet.</p>';

    const total = reviews.length;
    if (toggleAllReviewsBtn) {
      if (reviews.length <= 2) {
        toggleAllReviewsBtn.hidden = true;
        toggleAllReviewsBtn.innerHTML = "";
      } else {
        toggleAllReviewsBtn.hidden = false;
        toggleAllReviewsBtn.innerHTML = showAllReviews
          ? 'Show fewer reviews <i data-lucide="arrow-up" class="link-icon" aria-hidden="true"></i>'
          : `View all <span id="reviewsCountLink">${total}</span> reviews <i data-lucide="arrow-right" class="link-icon" aria-hidden="true"></i>`;
      }
    }

    updateReviewFormState(profile);

    if (window.lucide) {
      lucide.createIcons();
    }
  }

  // ---------- 2b. Write, Edit & Delete a Review ----------
  function closeReviewActions() {
    if (!reviewsList) return;
    reviewsList.querySelectorAll(".review-item.own-review").forEach((item) => {
      const actions = item.querySelector(".review-actions");
      if (!actions) return;
      actions.hidden = true;
      item.setAttribute("aria-expanded", "false");
    });
  }

  function toggleReviewActions(item) {
    if (!item) return;
    const actions = item.querySelector(".review-actions");
    if (!actions) return;
    const shouldOpen = actions.hidden;
    closeReviewActions();
    if (shouldOpen) {
      actions.hidden = false;
      item.setAttribute("aria-expanded", "true");
    }
  }

  function chosenRating() {
    const checked = starPicker ? starPicker.querySelector("input:checked") : null;
    return checked ? Number(checked.value) : 0;
  }

  function syncStarPicker() {
    if (!starPicker) return;
    const chosen = chosenRating();
    starPicker.querySelectorAll(".star-choice").forEach((label) => {
      label.classList.toggle("active", Number(label.querySelector("input").value) <= chosen);
    });
  }

  function resetReviewForm() {
    if (reviewForm) reviewForm.reset();
    if (reviewComment) reviewComment.value = "";
    if (starPicker) {
      const five = starPicker.querySelector('input[name="rating"][value="5"]');
      if (five) five.checked = true;
    }
    syncStarPicker();
  }

  function showReviewMessage(text, type) {
    if (!reviewStatus) return;
    reviewStatus.textContent = text;
    reviewStatus.className = `booking-status ${type}`;
    reviewStatus.hidden = false;
  }

  function updateDoctorReviewSummary(average, count) {
    if (activeProfile && activeProfile.doctor) {
      activeProfile.doctor.rating = average;
      activeProfile.doctor.review_count = count;
    }
    const countEl = document.getElementById("doctorReviewCount");
    const ratingEl = document.getElementById("doctorRating");
    if (countEl) countEl.textContent = count;
    if (ratingEl) ratingEl.textContent = Number(average || 0).toFixed(1);
  }

  function startEditReview(reviewId) {
    if (!activeProfile) return;
    const review = (activeProfile.reviews || []).find((rev) => rev.id === reviewId);
    if (!review || !review.is_own) return;

    editingReviewId = review.id;
    if (reviewForm) {
      const ratingInput = starPicker
        ? starPicker.querySelector(`input[name="rating"][value="${Number(review.rating) || 5}"]`)
        : null;
      if (ratingInput) ratingInput.checked = true;
      if (reviewComment) reviewComment.value = review.comment || "";
      syncStarPicker();
    }
    showAllReviews = true;
    if (reviewStatus) reviewStatus.hidden = true;
    renderReviews(activeProfile);
    if (reviewFormWrap) {
      reviewFormWrap.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    if (reviewComment) reviewComment.focus();
  }

  function cancelEditReview() {
    editingReviewId = null;
    resetReviewForm();
    if (reviewStatus) reviewStatus.hidden = true;
    if (activeProfile) renderReviews(activeProfile);
  }

  async function handleSubmitReview(event) {
    event.preventDefault();
    if (!activeProfile || !activeProfile.doctor) return;

    const rating = chosenRating();
    const comment = reviewComment.value.trim();

    if (!rating) {
      showReviewMessage("Please choose a star rating.", "error");
      return;
    }
    if (comment.length < 3) {
      showReviewMessage("Please write a few words about your experience.", "error");
      return;
    }

    const isEdit = editingReviewId !== null;
    const baseUrl = `/api/doctors/${activeProfile.doctor.id}/reviews`;
    const url = isEdit ? `${baseUrl}/${editingReviewId}` : baseUrl;

    submitReviewBtn.disabled = true;
    submitReviewBtn.textContent = isEdit ? "Saving..." : "Submitting...";

    try {
      const res = await fetch(url, {
        method: isEdit ? "PUT" : "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": window.CSRF_TOKEN || ""
        },
        body: JSON.stringify({ rating, comment })
      });
      const data = await res.json().catch(() => ({}));

      if (!res.ok) {
        showReviewMessage(data.error || "Could not save your review.", "error");
        return;
      }

      const review = data.review;
      const reviews = activeProfile.reviews || [];
      activeProfile.reviews = isEdit
        ? reviews.map((item) => (item.id === review.id ? review : item))
        : [review, ...reviews];

      updateDoctorReviewSummary(review.rating_average, review.review_count);

      editingReviewId = null;
      resetReviewForm();
      if (!isEdit) showAllReviews = true;
      renderReviews(activeProfile);
      showReviewMessage(
        isEdit ? "Your review has been updated." : "Thanks! Your review has been added.",
        "success"
      );
    } catch (err) {
      showReviewMessage("Network error while saving your review.", "error");
    } finally {
      submitReviewBtn.disabled = false;
      updateReviewFormState(activeProfile);
    }
  }

  async function handleDeleteReview(reviewId) {
    if (!activeProfile || !activeProfile.doctor) return;
    const review = (activeProfile.reviews || []).find((rev) => rev.id === reviewId);
    if (!review || !review.is_own) return;
    if (!window.confirm("Delete your review? This cannot be undone.")) return;

    try {
      const res = await fetch(
        `/api/doctors/${activeProfile.doctor.id}/reviews/${reviewId}`,
        {
          method: "DELETE",
          headers: { "X-CSRFToken": window.CSRF_TOKEN || "" }
        }
      );
      const data = await res.json().catch(() => ({}));

      if (!res.ok) {
        showReviewMessage(data.error || "Could not delete your review.", "error");
        return;
      }

      activeProfile.reviews = (activeProfile.reviews || []).filter(
        (item) => item.id !== reviewId
      );
      if (editingReviewId === reviewId) {
        editingReviewId = null;
        resetReviewForm();
      }
      updateDoctorReviewSummary(data.rating_average, data.review_count);
      if ((activeProfile.reviews || []).length <= 2) showAllReviews = false;
      renderReviews(activeProfile);
      showReviewMessage("Your review has been deleted.", "success");
    } catch (err) {
      showReviewMessage("Network error while deleting your review.", "error");
    }
  }

  // ---------- 3. Date Carousel & Time Slot Selection ----------
  function renderDateCards(dates) {
    if (!dates.length) {
      dateCardsContainer.innerHTML = '<span class="muted-note">No dates available</span>';
      timeSlotsContainer.innerHTML = "";
      selectedDate = null;
      selectedSlotId = null;
      selectedConsultationType = "In-person OPD";
      return;
    }

    selectedDate = dates[0].slot_date;
    dateCardsContainer.innerHTML = dates
      .map(
        (d, idx) => `
          <button
            type="button"
            class="date-card${idx === 0 ? " active" : ""}"
            data-date="${escapeHtml(d.slot_date)}"
          >
            <span class="date-month">${escapeHtml(d.slot_month)}</span>
            <span class="date-day">${escapeHtml(d.slot_day)}</span>
            <span class="date-short">${escapeHtml(d.slot_month_short)}</span>
          </button>
        `
      )
      .join("");

    attachDateHandlers(dates);
    renderTimeSlots(dates[0].slots || []);
  }

  function attachDateHandlers(dates) {
    dateCardsContainer.querySelectorAll(".date-card").forEach((card) => {
      card.addEventListener("click", () => {
        dateCardsContainer.querySelectorAll(".date-card").forEach((c) => c.classList.remove("active"));
        card.classList.add("active");
        selectedDate = card.dataset.date;
        const found = dates.find((d) => d.slot_date === selectedDate);
        renderTimeSlots(found ? found.slots : []);
      });
    });
  }

  function renderTimeSlots(slots) {
    const firstAvailable = slots.find((s) => s.status === "available");
    selectedSlotId = firstAvailable ? firstAvailable.id : null;
    selectedConsultationType = firstAvailable
      ? firstAvailable.consultation_type || "In-person OPD"
      : "In-person OPD";

    let html = "";
    slots.forEach((slot, idx) => {
      if (idx % 2 === 0) {
        html += '<div class="time-row-label">Time</div>';
      }
      const status = ["available", "booked", "unavailable"].includes(slot.status)
        ? slot.status
        : "available";
      const isSelected = selectedSlotId === slot.id;
      const disabled = status === "available" ? "" : "disabled";
      const label = status.charAt(0).toUpperCase() + status.slice(1);
      const consultationType = slot.consultation_type || "In-person OPD";
      html += `
        <button
          type="button"
          class="time-slot-btn${isSelected ? " active" : ""} ${status}"
          data-slot-id="${escapeHtml(String(slot.id))}"
          data-status="${status}"
          data-consultation-type="${escapeHtml(consultationType)}"
          ${disabled}
        >
          <span class="slot-time">${escapeHtml(slot.slot_time)}</span>
          <span class="slot-type">${escapeHtml(consultationType)}</span>
          <span class="slot-status">${escapeHtml(label)}</span>
        </button>
      `;
    });

    timeSlotsContainer.innerHTML = html;

    timeSlotsContainer.querySelectorAll(".time-slot-btn:not(:disabled)").forEach((btn) => {
      btn.addEventListener("click", () => {
        timeSlotsContainer.querySelectorAll(".time-slot-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        selectedSlotId = Number(btn.dataset.slotId);
        selectedConsultationType = btn.dataset.consultationType || "In-person OPD";
      });
    });
  }

  function showBookingMessage(text, type) {
    bookingStatusMsg.textContent = text;
    bookingStatusMsg.className = `booking-status ${type}`;
    bookingStatusMsg.hidden = false;
  }

  // ---------- 4. Reserve Demo Appointment Slot (local DB only) ----------
  async function handleBookAppointment() {
    if (!activeProfile || !activeProfile.doctor) return;
    if (!selectedSlotId) {
      showBookingMessage("Please select an available time slot first.", "error");
      return;
    }

    bookBtn.disabled = true;
    bookBtn.textContent = "Reserving...";

    try {
      const res = await fetch("/api/appointments", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": window.CSRF_TOKEN || ""
        },
        body: JSON.stringify({
          doctor_id: activeProfile.doctor.id,
          slot_id: selectedSlotId,
          consultation_type: selectedConsultationType
        })
      });
      const data = await res.json().catch(() => ({}));

      if (!res.ok) {
        showBookingMessage(data.error || "Could not reserve demo slot.", "error");
        return;
      }

      // Mark slot as booked locally & re-render slots
      (activeProfile.dates || []).forEach((d) => {
        (d.slots || []).forEach((s) => {
          if (s.id === selectedSlotId) s.status = "booked";
        });
      });

      const currentDayObj = (activeProfile.dates || []).find((d) => d.slot_date === selectedDate);
      if (currentDayObj) {
        renderTimeSlots(currentDayObj.slots);
      }

      const appt = data.appointment;
      showBookingMessage(
        `Demo slot reserved with ${appt.doctor_name} on ${appt.date} at ${appt.time} (${appt.consultation_type || appt.fee_label}). No hospital has been notified.`,
        "success"
      );
    } catch (err) {
      showBookingMessage("Network error while reserving demo slot.", "error");
    } finally {
      bookBtn.disabled = false;
      bookBtn.textContent = "Reserve Demo Slot";
    }
  }

  // ---------- 5. Appointments Modal ----------
  async function openAppointmentsModal() {
    appointmentsModal.hidden = false;
    appointmentsModalBody.innerHTML = '<p class="muted-note">Loading appointments...</p>';

    try {
      const res = await fetch("/api/appointments");
      const data = await res.json();
      const appts = data.appointments || [];

      if (!appts.length) {
        appointmentsModalBody.innerHTML =
          '<p class="muted-note">You have no demo appointments yet. Select a date and time slot to reserve a demo slot.</p>';
        return;
      }

      appointmentsModalBody.innerHTML = appts
        .map(
          (a) => `
            <div class="appt-item">
              <strong>${escapeHtml(a.doctor_name)}</strong>
              <p>${escapeHtml(a.specialty)} &middot; ${escapeHtml(a.hospital_name)}</p>
              <p>${escapeHtml(a.appointment_date)} at ${escapeHtml(a.appointment_time)} &middot; ${escapeHtml(a.consultation_type)} &middot; ${escapeHtml(a.fee_label)}</p>
              <span class="appt-badge">${escapeHtml(a.status)}</span>
            </div>
          `
        )
        .join("");
    } catch (err) {
      appointmentsModalBody.innerHTML = '<p class="muted-note">Unable to load appointments.</p>';
    }
  }

  // ---------- Event Listeners ----------
  if (searchInput) {
    searchInput.addEventListener("focus", () => {
      fetchSearchResults(searchInput.value.trim());
    });

    searchInput.addEventListener("input", () => {
      clearTimeout(searchDebounce);
      searchDebounce = setTimeout(() => {
        fetchSearchResults(searchInput.value.trim());
      }, 180);
    });

    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        const firstOption = searchDropdown.querySelector(".search-result-item");
        if (firstOption) {
          firstOption.click();
        }
      } else if (e.key === "Escape") {
        searchDropdown.hidden = true;
      }
    });

    document.addEventListener("click", (e) => {
      if (!e.target.closest(".search-wrapper")) {
        searchDropdown.hidden = true;
      }
    });
  }

  if (toggleAllReviewsBtn) {
    toggleAllReviewsBtn.addEventListener("click", () => {
      if (!activeProfile) return;
      showAllReviews = !showAllReviews;
      renderReviews(activeProfile);
    });
  }

  if (bookBtn) {
    bookBtn.addEventListener("click", handleBookAppointment);
  }

  if (starPicker) {
    starPicker.addEventListener("change", syncStarPicker);
    syncStarPicker();
  }

  if (reviewForm) {
    reviewForm.addEventListener("submit", handleSubmitReview);
  }

  if (reviewsList) {
    reviewsList.addEventListener("click", (event) => {
      const actionBtn = event.target.closest("[data-review-action]");
      if (actionBtn) {
        const reviewId = Number(actionBtn.dataset.reviewId);
        if (actionBtn.dataset.reviewAction === "edit") {
          startEditReview(reviewId);
        } else if (actionBtn.dataset.reviewAction === "delete") {
          handleDeleteReview(reviewId);
        }
        return;
      }

      const ownReview = event.target.closest(".review-item.own-review");
      if (ownReview) {
        toggleReviewActions(ownReview);
      } else {
        closeReviewActions();
      }
    });

    reviewsList.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        closeReviewActions();
        return;
      }
      if (event.key !== "Enter" && event.key !== " ") return;
      const ownReview = event.target.closest(".review-item.own-review");
      if (!ownReview || event.target !== ownReview) return;
      event.preventDefault();
      toggleReviewActions(ownReview);
    });
  }

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".review-item.own-review")) {
      closeReviewActions();
    }
  });

  cancelEditBtn?.addEventListener("click", cancelEditReview);

  document.getElementById("prevDatesBtn")?.addEventListener("click", () => {
    dateCardsContainer.scrollBy({ left: -140, behavior: "smooth" });
  });

  document.getElementById("nextDatesBtn")?.addEventListener("click", () => {
    dateCardsContainer.scrollBy({ left: 140, behavior: "smooth" });
  });

  openAppointmentsBtn?.addEventListener("click", (e) => {
    e.preventDefault();
    openAppointmentsModal();
  });

  closeAppointmentsModal?.addEventListener("click", () => {
    appointmentsModal.hidden = true;
  });

  appointmentsModal?.addEventListener("click", (e) => {
    if (e.target === appointmentsModal) {
      appointmentsModal.hidden = true;
    }
  });

  // Initialize date/slot handlers for initial server-rendered doctor
  if (activeProfile && activeProfile.dates && activeProfile.dates.length) {
    attachDateHandlers(activeProfile.dates);
    const activeSlot = activeProfile.dates[0].slots.find((s) => s.status === "available");
    selectedDate = activeProfile.dates[0].slot_date;
    selectedSlotId = activeSlot ? activeSlot.id : null;
    selectedConsultationType = activeSlot
      ? activeSlot.consultation_type || "In-person OPD"
      : "In-person OPD";
    if (activeSlot) {
      const activeBtn = timeSlotsContainer.querySelector(
        `.time-slot-btn[data-slot-id="${activeSlot.id}"]`
      );
      if (activeBtn) activeBtn.classList.add("active");
    }

    timeSlotsContainer.querySelectorAll(".time-slot-btn:not(:disabled)").forEach((btn) => {
      btn.addEventListener("click", () => {
        timeSlotsContainer.querySelectorAll(".time-slot-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        selectedSlotId = Number(btn.dataset.slotId);
        selectedConsultationType = btn.dataset.consultationType || "In-person OPD";
      });
    });
  }
})();
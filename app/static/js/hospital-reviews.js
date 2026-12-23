// MediLink - Hospital profile reviews and feedback

(function () {
  const hospitalId = window.HOSPITAL_ID;
  let reviews = Array.isArray(window.INITIAL_HOSPITAL_REVIEWS)
    ? window.INITIAL_HOSPITAL_REVIEWS.slice()
    : [];
  let summary = window.HOSPITAL_REVIEW_SUMMARY || {
    rating_average: 0,
    review_count: reviews.length
  };
  let editingReviewId = null;
  const loggedIn = Boolean(window.HOSPITAL_REVIEW_LOGGED_IN);

  const reviewsList = document.getElementById("hospitalReviewsList");
  const summaryEl = document.getElementById("hospitalReviewSummary");
  const reviewFormWrap = document.getElementById("hospitalReviewFormWrap");
  const reviewFormTitle = document.getElementById("hospitalReviewFormTitle");
  const reviewOwnNote = document.getElementById("hospitalReviewOwnNote");
  const cancelEditBtn = document.getElementById("hospitalCancelEditBtn");
  const reviewForm = document.getElementById("hospitalReviewForm");
  const starPicker = document.getElementById("hospitalStarPicker");
  const reviewComment = document.getElementById("hospitalReviewComment");
  const submitReviewBtn = document.getElementById("hospitalSubmitReviewBtn");
  const reviewStatus = document.getElementById("hospitalReviewStatus");

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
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
    reviewStatus.className = `review-status ${type}`;
    reviewStatus.hidden = false;
  }

  function updateSummary(average, count) {
    summary = {
      rating_average: Number(average || 0),
      review_count: Number(count || 0)
    };
    if (!summaryEl) return;
    summaryEl.textContent = summary.review_count
      ? `Rated ${summary.rating_average.toFixed(1)} out of 5 from ${summary.review_count} review${summary.review_count === 1 ? "" : "s"}.`
      : "Share your experience at this hospital.";
  }

  function updateReviewFormState() {
    if (!reviewForm || !loggedIn) return;
    const ownReview = reviews.find((rev) => rev.is_own);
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

  function renderReviews() {
    if (!reviewsList) return;
    const ownReview = reviews.find((rev) => rev.is_own);
    if (editingReviewId !== null && (!ownReview || ownReview.id !== editingReviewId)) {
      editingReviewId = null;
    }

    reviewsList.innerHTML = reviews.length
      ? reviews
          .map((rev) => {
            const rating = Number(rev.rating) || 0;
            const stars = Array.from(
              { length: rating },
              () => '<span class="star-icon" aria-hidden="true">&#9733;</span>'
            ).join("");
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
                  <div class="stars-row" aria-label="${rating} out of 5 stars">${stars}</div>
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
      : '<p class="reviews-empty">No patient reviews yet.</p>';

    updateReviewFormState();
    if (window.lucide) {
      lucide.createIcons();
    }
  }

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

  function startEditReview(reviewId) {
    const review = reviews.find((rev) => rev.id === reviewId);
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
    if (reviewStatus) reviewStatus.hidden = true;
    renderReviews();
    if (reviewFormWrap) {
      reviewFormWrap.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    if (reviewComment) reviewComment.focus();
  }

  function cancelEditReview() {
    editingReviewId = null;
    resetReviewForm();
    if (reviewStatus) reviewStatus.hidden = true;
    renderReviews();
  }

  async function handleSubmitReview(event) {
    event.preventDefault();
    if (!hospitalId) return;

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
    const baseUrl = `/api/hospitals/${hospitalId}/reviews`;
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
      reviews = isEdit
        ? reviews.map((item) => (item.id === review.id ? review : item))
        : [review, ...reviews];
      updateSummary(review.rating_average, review.review_count);

      editingReviewId = null;
      resetReviewForm();
      renderReviews();
      showReviewMessage(
        isEdit ? "Your review has been updated." : "Thanks! Your review has been added.",
        "success"
      );
    } catch (err) {
      showReviewMessage("Network error while saving your review.", "error");
    } finally {
      submitReviewBtn.disabled = false;
      updateReviewFormState();
    }
  }

  async function handleDeleteReview(reviewId) {
    if (!hospitalId) return;
    const review = reviews.find((rev) => rev.id === reviewId);
    if (!review || !review.is_own) return;
    if (!window.confirm("Delete your review? This cannot be undone.")) return;

    try {
      const res = await fetch(`/api/hospitals/${hospitalId}/reviews/${reviewId}`, {
        method: "DELETE",
        headers: { "X-CSRFToken": window.CSRF_TOKEN || "" }
      });
      const data = await res.json().catch(() => ({}));

      if (!res.ok) {
        showReviewMessage(data.error || "Could not delete your review.", "error");
        return;
      }

      reviews = reviews.filter((item) => item.id !== reviewId);
      if (editingReviewId === reviewId) {
        editingReviewId = null;
        resetReviewForm();
      }
      updateSummary(data.rating_average, data.review_count);
      renderReviews();
      showReviewMessage("Your review has been deleted.", "success");
    } catch (err) {
      showReviewMessage("Network error while deleting your review.", "error");
    }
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

  updateSummary(summary.rating_average, summary.review_count);
})();

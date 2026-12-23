(function () {
  var input = document.getElementById("profile_photo");
  if (!input) {
    return;
  }

  var preview = document.getElementById("photoPreview");
  var fallback = document.getElementById("photoPreviewFallback");
  var remove = document.getElementById("remove_photo");
  var initialSrc = preview.getAttribute("src") || "";
  var initialHasPhoto = Boolean(initialSrc) && !preview.hidden;

  function showPreview(src) {
    preview.src = src;
    preview.hidden = false;
    fallback.hidden = true;
  }

  function showInitials() {
    preview.hidden = true;
    fallback.hidden = false;
  }

  input.addEventListener("change", function () {
    var file = input.files && input.files[0];
    if (!file) {
      if (initialHasPhoto && !(remove && remove.checked)) {
        showPreview(initialSrc);
      } else {
        showInitials();
      }
      return;
    }

    var reader = new FileReader();
    reader.onload = function (event) {
      showPreview(String(event.target.result));
    };
    reader.readAsDataURL(file);
    if (remove) {
      remove.checked = false;
    }
  });

  if (remove) {
    remove.addEventListener("change", function () {
      if (remove.checked) {
        input.value = "";
        showInitials();
      } else if (initialHasPhoto) {
        showPreview(initialSrc);
      } else {
        showInitials();
      }
    });
  }

  if (input.form) {
    input.form.addEventListener("reset", function () {
      window.setTimeout(function () {
        if (initialHasPhoto && !(remove && remove.checked)) {
          showPreview(initialSrc);
        } else {
          showInitials();
        }
      }, 0);
    });
  }
})();

(function () {
  "use strict";

  // Per-field: allowed = single-char regex of permitted chars; max = length cap
  var FIELDS = {
    full_name:     { allowed: /[A-Za-z .'-]/ },
    father_name:   { allowed: /[A-Za-z .'-]/ },
    mother_name:   { allowed: /[A-Za-z .'-]/ },

    phone_number:  { allowed: /[0-9]/, min:10, max: 10, pattern: /^[1-9][0-9]{9}$/ },
    aadhar_no:     { allowed: /[0-9]/, min:12, max: 12 },
    apaar_id:      { allowed: /[0-9]/, max: 12 },
    pin_code:      { allowed: /[0-9]/, max: 6  },
    year_of_passing: { allowed: /[0-9]/, max: 4 },

    institute_name:{ allowed: /[A-Za-z0-9 ,.\-&'()]/ },
    village:       { allowed: /[A-Za-z0-9 ,.\-\/()#]/ },
    post_office:   { allowed: /[A-Za-z0-9 ,.\-\/()#]/ },
    city:          { allowed: /[A-Za-z0-9 ,.\-\/()#]/ },
    district:      { allowed: /[A-Za-z0-9 ,.\-\/()#]/ },
    state:         { allowed: /[A-Za-z0-9 ,.\-\/()#]/ },
    address:       { allowed: /[A-Za-z0-9 ,.\-\/()#\n]/, max: 250 }
  };

  function filterValue(el, rule) {
    var original = el.value;
    var caret = el.selectionStart;

    // Keep only allowed characters
    var kept = "";
    var removedBeforeCaret = 0;

    for (var i = 0; i < original.length; i++) {
      var ch = original[i];
      if (rule.allowed.test(ch)) {
        kept += ch;
      } else if (i < caret) {
        removedBeforeCaret++;
      }
    }

    if (rule.max && kept.length > rule.max) {
      kept = kept.slice(0, rule.max);
    }

    if (kept === original) return; // nothing changed, leave caret alone

    el.value = kept;

    // Restore caret to roughly where the user was typing
    var pos = Math.max(0, Math.min(kept.length, caret - removedBeforeCaret));
    try { el.setSelectionRange(pos, pos); } catch (e) {}
  }

  document.addEventListener("DOMContentLoaded", function () {
    var form = document.querySelector("form[method='post']");
    if (!form) return;

    form.querySelectorAll("input, select, textarea").forEach(function (el) {
      el.disabled = false;
    });

    Object.keys(FIELDS).forEach(function (name) {
      var el = form.querySelector("[name='" + name + "']");
      if (!el) return;

      var rule = FIELDS[name];

      el.addEventListener("input", function () {
        filterValue(el, rule);
      });
    });
  });
})();

/* == LOGIC FOR PROFILE PICTURE UPLOAD == */

(function () {
    var MAX_SIZE_MB = 10;
    var MAX_BYTES = MAX_SIZE_MB * 1024 * 1024;
    var ALLOWED = ["image/jpeg", "image/png", "image/webp"];

    var preview = document.getElementById("photo-preview");
    var nameLabel = document.getElementById("photo-filename");
    var errorBox = document.getElementById("photo-error");

    var cameraInput = document.getElementById("photo-input");
    var galleryInput = document.getElementById("photo-input-gallery");

    function formatSize(bytes) {
        if (bytes < 1024) return bytes + " B";
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
        return (bytes / (1024 * 1024)).toFixed(1) + " MB";
    }

  function handleFile(file) {
      errorBox.textContent = "";

      if (!file) {
          nameLabel.textContent = "No file selected";
          return;
      }

      if (ALLOWED.indexOf(file.type) === -1) {
          errorBox.textContent =
              "Unsupported type. Use JPG, PNG or WEBP.";
          return;
      }

      if (file.size > MAX_BYTES) {
          errorBox.textContent =
              "Image is " +
              (file.size / (1024 * 1024)).toFixed(1) +
              " MB. Maximum allowed is " +
              MAX_SIZE_MB +
              " MB.";
          return;
      }

      nameLabel.textContent =
          file.name + " (" + formatSize(file.size) + ")";

      var reader = new FileReader();

      reader.onload = function (e) {
          preview.src = e.target.result;
          preview.style.display = "block";
      };

      reader.readAsDataURL(file);
  }

  cameraInput.addEventListener("change", function () {

      var file = cameraInput.files[0];

      if (!file) return;

      handleFile(file);
  });

  galleryInput.addEventListener("change", function () {

      var file = galleryInput.files[0];

      if (!file) return;

      // validate + preview
      handleFile(file);

      // copy gallery file into main upload input
      var dt = new DataTransfer();
      dt.items.add(file);

      cameraInput.files = dt.files;
  });
  
})();

function formatSize(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    return (bytes / (1024 * 1024)).toFixed(2) + " MB";
}
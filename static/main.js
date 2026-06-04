document.addEventListener("DOMContentLoaded", function () {

    // =========================
    // FORM SUBMIT LOADING
    // =========================
    document.querySelectorAll("form").forEach(form => {

        form.addEventListener("submit", function (e) {

            const clickedButton = e.submitter;

            if (!clickedButton) return;

            if (form.dataset.submitted === "true") {
                e.preventDefault();
                return;
            }

            form.dataset.submitted = "true";

            // preserve button value
            if (clickedButton.name && clickedButton.value) {

                const hiddenInput = document.createElement("input");

                hiddenInput.type = "hidden";
                hiddenInput.name = clickedButton.name;
                hiddenInput.value = clickedButton.value;

                form.appendChild(hiddenInput);
            }

            clickedButton.style.pointerEvents = "none";
            clickedButton.style.opacity = "0.7";

            clickedButton.dataset.originalHtml = clickedButton.innerHTML;

            clickedButton.innerHTML = `
                <span class="btn-loader-wrap">
                    <span class="spinner"></span>
                    ${clickedButton.getAttribute("data-processing") ? "Processing..." : ""}
                </span>
            `;
        });

    });


    // =========================
    // LINK LOADING
    // =========================
    document.querySelectorAll("a[data-loading]").forEach(link => {

        link.addEventListener("click", function (e) {

            if (link.dataset.loadingActive === "true") {
                e.preventDefault();
                return;
            }

            link.dataset.loadingActive = "true";

            link.style.pointerEvents = "none";
            link.style.opacity = "0.7";

            link.dataset.originalHtml = link.innerHTML;

            link.innerHTML = `
                <span class="btn-loader-wrap">
                    <span class="spinner"></span>
                    Loading...
                </span>
            `;
        });

    });

});


/* == GLOBAL BASIC SANITIZATION FOR ALL TEXT FIELDS == */
// (function () {
//   "use strict";

//   var ALLOWED = /[A-Za-z0-9 \n.@,'\-_\/()&:;]/;

//   var SKIP_TYPES = [
//     "password", "file", "hidden", "checkbox", "radio",
//     "range", "color", "date", "datetime-local",
//     "month", "week", "time", "number", "url"
//   ];

//   function isSanitizable(el) {
//     if (!el) return false;
//     if (el.tagName === "TEXTAREA") return true;
//     if (el.tagName !== "INPUT") return false;
//     var type = (el.getAttribute("type") || "text").toLowerCase();
//     return SKIP_TYPES.indexOf(type) === -1;
//   }

//   function sanitize(el) {
//     if (el.hasAttribute("data-no-sanitize")) return;

//     var original = el.value;
//     var caret = el.selectionStart || 0;

//     var kept = "";
//     var removedBeforeCaret = 0;
//     for (var i = 0; i < original.length; i++) {
//       var ch = original[i];
//       if (ALLOWED.test(ch)) {
//         kept += ch;
//       } else if (i < caret) {
//         removedBeforeCaret++;
//       }
//     }

//     if (kept === original) return; // nothing changed

//     el.value = kept;
//     var pos = Math.max(0, Math.min(kept.length, caret - removedBeforeCaret));
//     try { el.setSelectionRange(pos, pos); } catch (e) {}
//   }

//   document.addEventListener("input", function (e) {
//     if (isSanitizable(e.target)) sanitize(e.target);
//   });
// })();
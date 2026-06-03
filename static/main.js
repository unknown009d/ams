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
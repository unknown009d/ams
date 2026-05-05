/* faces/static/faces/js/face_save.js
 *
 * Step-by-step enrollment: details → front → left → right → save.
 */
(function () {
  "use strict";

  const ANGLES = ["front", "left", "right"];
  const HINTS = {
    front: "Look straight at the camera.",
    left:  "Turn your head slightly to your LEFT.",
    right: "Turn your head slightly to your RIGHT.",
  };

  const csrf = () =>
    document.querySelector('meta[name="csrf-token"]')?.content || "";

  const $ = (sel) => document.querySelector(sel);

  const state = {
    name: "",
    code: "",
    className: "",
    captured: { front: null, left: null, right: null },  // dataURLs
    angleIdx: 0,
    facingMode: "user",
    stream: null,
  };

  // ----- Camera ---------------------------------------------------------

  async function startCamera() {
    stopCamera();
    try {
      state.stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: state.facingMode, width: { ideal: 1280 }, height: { ideal: 960 } },
        audio: false,
      });
      const video = $("#cam");
      video.srcObject = state.stream;
      await video.play().catch(() => {});
    } catch (err) {
      showStatus("error", `Camera error: ${err.message || err}`);
    }
  }

  function stopCamera() {
    if (state.stream) {
      state.stream.getTracks().forEach((t) => t.stop());
      state.stream = null;
    }
  }

  function captureFrame() {
    const video = $("#cam");
    const canvas = $("#cam-canvas");
    const w = video.videoWidth, h = video.videoHeight;
    if (!w || !h) return null;
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext("2d");

    // Mirror selfie cam so the saved image matches what the user sees.
    if (state.facingMode === "user") {
      ctx.translate(w, 0);
      ctx.scale(-1, 1);
    }
    ctx.drawImage(video, 0, 0, w, h);
    return canvas.toDataURL("image/jpeg", 0.9);
  }

  // ----- UI helpers -----------------------------------------------------

  function setStep(stepName) {
    document.querySelectorAll(".steps .step").forEach((el) => {
      el.classList.toggle("step-primary", false);
    });
    const order = ["details", "front", "left", "right", "done"];
    const idx = order.indexOf(stepName);
    document.querySelectorAll(".steps .step").forEach((el, i) => {
      if (i <= idx) el.classList.add("step-primary");
    });
  }

  function showStatus(kind, message) {
    const el = $("#cam-status");
    if (!el) return;
    el.className = `absolute top-2 left-2 right-2 alert alert-${kind} py-2 text-sm`;
    el.textContent = message;
    el.classList.remove("hidden");
    if (kind !== "error") {
      setTimeout(() => el.classList.add("hidden"), 2500);
    }
  }

  function showPanel(id) {
    ["#panel-details", "#panel-capture", "#panel-review"].forEach((p) => {
      $(p).classList.toggle("hidden", p !== id);
    });
  }

  function setThumb(angle, dataUrl) {
    const ph = $(`#thumb-${angle}`);
    if (!ph) return;
    ph.innerHTML = `<img src="${dataUrl}" class="w-full h-full object-cover rounded" alt="${angle}"/>`;
  }

  function refreshCaptureUi() {
    const angle = ANGLES[state.angleIdx];
    $("#capture-title").textContent = `${angle[0].toUpperCase()}${angle.slice(1)} view`;
    $("#capture-hint").textContent = HINTS[angle];
    const hasCurrent = !!state.captured[angle];
    $("#cam-preview").classList.toggle("hidden", !hasCurrent);
    if (hasCurrent) $("#cam-preview").src = state.captured[angle];
    $("#pose-guide").classList.toggle("hidden", hasCurrent);

    $("#btn-retake").disabled = !hasCurrent;
    $("#btn-capture").classList.toggle("hidden", hasCurrent);
    $("#btn-next").classList.toggle("hidden", !hasCurrent);

    if (state.angleIdx === ANGLES.length - 1 && hasCurrent) {
      $("#btn-next").textContent = "Review →";
    } else {
      $("#btn-next").textContent = "Next →";
    }
    setStep(angle);
  }

  // ----- Step 1: details ------------------------------------------------

  function validateDetails() {
    state.name = $("#f-name").value.trim();
    state.code = $("#f-code").value.trim();
    state.className = $("#f-class").value.trim();
    $("#btn-start-capture").disabled = !(state.name && state.code);
  }

  let lookupTimer = null;
  async function lookupCode() {
    const code = $("#f-code").value.trim();
    const out = $("#code-status");
    if (!code) { out.textContent = ""; return; }
    out.textContent = "Checking…";
    try {
      const r = await fetch(`/faces/api/students/lookup/?code=${encodeURIComponent(code)}`);
      const j = await r.json();
      if (j.exists) {
        out.innerHTML = `<span class="text-warning">Existing student "${j.student.name}" — saving will overwrite their face data.</span>`;
        if (!$("#f-name").value.trim()) $("#f-name").value = j.student.name;
      } else {
        out.innerHTML = `<span class="text-success">New ID — looks good.</span>`;
      }
      validateDetails();
    } catch {
      out.textContent = "";
    }
  }

  // ----- Step 2-4: capture loop ----------------------------------------

  function onCapture() {
    const angle = ANGLES[state.angleIdx];
    const data = captureFrame();
    if (!data) { showStatus("error", "Camera not ready yet — wait a moment."); return; }
    state.captured[angle] = data;
    setThumb(angle, data);
    refreshCaptureUi();
  }

  function onRetake() {
    const angle = ANGLES[state.angleIdx];
    state.captured[angle] = null;
    refreshCaptureUi();
  }

  function onNext() {
    if (state.angleIdx < ANGLES.length - 1) {
      state.angleIdx += 1;
      refreshCaptureUi();
    } else {
      goToReview();
    }
  }

  // ----- Step 5: review & save -----------------------------------------

  function goToReview() {
    showPanel("#panel-review");
    setStep("done");
    $("#rev-front").src = state.captured.front;
    $("#rev-left").src = state.captured.left;
    $("#rev-right").src = state.captured.right;
    stopCamera();
  }

  function onBackFromReview() {
    showPanel("#panel-capture");
    state.angleIdx = ANGLES.length - 1;
    refreshCaptureUi();
    startCamera();
  }

  async function onSave() {
    const out = $("#save-result");
    out.classList.add("hidden");
    $("#btn-save").disabled = true;
    $("#save-spinner").classList.remove("hidden");

    try {
      const r = await fetch("/faces/api/save/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrf(),
        },
        body: JSON.stringify({
          name: state.name,
          student_code: state.code,
          class_name: state.className,
          front: state.captured.front,
          left: state.captured.left,
          right: state.captured.right,
        }),
      });
      const j = await r.json();
      if (j.ok) {
        out.className = "alert alert-success";
        out.innerHTML = `Saved <strong>${j.student.name}</strong> (${j.student.student_code}). <a class="link" href="/faces/students/">View list →</a>`;
        out.classList.remove("hidden");
        $("#btn-save").classList.add("hidden");
      } else {
        const details = j.details
          ? Object.entries(j.details).map(([k, v]) => `<li><strong>${k}:</strong> ${v}</li>`).join("")
          : "";
        out.className = "alert alert-error";
        out.innerHTML = `${j.error || "Could not save."}${details ? `<ul class="mt-1 ml-4 list-disc text-xs">${details}</ul>` : ""}`;
        out.classList.remove("hidden");
      }
    } catch (err) {
      out.className = "alert alert-error";
      out.textContent = `Network error: ${err.message || err}`;
      out.classList.remove("hidden");
    } finally {
      $("#btn-save").disabled = false;
      $("#save-spinner").classList.add("hidden");
    }
  }

  // ----- Wire-up --------------------------------------------------------

  document.addEventListener("DOMContentLoaded", () => {
    $("#f-name").addEventListener("input", validateDetails);
    $("#f-class").addEventListener("input", validateDetails);
    $("#f-code").addEventListener("input", () => {
      validateDetails();
      clearTimeout(lookupTimer);
      lookupTimer = setTimeout(lookupCode, 350);
    });

    $("#btn-start-capture").addEventListener("click", () => {
      showPanel("#panel-capture");
      state.angleIdx = 0;
      refreshCaptureUi();
      startCamera();
    });

    $("#btn-flip").addEventListener("click", () => {
      state.facingMode = state.facingMode === "user" ? "environment" : "user";
      startCamera();
    });
    $("#btn-capture").addEventListener("click", onCapture);
    $("#btn-retake").addEventListener("click", onRetake);
    $("#btn-next").addEventListener("click", onNext);

    $("#btn-back-capture").addEventListener("click", onBackFromReview);
    $("#btn-save").addEventListener("click", onSave);

    window.addEventListener("beforeunload", stopCamera);
  });
})();

/* faces/static/faces/js/face_recognize.js
 *
 * Capture a single shot or 4-frame burst, send to the recognize API,
 * draw bounding boxes over the result.
 */
(function () {
  "use strict";

  const BURST_COUNT = 4;
  const BURST_INTERVAL_MS = 180;

  const csrf = () =>
    document.querySelector('meta[name="csrf-token"]')?.content || "";

  const $ = (sel) => document.querySelector(sel);

  const state = {
    facingMode: "environment",
    stream: null,
    busy: false,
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
      alert(`Camera error: ${err.message || err}`);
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
    if (state.facingMode === "user") {
      ctx.translate(w, 0);
      ctx.scale(-1, 1);
    }
    ctx.drawImage(video, 0, 0, w, h);
    return canvas.toDataURL("image/jpeg", 0.85);
  }

  function sleep(ms) { return new Promise((r) => setTimeout(r, ms)); }

  async function captureBurst() {
    const frames = [];
    const ind = $("#burst-indicator");
    const txt = $("#burst-text");
    ind.classList.remove("hidden");
    for (let i = 0; i < BURST_COUNT; i++) {
      txt.textContent = `Capturing ${i + 1}/${BURST_COUNT}…`;
      const frame = captureFrame();
      if (frame) frames.push(frame);
      if (i < BURST_COUNT - 1) await sleep(BURST_INTERVAL_MS);
    }
    ind.classList.add("hidden");
    return frames;
  }

  // ----- Result rendering -----------------------------------------------

  function showResultImage(dataUrl) {
    const overlay = $("#result-overlay");
    const img = $("#result-image");
    img.src = dataUrl;
    overlay.classList.remove("hidden");
    $("#btn-retake").classList.remove("hidden");
  }

  function clearResult() {
    $("#result-overlay").classList.add("hidden");
    $("#result-svg").innerHTML = "";
    $("#panel-results").classList.add("hidden");
    $("#btn-retake").classList.add("hidden");
    $("#results-list").innerHTML = "";
  }

  function drawBoxes(faces) {
    const img = $("#result-image");
    const svg = $("#result-svg");
    svg.innerHTML = "";

    const draw = () => {
      const iw = img.naturalWidth, ih = img.naturalHeight;
      if (!iw || !ih) return;
      svg.setAttribute("viewBox", `0 0 ${iw} ${ih}`);
      faces.forEach((f, idx) => {
        const { left, top, width, height } = f.box;
        const color = f.recognized ? "#16a34a" : "#dc2626";
        const label = f.recognized ? f.match.name : "Unknown";
        svg.insertAdjacentHTML("beforeend", `
          <g>
            <rect x="${left}" y="${top}" width="${width}" height="${height}"
              fill="none" stroke="${color}" stroke-width="3" rx="4"/>
            <rect x="${left}" y="${Math.max(0, top - 26)}" width="${Math.max(80, label.length * 9)}" height="24"
              fill="${color}" rx="4"/>
            <text x="${left + 6}" y="${Math.max(16, top - 9)}" fill="white" font-size="16" font-family="sans-serif" font-weight="600">${escapeHtml(label)}</text>
            <text x="${left + width - 4}" y="${top + height - 6}" fill="${color}" font-size="14" font-weight="700" text-anchor="end" stroke="white" stroke-width="3" paint-order="stroke">#${idx + 1}</text>
          </g>
        `);
      });
    };

    if (img.complete) draw();
    else img.addEventListener("load", draw, { once: true });
  }

  function renderResults(payload) {
    const list = $("#results-list");
    list.innerHTML = "";
    $("#badge-detected").textContent = `${payload.faces_detected} detected`;
    $("#badge-recognized").textContent = `${payload.faces_recognized} recognized`;
    $("#panel-results").classList.remove("hidden");

    if (!payload.faces || payload.faces.length === 0) {
      $("#results-empty").classList.remove("hidden");
      return;
    }
    $("#results-empty").classList.add("hidden");

    payload.faces.forEach((f, idx) => {
      const li = document.createElement("li");
      li.className = "py-3 flex items-center gap-3";
      const num = `<div class="badge badge-neutral badge-lg shrink-0">#${idx + 1}</div>`;
      if (f.recognized) {
        const m = f.match;
        const conf = Math.round(m.confidence * 100);
        li.innerHTML = `
          ${num}
          <div class="flex-1 min-w-0">
            <div class="font-medium truncate">${escapeHtml(m.name)}</div>
            <div class="text-xs text-base-content/60">${escapeHtml(m.student_code)}</div>
          </div>
          <div class="flex flex-col items-end gap-1">
            <span class="badge badge-success badge-sm">Match</span>
            <progress class="progress progress-success w-16" value="${conf}" max="100"></progress>
            <span class="text-[10px] text-base-content/60">${conf}%</span>
          </div>`;
      } else {
        li.innerHTML = `
          ${num}
          <div class="flex-1 min-w-0">
            <div class="font-medium text-base-content/60">Unknown face</div>
            <div class="text-xs text-base-content/50">No match in the gallery</div>
          </div>
          <span class="badge badge-error badge-sm shrink-0">Unknown</span>`;
      }
      list.appendChild(li);
    });
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  // ----- Capture handler -----------------------------------------------

  async function onCapture() {
    if (state.busy) return;
    state.busy = true;
    $("#btn-capture").disabled = true;
    clearResult();

    try {
      const useBurst = $("#opt-burst").checked;
      const frames = useBurst ? await captureBurst() : [captureFrame()].filter(Boolean);
      if (frames.length === 0) {
        alert("Camera not ready — try again.");
        return;
      }

      // Show the sharpest frame straight away as the result canvas.
      showResultImage(frames[0]);

      const r = await fetch("/faces/api/recognize/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrf(),
        },
        body: JSON.stringify(frames.length > 1 ? { images: frames } : { image: frames[0] }),
      });
      const j = await r.json();
      if (!j.ok) {
        alert(j.error || "Recognition failed.");
        return;
      }
      renderResults(j);
      drawBoxes(j.faces || []);
    } catch (err) {
      alert(`Network error: ${err.message || err}`);
    } finally {
      state.busy = false;
      $("#btn-capture").disabled = false;
    }
  }

  function onRetake() {
    clearResult();
  }

  // ----- Wire-up --------------------------------------------------------

  document.addEventListener("DOMContentLoaded", () => {
    $("#btn-flip").addEventListener("click", () => {
      state.facingMode = state.facingMode === "environment" ? "user" : "environment";
      startCamera();
    });
    $("#btn-capture").addEventListener("click", onCapture);
    $("#btn-retake").addEventListener("click", onRetake);
    window.addEventListener("beforeunload", stopCamera);
    startCamera();
  });
})();

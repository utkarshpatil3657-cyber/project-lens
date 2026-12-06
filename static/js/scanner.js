/* Barcode scanner: camera -> nutrition detail -> confirm.
 * The scan directs the user to a nutrition card before anything is logged.
 * Manual entry is always available, and external data is labelled as such.
 *
 * Cross-browser: uses native window.BarcodeDetector when available, otherwise
 * loads the Sec-ant/barcode-detector ponyfill (ZXing-C++ WebAssembly) from a
 * CDN so Safari, Firefox and older Chromium also get live scanning.
 */
(async function () {
  "use strict";

  const dialog = document.getElementById("scanner-dialog");
  if (!dialog) return;

  const openers = document.querySelectorAll("[data-scan-open]");
  const closeButton = dialog.querySelector("[data-scan-close]");
  const stage = dialog.querySelector("[data-scan-stage]");
  const video = dialog.querySelector("[data-scan-video]");
  const hint = dialog.querySelector("[data-scan-hint]");
  const status = dialog.querySelector("[data-scan-status]");
  const manualForm = dialog.querySelector("[data-scan-manual]");
  const manualInput = dialog.querySelector("#scan-manual");
  const torchButton = dialog.querySelector("[data-scan-torch]");
  const lookupUrl = dialog.dataset.scanUrl;
  const searchUrl = dialog.dataset.scanSearchUrl;
  const mealType = dialog.dataset.scanMeal || "breakfast";
  const scanDate = dialog.dataset.scanDate || "";

  const result = dialog.querySelector("[data-scan-result]");
  const resultSource = dialog.querySelector("[data-scan-result-source]");
  const resultName = dialog.querySelector("[data-scan-result-name]");
  const resultMeta = dialog.querySelector("[data-scan-result-meta]");
  const resultServing = dialog.querySelector("[data-scan-serving]");
  const valueKcal = dialog.querySelector("[data-scan-kcal]");
  const valueProtein = dialog.querySelector("[data-scan-protein]");
  const valueCarbs = dialog.querySelector("[data-scan-carbs]");
  const valueFat = dialog.querySelector("[data-scan-fat]");
  const valueFibre = dialog.querySelector("[data-scan-fibre]");
  const logLink = dialog.querySelector("[data-scan-log]");
  const againButton = dialog.querySelector("[data-scan-again]");

  let stream = null;
  let detector = null;
  let pollTimer = null;
  let busy = false;
  let torchOn = false;
  let ponyfillLoading = false;

  function setStatus(message, tone) {
    status.textContent = message;
    status.dataset.tone = tone || "";
  }

  function stopCamera() {
    window.clearTimeout(pollTimer);
    pollTimer = null;
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      stream = null;
    }
    if (video) video.srcObject = null;
  }

  function reset() {
    busy = false;
    torchOn = false;
    if (torchButton) {
      torchButton.hidden = true;
      torchButton.setAttribute("aria-pressed", "false");
    }
    setStatus("");
  }

  function resetResult() {
    if (result) result.hidden = true;
    if (stage) stage.hidden = false;
    if (manualForm) manualForm.hidden = false;
    if (resultName) resultName.textContent = "";
    if (resultMeta) resultMeta.textContent = "";
    if (resultServing) resultServing.textContent = "";
    if (resultSource) resultSource.textContent = "";
  }

  function showResult(product, source) {
    stopCamera();
    if (stage) stage.hidden = true;
    if (manualForm) manualForm.hidden = true;
    if (!result) return;

    const isLibrary = source === "library";
    result.hidden = false;

    if (resultName) {
      resultName.textContent = product.name || "Scanned product";
    }
    if (resultSource) {
      resultSource.textContent = isLibrary
        ? product.source
        : "Open Food Facts, community data";
    }

    const metaParts = isLibrary
      ? [product.category, product.diet, product.serving_label]
      : [product.brand, "Estimated value"];
    if (resultMeta) {
      resultMeta.textContent = metaParts.filter(Boolean).join(" · ");
    }

    if (valueKcal) valueKcal.textContent = product.calories ?? "0";
    if (valueProtein) valueProtein.textContent = product.protein_g ?? "0";
    if (valueCarbs) valueCarbs.textContent = product.carbs_g ?? "0";
    if (valueFat) valueFat.textContent = product.fat_g ?? "0";
    if (valueFibre) valueFibre.textContent = product.fibre_g ?? "0";

    if (resultServing) {
      if (isLibrary && product.serving_label) {
        const gramsValue = Number(product.serving_size_g);
        const grams = gramsValue ? `, about ${gramsValue} g` : "";
        resultServing.textContent = `One serving: ${product.serving_label}${grams}. Values shown per 100 g.`;
      } else {
        resultServing.textContent =
          "Values are per 100 g and come from a community database. Check the pack before relying on them.";
      }
    }

    if (logLink) {
      if (isLibrary && product.log_url) {
        logLink.href = product.log_url;
        logLink.textContent = "Log this food";
      } else {
        const params = new URLSearchParams({ q: product.name || "", meal: mealType });
        logLink.href = `${searchUrl}?${params.toString()}`;
        logLink.textContent = "Search by name";
      }
      logLink.hidden = false;
    }

    setStatus("");
    if (typeof result.focus === "function") result.focus();
  }

  function openDialog() {
    reset();
    resetResult();
    if (typeof dialog.showModal === "function") {
      dialog.showModal();
    } else {
      dialog.setAttribute("open", "");
    }
    startCamera();
  }

  function closeDialog() {
    stopCamera();
    if (typeof dialog.close === "function") {
      dialog.close();
    } else {
      dialog.removeAttribute("open");
    }
  }

  function looksLikeBarcode(value) {
    return /^\d{8,14}$/.test(value);
  }

  async function lookup(code) {
    if (busy) return;
    busy = true;
    setStatus("Checking the library…");
    try {
      const params = new URLSearchParams({ barcode: code, meal: mealType });
      if (scanDate) params.set("date", scanDate);
      const response = await fetch(`${lookupUrl}?${params.toString()}`, {
        headers: { Accept: "application/json" },
      });
      const data = await response.json();
      if (data.error) {
        setStatus(data.error, "error");
        busy = false;
        return;
      }
      if (data.found && data.food) {
        showResult(data.food, "library");
        return;
      }
      if (data.external) {
        showResult(data.external, "external");
        return;
      }
      setStatus("No match for that barcode. Type the number or search by name.", "error");
    } catch (error) {
      setStatus("Could not check that barcode. Check your connection and try again.", "error");
    } finally {
      busy = false;
    }
  }

  async function getDetector() {
    if (detector) return detector;

    if (typeof window.BarcodeDetector !== "undefined") {
      try {
        detector = new window.BarcodeDetector({
          formats: ["ean_13", "ean_8", "upc_a", "upc_e", "code_128"],
        });
        return detector;
      } catch (error) {
        detector = null;
      }
    }

    if (!ponyfillLoading) {
      ponyfillLoading = true;
      try {
        const mod = await import("https://fastly.jsdelivr.net/npm/barcode-detector@3/dist/es/ponyfill.min.js");
        const BarcodeDetectorCls = mod.default || mod.BarcodeDetector;
        if (BarcodeDetectorCls) {
          detector = new BarcodeDetectorCls({
            formats: ["ean_13", "ean_8", "upc_a", "upc_e", "code_128"],
          });
        }
      } catch (error) {
        detector = null;
      } finally {
        ponyfillLoading = false;
      }
    }
    return detector;
  }

  async function startCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !video) {
      if (hint) hint.textContent = "Live scanning is not available here. Type the barcode below.";
      setStatus("Camera not available. Use manual entry.", "warn");
      stopCamera();
      return;
    }

    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });
      video.srcObject = stream;
      await video.play();
    } catch (error) {
      if (hint) hint.textContent = "Camera is off. Type the barcode number below.";
      setStatus("Camera permission was not granted. Use manual entry.", "warn");
      return;
    }

    const track = stream.getVideoTracks()[0];
    const capabilities = track && track.getCapabilities ? track.getCapabilities() : {};
    if (torchButton && capabilities && capabilities.torch) {
      torchButton.hidden = false;
    }

    try {
      detector = await getDetector();
      if (detector) {
        if (hint) hint.textContent = "Centre the barcode inside the frame.";
        poll();
        return;
      } catch (error) {
        detector = null;
      }
    } catch (error) {
      detector = null;
    }

    if (hint) hint.textContent = "This browser cannot scan live. Type the barcode below.";
    setStatus("Live scanning is not supported here. Use manual entry.", "warn");
  }

  async function poll() {
    if (!detector || !video || !dialog.open) return;
    try {
      const codes = await detector.detect(video);
      if (codes && codes.length) {
        const value = (codes[0].rawValue || "").replace(/\D/g, "");
        if (looksLikeBarcode(value)) {
          if (navigator.vibrate) navigator.vibrate(80);
          setStatus(`Barcode ${value} found. Checking…`, "ok");
          await lookup(value);
          // On a result the camera is stopped; otherwise keep looking.
          if (dialog.open && result && result.hidden) {
            pollTimer = window.setTimeout(poll, 1200);
          }
          return;
        }
      }
    } catch (error) {
      /* Detection is best-effort; keep polling. */
    }
    pollTimer = window.setTimeout(poll, 320);
  }

  openers.forEach((button) => button.addEventListener("click", openDialog));
  if (closeButton) closeButton.addEventListener("click", closeDialog);
  dialog.addEventListener("close", stopCamera);

  if (againButton) {
    againButton.addEventListener("click", () => {
      reset();
      resetResult();
      startCamera();
    });
  }

  if (manualForm) {
    manualForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const value = (manualInput.value || "").replace(/\D/g, "");
      if (!looksLikeBarcode(value)) {
        setStatus("Enter an 8 to 14 digit barcode.", "error");
        manualInput.focus();
        return;
      }
      lookup(value);
    });
  }

  if (torchButton) {
    torchButton.addEventListener("click", async () => {
      if (!stream) return;
      const track = stream.getVideoTracks()[0];
      if (!track || !track.applyConstraints) return;
      torchOn = !torchOn;
      try {
        await track.applyConstraints({ advanced: [{ torch: torchOn }] });
        torchButton.setAttribute("aria-pressed", String(torchOn));
      } catch (error) {
        torchButton.hidden = true;
      }
    });
  }
})();

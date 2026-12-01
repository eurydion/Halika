(function () {
  const PIN_KEY = "halika_pin";
  const pinSection = document.getElementById("pin-section");
  const scannerSection = document.getElementById("scanner-section");
  const pinForm = document.getElementById("pin-form");
  const pinInput = document.getElementById("pin");
  const pinError = document.getElementById("pin-error");
  const manualForm = document.getElementById("manual-form");
  const manualInput = document.getElementById("manual-input");
  const deviceLabelInput = document.getElementById("device-label");
  const resultCard = document.getElementById("result");
  const cameraToggle = document.getElementById("camera-toggle");
  const page = document.querySelector("main.page");
  const checkinEndpoint = page?.dataset?.checkinEndpoint || "/api/checkin";

  let html5Qr = null;
  let cameraRunning = false;
  let lastCode = "";
  let lastCodeAt = 0;

  function getPin() {
    return sessionStorage.getItem(PIN_KEY) || "";
  }

  function showPinError(message) {
    pinError.textContent = `— ${message}`;
    pinError.hidden = false;
  }

  function clearPinError() {
    pinError.hidden = true;
    pinError.textContent = "";
  }

  function showScanner() {
    pinSection.classList.add("hidden");
    scannerSection.classList.remove("hidden");
    if (manualInput) {
      manualInput.focus();
    }
  }

  function setResult(status, message, details) {
    const title =
      status === "ok"
        ? "CHECKED IN"
        : status === "already"
          ? "ALREADY CHECKED IN"
          : "INVALID TICKET";

    resultCard.classList.remove("status-ok", "status-other");
    resultCard.classList.add(status === "ok" ? "status-ok" : "status-other");
    resultCard.innerHTML = `
      <div class="result-title">${title}</div>
      <p>${message || ""}</p>
      ${details ? `<p>${details}</p>` : ""}
    `;
  }

  async function submitPayload(payload) {
    const code = String(payload || "").trim();
    if (!code) return;

    const now = Date.now();
    if (code === lastCode && now - lastCodeAt < 2000) {
      return;
    }
    lastCode = code;
    lastCodeAt = now;

    const pin = getPin();
    const device = (deviceLabelInput.value || "").trim();

    try {
      const response = await fetch(checkinEndpoint, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Halika-Pin": pin,
        },
        body: JSON.stringify({ payload: code, device }),
      });

      const result = await response.json().catch(() => ({}));

      if (response.status === 401) {
        sessionStorage.removeItem(PIN_KEY);
        showPinError("Invalid PIN.");
        scannerSection.classList.add("hidden");
        pinSection.classList.remove("hidden");
        pinInput.focus();
        return;
      }

      if (result.status === "ok") {
        setResult(
          "ok",
          `${result.name || "Attendee"}${result.organization ? ` — ${result.organization}` : ""}`,
          result.checked_in_at || ""
        );
      } else if (result.status === "already") {
        setResult(
          "already",
          `${result.name || "Attendee"}${result.organization ? ` — ${result.organization}` : ""}`,
          result.checked_in_at || ""
        );
      } else {
        setResult("invalid", "This QR code is not valid for this event.", "");
      }
    } catch (error) {
      setResult("invalid", "Check-in request failed. Try again.", "");
    }

    setTimeout(() => {
      if (manualInput) manualInput.focus();
    }, 2000);
  }

  async function startCamera() {
    if (!window.Html5Qrcode) {
      setResult("invalid", "Camera library failed to load.", "");
      return;
    }

    if (!html5Qr) {
      html5Qr = new Html5Qrcode("reader");
    }

    await html5Qr.start(
      { facingMode: "environment" },
      { fps: 10, qrbox: { width: 250, height: 250 } },
      async (decodedText) => {
        await submitPayload(decodedText);
      }
    );

    cameraRunning = true;
    cameraToggle.textContent = "Stop camera";
  }

  async function stopCamera() {
    if (html5Qr && cameraRunning) {
      await html5Qr.stop();
      cameraRunning = false;
      cameraToggle.textContent = "Start camera";
    }
  }

  pinForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearPinError();
    const pin = (pinInput.value || "").trim();
    if (!pin) {
      showPinError("PIN is required.");
      return;
    }

    sessionStorage.setItem(PIN_KEY, pin);
    showScanner();
  });

  manualForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = (manualInput.value || "").trim();
    manualInput.value = "";
    await submitPayload(payload);
  });

  cameraToggle.addEventListener("click", async () => {
    try {
      if (cameraRunning) {
        await stopCamera();
      } else {
        await startCamera();
      }
    } catch (error) {
      setResult("invalid", "Camera error. Check permissions and HTTPS.", "");
      cameraRunning = false;
      cameraToggle.textContent = "Start camera";
    }
  });

  if (getPin()) {
    showScanner();
  }
})();

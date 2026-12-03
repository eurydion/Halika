(function () {
  const { esc, icon, setBusy } = window.Halika;
  const main = document.querySelector("main[data-slug]");
  const slug = main.dataset.slug;
  const endpoint = main.dataset.endpoint;
  const isHost = main.dataset.isHost === "1";
  const PIN_KEY = `halika_pin:${slug}`;
  const STATION_KEY = "halika_station";

  const pinScreen = document.getElementById("pin-screen");
  const scannerScreen = document.getElementById("scanner-screen");
  const pinForm = document.getElementById("pin-form");
  const pinInput = document.getElementById("pin");
  const pinError = document.getElementById("err-pin");
  const stationInput = document.getElementById("station");
  const countIn = document.getElementById("count-in");
  const countTotal = document.getElementById("count-total");
  const resultEl = document.getElementById("result");
  const startBtn = document.getElementById("camera-start");
  const stopBtn = document.getElementById("camera-stop");
  const idle = document.getElementById("idle");
  const idleText = document.getElementById("idle-text");
  const frame = document.getElementById("frame");
  const findInput = document.getElementById("find");
  const findResults = document.getElementById("find-results");

  let pin = sessionStorage.getItem(PIN_KEY) || "";
  let counts = { in: 0, total: 0 };
  let scanner = null;
  let cameraOn = false;
  let busy = false;
  let lastCode = "";
  let lastAt = 0;
  let dismissTimer = null;

  stationInput.value = localStorage.getItem(STATION_KEY) || "";

  function headers() {
    const h = { "Content-Type": "application/json" };
    if (pin) h["X-Halika-Pin"] = pin;
    return h;
  }

  function setCounts(data) {
    if (typeof data.total === "number") counts.total = data.total;
    if (typeof data.checked_in === "number") counts.in = data.checked_in;
    countIn.textContent = counts.in;
    countTotal.textContent = counts.total;
  }

  function showPinScreen(message) {
    stopCamera();
    scannerScreen.hidden = true;
    pinScreen.hidden = false;
    if (message) {
      pinError.textContent = message;
      pinError.hidden = false;
      pinInput.setAttribute("aria-invalid", "true");
    }
    pinInput.focus();
  }

  function showScanner() {
    pinScreen.hidden = true;
    scannerScreen.hidden = false;
    if (window.matchMedia("(pointer: coarse)").matches) startCamera();
    else findInput.focus();
  }

  async function verify() {
    try {
      const response = await fetch(`${endpoint}/verify`, { method: "POST", headers: headers() });
      const data = await response.json().catch(() => ({}));
      if (response.ok) {
        setCounts(data);
        return { ok: true };
      }
      return { ok: false, message: data.message || "That PIN didn't work." };
    } catch (error) {
      return { ok: false, message: "No connection. Check the internet and try again." };
    }
  }

  // ---------- Result overlay ----------
  function hideResult() {
    window.clearTimeout(dismissTimer);
    resultEl.hidden = true;
    busy = false;
    if (scanner && cameraOn) {
      try { scanner.resume(); } catch (error) { /* already running */ }
    }
    if (!window.matchMedia("(pointer: coarse)").matches) findInput.focus();
  }

  function showResult(data) {
    const status = data.status === "ok" || data.status === "already" ? data.status : "invalid";
    const copy = {
      ok: { title: "Checked in", icon: "check", sub: data.organization || "" },
      already: {
        title: "Already checked in",
        icon: "alert",
        sub: `Arrived ${data.checked_in_label || "earlier"}${data.checked_in_by ? ` · ${data.checked_in_by}` : ""}`,
      },
      invalid: {
        title: "Not a valid ticket",
        icon: "x",
        sub: data.message || "This QR isn't for this event. Ask for another ticket or search by name.",
      },
    }[status];
    const duration = status === "ok" ? 2200 : 4000;

    resultEl.dataset.status = status;
    resultEl.style.setProperty("--dur", `${duration}ms`);
    resultEl.innerHTML = `
      <span class="result-icon">${icon(copy.icon)}</span>
      <span class="result-status">${copy.title}</span>
      ${data.name ? `<span class="result-name">${esc(data.name)}</span>` : ""}
      <span class="result-sub">${esc(copy.sub)}</span>
      <span class="result-hint">Tap anywhere to continue</span>
      <span class="result-bar"></span>`;
    resultEl.hidden = false;

    if (navigator.vibrate) navigator.vibrate(status === "ok" ? 80 : [60, 60, 60]);
    dismissTimer = window.setTimeout(hideResult, duration);
  }

  resultEl.addEventListener("click", hideResult);
  document.addEventListener("keydown", (e) => {
    if (!resultEl.hidden && (e.key === "Escape" || e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      hideResult();
    }
  });

  // ---------- Check-in ----------
  async function checkIn(body) {
    busy = true;
    if (scanner && cameraOn) {
      try { scanner.pause(true); } catch (error) { /* not scanning */ }
    }
    let data = {};
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: headers(),
        body: JSON.stringify(Object.assign({ device: stationInput.value.trim() }, body)),
      });
      data = await response.json().catch(() => ({}));
      if (response.status === 401) {
        busy = false;
        sessionStorage.removeItem(PIN_KEY);
        pin = "";
        showPinScreen("The PIN changed or expired. Enter it again.");
        return;
      }
      if (!response.ok) data = { status: "invalid", message: data.message || "Something went wrong. Try again." };
    } catch (error) {
      data = { status: "invalid", message: "No connection. Check the internet and scan again." };
    }
    if (data.status === "ok") setCounts({ checked_in: counts.in + 1 });
    showResult(data);
    if (findInput.value) runSearch();
  }

  function onScan(text) {
    const code = String(text || "").trim();
    if (!code || busy) return;
    const now = Date.now();
    if (code === lastCode && now - lastAt < 3000) return;
    lastCode = code;
    lastAt = now;
    checkIn({ payload: code });
  }

  // ---------- Camera ----------
  async function startCamera() {
    if (cameraOn) return;
    if (!window.Html5Qrcode) {
      idleText.textContent = "The camera scanner couldn't load. Check the connection, or search guests by name below.";
      return;
    }
    setBusy(startBtn, true, "Starting…");
    try {
      scanner = scanner || new Html5Qrcode("reader", { verbose: false });
      await scanner.start(
        { facingMode: "environment" },
        { fps: 12, qrbox: (w, h) => ({ width: Math.floor(Math.min(w, h) * 0.64), height: Math.floor(Math.min(w, h) * 0.64) }), aspectRatio: 1 },
        onScan,
        () => {}
      );
      cameraOn = true;
      idle.hidden = true;
      frame.classList.remove("hidden");
      stopBtn.classList.remove("hidden");
    } catch (error) {
      idleText.textContent = window.isSecureContext
        ? "Camera access was blocked. Allow camera permission in your browser settings, then try again."
        : "The camera only works on a secure (https) link. Use the https address, or search guests by name below.";
    } finally {
      setBusy(startBtn, false);
    }
  }

  async function stopCamera() {
    if (!scanner || !cameraOn) return;
    try { await scanner.stop(); } catch (error) { /* ignore */ }
    cameraOn = false;
    idle.hidden = false;
    idleText.textContent = "Camera paused.";
    frame.classList.add("hidden");
    stopBtn.classList.add("hidden");
  }

  startBtn.addEventListener("click", startCamera);
  stopBtn.addEventListener("click", stopCamera);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopCamera();
  });

  // ---------- Search / USB scanner ----------
  let searchTimer = null;

  async function runSearch() {
    const q = findInput.value.trim();
    if (q.toUpperCase().startsWith("HALIKA:") || q.length < 2) {
      findResults.innerHTML = "";
      return;
    }
    try {
      const response = await fetch(`${endpoint}/guests?q=${encodeURIComponent(q)}`, { headers: headers() });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) return;
      setCounts(data);
      const guests = data.guests || [];
      findResults.innerHTML = guests.length
        ? guests
            .map(
              (g) => `
            <div class="door-guest">
              <span class="who">${Halika.avatar(g.full_name)}<span><strong>${esc(g.full_name)}</strong><span>${esc(g.organization)}</span></span></span>
              ${
                g.checked_in_at
                  ? `<span class="pill pill-ok">${icon("check")}${esc(g.checked_in_label)}</span>`
                  : `<button class="btn btn-primary btn-sm" type="button" data-id="${g.id}">Check in</button>`
              }
            </div>`
            )
            .join("")
        : `<p class="muted small">No guest matches “${esc(q)}”.</p>`;
    } catch (error) {
      findResults.innerHTML = `<p class="muted small">No connection.</p>`;
    }
  }

  findInput.addEventListener("input", () => {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(runSearch, 220);
  });

  document.getElementById("find-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const value = findInput.value.trim();
    if (value.toUpperCase().startsWith("HALIKA:")) {
      findInput.value = "";
      findResults.innerHTML = "";
      checkIn({ payload: value });
    } else {
      runSearch();
    }
  });

  findResults.addEventListener("click", (e) => {
    const button = e.target.closest("button[data-id]");
    if (button) checkIn({ attendee_id: button.dataset.id });
  });

  // ---------- PIN ----------
  pinForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    pinError.hidden = true;
    pinInput.removeAttribute("aria-invalid");
    const value = pinInput.value.trim();
    if (!value) {
      showPinScreen("Enter the PIN.");
      return;
    }
    localStorage.setItem(STATION_KEY, stationInput.value.trim());
    pin = value;
    const button = document.getElementById("pin-submit");
    setBusy(button, true, "Checking…");
    const result = await verify();
    setBusy(button, false);
    if (!result.ok) {
      pin = "";
      showPinScreen(result.message);
      return;
    }
    sessionStorage.setItem(PIN_KEY, value);
    showScanner();
  });

  document.getElementById("lock").addEventListener("click", () => {
    sessionStorage.removeItem(PIN_KEY);
    pin = "";
    pinInput.value = "";
    if (isHost) {
      window.location.assign(`/manage/${slug}`);
      return;
    }
    showPinScreen();
  });

  if (isHost) document.getElementById("lock").textContent = "Back to event dashboard";

  (async function boot() {
    if (isHost || pin) {
      const result = await verify();
      if (result.ok) {
        showScanner();
        return;
      }
      sessionStorage.removeItem(PIN_KEY);
      pin = "";
    }
    showPinScreen();
  })();
})();

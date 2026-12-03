(function () {
  const { api, setBusy, fieldErrors } = window.Halika;
  const page = document.querySelector("main.event-page");
  if (!page) return;

  Halika.hydrateNav();

  const state = page.dataset.regState || "open";
  const form = document.getElementById("reg-form");
  const alertEl = document.getElementById("reg-alert");
  const submitBtn = document.getElementById("reg-submit");

  if (page.dataset.canManage === "1") {
    document.getElementById("host-banner").classList.remove("hidden");
  }

  if (state === "open") {
    form.classList.remove("hidden");
  } else {
    document.querySelector(`.reg-closed[data-state="${state}"]`)?.classList.remove("hidden");
  }

  const about = document.getElementById("about");
  if (!about.querySelector("p").textContent.trim()) about.remove();

  const locText = document.getElementById("loc-text");
  if (page.dataset.locationType === "online") {
    document.querySelector("#loc-icon use").setAttribute("href", "/static/img/icons.svg#i-globe");
    const url = locText.textContent.trim();
    if (/^https?:\/\//i.test(url)) {
      locText.innerHTML = "";
      const a = document.createElement("a");
      a.href = url;
      a.rel = "noopener";
      a.target = "_blank";
      a.textContent = url.replace(/^https?:\/\//i, "");
      locText.appendChild(a);
    }
  }

  const phoneRe = /^[0-9+\-\s()]{7,20}$/;

  function validate(data) {
    const errors = {};
    if (data.full_name.length < 2) errors.full_name = "Enter your full name.";
    if (!/^\S+@\S+\.\S+$/.test(data.email)) errors.email = "Enter a valid email, like name@example.com.";
    if (!data.organization) errors.organization = "Enter your organization. Write “None” if it doesn't apply.";
    if (!phoneRe.test(data.contact_number)) errors.contact_number = "Enter a phone number (7 to 20 digits; spaces, +, - and () are fine).";
    return errors;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    alertEl.hidden = true;

    const data = {
      full_name: form.full_name.value.trim(),
      email: form.email.value.trim().toLowerCase(),
      organization: form.organization.value.trim(),
      contact_number: form.contact_number.value.trim(),
    };

    const errors = validate(data);
    if (fieldErrors(form, errors)) return;

    setBusy(submitBtn, true, "Getting your ticket…");
    const { ok, status, data: body } = await api(page.dataset.registerEndpoint, { method: "POST", json: data });

    if (ok && body.ticket_url) {
      window.location.assign(body.ticket_url);
      return;
    }

    setBusy(submitBtn, false);
    if (status === 422 && body.errors) {
      fieldErrors(form, body.errors);
      return;
    }
    if (status === 409 && body.field === "email") {
      fieldErrors(form, { email: "You're already registered with this email. Check your inbox for your ticket." });
      return;
    }
    alertEl.textContent = body.message || "Something went wrong. Please try again.";
    alertEl.hidden = false;
  });

  form.querySelectorAll("input").forEach((input) => {
    input.addEventListener("input", () => {
      if (input.getAttribute("aria-invalid")) {
        input.removeAttribute("aria-invalid");
        const slot = form.querySelector(`.error[data-for="${input.name}"]`);
        if (slot) slot.hidden = true;
      }
    });
  });
})();

(function () {
  const form = document.getElementById("register-form");
  if (!form) return;

  const page = document.querySelector("main.page");
  const registerEndpoint = page?.dataset?.registerEndpoint || "/api/register";
  const successUrl = page?.dataset?.successUrl || "/success";

  const submitBtn = document.getElementById("submit-btn");
  const fields = ["full_name", "email", "organization", "contact_number"];
  const phoneRe = /^[0-9+\-\s()]{7,20}$/;

  function setError(field, message) {
    const input = document.getElementById(field);
    const errorEl = document.getElementById(`error-${field}`);
    if (!input || !errorEl) return;
    input.setAttribute("aria-invalid", "true");
    errorEl.textContent = `— ${message}`;
    errorEl.hidden = false;
  }

  function clearError(field) {
    const input = document.getElementById(field);
    const errorEl = document.getElementById(`error-${field}`);
    if (!input || !errorEl) return;
    input.removeAttribute("aria-invalid");
    errorEl.textContent = "";
    errorEl.hidden = true;
  }

  function clearErrors() {
    fields.forEach(clearError);
  }

  function collect() {
    return {
      full_name: document.getElementById("full_name").value.trim(),
      email: document.getElementById("email").value.trim().toLowerCase(),
      organization: document.getElementById("organization").value.trim(),
      contact_number: document.getElementById("contact_number").value.trim(),
    };
  }

  function validateClient(data) {
    const errors = {};

    if (data.full_name.length < 2 || data.full_name.length > 100) {
      errors.full_name = "Full Name must be 2 to 100 characters.";
    }

    if (!data.email || !/^\S+@\S+\.\S+$/.test(data.email)) {
      errors.email = "Enter a valid email address.";
    }

    if (!data.organization || data.organization.length > 120) {
      errors.organization = "Organization is required (max 120 characters).";
    }

    if (!phoneRe.test(data.contact_number)) {
      errors.contact_number =
        "Contact Number must be 7 to 20 characters using digits, spaces, +, -, or parentheses.";
    }

    return errors;
  }

  function setSubmitting(submitting) {
    if (!submitBtn) return;
    submitBtn.disabled = submitting;
    submitBtn.textContent = submitting ? "Registering…" : "Register";
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors();

    const data = collect();
    const clientErrors = validateClient(data);
    if (Object.keys(clientErrors).length > 0) {
      Object.entries(clientErrors).forEach(([field, message]) => setError(field, message));
      return;
    }

    setSubmitting(true);
    try {
      const response = await fetch(registerEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });

      const result = await response.json().catch(() => ({}));

      if (response.ok) {
        window.location.assign(successUrl);
        return;
      }

      if (response.status === 409 && result.field === "email") {
        setError("email", result.message || "This email is already registered.");
        return;
      }

      if (response.status === 422 && result.errors) {
        Object.entries(result.errors).forEach(([field, message]) => {
          setError(field, String(message));
        });
        return;
      }

      setError("email", result.message || "Registration failed. Please try again.");
    } catch (error) {
      setError("email", "Registration failed. Please try again.");
    } finally {
      setSubmitting(false);
    }
  });
})();

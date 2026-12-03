(function () {
  const { api, setBusy, fieldErrors } = window.Halika;
  const page = document.querySelector("main.auth");
  const form = document.getElementById("auth-form");
  if (!page || !form) return;

  const title = document.getElementById("auth-title");
  const sub = document.getElementById("auth-sub");
  const submitBtn = document.getElementById("auth-submit");
  const toggleBtn = document.getElementById("auth-toggle");
  const toggleText = document.getElementById("toggle-text");
  const hint = document.getElementById("password-hint");
  const alertEl = document.getElementById("auth-alert");
  const password = document.getElementById("password");
  const nextUrl = page.dataset.nextUrl || "/events";

  let mode = page.dataset.mode === "signup" ? "signup" : "signin";

  function render() {
    const signup = mode === "signup";
    title.textContent = signup ? "Create your account" : "Welcome back";
    sub.textContent = signup
      ? "Host events, share one link, and check guests in. Guests never need an account."
      : "Sign in to manage your events.";
    submitBtn.textContent = signup ? "Create account" : "Sign in";
    toggleText.textContent = signup ? "Already have an account?" : "New to Halika?";
    toggleBtn.textContent = signup ? "Sign in" : "Create an account";
    password.autocomplete = signup ? "new-password" : "current-password";
    hint.hidden = !signup;
    alertEl.hidden = true;
    fieldErrors(form, {});
  }

  toggleBtn.addEventListener("click", () => {
    mode = mode === "signin" ? "signup" : "signin";
    render();
    document.getElementById("email").focus();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    alertEl.hidden = true;

    const email = form.email.value.trim().toLowerCase();
    const pass = form.password.value;
    const errors = {};
    if (!/^\S+@\S+\.\S+$/.test(email)) errors.email = "Enter a valid email address.";
    if (!pass) errors.password = "Enter your password.";
    else if (mode === "signup" && pass.length < 8) errors.password = "Use at least 8 characters.";
    if (fieldErrors(form, errors)) return;

    setBusy(submitBtn, true, mode === "signup" ? "Creating account…" : "Signing in…");
    const endpoint = mode === "signup" ? "/api/auth/signup" : "/api/auth/login";
    const { ok, data } = await api(endpoint, {
      method: "POST",
      json: { email, password: pass, next: nextUrl },
      redirectOn401: false,
    });

    if (ok) {
      window.location.assign(data.next || nextUrl);
      return;
    }

    setBusy(submitBtn, false);
    if (data.errors) {
      fieldErrors(form, data.errors);
      return;
    }
    alertEl.textContent = data.message || "Something went wrong. Please try again.";
    alertEl.hidden = false;
  });

  render();
})();

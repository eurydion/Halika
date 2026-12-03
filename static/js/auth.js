(function () {
  const card = document.querySelector("section.card");
  const form = document.getElementById("auth-form");
  const title = document.getElementById("auth-title");
  const submitBtn = document.getElementById("auth-submit");
  const toggleBtn = document.getElementById("auth-toggle");
  const passwordHint = document.getElementById("password-hint");
  const errorEl = document.getElementById("auth-error");
  const toastWrap = document.getElementById("toast-wrap");

  if (!form || !card) return;

  let mode = "signin";
  const nextUrl = card.dataset.nextUrl || "/events/new";

  function showToast(message, type) {
    if (!toastWrap) return;
    const item = document.createElement("div");
    item.className = `toast ${type || ""}`;
    item.textContent = message;
    toastWrap.appendChild(item);
    window.setTimeout(() => item.remove(), 2600);
  }

  function setMode(nextMode) {
    mode = nextMode;
    if (mode === "signup") {
      title.textContent = "Create account";
      submitBtn.textContent = "Create account";
      toggleBtn.textContent = "Already have an account? Sign in";
      passwordHint.hidden = false;
    } else {
      title.textContent = "Sign in";
      submitBtn.textContent = "Sign in";
      toggleBtn.textContent = "New here? Create an account";
      passwordHint.hidden = true;
    }
  }

  function setError(message) {
    errorEl.textContent = `— ${message}`;
    errorEl.hidden = false;
  }

  function clearError() {
    errorEl.hidden = true;
    errorEl.textContent = "";
  }

  async function submit(event) {
    event.preventDefault();
    clearError();

    const email = document.getElementById("email").value.trim().toLowerCase();
    const password = document.getElementById("password").value;

    const endpoint = mode === "signup" ? "/api/auth/signup" : "/api/auth/login";

    try {
      submitBtn.disabled = true;
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password, next: nextUrl }),
      });
      const body = await response.json().catch(() => ({}));

      if (!response.ok) {
        setError(body.message || "Authentication failed.");
        return;
      }

      showToast(mode === "signup" ? "Account created." : "Signed in.", "success");
      window.setTimeout(() => {
        window.location.assign(body.next || nextUrl);
      }, 120);
    } catch (error) {
      setError("Authentication failed.");
    } finally {
      submitBtn.disabled = false;
    }
  }

  toggleBtn.addEventListener("click", () => {
    clearError();
    setMode(mode === "signin" ? "signup" : "signin");
  });

  form.addEventListener("submit", submit);
})();

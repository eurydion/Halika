(function () {
  const form = document.getElementById("admin-login-form");
  const errorEl = document.getElementById("login-error");
  if (!form) return;

  function showError(message) {
    errorEl.textContent = `— ${message}`;
    errorEl.hidden = false;
  }

  function clearError() {
    errorEl.textContent = "";
    errorEl.hidden = true;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();

    const email = document.getElementById("email").value.trim().toLowerCase();
    const password = document.getElementById("password").value;

    try {
      const response = await fetch("/api/admin/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const body = await response.json().catch(() => ({}));

      if (!response.ok) {
        showError(body.message || "Login failed.");
        return;
      }

      window.location.assign("/admin/events");
    } catch (error) {
      showError("Login failed.");
    }
  });
})();

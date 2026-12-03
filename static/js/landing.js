(function () {
  const signinLink = document.getElementById("signin-link");
  const ctaNav = document.getElementById("cta-nav");
  const ctaHero = document.getElementById("cta-hero");

  async function hydrateAuthState() {
    try {
      const response = await fetch("/api/auth/me");
      if (!response.ok) return;
      const data = await response.json();
      if (!data.authenticated) return;

      if (signinLink) {
        signinLink.textContent = "Dashboard";
        signinLink.setAttribute("href", "/events/mine");
      }
      if (ctaNav) ctaNav.setAttribute("href", "/events/new");
      if (ctaHero) ctaHero.setAttribute("href", "/events/new");
    } catch (error) {
      // no-op
    }
  }

  hydrateAuthState();
})();

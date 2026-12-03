(function () {
  const signinLink = document.getElementById("signin-link");
  const ctaNav = document.getElementById("cta-nav");
  const ctaHero = document.getElementById("cta-hero");
  const skeleton = document.getElementById("discover-skeleton");
  const grid = document.getElementById("discover-grid");
  const empty = document.getElementById("discover-empty");

  function escapeHtml(value) {
    return String(value || "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function cover(url) {
    if (!url) return `<div class="event-cover no-image"></div>`;
    return `<img class="event-cover" src="${escapeHtml(url)}" alt="Event cover" />`;
  }

  function card(event) {
    return `
      <article class="event-card">
        ${cover(event.cover_image_url)}
        <div class="event-card-body">
          <h3>${escapeHtml(event.name)}</h3>
          <p class="event-meta">${escapeHtml(event.starts_at || "TBD")}</p>
          <p class="event-meta">${escapeHtml(event.location_text || "TBD")}</p>
          <div class="event-actions">
            <a class="btn btn-primary" href="${escapeHtml(event.details_url || event.register_url)}">View event</a>
          </div>
        </div>
      </article>
    `;
  }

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

  async function loadDiscover() {
    if (!skeleton || !grid || !empty) return;
    try {
      const response = await fetch("/api/discover?limit=3");
      if (!response.ok) throw new Error("failed");
      const body = await response.json();
      const events = body.events || [];

      skeleton.classList.add("hidden");

      if (!events.length) {
        empty.classList.remove("hidden");
        return;
      }

      grid.innerHTML = events.map(card).join("");
      grid.classList.remove("hidden");
    } catch (error) {
      skeleton.classList.add("hidden");
      empty.classList.remove("hidden");
    }
  }

  hydrateAuthState();
  loadDiscover();
})();

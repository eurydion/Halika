(function () {
  const signinLink = document.getElementById("signin-link");
  const ctaNav = document.getElementById("cta-nav");
  const skeleton = document.getElementById("discover-skeleton");
  const grid = document.getElementById("discover-grid");
  const empty = document.getElementById("discover-empty");
  const errorCard = document.getElementById("discover-error");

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
          <p class="event-meta">${Number(event.attendee_count || 0)} registered</p>
          <div class="event-actions">
            <a class="btn btn-primary" href="${escapeHtml(event.details_url || event.register_url)}">View event</a>
            <a class="btn btn-secondary" href="${escapeHtml(event.checkin_url)}" target="_blank" rel="noreferrer">Check-in page</a>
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
    } catch (error) {
      // no-op
    }
  }

  async function loadEvents() {
    try {
      const response = await fetch("/api/discover?limit=24");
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
      errorCard.classList.remove("hidden");
    }
  }

  hydrateAuthState();
  loadEvents();
})();

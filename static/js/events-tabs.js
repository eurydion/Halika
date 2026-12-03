(function () {
  const page = document.querySelector("main.page");
  const activeTab = page?.dataset?.activeTab || "mine";
  const tabs = Array.from(document.querySelectorAll(".tab-link"));
  const skeleton = document.getElementById("events-skeleton");
  const grid = document.getElementById("events-grid");
  const empty = document.getElementById("events-empty");
  const errorCard = document.getElementById("events-error");
  const logoutBtn = document.getElementById("logout-btn");
  const toastWrap = document.getElementById("toast-wrap");

  function escapeHtml(value) {
    return String(value || "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function showToast(message, type) {
    if (!toastWrap) return;
    const el = document.createElement("div");
    el.className = `toast ${type || ""}`;
    el.textContent = message;
    toastWrap.appendChild(el);
    window.setTimeout(() => el.remove(), 2800);
  }

  function coverHtml(url) {
    if (!url) return `<div class="event-cover no-image"></div>`;
    return `<img class="event-cover" src="${escapeHtml(url)}" alt="Event cover" />`;
  }

  function eventCard(event) {
    const statusPill = event.status === "draft" ? `<span class="pill">Draft</span>` : "";
    return `
      <article class="event-card">
        ${coverHtml(event.cover_image_url)}
        <div class="event-card-body">
          ${statusPill}
          <h3>${escapeHtml(event.name)}</h3>
          <p class="event-meta">${escapeHtml(event.starts_at || "TBD")}</p>
          <p class="event-meta">${escapeHtml(event.location_text || "TBD")}</p>
          <p class="event-meta">${event.attendee_count} registered · ${event.checked_in_count} checked in</p>
          <div class="event-actions">
            <a class="btn btn-secondary" href="${event.details_url}" target="_blank" rel="noreferrer">Details</a>
            <a class="btn btn-ghost" href="${event.register_url}" target="_blank" rel="noreferrer">Register form</a>
            <a class="btn btn-ghost" href="${event.checkin_url}" target="_blank" rel="noreferrer">Check-in</a>
          </div>
        </div>
      </article>
    `;
  }

  function setLoading(state) {
    if (state) {
      skeleton.classList.remove("hidden");
      grid.classList.add("hidden");
      empty.classList.add("hidden");
      errorCard.classList.add("hidden");
      return;
    }
    skeleton.classList.add("hidden");
  }

  async function loadEvents() {
    setLoading(true);
    try {
      const response = await fetch(`/api/events?tab=${encodeURIComponent(activeTab)}`);
      if (response.status === 401) {
        window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname)}`);
        return;
      }
      if (!response.ok) {
        throw new Error("failed");
      }

      const data = await response.json();
      const events = data.events || [];

      setLoading(false);
      if (!events.length) {
        empty.classList.remove("hidden");
        grid.classList.add("hidden");
        return;
      }

      grid.innerHTML = events.map(eventCard).join("");
      grid.classList.remove("hidden");
      empty.classList.add("hidden");
    } catch (error) {
      setLoading(false);
      grid.classList.add("hidden");
      empty.classList.add("hidden");
      errorCard.classList.remove("hidden");
    }
  }

  tabs.forEach((tab) => {
    if (tab.dataset.tab === activeTab) {
      tab.classList.add("active");
      tab.setAttribute("aria-current", "page");
    }
  });

  logoutBtn?.addEventListener("click", async () => {
    await fetch("/api/auth/logout", { method: "POST" });
    window.location.assign("/login");
  });

  const params = new URLSearchParams(window.location.search);
  const toast = params.get("toast");
  if (toast === "published") {
    showToast("Event published.", "success");
  } else if (toast === "saved") {
    showToast("Draft saved.", "success");
  } else if (toast === "archived") {
    showToast("Event archived.", "success");
  } else if (toast === "deleted") {
    showToast("Event deleted.", "success");
  }

  loadEvents();
})();

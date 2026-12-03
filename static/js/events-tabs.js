(function () {
  const { api, esc, icon, cover, toast } = window.Halika;
  const page = document.querySelector("main[data-active-tab]");
  const tab = page?.dataset.activeTab || "upcoming";
  const list = document.getElementById("list");

  document.querySelectorAll("[data-tab]").forEach((link) => {
    if (link.dataset.tab === tab) link.setAttribute("aria-current", "page");
  });

  const EMPTY = {
    upcoming: {
      title: "No upcoming events",
      text: "Create an event, publish it, and share the link. Registrations will show up here.",
      cta: true,
    },
    drafts: { title: "No drafts", text: "Events you save without publishing stay here until you're ready.", cta: true },
    past: { title: "No past events yet", text: "Events move here after their date, along with any you archive.", cta: false },
  };

  function statusPill(event) {
    if (event.status === "draft") return `<span class="pill pill-warn">Draft</span>`;
    if (event.status === "archived") return `<span class="pill">Archived</span>`;
    if (event.capacity && event.attendee_count >= event.capacity) return `<span class="pill">Full</span>`;
    return "";
  }

  function row(event) {
    const going = event.capacity
      ? `${event.attendee_count} / ${event.capacity} registered`
      : `${event.attendee_count} registered`;
    const checked = event.checked_in_count ? `<span>${icon("check")}${event.checked_in_count} checked in</span>` : "";
    const where = event.location_type === "online" ? "Online" : event.location_text;
    return `
      <a class="row-card" href="${esc(event.manage_url)}">
        <div class="row-card-body">
          <span class="row-time">${esc(event.time_label || "Time to be announced")}</span>
          <h3>${esc(event.name)}</h3>
          <div class="row-facts">
            <span>${icon(event.location_type === "online" ? "globe" : "pin")}${esc(where || "No location")}</span>
            <span>${icon("users")}${esc(going)}</span>
            ${checked}
          </div>
          <div class="row-pills">${statusPill(event)}</div>
        </div>
        ${cover(event, "cover-thumb")}
      </a>`;
  }

  function groupByDay(events) {
    const groups = [];
    events.forEach((event) => {
      const key = `${event.month} ${event.day}|${event.weekday}`;
      const last = groups[groups.length - 1];
      if (last && last.key === key) last.items.push(event);
      else groups.push({ key, event, items: [event] });
    });
    return groups;
  }

  function render(events) {
    if (!events.length) {
      const e = EMPTY[tab] || EMPTY.upcoming;
      list.innerHTML = `
        <div class="empty">
          <span class="tile">${icon("calendar")}</span>
          <h3>${e.title}</h3>
          <p>${e.text}</p>
          ${e.cta ? `<a class="btn btn-primary" href="/events/new">${icon("plus")}Create event</a>` : ""}
        </div>`;
      return;
    }

    list.innerHTML = groupByDay(events)
      .map((group) => {
        const ev = group.event;
        const label = ev.month
          ? `${ev.month.charAt(0)}${ev.month.slice(1).toLowerCase()} ${ev.day} <span>${esc(ev.weekday)}</span>`
          : `<span>${esc(ev.date_label)}</span>`;
        return `
          <section class="day-group">
            <div class="day-label">${label}</div>
            <div class="rows">${group.items.map(row).join("")}</div>
          </section>`;
      })
      .join("");
  }

  async function load() {
    const { ok, data } = await api(`/api/events?tab=${encodeURIComponent(tab)}`);
    list.removeAttribute("aria-busy");
    if (!ok) {
      list.innerHTML = `<div class="empty"><span class="tile">${icon("alert")}</span><h3>Couldn't load your events</h3><p>${esc(data.message || "Refresh the page to try again.")}</p></div>`;
      return;
    }
    Object.entries(data.counts || {}).forEach(([key, value]) => {
      const slot = document.querySelector(`[data-count="${key}"]`);
      if (slot) slot.textContent = value ? String(value) : "";
    });
    render(data.events || []);
  }

  const params = new URLSearchParams(window.location.search);
  const flash = { archived: "Event archived", deleted: "Event deleted" }[params.get("toast")];
  if (flash) {
    toast(flash);
    history.replaceState(null, "", window.location.pathname);
  }

  load();
})();

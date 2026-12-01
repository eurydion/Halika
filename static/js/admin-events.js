(function () {
  const form = document.getElementById("event-form");
  const bodyEl = document.getElementById("events-body");
  const errorEl = document.getElementById("event-error");
  const logoutBtn = document.getElementById("logout-btn");

  function showError(message) {
    errorEl.textContent = `— ${message}`;
    errorEl.hidden = false;
  }

  function clearError() {
    errorEl.textContent = "";
    errorEl.hidden = true;
  }

  function eventRow(event) {
    const reg = `/e/${event.slug}`;
    const checkin = `/e/${event.slug}/checkin`;
    const attendees = `/admin/e/${event.slug}/attendees`;
    return `
      <tr>
        <td>${event.name}</td>
        <td>${event.slug}</td>
        <td>${event.event_date}</td>
        <td>${event.venue}</td>
        <td>${event.attendee_count} / ${event.checked_in_count}</td>
        <td>
          <a href="${reg}" target="_blank" rel="noreferrer">Register</a> |
          <a href="${checkin}" target="_blank" rel="noreferrer">Check-in</a> |
          <a href="${attendees}">Attendees</a>
        </td>
      </tr>
    `;
  }

  async function loadEvents() {
    const response = await fetch("/api/admin/events");
    if (response.status === 401) {
      window.location.assign("/admin/login");
      return;
    }
    const data = await response.json();
    bodyEl.innerHTML = (data.events || []).map(eventRow).join("");
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();

    const payload = {
      slug: document.getElementById("slug").value.trim().toLowerCase(),
      name: document.getElementById("name").value.trim(),
      event_date: document.getElementById("event_date").value.trim(),
      venue: document.getElementById("venue").value.trim(),
      checkin_pin: document.getElementById("checkin_pin").value.trim(),
      is_published: document.getElementById("is_published").checked,
    };

    try {
      const response = await fetch("/api/admin/events", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        showError(body.message || "Could not create event.");
        return;
      }

      form.reset();
      document.getElementById("is_published").checked = true;
      await loadEvents();
    } catch (err) {
      showError("Could not create event.");
    }
  });

  logoutBtn.addEventListener("click", async () => {
    await fetch("/api/admin/logout", { method: "POST" });
    window.location.assign("/admin/login");
  });

  loadEvents();
})();

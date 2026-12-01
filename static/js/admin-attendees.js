(function () {
  const page = document.querySelector("main.page");
  const slug = page?.dataset?.eventSlug;
  const bodyEl = document.getElementById("attendees-body");
  const titleEl = document.getElementById("event-title");

  if (!slug) return;

  function row(attendee) {
    return `
      <tr>
        <td>${attendee.full_name}</td>
        <td>${attendee.email}</td>
        <td>${attendee.organization}</td>
        <td>${attendee.contact_number}</td>
        <td>${attendee.email_status}</td>
        <td>${attendee.checked_in_at || ""}</td>
      </tr>
    `;
  }

  async function load() {
    const response = await fetch(`/api/admin/events/${slug}/attendees`);
    if (response.status === 401) {
      window.location.assign("/admin/login");
      return;
    }
    const data = await response.json();
    if (data.event) {
      titleEl.textContent = `${data.event.name} — Attendees`;
    }
    bodyEl.innerHTML = (data.attendees || []).map(row).join("");
  }

  load();
})();

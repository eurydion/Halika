(function () {
  const { api, esc, icon, cover, avatar, toast, copy, setBusy } = window.Halika;
  const main = document.querySelector("main[data-slug]");
  const slug = main.dataset.slug;
  const base = `/api/events/${encodeURIComponent(slug)}`;

  let event = null;
  let guests = null;
  let editForm = null;

  // ---------- Tabs ----------
  const tabs = Array.from(document.querySelectorAll('[role="tab"]'));

  function showTab(name, push) {
    if (!["overview", "guests", "edit"].includes(name)) name = "overview";
    tabs.forEach((tab) => {
      const active = tab.dataset.tab === name;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      document.getElementById(`panel-${tab.dataset.tab}`).hidden = !active;
    });
    if (push) history.replaceState(null, "", `${location.pathname}${location.search}#${name}`);
    if (name === "guests" && guests === null) loadGuests();
    if (name === "edit" && event && !editForm) mountEdit();
  }

  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => showTab(tab.dataset.tab, true));
    tab.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
      next.focus();
      showTab(next.dataset.tab, true);
    });
  });

  // ---------- Header ----------
  function statusPill(status) {
    if (status === "draft") return `<span class="pill pill-warn">Draft · only you can see it</span>`;
    if (status === "archived") return `<span class="pill">Archived</span>`;
    return `<span class="pill pill-live">Published</span>`;
  }

  function renderHead() {
    document.getElementById("head-cover").innerHTML = cover(event, "cover-thumb");
    document.getElementById("head-name").textContent = event.name;
    document.getElementById("head-when").textContent = event.short_label;
    document.getElementById("head-status").innerHTML = statusPill(event.status);
    document.getElementById("guest-count").textContent = event.attendee_count ? String(event.attendee_count) : "";
    document.title = `Manage · ${event.name} · Halika`;
  }

  // ---------- Overview ----------
  function guestLine(g) {
    const status = g.checked_in_at
      ? `<span class="pill pill-ok">${icon("check")}In</span>`
      : `<span class="muted small num">${esc(g.created_label)}</span>`;
    return `<div><span class="who">${avatar(g.full_name)}<span><strong>${esc(g.full_name)}</strong><span>${esc(g.organization)}</span></span></span>${status}</div>`;
  }

  function renderOverview() {
    const params = new URLSearchParams(location.search);
    const created = params.get("created");
    const flash = document.getElementById("flash");
    flash.innerHTML = "";
    if (created === "published" && event.status === "published") {
      flash.innerHTML = `<div class="banner" style="margin-bottom:16px">${icon("check")}<span><b>Your event is live.</b> Copy the link below and share it anywhere.</span></div>`;
    }
    if (event.status === "draft") {
      flash.innerHTML += `<div class="banner banner-warn" style="margin-bottom:16px"><span>${created === "draft" ? "<b>Draft saved.</b> " : ""}Guests can't see or register for this event until you publish it.</span><button class="btn btn-primary btn-sm" data-publish>Publish now</button></div>`;
    }
    if (event.status === "archived") {
      flash.innerHTML += `<div class="banner banner-warn" style="margin-bottom:16px"><span>This event is archived. Registration is closed and it's hidden from guests.</span><button class="btn btn-secondary btn-sm" data-publish>Publish again</button></div>`;
    }

    const cap = event.capacity;
    const total = event.attendee_count;
    const checked = event.checked_in_count;
    const pct = total ? Math.round((checked / total) * 100) : 0;

    document.getElementById("overview").removeAttribute("aria-busy");
    document.getElementById("overview").innerHTML = `
      <div class="card span-2">
        <div class="card-head" style="margin-bottom:10px">
          <h2>Share your event</h2>
          ${event.status === "published" ? "" : `<span class="pill pill-warn">Publish first</span>`}
        </div>
        <p class="muted small" style="margin-bottom:12px">Guests open this link to see the event and register. No account needed.</p>
        <div class="share-row">
          <label for="share-url" class="sr-only">Event link</label>
          <input id="share-url" readonly value="${esc(event.share_url)}" />
          <button class="btn btn-primary" type="button" data-copy="${esc(event.share_url)}" data-copy-label="Event link copied">${icon("copy")}Copy</button>
        </div>
      </div>

      <div class="card">
        <h2 style="margin-bottom:18px">Registrations</h2>
        <div class="stat-pair">
          <div>
            <div class="stat-line"><b>${total}</b>${cap ? `<span class="muted">/ ${cap}</span>` : ""}</div>
            <p class="muted small">${cap ? (total >= cap ? "Full, registration closed" : `${cap - total} spots left`) : "Registered"}</p>
          </div>
          <div>
            <div class="stat-line"><b>${checked}</b></div>
            <p class="muted small">Checked in</p>
          </div>
        </div>
        <div class="meter" role="img" aria-label="${pct}% of guests checked in"><i style="--pct:${pct}%"></i></div>
        <p class="muted small" style="margin-top:8px">${total ? `${pct}% of guests have arrived` : "Check-ins appear here on event day"}</p>
      </div>

      <div class="card">
        <h2 style="margin-bottom:6px">Door check-in</h2>
        <p class="muted small">Open the scanner on any phone and point it at guests' QR codes. Door staff need this PIN:</p>
        <div class="pin-box">
          <span class="pin" aria-label="PIN ${esc(event.checkin_pin.split("").join(" "))}">${esc(event.checkin_pin)}</span>
          <button class="btn btn-ghost btn-sm" type="button" data-copy="${esc(event.checkin_pin)}" data-copy-label="PIN copied">${icon("copy")}Copy</button>
        </div>
        <div class="editor-actions">
          <a class="btn btn-primary" href="${esc(event.checkin_url)}">${icon("scan")}Open scanner</a>
          <button class="btn btn-secondary" type="button" data-copy="${esc(event.checkin_share_url)}" data-copy-label="Scanner link copied">Copy scanner link</button>
        </div>
      </div>

      <div class="card span-2">
        <div class="card-head">
          <h2>Latest registrations</h2>
          ${total ? `<button class="btn btn-ghost btn-sm" type="button" data-goto="guests">See all ${total}${icon("arrow-right")}</button>` : ""}
        </div>
        ${
          total
            ? `<div class="guest-mini">${event.recent_guests.map(guestLine).join("")}</div>`
            : `<p class="muted">No one has registered yet. Share your event link to get started.</p>`
        }
      </div>`;
  }

  // ---------- Guests ----------
  function guestRow(g) {
    const status = g.checked_in_at
      ? `<span class="pill pill-ok">${icon("check")}${esc(g.checked_in_label)}</span>`
      : `<span class="muted small">Not yet</span>`;
    const action = g.checked_in_at
      ? `<button class="btn btn-ghost btn-sm" data-undo="${g.id}">Undo</button>`
      : `<button class="btn btn-secondary btn-sm" data-checkin="${g.id}">Check in</button>`;
    return `
      <tr>
        <td><span class="who">${avatar(g.full_name)}<span><strong>${esc(g.full_name)}</strong><span>${esc(g.email)}</span></span></span></td>
        <td class="col-org">${esc(g.organization)}</td>
        <td class="col-contact num">${esc(g.contact_number)}</td>
        <td class="col-reg num">${esc(g.created_label)}</td>
        <td class="col-status">${status}</td>
        <td class="actions">${action}</td>
      </tr>`;
  }

  function renderGuests() {
    const wrap = document.getElementById("guests");
    const term = document.getElementById("guest-search").value.trim().toLowerCase();
    if (!guests.length) {
      wrap.innerHTML = `<div class="empty"><span class="tile">${icon("users")}</span><h3>No guests yet</h3><p>People who register through your event link will appear here.</p><button class="btn btn-primary" type="button" data-copy="${esc(event?.share_url || "")}" data-copy-label="Event link copied">${icon("copy")}Copy event link</button></div>`;
      return;
    }
    const list = term
      ? guests.filter((g) => `${g.full_name} ${g.email} ${g.organization}`.toLowerCase().includes(term))
      : guests;
    const checked = guests.filter((g) => g.checked_in_at).length;
    wrap.innerHTML = `
      <p class="muted small" style="margin-bottom:10px">${guests.length} registered · ${checked} checked in${term ? ` · ${list.length} match${list.length === 1 ? "" : "es"}` : ""}</p>
      <div class="card table-card">
        ${
          list.length
            ? `<table class="guest-table">
                <thead><tr><th>Guest</th><th>Organization</th><th>Contact</th><th>Registered</th><th>Check-in</th><th><span class="sr-only">Action</span></th></tr></thead>
                <tbody>${list.map(guestRow).join("")}</tbody>
              </table>`
            : `<p class="muted" style="padding:20px 12px">No guests match “${esc(term)}”.</p>`
        }
      </div>`;
  }

  async function loadGuests() {
    const wrap = document.getElementById("guests");
    wrap.innerHTML = `<div class="skeleton-row"></div>`;
    const { ok, data } = await api(`${base}/guests`);
    if (!ok) {
      wrap.innerHTML = `<div class="empty"><h3>Couldn't load guests</h3><p>${esc(data.message || "Refresh to try again.")}</p></div>`;
      guests = null;
      return;
    }
    guests = data.guests || [];
    renderGuests();
  }

  document.getElementById("guest-search").addEventListener("input", () => guests && renderGuests());

  async function toggleCheckin(id, undo, button) {
    setBusy(button, true);
    const { ok, data } = await api(`${base}/guests/${id}/checkin`, { method: undo ? "DELETE" : "POST" });
    if (!ok) {
      setBusy(button, false);
      toast(data.message || "Couldn't update check-in.", "error");
      return;
    }
    const g = guests.find((x) => x.id === id);
    if (g) {
      g.checked_in_at = undo ? null : data.checked_in_at;
      g.checked_in_label = undo ? "" : data.checked_in_label;
    }
    event.checked_in_count += undo ? -1 : data.status === "ok" ? 1 : 0;
    toast(undo ? `${g?.full_name || "Guest"} unchecked` : `${g?.full_name || "Guest"} checked in`);
    renderGuests();
    renderOverview();
  }

  // ---------- Edit ----------
  function renderPublishRow() {
    const row = document.getElementById("publish-row");
    if (event.status === "published") {
      row.innerHTML = `<div><strong>Unpublish</strong><p class="muted small">Turns the event back into a draft. Guests can't open the page or register.</p></div><button type="button" class="btn btn-secondary" data-status="draft">Unpublish</button>`;
    } else {
      row.innerHTML = `<div><strong>${event.status === "archived" ? "Publish again" : "Publish"}</strong><p class="muted small">Makes the event page public and opens registration.</p></div><button type="button" class="btn btn-primary" data-status="published">Publish</button>`;
    }
    document.getElementById("archive-btn").closest(".row").hidden = event.status === "archived";
  }

  function mountEdit() {
    const form = document.getElementById("edit-form");
    editForm = window.EventForm.mount(form, event);
    form.querySelector(".editor").style.paddingBottom = "28px";
    editForm.actions.innerHTML = `<button type="submit" class="btn btn-primary btn-lg" id="save-btn">Save changes</button><span class="hint">Changes show on the event page right away.</span>`;
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      editForm.alert("");
      if (editForm.showErrors(editForm.validate())) return;
      const btn = document.getElementById("save-btn");
      setBusy(btn, true, "Saving…");
      const { ok, data } = await api(base, { method: "PATCH", json: editForm.values() });
      setBusy(btn, false);
      if (!ok) {
        if (data.errors) editForm.showErrors(data.errors);
        else editForm.alert(data.message || "Couldn't save changes.");
        return;
      }
      toast("Changes saved");
      await loadEvent();
    });
    renderPublishRow();
  }

  async function setStatus(status, button) {
    setBusy(button, true);
    const { ok, data } = await api(base, { method: "PATCH", json: { status } });
    setBusy(button, false);
    if (!ok) {
      toast(data.message || Object.values(data.errors || {})[0] || "Couldn't change the status.", "error");
      return;
    }
    toast(status === "published" ? "Event published" : "Event unpublished");
    history.replaceState(null, "", `${location.pathname}${location.hash}`);
    await loadEvent();
  }

  document.getElementById("archive-btn").addEventListener("click", async (e) => {
    if (!window.confirm("Archive this event? Registration closes and guests can no longer open the page.")) return;
    setBusy(e.currentTarget, true);
    const { ok } = await api(`${base}/archive`, { method: "POST" });
    if (ok) window.location.assign("/events/past?toast=archived");
    else {
      setBusy(e.currentTarget, false);
      toast("Couldn't archive the event.", "error");
    }
  });

  document.getElementById("delete-btn").addEventListener("click", async (e) => {
    const n = event.attendee_count;
    const msg = n
      ? `Delete “${event.name}” and its ${n} registration${n === 1 ? "" : "s"}? This can't be undone.`
      : `Delete “${event.name}”? This can't be undone.`;
    if (!window.confirm(msg)) return;
    setBusy(e.currentTarget, true);
    const { ok } = await api(base, { method: "DELETE" });
    if (ok) window.location.assign("/events/upcoming?toast=deleted");
    else {
      setBusy(e.currentTarget, false);
      toast("Couldn't delete the event.", "error");
    }
  });

  // ---------- Delegated clicks ----------
  document.addEventListener("click", (e) => {
    const target = e.target.closest("[data-copy],[data-goto],[data-publish],[data-status],[data-checkin],[data-undo]");
    if (!target) return;
    if (target.dataset.copy !== undefined) copy(target.dataset.copy, target.dataset.copyLabel);
    else if (target.dataset.goto) showTab(target.dataset.goto, true);
    else if (target.dataset.publish !== undefined) setStatus("published", target);
    else if (target.dataset.status) setStatus(target.dataset.status, target);
    else if (target.dataset.checkin) toggleCheckin(target.dataset.checkin, false, target);
    else if (target.dataset.undo) toggleCheckin(target.dataset.undo, true, target);
  });

  // ---------- Load ----------
  async function loadEvent() {
    const { ok, data } = await api(`${base}/manage`);
    if (!ok) {
      document.getElementById("overview").innerHTML = `<div class="empty span-2"><h3>Couldn't load this event</h3><p>${esc(data.message || "Refresh to try again.")}</p></div>`;
      return;
    }
    event = data.event;
    renderHead();
    renderOverview();
    if (editForm) renderPublishRow();
    const current = tabs.find((t) => t.getAttribute("aria-selected") === "true")?.dataset.tab;
    if (current === "edit" && !editForm) mountEdit();
  }

  showTab((location.hash || "#overview").slice(1), false);
  loadEvent();
})();

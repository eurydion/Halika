(function () {
  const ICONS = "/static/img/icons.svg";

  function esc(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function icon(name, cls) {
    return `<svg class="icon ${cls || ""}" aria-hidden="true"><use href="${ICONS}#i-${name}"></use></svg>`;
  }

  function toast(message, type) {
    let wrap = document.querySelector(".toasts");
    if (!wrap) {
      wrap = document.createElement("div");
      wrap.className = "toasts";
      wrap.setAttribute("role", "status");
      wrap.setAttribute("aria-live", "polite");
      document.body.appendChild(wrap);
    }
    const el = document.createElement("div");
    el.className = `toast toast-${type || "ok"}`;
    el.innerHTML = `${icon(type === "error" ? "alert" : "check")}<span>${esc(message)}</span>`;
    wrap.appendChild(el);
    window.setTimeout(() => el.remove(), 3200);
  }

  function cover(event, cls) {
    const extra = cls || "";
    if (event.cover_image_url) {
      return `<div class="cover ${extra}"><img src="${esc(event.cover_image_url)}" alt="" loading="lazy" decoding="async" /></div>`;
    }
    const tag = [event.month, event.day].filter(Boolean).join(" ");
    return `<div class="cover cover-gen tone-${Number(event.cover_tone) || 0} ${extra}" aria-hidden="true"><span class="cover-date">${esc(tag)}</span><span class="cover-title">${esc(event.name)}</span></div>`;
  }

  function initials(name) {
    const parts = String(name || "?").trim().split(/\s+/);
    return ((parts[0] || "?")[0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
  }

  function toneFor(text) {
    let h = 0;
    for (const ch of String(text || "")) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    return h % 6;
  }

  function avatar(name) {
    return `<span class="avatar tone-${toneFor(name)}" aria-hidden="true">${esc(initials(name))}</span>`;
  }

  async function api(url, options) {
    const opts = Object.assign({ headers: {} }, options || {});
    if (opts.json !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(opts.json);
      delete opts.json;
    }
    let response;
    try {
      response = await fetch(url, opts);
    } catch (error) {
      return { ok: false, status: 0, data: { message: "You seem to be offline. Check your connection and try again." } };
    }
    const data = await response.json().catch(() => ({}));
    if (response.status === 401 && opts.redirectOn401 !== false && !url.includes("/api/e/")) {
      window.location.assign(`/login?next=${encodeURIComponent(window.location.pathname + window.location.hash)}`);
    }
    return { ok: response.ok, status: response.status, data };
  }

  async function copy(text, label) {
    try {
      await navigator.clipboard.writeText(text);
    } catch (error) {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    toast(label || "Copied");
  }

  function setBusy(button, busy, busyText) {
    if (!button) return;
    if (busy) {
      button.dataset.label = button.innerHTML;
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      if (busyText) button.textContent = busyText;
    } else {
      button.disabled = false;
      button.removeAttribute("aria-busy");
      if (button.dataset.label) button.innerHTML = button.dataset.label;
    }
  }

  function fieldErrors(form, errors) {
    form.querySelectorAll("[aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
    form.querySelectorAll(".error[data-for]").forEach((el) => {
      el.textContent = "";
      el.hidden = true;
    });
    let first = null;
    Object.entries(errors || {}).forEach(([name, message]) => {
      const input = form.querySelector(`[name="${name}"]`);
      const slot = form.querySelector(`.error[data-for="${name}"]`);
      if (input) {
        input.setAttribute("aria-invalid", "true");
        if (slot) input.setAttribute("aria-describedby", slot.id);
        first = first || input;
      }
      if (slot) {
        slot.textContent = String(message);
        slot.hidden = false;
      }
    });
    if (first) first.focus();
    return Boolean(first);
  }

  async function hydrateNav() {
    const slot = document.querySelector("[data-nav-auth]");
    if (!slot) return;
    const { ok, data } = await api("/api/auth/me", { redirectOn401: false });
    if (!ok || !data.authenticated) return;
    slot.innerHTML = `<a class="btn btn-ghost" href="/events">My events</a><a class="btn btn-primary" href="/events/new">${icon("plus")}Create event</a>`;
  }

  function bindNav() {
    const nav = document.querySelector(".nav");
    if (nav) {
      const onScroll = () => nav.classList.toggle("scrolled", window.scrollY > 4);
      window.addEventListener("scroll", onScroll, { passive: true });
      onScroll();
    }
    const logout = document.querySelector("[data-logout]");
    logout?.addEventListener("click", async () => {
      await fetch("/api/auth/logout", { method: "POST" });
      window.location.assign("/");
    });
  }

  function eventCard(event) {
    return `
      <a class="event-card" href="${esc(event.details_url)}">
        ${cover(event, "cover-card")}
        <div class="event-card-meta">
          <span class="when">${esc(event.short_label)}</span>
          <h3>${esc(event.name)}</h3>
          <span>${esc(event.location_type === "online" ? "Online" : event.location_text || "")}</span>
        </div>
      </a>`;
  }

  window.Halika = { esc, icon, toast, cover, avatar, initials, api, copy, setBusy, fieldErrors, eventCard, hydrateNav };

  document.addEventListener("DOMContentLoaded", bindNav);
})();

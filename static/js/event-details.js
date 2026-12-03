(function () {
  const page = document.querySelector("main.page");
  if (!page) return;

  const managePanel = document.getElementById("manage-panel");
  const manageForm = document.getElementById("manage-form");
  const saveBtn = document.getElementById("save-btn");
  const archiveBtn = document.getElementById("archive-btn");
  const deleteBtn = document.getElementById("delete-btn");
  const manageError = document.getElementById("manage-error");
  const toastWrap = document.getElementById("toast-wrap");
  const cover = document.getElementById("event-cover");
  const capacityLine = document.getElementById("capacity-line");

  const canManage = page.dataset.canManage === "1";
  const manageEndpoint = page.dataset.manageEndpoint || "";

  const fields = {
    name: document.getElementById("name"),
    starts_at: document.getElementById("starts_at"),
    location_type: document.getElementById("location_type"),
    location_text: document.getElementById("location_text"),
    cover_image_url: document.getElementById("cover_image_url"),
    capacity: document.getElementById("capacity"),
    description: document.getElementById("description"),
  };

  function showToast(message, type) {
    if (!toastWrap) return;
    const node = document.createElement("div");
    node.className = `toast ${type || ""}`;
    node.textContent = message;
    toastWrap.appendChild(node);
    window.setTimeout(() => node.remove(), 2800);
  }

  function renderCover() {
    if (!cover || !fields.cover_image_url) return;
    const url = fields.cover_image_url.value.trim();
    cover.innerHTML = "";
    if (!url) return;
    const img = document.createElement("img");
    img.src = url;
    img.alt = "Event cover";
    cover.appendChild(img);
  }

  function renderCapacity() {
    if (!capacityLine || !fields.capacity) return;
    const value = fields.capacity.value.trim();
    capacityLine.textContent = value ? `Capacity: ${value}` : "Capacity: Open";
  }

  function clearErrors() {
    ["name", "starts_at", "location_text", "cover_image_url", "capacity"].forEach((name) => {
      fields[name]?.removeAttribute("aria-invalid");
      const el = document.getElementById(`error-${name}`);
      if (el) {
        el.textContent = "";
        el.hidden = true;
      }
    });
    if (manageError) {
      manageError.hidden = true;
      manageError.textContent = "";
    }
  }

  function setFieldError(name, message) {
    fields[name]?.setAttribute("aria-invalid", "true");
    const el = document.getElementById(`error-${name}`);
    if (el) {
      el.textContent = `— ${message}`;
      el.hidden = false;
    }
  }

  function collect() {
    return {
      name: fields.name?.value?.trim() || "",
      starts_at: fields.starts_at?.value || "",
      location_type: fields.location_type?.value || "in_person",
      location_text: fields.location_text?.value?.trim() || "",
      cover_image_url: fields.cover_image_url?.value?.trim() || "",
      capacity: fields.capacity?.value?.trim() || null,
      description: fields.description?.value?.trim() || "",
    };
  }

  function setSubmitting(state) {
    if (saveBtn) {
      saveBtn.disabled = state;
      saveBtn.textContent = state ? "Saving…" : "Save changes";
    }
    if (archiveBtn) archiveBtn.disabled = state;
    if (deleteBtn) deleteBtn.disabled = state;
  }

  async function save(event) {
    event.preventDefault();
    clearErrors();

    const body = collect();
    setSubmitting(true);
    try {
      const response = await fetch(manageEndpoint, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const result = await response.json().catch(() => ({}));

      if (!response.ok) {
        if (result.errors && typeof result.errors === "object") {
          Object.entries(result.errors).forEach(([name, message]) => {
            setFieldError(name, String(message));
          });
          return;
        }
        manageError.hidden = false;
        manageError.textContent = `— ${result.message || "Could not save event."}`;
        return;
      }

      showToast("Event updated.", "success");
      window.setTimeout(() => window.location.reload(), 160);
    } catch (error) {
      manageError.hidden = false;
      manageError.textContent = "— Could not save event.";
    } finally {
      setSubmitting(false);
    }
  }

  async function archiveEvent() {
    if (!window.confirm("Archive this event? It will be removed from upcoming listings.")) return;

    setSubmitting(true);
    try {
      const response = await fetch(`${manageEndpoint}/archive`, { method: "POST" });
      if (!response.ok) throw new Error("failed");
      window.location.assign("/events/mine?toast=archived");
    } catch (error) {
      showToast("Could not archive event.", "error");
      setSubmitting(false);
    }
  }

  async function deleteEvent() {
    if (!window.confirm("Delete this event and all attendees permanently?")) return;

    setSubmitting(true);
    try {
      const response = await fetch(manageEndpoint, { method: "DELETE" });
      if (!response.ok) throw new Error("failed");
      window.location.assign("/events/mine?toast=deleted");
    } catch (error) {
      showToast("Could not delete event.", "error");
      setSubmitting(false);
    }
  }

  if (fields.location_type) {
    fields.location_type.value = page.dataset.locationType || "in_person";
  }

  renderCover();
  renderCapacity();

  fields.cover_image_url?.addEventListener("input", renderCover);
  fields.capacity?.addEventListener("input", renderCapacity);

  if (!canManage) {
    return;
  }

  managePanel?.classList.remove("hidden");
  manageForm?.addEventListener("submit", save);
  archiveBtn?.addEventListener("click", archiveEvent);
  deleteBtn?.addEventListener("click", deleteEvent);
})();

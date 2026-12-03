(function () {
  const form = document.getElementById("create-event-form");
  if (!form) return;

  const toastWrap = document.getElementById("toast-wrap");
  const fields = {
    name: document.getElementById("name"),
    starts_at: document.getElementById("starts_at"),
    location_type: document.getElementById("location_type"),
    location_text: document.getElementById("location_text"),
    cover_image_url: document.getElementById("cover_image_url"),
    capacity: document.getElementById("capacity"),
    description: document.getElementById("description"),
  };

  const preview = {
    cover: document.getElementById("preview-cover"),
    name: document.getElementById("preview-name"),
    when: document.getElementById("preview-when"),
    where: document.getElementById("preview-where"),
    capacity: document.getElementById("preview-capacity"),
    description: document.getElementById("preview-description"),
  };

  const saveDraftBtn = document.getElementById("save-draft");
  const publishBtn = document.getElementById("publish");
  const formError = document.getElementById("form-error");

  function showToast(message, type) {
    const el = document.createElement("div");
    el.className = `toast ${type || ""}`;
    el.textContent = message;
    toastWrap.appendChild(el);
    window.setTimeout(() => el.remove(), 2800);
  }

  function setFieldError(name, message) {
    const input = fields[name];
    const err = document.getElementById(`error-${name}`);
    if (input) input.setAttribute("aria-invalid", "true");
    if (err) {
      err.textContent = `— ${message}`;
      err.hidden = false;
    }
  }

  function clearErrors() {
    Object.keys(fields).forEach((name) => {
      fields[name]?.removeAttribute("aria-invalid");
      const err = document.getElementById(`error-${name}`);
      if (err) {
        err.textContent = "";
        err.hidden = true;
      }
    });
    formError.hidden = true;
    formError.textContent = "";
  }

  function updatePreview() {
    const name = fields.name.value.trim() || "Your event title";
    const when = fields.starts_at.value ? new Date(fields.starts_at.value).toLocaleString() : "Date and time";
    const where = fields.location_text.value.trim() || "Location";
    const cap = fields.capacity.value.trim() ? `Capacity: ${fields.capacity.value.trim()}` : "Capacity: —";
    const desc = fields.description.value.trim() || "Your event description will appear here.";
    const coverUrl = fields.cover_image_url.value.trim();

    preview.name.textContent = name;
    preview.when.textContent = when;
    preview.where.textContent = where;
    preview.capacity.textContent = cap;
    preview.description.textContent = desc;

    preview.cover.innerHTML = "";
    if (coverUrl) {
      const img = document.createElement("img");
      img.src = coverUrl;
      img.alt = "Cover preview";
      preview.cover.appendChild(img);
    }
  }

  function payload(status) {
    return {
      name: fields.name.value.trim(),
      starts_at: fields.starts_at.value,
      location_type: fields.location_type.value,
      location_text: fields.location_text.value.trim(),
      cover_image_url: fields.cover_image_url.value.trim(),
      capacity: fields.capacity.value.trim() || null,
      description: fields.description.value.trim(),
      status,
    };
  }

  async function submit(status) {
    clearErrors();
    const body = payload(status);

    saveDraftBtn.disabled = true;
    publishBtn.disabled = true;

    try {
      const response = await fetch("/api/events", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        if (data.errors && typeof data.errors === "object") {
          Object.entries(data.errors).forEach(([name, message]) => {
            setFieldError(name, String(message));
          });
        } else {
          formError.textContent = `— ${data.message || "Could not save event."}`;
          formError.hidden = false;
        }
        return;
      }

      showToast(data.message || (status === "published" ? "Event published." : "Draft saved."), "success");
      window.setTimeout(() => {
        window.location.assign(data.next || "/events/mine");
      }, 120);
    } catch (error) {
      formError.textContent = "— Could not save event.";
      formError.hidden = false;
    } finally {
      saveDraftBtn.disabled = false;
      publishBtn.disabled = false;
    }
  }

  Object.values(fields).forEach((el) => {
    el?.addEventListener("input", updatePreview);
    el?.addEventListener("change", updatePreview);
  });

  saveDraftBtn.addEventListener("click", () => submit("draft"));
  publishBtn.addEventListener("click", () => submit("published"));

  updatePreview();
})();

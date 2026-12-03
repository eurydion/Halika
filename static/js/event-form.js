(function () {
  const { esc } = window.Halika;
  const TONES = ["Mango", "Ube", "Kalamansi", "Dagat", "Gumamela", "Uling"];

  function splitStart(value) {
    const raw = String(value || "");
    if (!raw) return { date: "", time: "" };
    const [d, t] = raw.split("T");
    return { date: d || "", time: (t || "").slice(0, 5) };
  }

  function template(initial) {
    const start = splitStart(initial.starts_at);
    const tone = Number.isInteger(initial.cover_tone) ? initial.cover_tone : Math.floor(Math.random() * 6);
    const online = initial.location_type === "online";
    return `
      <div class="editor">
        <aside class="editor-aside">
          <div id="ef-preview"></div>
          <div class="field">
            <span class="label">Cover color</span>
            <div class="tone-picker" role="radiogroup" aria-label="Cover color">
              ${TONES.map(
                (name, i) => `
                <input type="radio" name="cover_tone" id="tone-${i}" value="${i}" ${i === tone ? "checked" : ""} />
                <label for="tone-${i}" class="tone-${i}" title="${name}"><span class="sr-only">${name}</span></label>`
              ).join("")}
            </div>
          </div>
          <div class="field">
            <label for="cover_image_url">Or use an image link <span class="label-note">(optional)</span></label>
            <input id="cover_image_url" name="cover_image_url" type="url" inputmode="url" placeholder="https://…" value="${esc(initial.cover_image_url)}" />
            <p class="error" id="err-cover_image_url" data-for="cover_image_url" hidden></p>
          </div>
        </aside>

        <div class="stack" style="--gap: 22px">
          <div class="field">
            <label for="name" class="sr-only">Event name</label>
            <input id="name" name="name" class="title-input" placeholder="Event name" maxlength="140" required value="${esc(initial.name)}" autocomplete="off" />
            <p class="error" id="err-name" data-for="name" hidden></p>
          </div>

          <div class="grid-2">
            <div class="field">
              <label for="start_date">Date</label>
              <input id="start_date" name="start_date" type="date" required value="${esc(start.date)}" />
            </div>
            <div class="field">
              <label for="start_time">Start time</label>
              <input id="start_time" name="start_time" type="time" required value="${esc(start.time)}" />
            </div>
          </div>
          <p class="error" id="err-starts_at" data-for="starts_at" hidden style="margin-top: -12px"></p>

          <div class="field">
            <span class="label" id="loc-type-label">Where</span>
            <div class="seg" role="radiogroup" aria-labelledby="loc-type-label" style="justify-self: start">
              <input type="radio" name="location_type" id="lt-in" value="in_person" ${online ? "" : "checked"} />
              <label for="lt-in">In person</label>
              <input type="radio" name="location_type" id="lt-on" value="online" ${online ? "checked" : ""} />
              <label for="lt-on">Online</label>
            </div>
            <label for="location_text" class="sr-only" id="loc-label">Venue or address</label>
            <input id="location_text" name="location_text" required value="${esc(initial.location_text)}" placeholder="${online ? "Meeting link" : "Venue or address"}" style="margin-top: 4px" />
            <p class="error" id="err-location_text" data-for="location_text" hidden></p>
          </div>

          <div class="field">
            <label for="description">Description <span class="label-note">(optional)</span></label>
            <textarea id="description" name="description" placeholder="What should guests know? Agenda, what to bring, who it's for.">${esc(initial.description)}</textarea>
          </div>

          <div class="field" style="max-width: 260px">
            <label for="capacity">Capacity <span class="label-note">(optional)</span></label>
            <input id="capacity" name="capacity" type="number" min="1" inputmode="numeric" placeholder="Unlimited" value="${initial.capacity ?? ""}" />
            <p class="hint">Registration closes when this many people sign up.</p>
            <p class="error" id="err-capacity" data-for="capacity" hidden></p>
          </div>

          <p class="form-alert" id="ef-alert" role="alert" hidden></p>
          <div class="editor-actions" id="ef-actions"></div>
        </div>
      </div>`;
  }

  function mount(form, initial) {
    initial = initial || {};
    form.innerHTML = template(initial);
    const field = (n) => form.elements.namedItem(n);
    const preview = form.querySelector("#ef-preview");
    const locText = form.querySelector("#location_text");
    const locLabel = form.querySelector("#loc-label");

    function values() {
      const date = field("start_date").value;
      const time = field("start_time").value;
      const tone = form.querySelector('input[name="cover_tone"]:checked');
      return {
        name: field("name").value.trim(),
        starts_at: date ? (time ? `${date}T${time}` : date) : "",
        location_type: form.querySelector('input[name="location_type"]:checked')?.value || "in_person",
        location_text: field("location_text").value.trim(),
        description: field("description").value.trim(),
        capacity: field("capacity").value.trim() || null,
        cover_image_url: field("cover_image_url").value.trim(),
        cover_tone: tone ? Number(tone.value) : null,
      };
    }

    function renderPreview() {
      const v = values();
      let month = "";
      let day = "";
      if (v.starts_at) {
        const d = new Date(v.starts_at.length === 10 ? `${v.starts_at}T00:00` : v.starts_at);
        if (!Number.isNaN(d.getTime())) {
          month = d.toLocaleString("en-US", { month: "short" }).toUpperCase();
          day = String(d.getDate());
        }
      }
      preview.innerHTML = Halika.cover(
        { name: v.name || "Your event", cover_image_url: v.cover_image_url, cover_tone: v.cover_tone, month, day },
        "cover-square"
      );
    }

    function syncLocation() {
      const online = values().location_type === "online";
      locText.placeholder = online ? "Meeting link, e.g. https://meet.google.com/…" : "Venue or address";
      locLabel.textContent = online ? "Meeting link" : "Venue or address";
      locText.inputMode = online ? "url" : "text";
    }

    form.addEventListener("input", (event) => {
      renderPreview();
      const el = event.target;
      if (el.getAttribute && el.getAttribute("aria-invalid")) {
        el.removeAttribute("aria-invalid");
        const name = el.name === "start_date" || el.name === "start_time" ? "starts_at" : el.name;
        const slot = form.querySelector(`.error[data-for="${name}"]`);
        if (slot) slot.hidden = true;
      }
    });
    form.addEventListener("change", () => {
      renderPreview();
      syncLocation();
    });

    renderPreview();
    syncLocation();

    function showErrors(errors) {
      const mapped = Object.assign({}, errors);
      const ok = Halika.fieldErrors(form, mapped);
      if (mapped.starts_at) {
        const date = field("start_date");
        const time = field("start_time");
        if (!date.value || mapped.starts_at.includes("valid")) date.setAttribute("aria-invalid", "true");
        if (!time.value) time.setAttribute("aria-invalid", "true");
        if (!date.value) date.setAttribute("aria-invalid", "true");
        if (!ok) (date.value ? time : date).focus();
        return true;
      }
      return ok;
    }

    function validate() {
      const v = values();
      const errors = {};
      if (v.name.length < 3) errors.name = "Give your event a name (at least 3 characters).";
      if (!field("start_date").value || !field("start_time").value) errors.starts_at = "Pick a date and a start time.";
      if (!v.location_text) errors.location_text = v.location_type === "online" ? "Add a meeting link." : "Add a venue or address.";
      if (v.capacity !== null && !(Number(v.capacity) >= 1)) errors.capacity = "Use a number of 1 or more, or leave it empty.";
      if (v.cover_image_url && !/^https?:\/\//i.test(v.cover_image_url)) errors.cover_image_url = "Paste a full link starting with https://";
      return errors;
    }

    const alertEl = form.querySelector("#ef-alert");
    return {
      actions: form.querySelector("#ef-actions"),
      values,
      validate,
      showErrors,
      alert(message) {
        alertEl.textContent = message || "";
        alertEl.hidden = !message;
      },
    };
  }

  window.EventForm = { mount };
})();

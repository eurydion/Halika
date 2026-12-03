(function () {
  const { api, setBusy } = window.Halika;
  const form = document.getElementById("create-form");
  if (!form) return;

  const ef = window.EventForm.mount(form, {});
  ef.actions.innerHTML = `
    <button type="submit" class="btn btn-primary btn-lg" id="publish">Publish event</button>
    <button type="button" class="btn btn-secondary btn-lg" id="draft">Save as draft</button>`;

  const publishBtn = document.getElementById("publish");
  const draftBtn = document.getElementById("draft");
  document.getElementById("name").focus();

  async function save(status, button) {
    ef.alert("");
    const errors = ef.validate();
    if (status === "draft") {
      Object.keys(errors).forEach((key) => {
        if (key !== "name" && key !== "starts_at") delete errors[key];
      });
    }
    if (ef.showErrors(errors)) return;

    const payload = Object.assign(ef.values(), { status });
    if (status === "draft" && !payload.location_text) payload.location_text = "To be announced";

    publishBtn.disabled = draftBtn.disabled = true;
    setBusy(button, true, status === "published" ? "Publishing…" : "Saving…");
    const { ok, data } = await api("/api/events", { method: "POST", json: payload });
    if (ok) {
      window.location.assign(data.next);
      return;
    }
    setBusy(button, false);
    publishBtn.disabled = draftBtn.disabled = false;
    if (data.errors) ef.showErrors(data.errors);
    else ef.alert(data.message || "Couldn't save the event. Please try again.");
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    save("published", publishBtn);
  });
  draftBtn.addEventListener("click", () => save("draft", draftBtn));
})();

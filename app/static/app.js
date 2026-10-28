(() => {
  const list = document.querySelector("#location-list");
  const select = document.querySelector("#location-select");
  const rackCount = document.querySelector("#rack-count");
  const form = document.querySelector("#analyze-form");
  const zone = document.querySelector("#upload-zone");
  const input = document.querySelector("#photo-input");
  const previewWrap = document.querySelector("#preview-wrap");
  const preview = document.querySelector("#photo-preview");
  const result = document.querySelector("#result-card");
  const submit = document.querySelector("#submit-button");
  const toast = document.querySelector("#toast");
  let locations = [];
  let previewUrl = null;

  function notify(message) {
    toast.textContent = message;
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 2600);
  }

  function setLocation(id) {
    select.value = id;
    document.querySelectorAll(".location-row").forEach((row) => {
      row.classList.toggle("selected", row.dataset.id === id);
    });
  }

  function renderLocations(items) {
    locations = items;
    rackCount.textContent = `${String(items.length).padStart(2, "0")} SPOTS`;
    select.innerHTML = "";
    items.forEach((item, index) => {
      const option = document.createElement("option");
      option.value = item.id;
      option.textContent = `${item.name} · ${item.area}`;
      select.append(option);

      const row = document.createElement("button");
      row.type = "button";
      row.className = `location-row${index === 0 ? " selected" : ""}`;
      row.dataset.id = item.id;
      row.innerHTML = `<span class="rack-icon" aria-hidden="true">⌁</span><span class="rack-info"><strong></strong><small></small></span><span class="rack-arrow" aria-hidden="true">›</span>`;
      row.querySelector(".rack-info strong").textContent = item.name;
      row.querySelector(".rack-info small").textContent = `${item.area}  ·  ${item.capacity} rack positions`;
      row.addEventListener("click", () => setLocation(item.id));
      list.append(row);
    });
    setLocation(items[0]?.id || "");
  }

  async function loadLocations() {
    try {
      const response = await fetch("/api/locations");
      if (!response.ok) throw new Error("Location service unavailable");
      renderLocations(await response.json());
    } catch (error) {
      list.innerHTML = '<div class="loading-row">Rack locations could not be loaded. Refresh to try again.</div>';
      select.innerHTML = '<option value="">Locations unavailable</option>';
    }
  }

  function acceptFile(file) {
    if (!file) return;
    const allowed = ["image/jpeg", "image/png", "image/webp"];
    if (!allowed.includes(file.type)) {
      notify("Choose a JPG, PNG, or WEBP photo.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      notify("That photo is over the 10 MB limit.");
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(file);
    preview.src = previewUrl;
    document.querySelector("#preview-name").textContent = file.name;
    document.querySelector("#file-title").textContent = "Photo ready to check";
    document.querySelector("#file-help").innerHTML = "Your rack photo is selected";
    previewWrap.hidden = false;
    result.hidden = true;
  }

  zone.addEventListener("click", () => input.click());
  zone.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      input.click();
    }
  });
  input.addEventListener("change", () => acceptFile(input.files[0]));
  ["dragenter", "dragover"].forEach((name) => zone.addEventListener(name, (event) => {
    event.preventDefault();
    zone.classList.add("dragging");
  }));
  ["dragleave", "drop"].forEach((name) => zone.addEventListener(name, (event) => {
    event.preventDefault();
    zone.classList.remove("dragging");
  }));
  zone.addEventListener("drop", (event) => acceptFile(event.dataTransfer.files[0]));

  document.querySelector("#remove-photo").addEventListener("click", () => {
    input.value = "";
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = null;
    preview.removeAttribute("src");
    previewWrap.hidden = true;
    document.querySelector("#file-title").textContent = "Drop a rack photo here";
    document.querySelector("#file-help").innerHTML = 'or <span>browse files</span> from your device';
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!select.value || !input.files[0]) {
      notify(!select.value ? "Choose a supported rack first." : "Add a rack photo to continue.");
      return;
    }
    submit.disabled = true;
    submit.querySelector("span:first-child").textContent = "Checking the photo…";
    result.hidden = true;
    try {
      const response = await fetch("/api/analyze", { method: "POST", body: new FormData(form) });
      const payload = await response.json();
      result.classList.toggle("error", !response.ok);
      if (!response.ok) {
        result.innerHTML = "<h3>We couldn't make an estimate</h3><p></p>";
        result.querySelector("p").textContent = payload.error || "Please try another photo.";
      } else {
        const stamp = new Date(payload.analyzed_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
        result.innerHTML = `<h3><span class="result-number"></span> estimated spaces</h3><p class="result-caption"></p>`;
        result.querySelector(".result-number").textContent = payload.available_estimate;
        result.querySelector(".result-caption").textContent = `${payload.location} · Checked ${stamp}. ${payload.warning}`;
      }
    } catch (error) {
      result.classList.add("error");
      result.innerHTML = "<h3>Connection issue</h3><p>We couldn't reach the analysis service. Check your connection and try again.</p>";
    } finally {
      result.hidden = false;
      submit.disabled = false;
      submit.querySelector("span:first-child").textContent = "Check this rack";
      result.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  });

  loadLocations();
})();

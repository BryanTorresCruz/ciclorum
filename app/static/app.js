(() => {
  const list = document.querySelector("#location-list");
  const select = document.querySelector("#location-select");
  const countInput = document.querySelector("#available-spaces");
  const capacityHint = document.querySelector("#capacity-hint");
  const rackCount = document.querySelector("#rack-count");
  const form = document.querySelector("#analyze-form");
  const zone = document.querySelector("#upload-zone");
  const input = document.querySelector("#photo-input");
  const previewWrap = document.querySelector("#preview-wrap");
  const preview = document.querySelector("#photo-preview");
  const result = document.querySelector("#result-card");
  const submit = document.querySelector("#submit-button");
  const aiSubmit = document.querySelector("#analyze-ai-button");
  const toast = document.querySelector("#toast");
  let locations = [];
  let previewUrl = null;
  let selectedFile = null;
  let historyRequest = 0;
  let summaryRequest = 0;
  const historyPanel = document.querySelector("#report-history");
  const historyList = document.querySelector("#history-list");
  const historyStatus = document.querySelector("#history-status");

  function formatTime(value) {
    return new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  }

  async function loadHistory(silent = false) {
    historyStatus.setAttribute("aria-live", silent ? "off" : "polite");
    const location = locations.find((item) => item.id === select.value);
    if (!location) return;
    const requestId = ++historyRequest;
    document.querySelector("#history-location").textContent = location.name;
    historyPanel.setAttribute("aria-busy", "true");
    document.querySelector("#history-rule").textContent = "Counts are rider reports and may change before you arrive.";
    historyList.replaceChildren();
    historyStatus.textContent = silent ? "Updating reports…" : "Loading recent reports…";
    try {
      const response = await fetch(`/api/reports/${encodeURIComponent(location.id)}/history`, { cache: "no-store" });
      if (!response.ok) throw new Error("History unavailable");
      const payload = await response.json();
      if (requestId !== historyRequest) return;
      document.querySelector("#history-rule").textContent = `Fresh means submitted within ${payload.freshness_minutes} minutes. Counts are rider reports and may change before you arrive.`;
      historyStatus.textContent = payload.reports.length ? "Showing up to 10 reports, newest first" : "No reports yet. Share the first update for this station.";
      payload.reports.forEach((report, index) => {
        const item = document.createElement("li");
        const heading = document.createElement("div");
        const count = document.createElement("strong");
        count.textContent = `${report.available_spaces} open positions reported`;
        const badge = document.createElement("span");
        badge.className = `report-badge ${report.status}`;
        badge.textContent = `${index === 0 ? "Latest · " : ""}${report.fresh ? "Fresh" : "Outdated"}`;
        heading.append(count, badge);
        const time = document.createElement("time");
        time.dateTime = report.reported_at;
        time.textContent = `${formatTime(report.reported_at)} · ${ageLabel(report.age_minutes)}`;
        item.append(heading, time);
        historyList.append(item);
      });
    } catch (error) {
      if (requestId === historyRequest) historyStatus.textContent = "Report history is unavailable. Use Refresh to try again.";
    } finally {
      if (requestId === historyRequest) historyPanel.setAttribute("aria-busy", "false");
    }
  }

  function notify(message) {
    toast.textContent = message;
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 2600);
  }

  function showResult(title, detail, number = null, error = false) {
    result.replaceChildren();
    const heading = document.createElement("h3");
    if (number !== null) {
      const numberNode = document.createElement("span");
      numberNode.className = "result-number";
      numberNode.textContent = String(number);
      heading.append(numberNode, document.createTextNode(title));
    } else {
      heading.textContent = title;
    }
    const description = document.createElement("p");
    description.textContent = detail;
    result.append(heading, description);
    result.classList.toggle("error", error);
    result.hidden = false;
  }

  function finishResult() {
    result.focus({ preventScroll: true });
    result.scrollIntoView({
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
      block: "nearest",
    });
  }

  const initialToast = toast.textContent.trim();
  if (initialToast) {
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 3200);
  }

  function setLocation(id) {
    select.value = id;
    loadHistory();
    const location = locations.find((item) => item.id === id);
    if (location) {
      const limit = location.capacity == null ? 40 : location.capacity;
      const range = capacityRange(location);
      countInput.max = String(limit);
      countInput.placeholder = range ? `About ${range} open positions` : "Open positions you can see";
      capacityHint.textContent = range ? `of about ${range} positions` : "capacity not measured";
      if (Number(countInput.value) > limit) countInput.value = "";
    }
    document.querySelectorAll(".map-pin").forEach((pin) => {
      pin.setAttribute("aria-pressed", String(pin.dataset.id === id));
    });
    document.querySelectorAll(".location-row").forEach((row) => {
      row.classList.toggle("selected", row.dataset.id === id);
      row.setAttribute("aria-pressed", String(row.dataset.id === id));
    });
  }

  function renderLocations(items) {
    locations = items;
    rackCount.textContent = `${String(items.length).padStart(2, "0")} STATIONS`;
    list.replaceChildren();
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
      row.setAttribute("aria-pressed", String(index === 0));
      row.innerHTML = `<span class="station-photo"></span><span class="rack-info"><strong></strong><small class="station-meta"></small><span class="rack-latest">Waiting for first rider report</span></span><span class="rack-arrow" aria-hidden="true">›</span>`;
      row.querySelector(".rack-info strong").textContent = item.name;
      const range = capacityRange(item);
      row.querySelector(".station-meta").textContent = range ? `${item.area}  ·  about ${range}` : `${item.area}  ·  ${item.size}`;
      const photoFrame = row.querySelector(".station-photo");
      if (item.photo) {
        const photo = document.createElement("img");
        photo.src = item.photo;
        photo.loading = "lazy";
        photo.decoding = "async";
        photo.alt = item.photo_alt || `Reference photo of ${item.name}`;
        photoFrame.replaceChildren(photo);
      } else {
        photoFrame.classList.add("is-placeholder");
        photoFrame.innerHTML = `<span class="station-photo-symbol" aria-hidden="true">⌁</span><span class="station-photo-caption">Photo coming soon</span>`;
      }
      row.addEventListener("click", () => setLocation(item.id));
      list.append(row);
    });
    renderMapPins();
    setLocation(items[0]?.id || "");
    loadReports();
  }

  function capacityRange(item) {
    if (item.capacity_min != null && item.capacity_max != null) return `${item.capacity_min}–${item.capacity_max}`;
    if (item.capacity != null) return String(item.capacity);
    return "";
  }

  function mapPoint(lat, lng) {
    // The campus drawing is not to scale. This frame keeps north/east order
    // and places the Centro/Biblioteca cluster on the central buildings.
    const west = -67.14155;
    const east = -67.14078;
    const south = 18.21020;
    const north = 18.21138;
    return {
      x: 40 + ((lng - west) / (east - west)) * 22,
      y: 32 + ((north - lat) / (north - south)) * 24,
    };
  }

  function renderMapPins() {
    const layer = document.querySelector("#map-pins");
    if (!layer) return;
    layer.replaceChildren();
    const placed = [];
    locations.forEach((item) => {
      if (item.lat == null || item.lng == null) return;
      const point = mapPoint(item.lat, item.lng);
      placed.forEach((other) => {
        if (Math.hypot(point.x - other.x, point.y - other.y) < 3.4) point.x += 3.4;
      });
      placed.push(point);
      const pin = document.createElement("button");
      pin.type = "button";
      pin.className = "map-pin";
      pin.style.left = `${point.x}%`;
      pin.style.top = `${point.y}%`;
      pin.dataset.id = item.id;
      pin.textContent = String(item.number);
      pin.title = item.name;
      pin.setAttribute("aria-label", `${item.number}. ${item.name}`);
      pin.addEventListener("click", () => setLocation(item.id));
      layer.append(pin);
    });
  }

  function ageLabel(minutes) {
    if (minutes === 0) return "just now";
    if (minutes < 60) return `${minutes} min ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours} hr ago`;
    const days = Math.floor(hours / 24);
    return `${days} ${days === 1 ? "day" : "days"} ago`;
  }

  async function loadReports() {
    const requestId = ++summaryRequest;
    try {
      const response = await fetch("/api/reports", { cache: "no-store" });
      if (!response.ok) throw new Error("Reports unavailable");
      const reports = await response.json();
      if (requestId !== summaryRequest) return;
      reports.forEach((report) => {
        const row = list.querySelector(`[data-id="${CSS.escape(report.location_id)}"]`);
        if (!row) return;
        const latest = row.querySelector(".rack-latest");
        if (report.available_spaces === null) {
          latest.textContent = "No reports yet · availability unknown";
          latest.className = "rack-latest";
          return;
        }
        latest.textContent = `${report.fresh ? "Fresh" : "Outdated"} · ${report.available_spaces} reported free · ${ageLabel(report.age_minutes)}`;
        latest.title = `Submitted ${formatTime(report.reported_at)}. Freshness window: ${report.freshness_minutes} minutes.`;
        latest.className = `rack-latest ${report.fresh ? "fresh" : "stale"}`;
      });
    } catch (error) {
      if (requestId !== summaryRequest) return;
      list.querySelectorAll(".rack-latest").forEach((latest) => {
        latest.textContent = "Updates unavailable · refresh to try again";
        latest.className = "rack-latest";
        latest.removeAttribute("title");
      });
    }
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

  const photoError = document.querySelector("#photo-error");
  function showPhotoError(message) {
    selectedFile = null;
    input.value = "";
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = null;
    preview.removeAttribute("src");
    previewWrap.hidden = true;
    document.querySelector("#file-title").textContent = "Choose a rack photo";
    document.querySelector("#file-help").textContent = "Browse photos or take a photo on your phone";
    photoError.textContent = message;
    photoError.hidden = false;
    zone.setAttribute("aria-invalid", "true");
    zone.focus();
  }

  function acceptFile(file) {
    if (!file) return;
    const allowed = ["image/jpeg", "image/png", "image/webp"];
    if (!allowed.includes(file.type)) {
      showPhotoError("Choose a JPG, PNG, or WEBP photo.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      showPhotoError("That photo is over the 10 MB limit. Choose a smaller photo.");
      return;
    }
    photoError.hidden = true;
    photoError.textContent = "";
    zone.removeAttribute("aria-invalid");
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    selectedFile = file;
    previewUrl = URL.createObjectURL(file);
    preview.src = previewUrl;
    document.querySelector("#preview-name").textContent = file.name;
    document.querySelector("#file-title").textContent = "Photo ready to check";
    document.querySelector("#file-help").innerHTML = "Your rack photo is selected";
    previewWrap.hidden = false;
    result.hidden = true;
  }

  zone.addEventListener("click", () => input.click());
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
    selectedFile = null;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = null;
    preview.removeAttribute("src");
    previewWrap.hidden = true;
    result.hidden = true;
    photoError.hidden = true;
    zone.removeAttribute("aria-invalid");
    zone.focus();
    document.querySelector("#file-title").textContent = "Drop a rack photo here";
    document.querySelector("#file-help").innerHTML = 'or <span>browse files</span> from your device';
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!select.value || !selectedFile) {
      if (!select.value) { notify("Choose a supported rack first."); select.focus(); }
      else showPhotoError("Add a rack photo to continue.");
      return;
    }
    form.setAttribute("aria-busy", "true");
    submit.disabled = true;
    aiSubmit.disabled = true;
    submit.querySelector("span:first-child").textContent = "Checking the photo…";
    result.hidden = true;
    try {
      const reportData = new FormData(form);
      reportData.set("photo", selectedFile);
      const response = await fetch("/api/report", { method: "POST", body: reportData });
      const payload = await response.json();
      if (!response.ok) {
        showResult("We couldn't save your report", payload.error || "Please try another photo.", null, true);
      } else {
        const stamp = formatTime(payload.reported_at);
        showResult(" open positions reported", `${payload.location} · Shared ${stamp}. ${payload.message}`, payload.available_spaces);
        await Promise.all([loadReports(), loadHistory()]);
      }
    } catch (error) {
      showResult("Connection issue", "We couldn't reach the reporting service. Check your connection and try again.", null, true);
    } finally {
      form.setAttribute("aria-busy", "false");
      result.hidden = false;
      submit.disabled = false;
      aiSubmit.disabled = false;
      submit.querySelector("span:first-child").textContent = "Share my rider report";
      finishResult();
    }
  });

  aiSubmit.addEventListener("click", async () => {
    if (!select.value || !selectedFile) {
      if (!select.value) { notify("Choose a supported rack first."); select.focus(); }
      else showPhotoError("Add a rack photo to continue.");
      return;
    }

    form.setAttribute("aria-busy", "true");
    aiSubmit.disabled = true;
    submit.disabled = true;
    aiSubmit.querySelector("span:first-child").textContent = "Analyzing photo…";
    result.hidden = true;
    try {
      const analysisData = new FormData();
      analysisData.set("csrf_token", form.querySelector('input[name="csrf_token"]').value);
      analysisData.set("location_id", select.value);
      analysisData.set("photo", selectedFile);
      const response = await fetch("/api/analyze", { method: "POST", body: analysisData });
      const payload = await response.json();
      if (!response.ok) {
        showResult("AI analysis unavailable", payload.error || "The image could not be analyzed.", null, true);
      } else if (payload.status !== "estimate" || payload.available_estimate === null) {
        showResult("No reliable count produced", payload.warning || "The model could not determine rack occupancy. Try a clearer photo or share a rider report.", null, true);
      } else {
        const stamp = formatTime(payload.analyzed_at);
        const detail = `${payload.location} · ${payload.detected_vehicles} detected object(s) · Mean detection score ${Math.round(payload.confidence * 100)}% · ${payload.processing_seconds}s · Analyzed ${stamp}. ${payload.warning}`;
        showResult(" estimated open positions", detail, payload.available_estimate);
      }
    } catch (error) {
      showResult("Connection issue", "We couldn't reach the analysis service. Check your connection and try again.", null, true);
    } finally {
      form.setAttribute("aria-busy", "false");
      aiSubmit.disabled = false;
      submit.disabled = false;
      aiSubmit.querySelector("span:first-child").textContent = "Estimate with computer vision";
      finishResult();
    }
  });

  select.addEventListener("change", () => setLocation(select.value));
  document.querySelector("#refresh-reports").addEventListener("click", () => {
    loadReports();
    loadHistory();
  });
  function refreshVisibleReports() {
    if (!document.hidden && locations.length && document.querySelector("#auto-refresh").checked) {
      loadReports();
      loadHistory(true);
    }
  }
  window.setInterval(refreshVisibleReports, 60000);
  document.addEventListener("visibilitychange", refreshVisibleReports);
  document.querySelectorAll(".nav-item").forEach((link) => {
    link.addEventListener("click", () => {
      document.querySelectorAll(".nav-item").forEach((item) => {
        item.classList.toggle("active", item === link);
        item.removeAttribute("aria-current");
      });
      link.setAttribute("aria-current", "location");
    });
  });
  loadLocations();
})();

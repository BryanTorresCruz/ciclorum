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
  const toast = document.querySelector("#toast");
  let locations = [];
  let previewUrl = null;
  let selectedFile = null;
  let manualPick = false;
  let historyRequest = 0;
  let summaryRequest = 0;
  const historyPanel = document.querySelector("#report-history");
  const historyList = document.querySelector("#history-list");
  const historyStatus = document.querySelector("#history-status");

  const countButton = document.querySelector("#count-bicycles");
  const yoloStatus = document.querySelector("#yolo-status");
  const availabilityCard = document.querySelector("#scan-availability");
  let availabilityEstimate = null;
  let adoptedEstimateValue = null;
  let lastSelectedLocationId = null;
  document.querySelector("#use-availability-estimate").addEventListener("click", () => {
    if (!availabilityEstimate || availabilityEstimate.location_id !== select.value) return;
    countInput.value = availabilityEstimate.estimated_available_spaces;
    adoptedEstimateValue = countInput.value;
    countInput.focus();
    notify("Estimate added. Check the free spaces before sharing your report.");
  });
  countInput.addEventListener("input", () => { adoptedEstimateValue = null; });
  let analysisController = null;
  let analysisRequest = 0;

  function resetBicycleCount() {
    if (adoptedEstimateValue !== null && countInput.value === adoptedEstimateValue) countInput.value = "";
    adoptedEstimateValue = null;
    availabilityCard.hidden = true;
    availabilityEstimate = null;
    document.querySelector("#detection-overlay").replaceChildren();
    ++analysisRequest;
    analysisController?.abort();
    countButton.disabled = !selectedFile;
    yoloStatus.textContent = "Choose a photo to count bicycles.";
  }

  async function countBicycles() {
    if (!selectedFile || !select.value) return;
    resetBicycleCount();
    const requestId = analysisRequest;
    const controller = new AbortController();
    analysisController = controller;
    const timeout = window.setTimeout(() => controller.abort(), 75000);
    countButton.disabled = true;
    yoloStatus.textContent = document.querySelector("#scan-mode").value === "detailed" ? "Checking the full photo, mirrored view, and close views… This can take several seconds." : "YOLO is counting visible bicycles…";
    try {
      const data = new FormData();
      data.set("photo", selectedFile);
      data.set("location_id", select.value);
      data.set("scan_mode", document.querySelector("#scan-mode").value);
      data.set("csrf_token", form.querySelector('[name="csrf_token"]').value);
      const response = await fetch("/api/analyze", { method: "POST", body: data, signal: controller.signal });
      const payload = await response.json();
      if (requestId !== analysisRequest) return;
      if (!response.ok) throw new Error(payload.error || "Counting is unavailable. Try again or submit your own report.");
      availabilityEstimate = payload;
      document.querySelector("#availability-rack").textContent = `${payload.location} · ${payload.capacity_status === "confirmed" ? "confirmed capacity" : "example capacity for testing"}`;
      document.querySelector("#availability-free").textContent = payload.estimated_available_spaces;
      document.querySelector("#availability-total").textContent = ` / ${payload.rack_capacity} spaces estimated free`;
      document.querySelector("#availability-full-percent").textContent = `${payload.estimated_full_percent}% full (estimated)`;
      document.querySelector("#availability-free-percent").textContent = `· ${payload.estimated_free_percent}% free`;
      document.querySelector("#availability-meter").value = payload.estimated_full_percent;
      document.querySelector("#availability-formula").textContent = `${payload.rack_capacity} total spaces − ${payload.detected_occupied_spaces} detected vehicles = ${payload.estimated_available_spaces} estimated free spaces${payload.over_capacity ? " (limited to zero)" : ""}.`;
      document.querySelector("#availability-caution").textContent = payload.availability_warning;
      availabilityCard.hidden = false;
      const overlay = document.querySelector("#detection-overlay");
      let bicycleLabel = 0;
      let scooterLabel = 0;
      (payload.detections || []).forEach((box, index) => {
        const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
        Object.entries({x:box.x*1000, y:box.y*1000, width:box.width*1000, height:box.height*1000}).forEach(([key,value]) => rect.setAttribute(key,value));
        const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
        label.setAttribute("x", box.x*1000 + 8);
        label.setAttribute("y", Math.max(28, box.y*1000 + 32));
        label.textContent = box.kind === "scooter" ? `S${++scooterLabel}` : String(++bicycleLabel);
        overlay.append(rect,label);
      });
      yoloStatus.textContent = `AI estimate: YOLO detected ${payload.detected_bicycles} ${payload.detected_bicycles === 1 ? "bicycle" : "bicycles"} in the photo (${payload.processing_seconds}s). ${payload.estimated_available_spaces} of ${payload.rack_capacity} spaces estimated free at ${payload.location}, ${payload.estimated_full_percent}% full. ${payload.scan_info?.view_disagreement || payload.scan_info?.overlap_ambiguity ? "Different views gave conflicting or overlapping detections. Check the numbered boxes carefully. " : ""}${payload.detected_scooters === null ? "Electric scooter counting is unavailable with this model. " : `${payload.detected_scooters} scooters detected. `}${payload.warning}`;
    } catch (error) {
      if (requestId === analysisRequest) yoloStatus.textContent = error.name === "AbortError" ? "Counting took too long. Try again or submit a rider report." : error.message;
    } finally {
      window.clearTimeout(timeout);
      if (requestId === analysisRequest) countButton.disabled = !selectedFile;
    }
  }
  countButton.addEventListener("click", countBicycles);
  document.querySelector("#scan-mode").addEventListener("change", countBicycles);

  const photoButton = document.querySelector("#view-latest-photo");
  const photoView = document.querySelector("#latest-photo-view");
  const latestPhoto = document.querySelector("#latest-report-photo");
  const latestPhotoStatus = document.querySelector("#latest-photo-status");
  let latestPhotoInfo = null;
  let latestPhotoUrl = null;
  let photoRequest = 0;

  function closeLatestPhoto() {
    ++photoRequest;
    if (latestPhotoUrl) URL.revokeObjectURL(latestPhotoUrl);
    latestPhotoUrl = null;
    latestPhoto.removeAttribute("src");
    photoView.hidden = true;
    photoButton.setAttribute("aria-expanded", "false");
    photoButton.textContent = "View latest blurred photo";
  }

  photoButton.addEventListener("click", async () => {
    if (!photoView.hidden) { closeLatestPhoto(); return; }
    if (!latestPhotoInfo) return;
    const info = latestPhotoInfo;
    const requestId = ++photoRequest;
    photoButton.disabled = true;
    latestPhotoStatus.textContent = "Loading blurred preview…";
    try {
      const response = await fetch(`/api/reports/${encodeURIComponent(info.locationId)}/photo?report_id=${info.reportId}`, { cache: "no-store" });
      if (!response.ok || !response.headers.get("Content-Type")?.startsWith("image/jpeg")) throw new Error("Preview unavailable");
      const blob = await response.blob();
      if (requestId !== photoRequest) return;
      latestPhotoUrl = URL.createObjectURL(blob);
      latestPhoto.src = latestPhotoUrl;
      latestPhoto.alt = `Subtly blurred latest report photo for ${info.name}`;
      document.querySelector("#latest-photo-caption").textContent = `Submitted ${formatTime(info.reportedAt)} · blurred preview only. Availability may have changed.`;
      photoView.hidden = false;
      photoButton.setAttribute("aria-expanded", "true");
      photoButton.textContent = "Hide blurred photo";
      latestPhotoStatus.textContent = "Only the blurred copy is available. The original was not saved.";
    } catch (error) {
      if (requestId === photoRequest) latestPhotoStatus.textContent = "Photo unavailable. Refresh reports and try again.";
    } finally {
      if (requestId === photoRequest) photoButton.disabled = false;
    }
  });

  function formatTime(value) {
    return new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  }

  async function loadHistory(silent = false) {
    historyStatus.setAttribute("aria-live", silent ? "off" : "polite");
    const location = locations.find((item) => item.id === select.value);
    if (!location) return;
    const requestId = ++historyRequest;
    if (latestPhotoInfo?.locationId !== location.id) {
      closeLatestPhoto();
      latestPhotoInfo = null;
    }
    photoButton.disabled = true;
    latestPhotoStatus.setAttribute("aria-live", silent ? "off" : "polite");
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
      if (latestPhotoInfo?.reportId !== payload.photo_report_id) closeLatestPhoto();
      latestPhotoInfo = payload.photo_report_id ? {locationId: location.id, name: location.name, reportId: payload.photo_report_id, reportedAt: payload.reports[0].reported_at} : null;
      photoButton.disabled = !latestPhotoInfo;
      latestPhotoStatus.textContent = latestPhotoInfo ? "View a subtly blurred copy of the latest report photo. Subtle blur keeps the scene visible; people and sensitive details may still be recognizable." : "No photo available for the latest report. New uploads will include a blurred preview.";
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
      if (requestId === historyRequest) {
        historyStatus.textContent = "Report history is unavailable. Use Refresh to try again.";
        closeLatestPhoto();
        latestPhotoInfo = null;
        latestPhotoStatus.textContent = "Photo information unavailable. Refresh to try again.";
      }
    } finally {
      if (requestId === historyRequest) historyPanel.setAttribute("aria-busy", "false");
    }
  }

  function notify(message) {
    toast.textContent = message;
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 2600);
  }

  const initialToast = toast.textContent.trim();
  if (initialToast) {
    toast.classList.add("show");
    window.setTimeout(() => toast.classList.remove("show"), 3200);
  }

  function setLocation(id) {
    if (id !== lastSelectedLocationId) {
      countInput.value = "";
      result.hidden = true;
      lastSelectedLocationId = id;
    }
    select.value = id;
    loadHistory();
    if (selectedFile) countBicycles();
    const location = locations.find((item) => item.id === id);
    if (location) {
      countInput.max = String(location.capacity);
      countInput.placeholder = `0–${location.capacity} open positions`;
      capacityHint.textContent = location.capacity_status === "confirmed"
        ? `of ${location.capacity} positions`
        : `of ${location.capacity} sample positions`;
      if (Number(countInput.value) > location.capacity) countInput.value = "";
    }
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
      option.textContent = `${item.name} · ${item.capacity} spaces · ${item.area}`;
      select.append(option);

      const row = document.createElement("button");
      row.type = "button";
      row.className = `location-row${index === 0 ? " selected" : ""}`;
      row.dataset.id = item.id;
      row.setAttribute("aria-pressed", String(index === 0));
      row.innerHTML = `<span class="station-photo"></span><span class="rack-info"><strong></strong><small class="station-meta"></small><span class="rack-latest">Waiting for first rider report</span></span><span class="rack-arrow" aria-hidden="true">›</span>`;
      row.querySelector(".rack-info strong").textContent = item.name;
      const capacityLabel = item.capacity_status === "confirmed"
        ? `${item.capacity} confirmed positions`
        : `Sample capacity: ${item.capacity}`;
      row.querySelector(".station-meta").textContent = `${item.area}  ·  ${capacityLabel}`;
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
      row.addEventListener("click", () => { manualPick = true; setLocation(item.id); });
      list.append(row);
    });
    setLocation(items[0]?.id || "");
    loadReports();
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

  // Suggest the rack from the phone's location. The user's own choice always wins,
  // and the coordinates are only used for this lookup (they are never stored).
  function suggestRack() {
    if (manualPick || !navigator.geolocation || !locations.length) return;
    navigator.geolocation.getCurrentPosition(async (position) => {
      try {
        const body = new FormData();
        body.set("lat", position.coords.latitude);
        body.set("lon", position.coords.longitude);
        body.set("accuracy", position.coords.accuracy);
        const csrf = form.querySelector('input[name="csrf_token"]');
        if (csrf) body.set("csrf_token", csrf.value);
        const response = await fetch("/api/match-rack", { method: "POST", body });
        if (!response.ok || manualPick) return;
        const match = await response.json();
        const names = match.candidates.map((item) => item.name).join(" or ");
        if (match.status === "matched") {
          setLocation(match.candidates[0].location_id);
          notify(`Rack detected: ${match.candidates[0].name}`);
        } else if (match.status === "ambiguous") {
          notify(`Several racks are close. Please choose yours: ${names}.`);
        } else {
          notify("We couldn't tell which rack you're at. Please choose it from the list.");
        }
      } catch (error) {
        /* Silent: choosing the rack by hand still works. */
      }
    }, () => {}, { enableHighAccuracy: true, timeout: 8000, maximumAge: 30000 });
  }

  const photoError = document.querySelector("#photo-error");
  function showPhotoError(message) {
    selectedFile = null;
    resetBicycleCount();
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
    suggestRack();
    countBicycles();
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
    resetBicycleCount();
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = null;
    preview.removeAttribute("src");
    previewWrap.hidden = true;
    result.hidden = true;
    photoError.hidden = true;
    zone.removeAttribute("aria-invalid");
    zone.focus();
    manualPick = false;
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
    submit.querySelector("span:first-child").textContent = "Checking the photo…";
    result.hidden = true;
    try {
      const reportData = new FormData(form);
      reportData.set("photo", selectedFile);
      const response = await fetch("/api/report", { method: "POST", body: reportData });
      const payload = await response.json();
      result.classList.toggle("error", !response.ok);
      if (!response.ok) {
        result.innerHTML = "<h3>We couldn't save your report</h3><p></p>";
        result.querySelector("p").textContent = payload.error || "Please try another photo.";
      } else {
        const stamp = formatTime(payload.reported_at);
        result.innerHTML = `<h3><span class="result-number"></span> open positions reported</h3><p class="result-caption"></p>`;
        result.querySelector(".result-number").textContent = payload.available_spaces;
        result.querySelector(".result-caption").textContent = `${payload.location} · Shared ${stamp}. ${payload.message}`;
        await Promise.all([loadReports(), loadHistory()]);
      }
    } catch (error) {
      result.classList.add("error");
      result.innerHTML = "<h3>Connection issue</h3><p>We couldn't reach the reporting service. Check your connection and try again.</p>";
    } finally {
      form.setAttribute("aria-busy", "false");
      result.hidden = false;
      submit.disabled = false;
      submit.querySelector("span:first-child").textContent = "Share this report";
      result.focus({ preventScroll: true });
      result.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "nearest" });
    }
  });

  select.addEventListener("change", () => { manualPick = true; setLocation(select.value); });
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
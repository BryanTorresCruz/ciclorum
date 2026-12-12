# CicloRUM

**A campus bicycle and scooter parking availability prototype for UPR Mayagüez.**

CicloRUM lets a rider select a rack, submit a recent photo, and report how many positions they saw free. Other riders can view the latest timestamped community report for each rack. The app stores the count, time, and a subtly blurred copy of the latest report photo for each station locally. Original uploads are processed in memory and are not saved. These are rider reports, not live or AI-verified counts.

## Project status

The MVP includes a responsive web app, local SQLite report history, photo and count validation, freshness labels, student account sign-in, guest sessions, and the dataset preparation workflow. Passwords are stored as one-way hashes. Selecting a photo runs a local YOLO26x bicycle count when its model files are installed. No campus-trained model or labeled dataset is included. Scans show a prototype free-space estimate using the selected rack capacity, and users review it before reporting; errors never become invented counts.

## Run locally

1. Use Python 3.10 or newer.
2. Create and activate a virtual environment.
3. Install dependencies with `pip install -r requirements.txt`.
4. Start the app with `python run.py`.
5. Open `http://127.0.0.1:5000`.

## English and Spanish

Use **Language / Idioma** in the main or account header to choose English or Español. The preference is saved locally in the browser and shared across the two pages. Switching translates interface text, accessible labels, dynamic scan/report/recommendation messages, and form validation without reloading or clearing photos, selected racks, or entered counts. Dates use en-US or es-PR formatting. Rack/building names, user-entered values, filenames, and the Spanish RUM motto are preserved.

The Spanish catalog is `app/static/translations/es.json`, embedded safely into each page with Jinja's JSON serializer. `app/static/i18n.js` translates known interface text and newly rendered messages with a reversible source cache; it never changes input values, request payloads, rack IDs, passwords, links, or GPS data. It uses text/attribute updates rather than inserting translated HTML. Unknown messages fall back to their original text. If local storage is unavailable, switching still works for the current page but the choice may not persist. JavaScript is required for switching; backend APIs retain their canonical English message strings.

Run `node tests/test_i18n.cjs` to check static/dynamic catalog entries and parameter handling. Main/account language persistence and switching with a filled report count were also checked in the live browser.

## Interactive campus map

The campus map uses [Leaflet 1.9.4](https://leafletjs.com/reference-1.9.4.html) and OpenStreetMap tiles, with no API key. Pan, use the zoom buttons or pinch to zoom, and select a marker to see the racks at that coordinate. Shared pins list each rack separately; **View this rack** selects the right location and rack in the directory. **Show all racks** resets the campus view. The dropdown remains an accessible fallback when the map or network is unavailable. The map plots the rider's position only after a location request succeeds; **Start GPS** explicitly enables live updates.

Leaflet assets load from the pinned unpkg CDN and background tiles load from `tile.openstreetmap.org`, so the map needs internet access. These providers receive normal browser requests (including the visible map area for tiles). Attribution stays visible, browser caching is respected, and no offline tile downloads or prefetching are implemented. Follow the [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/) and choose a suitable tile provider before a larger deployment. Test map grouping, selection, and failures with `node tests/ui_campus_map.cjs`.

## GPS and directions

Choose a **Destination rack** in the map navigation panel, select **Walking** or **Cycling**, then press **Start GPS**. The map displays a blue position dot, an accuracy circle, and an orange destination ring. The in-app distance is straight-line distance, not a computed route or arrival guarantee. **Center on me** returns the map to the latest fix; it does not continuously snap the map back while browsing. **Stop GPS**, hiding the page, or leaving it cancels the watch; late callbacks are ignored. Stale map fixes expire after one minute. GPS navigation starts only with an explicit button press.

**Open directions in Google Maps** opens a separate tab/app using the official Maps URL with the confirmed destination and walking/cycling mode. It does not require an API key; Google Maps supplies the route and turn-by-turn navigation where available. CicloRUM never embeds the rider's coordinates in that link. Google Maps may request its own location permission. The user must press the link to leave the app; no routing requests are sent automatically. Campus paths, access restrictions, and rack pins should be checked on site. GPS and routing still depend on device/browser location support, internet, and provider map coverage.

Positions stay in browser memory and are never sent to the CicloRUM server or saved. Normal tile requests can reveal the area being viewed to the tile provider. Checks: `node tests/ui_navigation.cjs` covers live updates, cancellation, expiry, denied/missing GPS, and direction link privacy.

## Rack coordinates

All 44 racks have user-supplied GPS coordinates in `data/locations.json`, marked with `coordinate_status: "confirmed"`. These pins were provided by the project owner and have not been independently surveyed. Racks supplied as a group share the same pin and remain separate racks with separate capacity and availability reports, including the three Biblioteca Derecha small racks.

To update a pin, edit the numeric `coordinates.latitude` and `coordinates.longitude` fields for that rack. Unmapped future racks should use `coordinates: null` and `coordinate_status: "pending"`; they are excluded from map navigation. Refresh the page after editing. GPS pins do not establish free-space availability; check recent rider reports in the rack directory.

The previous trip-finder panel and its automatic-location preference have been removed. Location is now requested only through **Start GPS**, or separately in Google Maps after opening directions. The app no longer reads the former `ciclorum-location-auto` preference or requests a location on page load.

## Choosing a campus location

Start by selecting a pin on the interactive campus map and pressing **View this rack**, or choose a location from the dropdown and then select one of its racks. The directory currently has 44 racks across 17 locations with rack details, including the eight Centro de Estudiante racks. The empty Edificio de Ingeniería placeholder has been removed. Pending locations show an empty state and disable report uploads/scanning. Changing locations clears the selected rack, photo, count, history, and previous estimate, and ignores stale responses from earlier scans. The rack must be selected explicitly before reporting or scanning.

Location options are configured in `data/sections.json` and combined with sections present in `data/locations.json`, so additional real rack sections appear automatically. The available rack count is computed by `/api/sections`.

The additional locations are Biología (2 racks), INCI/INQU (1), ADEM (3), Natatorio (1), Coliseo Manual (3), Gimnasio Espada (1), Enfermería (2), Química (3), Transporte (3), Sánchez Hidalgo (2), ININ (5), Estefani (3), INME (1), Calvario (3), Pinero (2), and Ingeniería Agrícola (1). Landmark notes retain entrance, parking, bridge, stairs, and neighboring-group details supplied by the team. Each physical rack has its own ID and report history. Capacities remain estimated ranges: small 8–9 spaces; large 18–20. Locations without exact sublocations keep neutral numbered names until surveyed. All locations are selectable in the dropdown and their confirmed coordinates appear on the interactive map.

## Judging rider reports

Station cards label the latest report as Fresh, Outdated, or No reports. Freshness uses each station's configured `freshness_minutes` window (currently 30 minutes), not a confidence score. Selecting a station shows its last 10 reports, newest first, with local submission times. The page refreshes reports every minute while visible and offers a manual Refresh button. A failed refresh is shown explicitly.

The newest submission supplies the directory count. To correct a mistake, submit a new count with a recent photo; earlier entries remain in the history. Different counts can reflect changing parking availability and are not independent verification. Reports remain anonymous and are not linked to accounts.

## Photo-based space estimates

Each successful scan shows the selected rack's capacity, detected vehicles, and **estimated free spaces = max(0, capacity - detected vehicles)**. For the current estimated capacities, two detected bikes yield 6–7 free spaces on a small rack or 16–18 on a large rack. Free/full percentages are also ranges: a small rack with two detected bikes is estimated 22.2–25% full. The meter shows the upper occupancy estimate, and the report button copies the lower free-space estimate for review. The card also shows an estimated percentage full and free, rounded to one decimal place, with an occupancy meter: two detected bikes in eight spaces means 25% full and 75% free. Percentages stay within 0–100%; over-capacity detections still trigger a warning. This assumes each detected vehicle occupies one rack position; it does not inspect the geometry of individual spaces. Bikes outside the rack, missed detections, multiple bikes per rail, and unsupported scooters can make the estimate wrong.

Supported scooter detections are included separately; when the installed model cannot count scooters, the UI states they are excluded. Zero detections are not proof that the rack is empty. Over-capacity detections are flagged and the estimate stops at zero. Selecting a different rack clears the previous estimate while the new scan runs. **Use this estimate in my report** copies the number into the editable report field; scanning does not publish a report.

## Latest blurred report photo

Select a station and choose **View latest blurred photo** below its recent reports. This viewer fetches only the blurred derivative, never the original upload. Older reports without a photo show an unavailable state. The uploader's own file preview stays local to their browser before submission.

`blur_report_photo` in `app/services.py` resizes the preview to a maximum of 960 pixels on its longest side (without upscaling), applies a subtle Gaussian blur (sigma 3.402, increased 50% from 2.268), and re-encodes it as JPEG at quality 85 without original metadata. This retains scene structure and makes bikes and racks easier to see. Subtle blur does not anonymize the photo: people, text, and sensitive details may remain recognizable. Do not upload sensitive scenes for public viewing. Originals remain only in memory for processing. Previously saved previews keep their existing blur; upload a new report photo to use the updated blur.

Only the newest report for each station has a retained preview. A newer submission clears the previous report's image field in the same database transaction. The image endpoint requires the latest report ID and returns `private, no-store` and `nosniff` headers. There is no original-image or unblur endpoint. A blur failure rejects the submission. Existing databases receive a nullable image column on startup; prior reports remain unchanged. SQLite backups may retain previously saved blurred copies.

Run the privacy regression checks with `.venv\Scripts\python.exe -m unittest discover -s tests -v`. They use synthetic images and temporary databases under the ignored `work/` folder.

## Phone use and accessibility

The interface has phone navigation, large touch controls, labeled form hints, visible keyboard focus, skip links, and password visibility buttons. Upload errors stay beside the photo control and report submission results receive keyboard focus. Automatic report updates can be paused with the checkbox beside the history. Background updates do not announce every refresh. Motion preferences are respected when scrolling to results. On phones, history uses the page scroll instead of a nested scrolling panel.

These features still need hands-on checks with real phones, browser zoom, and screen readers before a campus pilot; automated markup and interaction checks do not establish accessibility conformance.

## Accounts

Students can register with a name, email, and password, then sign in from the account page. Passwords are stored as one-way hashes in the local SQLite database. Visitors can choose **Continue as guest**; guest sessions are temporary and do not create a saved account. The app currently does not verify student email addresses, recover forgotten passwords, or link reports to a specific account. It is a local prototype, not a production identity service. A random session signing key is kept in the ignored `instance/session.secret` file; deployments should set `CICLORUM_SECRET_KEY` and enable `CICLORUM_COOKIE_SECURE=true` when served over HTTPS.

The directory includes eight racks under **Centro de Estudiante**: Banco Popular Large #1 and #2, Centro Centro Small, Biblioteca Izquierda Small, Biblioteca Derecha Large, and three separate Biblioteca Derecha Small racks (#1–#3). Small capacities are estimated at 8–9 spaces and large at 18–20, pending measurement. The prior fictional test racks are no longer listed. Historical test reports remain in local storage but are not attached to the new rack IDs. The directory accepts optional station reference photos: put approved images in `app/static/stations/`, then set each location's `photo` to a URL such as `/static/stations/north-rack.webp` and add useful `photo_alt` text in `data/locations.json`. Set `capacity_status` to `confirmed` only after the rack has been surveyed; otherwise use `estimated` with `capacity_min` and `capacity_max`. Replace placeholder locations with campus-approved names, locations, and measured capacities before any campus pilot. Reports are stored on the machine running the app in `instance/ciclorum.sqlite`; this is a local pilot, not a multi-user hosted service. Do not commit identifiable images or model weights.

## Computer vision setup

Install the official YOLO26x COCO model once per computer:

```powershell
.\.venv\Scripts\python.exe scripts/setup_yolo.py
```

The downloader retrieves YOLO26x weights from [Ultralytics](https://docs.ultralytics.com/models/yolo26/), stores them under ignored `data/model-artifacts/`, and prints a SHA256 checksum. Install `requirements.txt` first; inference uses the Ultralytics/PyTorch runtime on the CPU. Model weights are not pushed to GitHub, so partners must run the setup command too.

A selected upload automatically calls `/api/analyze` and displays an AI estimate with numbered detection boxes over the uploader's local preview. The boxes are not saved on originals or shared with report viewers. The UI always requests manual review; detection scores do not establish count accuracy. The detector filters bicycle classes and applies non-maximum suppression to reduce duplicate boxes. Originals are processed only in memory, and detection does not save images, crops, or annotated photos. Blurred previews remain part of the separate report-submission flow. Counting can be retried; changing photos discards stale results.

Standard is the default scan mode. The optional Detailed mode combines seven passes: full-frame at 640, mirrored at 640, full-frame at 960, and four overlapping close views at 640. Standard mode uses two 640-pixel passes (original and mirrored) so perspective-sensitive detections are not dependent on just one orientation. Full-frame confidence starts at 0.25; supplementary passes require at least 0.35. Suppression uses IoU 0.5. Coordinates are mapped back to the original image, internal tile-edge detections are discarded, and overlapping/contained detections are conservatively associated across views. Conflicting views and ambiguous overlap are flagged for review. Typical warm local detailed scans took about four seconds; startup is slower. To use a trusted local Ultralytics detection checkpoint, set `CICLORUM_YOLO_MODEL`; restart the app after changing models. `CICLORUM_CONFIDENCE_THRESHOLD` accepts a value strictly between 0 and 1. Missing/broken models return an unavailable message while manual reporting remains usable.

Photograph only the selected rack. This baseline counts all visible bicycles in the photo; it cannot assign bikes to separate racks or determine occupied rack positions. The default COCO model does not support an electric-scooter class: `detected_scooters` is null, not zero. A compatible custom model with scooter/electric_scooter labels can return scooter counts separately. Explicit electric_bike, e-bike, and electric bicycle labels in custom models are included in bicycle counts. Motorcycle labels are never substituted for scooters. A zero detection result does not establish that a rack is empty. Counts require validation on campus photos before relying on them. The current model counted the supplied three-bike and overlapping two-bike photos correctly in both modes, including the small electric bike. In two side-view development photos, detailed mode found four and one bicycles, compared with standard mode's four and zero. Manual totals for the side photos have not been confirmed. These development examples are not a held-out accuracy test. See [the model guide](docs/model-and-evaluation.md).

## Team ownership

- **Angel G. Burgos Guerrero — coordination and documentation:** scope, backlog, meeting decisions, campus contacts, milestones, reports, presentation.
- **Juan Ortiz Abouomar — vision and data:** site survey, permission status, privacy-safe photo collection, labeling, model training/evaluation, error analysis.
- **Bryan Torres Cruz — application and integration:** interface, upload/API, model integration, functional and usability checks.

All team members review changes and share collection, testing, and final revisions. See [the project plan](docs/project-plan.md) and [contribution guide](CONTRIBUTING.md).

## Privacy and safety

Use only campus-authorized rack photography. Crop to the rack; do not intentionally capture identifiable people or vehicles. Keep any dataset photos in approved restricted storage, and remove faces/plates or discard affected images before labeling. The MVP decodes an uploaded report photo in memory and saves only a subtly blurred derivative alongside rack ID, reported count, and server timestamp, without linking reports to accounts. Original photo bytes, filenames, and embedded image metadata are not retained. Student account email and password hashes are stored in the local SQLite database. Guest sessions are temporary and are not stored as accounts. Define permissions and a retention period before collecting photos for model training.

## MVP limits

- Free positions are entered by the rider. YOLO counts visible bicycles separately; it does not verify free spaces.
- Rack names are supplied by the team; capacities remain estimated ranges until measured.
- The latest report can be stale; the default freshness window is a prototype setting.
- The SQLite database is local to the server; accounts do not synchronize across computers. Student email verification, password recovery, moderation, and cloud synchronization are not implemented. Guest access is temporary.

## License and third-party components

This student project has not yet selected a license. OpenCV, YOLO implementations, pretrained weights, and map providers have separate licenses and terms. Confirm compatibility and attribution before redistributing code, weights, photos, or a public deployment.

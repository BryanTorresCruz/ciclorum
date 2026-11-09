# CicloRUM

**A campus bicycle and scooter parking availability prototype for UPR Mayagüez.**

CicloRUM is a responsive web prototype with two workflows. In the community-report workflow, a rider selects a rack, uploads a recent photo, and enters how many positions they saw free. The server validates the image, discards it after in-memory processing, and stores only the rack ID, rider-entered count, and server timestamp. Other riders can view the latest timestamped report and a short history.

A separate experimental computer-vision action can request an estimate from a locally configured Darknet-format YOLO model. OpenCV DNN runs the model, class-aware non-maximum suppression removes duplicate overlapping detections, and the result is marked provisional. When no bicycle or scooter is detected, the app abstains rather than treating an empty detection list as a completely free rack. No campus-trained weights or labeled campus dataset are included. Do not present an AI estimate as confirmed availability.

## Project status

The MVP includes a responsive web app, local SQLite report history, photo and count validation, freshness labels, student account sign-in, guest sessions, and the dataset preparation workflow. Passwords are stored as one-way hashes. The app includes separate manual-report and experimental AI-analysis actions. The computer-vision path needs local model files and is not validated for campus use.

## Run locally

1. Use Python 3.10 or newer.
2. Create and activate a virtual environment.
3. Install dependencies with `pip install -r requirements.txt`.
4. Start the app with `python run.py`.
5. Open `http://127.0.0.1:5000`.

For development tests, install `pip install -r requirements-dev.txt` and run `python -m pytest -q`.

## Judging rider reports

Station cards label the latest report as Fresh, Outdated, or No reports. Freshness uses each station's configured `freshness_minutes` window (currently 30 minutes), not a confidence score. Selecting a station shows its last 10 reports, newest first, with local submission times. The page refreshes reports every minute while visible and offers a manual Refresh button. A failed refresh is shown explicitly.

The newest submission supplies the directory count. To correct a mistake, submit a new count with a recent photo; earlier entries remain in the history. Different counts can reflect changing parking availability and are not independent verification. Reports remain anonymous and are not linked to accounts.

## Phone use and accessibility

The interface has phone navigation, large touch controls, labeled form hints, visible keyboard focus, skip links, and password visibility buttons. Upload errors stay beside the photo control and report submission results receive keyboard focus. Automatic report updates can be paused with the checkbox beside the history. Background updates do not announce every refresh. Motion preferences are respected when scrolling to results. On phones, history uses the page scroll instead of a nested scrolling panel.

These features still need hands-on checks with real phones, browser zoom, and screen readers before a campus pilot; automated markup and interaction checks do not establish accessibility conformance.

## Accounts

Students can register with a name, email, and password, then sign in from the account page. Passwords are stored as one-way hashes in the local SQLite database. Visitors can choose **Continue as guest**; guest sessions are temporary and do not create a saved account. The app currently does not verify student email addresses, recover forgotten passwords, or link reports to a specific account. It is a local prototype, not a production identity service. A random session signing key is kept in the ignored `instance/session.secret` file; deployments should set `CICLORUM_SECRET_KEY` and enable `CICLORUM_COOKIE_SECURE=true` when served over HTTPS.

By default the app uses three clearly marked sample locations and sample capacities. The directory accepts optional station reference photos: put approved images in `app/static/stations/`, then set each location's `photo` to a URL such as `/static/stations/north-rack.webp` and add useful `photo_alt` text in `data/locations.json`. Set `capacity_status` to `confirmed` only after the rack has been surveyed; otherwise keep it `sample`. Replace placeholder locations with campus-approved names, locations, and measured capacities before any campus pilot. Reports are stored on the machine running the app in `instance/ciclorum.sqlite`; this is a local pilot, not a multi-user hosted service. Do not commit identifiable images or model weights.

## Computer vision setup

The experimental adapter expects OpenCV Darknet-format YOLO files. Set all three environment variables to local paths:

- `CICLORUM_MODEL_CONFIG`: model `.cfg` file
- `CICLORUM_MODEL_WEIGHTS`: model `.weights` file
- `CICLORUM_MODEL_NAMES`: class-name `.names` file

Optional thresholds are `CICLORUM_CONFIDENCE_THRESHOLD` (default `0.55`) and `CICLORUM_NMS_THRESHOLD` (default `0.45`). Model artifacts and private photos are intentionally excluded from Git. Verify the source and license for any pretrained weights before use or redistribution. See [the model guide](docs/model-and-evaluation.md).

The adapter applies class-aware non-maximum suppression and uses objectness multiplied by class score as its detection score. A no-detection result is returned as **uncertain**, not as `capacity` free positions. A positive detection result still uses a simple baseline: detected bicycles/scooters are subtracted from the configured rack capacity. Validate that rule by rack against manually adjudicated ground truth before using it to guide riders. The processing time returned by the adapter includes model loading and inference, and excludes browser upload time and image decoding.

## Team ownership

- **Angel G. Burgos Guerrero — coordination and documentation:** scope, backlog, meeting decisions, campus contacts, milestones, reports, presentation.
- **Juan Ortiz Abouomar — vision and data:** site survey, permission status, privacy-safe photo collection, labeling, model training/evaluation, error analysis.
- **Bryan Torres Cruz — application and integration:** interface, upload/API, model integration, functional and usability checks.

All team members review changes and share collection, testing, and final revisions. See [the project plan](docs/project-plan.md), [the requirements/evidence tracker](docs/requirements-evidence.md), and [the contribution guide](CONTRIBUTING.md). The report-continuation draft is in [docs/report-continuation.md](docs/report-continuation.md).

## Privacy and safety

Use only campus-authorized rack photography. Crop to the rack; do not intentionally capture identifiable people or vehicles. Keep any dataset photos in approved restricted storage, and remove faces/plates or discard affected images before labeling. The MVP decodes an uploaded report photo in memory and does not save it; it stores only rack ID, reported count, and server timestamp, without linking reports to accounts. Student account email and password hashes are stored in the local SQLite database. Guest sessions are temporary and are not stored as accounts. Define permissions and a retention period before collecting photos for model training.

## MVP limits

- Community counts are entered by the rider. The experimental AI count is provisional and is withheld when the model detects no bicycle or scooter.
- The bundled rack names/capacities are placeholders, not campus facts.
- The latest report can be stale; the default freshness window is a prototype setting.
- The SQLite database is local to the server; accounts do not synchronize across computers. Student email verification, password recovery, moderation, and cloud synchronization are not implemented. Guest access is temporary.

## License and third-party components

This student project has not yet selected a license. OpenCV, YOLO implementations, pretrained weights, and map providers have separate licenses and terms. Confirm compatibility and attribution before redistributing code, weights, photos, or a public deployment.

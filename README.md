# CicloRUM

**A campus bicycle and scooter parking availability prototype for UPR Mayagüez.**

CicloRUM lets a rider select a designated rack, submit a photo, and receive an estimate of available capacity with a timestamp and a clear quality warning. It is photo-based, so an estimate is not a live guarantee. The first release is scoped to three campus racks.

## Project status

The web application shell and API are ready for local development. The computer-vision adapter supports an optional locally supplied OpenCV DNN model; the trained campus model and labeled dataset still need to be produced from authorized rack photos. Until model weights are configured, the service reports that inference is unavailable instead of inventing a count.

## Run locally

1. Use Python 3.10 or newer.
2. Create and activate a virtual environment.
3. Install dependencies with `pip install -r requirements.txt`.
4. Start the app with `python run.py`.
5. Open `http://127.0.0.1:5000`.

By default the app uses three clearly marked sample locations. Replace them with campus-approved rack names, capacities, and coordinates in `data/locations.json` before any campus pilot. Do not commit identifiable images or model weights without the team's approval.

## Computer vision setup

The adapter expects OpenCV Darknet-format YOLO files. Set `CICLORUM_MODEL_CONFIG`, `CICLORUM_MODEL_WEIGHTS`, and optionally `CICLORUM_MODEL_NAMES` to local paths. Model artifacts are intentionally excluded from Git. See [the model guide](docs/model-and-evaluation.md) for the labeling contract, training workflow, and evaluation safeguards.

The prototype currently counts detected bicycles/scooters as occupied units and subtracts that count from the rack's configured capacity. That is only a baseline: rack geometry, multiple bikes per rail, and overlapping detections require validation and may make the result unsuitable for user decisions. Never report results as confirmed availability.

## Team ownership

- **Angel G. Burgos Guerrero — coordination and documentation:** scope, backlog, meeting decisions, campus contacts, milestones, reports, presentation.
- **Juan Ortiz Abouomar — vision and data:** site survey, permission status, privacy-safe photo collection, labeling, model training/evaluation, error analysis.
- **Bryan Torres Cruz — application and integration:** interface, upload/API, model integration, functional and usability checks.

All team members review changes and share collection, testing, and final revisions. See [the project plan](docs/project-plan.md) and [contribution guide](CONTRIBUTING.md).

## Privacy and safety

Use only campus-authorized rack photography. Crop to the rack; do not intentionally capture identifiable people or vehicles. Keep raw data in approved storage, restrict access to the project team, and remove faces/plates or discard affected images before labeling. The demo server stores uploads only in a temporary folder and deletes them after analysis. Define a retention period with the campus before collecting real data.

## License and third-party components

This student project has not yet selected a license. OpenCV, YOLO implementations, pretrained weights, and map providers have separate licenses and terms. Confirm compatibility and attribution before redistributing code, weights, photos, or a public deployment.

# CicloRUM project plan

## Purpose and scope

Build a prototype that helps UPR Mayagüez riders check designated bicycle/scooter racks. The initial release covers three campus-approved rack locations, user-submitted photos, a location selector, upload validation, a timestamped estimate, and a warning when quality or model confidence is inadequate. It does not reserve spaces or promise live availability.

## Status and reforecast — November 7, 2026

The repository contains a responsive web MVP with a community-report workflow and a separate experimental AI-analysis action. The manual report path is the operational fallback. The AI path has YOLO output decoding, class-aware non-maximum suppression, and a no-detection abstention result, but the repository contains no campus-trained weights or campus photo dataset. The three current rack names and capacities are samples. Confirm whether photos, permissions, or model artifacts are maintained in private team storage before treating those activities as incomplete.

The following remaining schedule is a proposed reforecast, not evidence that the work has been completed. Replace each target date with the actual status after the next project meeting:

| Work | Lead | Target window | Evidence |
|---|---|---|---|
| Confirm final scope, rack permissions, and position definition | Angel + Juan | Nov 7–9 | Decision log and permission status |
| Survey selected racks and collect/organize at least 100 authorized images | Juan + team | Nov 8–14 | Site sheets and private capture-session inventory |
| Review labels and freeze session-grouped data splits | Juan + team | Nov 12–18 | Reviewed manifest and split report |
| Train a baseline and document model errors | Juan | Nov 15–22 | Model artifact, held-out metrics, error examples |
| Configure and test AI integration with the web app | Bryan + Juan | Nov 17–24 | End-to-end demo with configured model |
| Complete functional, usability, privacy, performance, and stress testing | Bryan + team | Nov 23–30 | Completed test log and evidence tracker |
| Fix major defects and finish report/user guide | Angel + team | Dec 1–7 | Final report draft, user guide, corrected code |
| Rehearse demo; finish website, elevator video, and slides | Angel + team | Dec 8–11 | Final documentation package |

If campus permission or a usable rack dataset cannot be secured in time, demonstrate the manual-report MVP and identify automated counting as experimental. Do not use unapproved images or invent model metrics.

## Current baseline and reforecast

The proposal's original September 24–December 12, 2026 schedule has begun to elapse. As of October 28, the remaining work should be planned against the course's actual submission date with Angel confirming it with the instructor. Proposed sequence:

| Work | Lead | Target window | Evidence |
|---|---|---|---|
| Confirm scope, rack sites, permissions, capacity definition | Angel + Juan | Oct 28–30 | Decision log; site approval status |
| Observe three candidate racks; freeze labeling and privacy protocol | Juan | Oct 29–Nov 2 | Site sheets; labeling guide |
| Collect at least 100 authorized, diverse images | Juan + team | Oct 30–Nov 7 | Private inventory and capture-session log |
| Label, reconcile, and split by capture session | Juan | Nov 3–10 | Reviewed labels; frozen split manifest |
| Train/evaluate baseline and report failure cases | Juan | Nov 8–17 | Held-out report and model artifact stored privately |
| Integrate inference into the web prototype | Bryan + Juan | Nov 10–21 | End-to-end local prototype |
| Functional, usability, privacy, and performance review | Bryan + team | Nov 21–30 | Requirement-to-evidence matrix |
| Fix, document, rehearse, submit | Angel + team | Dec 1–11 | Final report, guide, presentation, demo |

Dates are a working proposal, not confirmed commitments; Angel should adjust them after checking course milestones. The hard deadline in the proposal is December 12, 2026.

## Work ownership

### Angel — coordination and documentation

- Maintain the issue backlog, decision log, weekly check-ins, responsibilities, and milestone status.
- Confirm the instructor's deadline, campus photography permission, rack contacts, and test-user recruitment route.
- Keep the requirements-to-evidence matrix current; coordinate report, user guide, slides, and demo.
- Record scope changes and unresolved risks instead of treating assumptions as approved facts.

### Juan — vision and data

- Survey candidate racks and measure usable capacity consistently with the chosen definition of a position.
- Collect only permitted images, recording rack ID, date/session, angle, lighting, occupancy, and consent/permission status.
- Label occupancy and available positions under the labeling guide; review ambiguous cases with a second teammate.
- Create session-grouped train/validation/test splits; train a baseline, compare to ground truth, document errors and confidence limits.

### Bryan — application and integration

- Own the Flask interface, safe uploads, location selection, result state, warnings, and inference connection.
- Keep the app honest when no validated model is configured; do not substitute demo values for estimates.
- Coordinate functional, integration, usability, and response-time evidence with the team.

## Product requirements

1. Select a supported rack, enter the free positions seen, and upload JPG, PNG, or WEBP up to 10 MB.
2. Reject corrupt, unsupported, too small, badly lit, or blurry images with a useful message.
3. Show the latest rider report for each rack with its age and an explicit stale status.
4. Store only rack ID, reported count, and server timestamp; discard each uploaded photo after in-memory validation.
5. Support three rack records with explicit capacity and a stated rack-position definition.
6. Do not claim live, AI-verified, reserved, or guaranteed availability.

## Acceptance evidence

- Usability: at least four of five participants can select a rack, upload, and interpret the estimate without help.
- Vision: exact or within-one count on at least 85% of clear, framed, held-out images. Report numerator and denominator, plus error by rack and condition.
- Reliability: at least 90% of valid pilot images complete processing; malformed and oversized uploads are safely rejected.
- Performance: report median and 95th percentile end-to-end time on the named device/server; compare against the ~10-second objective.
- Privacy: document permission status, retention, access, and handling of faces/plates before any user pilot. The MVP itself does not retain uploaded photos.

## Decision log to resolve

- What constitutes one “space” for each rack: marked slot, independent lockable position, or capacity estimate?
- Which three actual rack locations and capacities are approved?
- Is the deliverable a responsive web app or installable mobile app? This repository starts with responsive web.
- Which model family and weights are licensed and feasible? YOLOv4-tiny is a proposal candidate, not an approved final choice.
- What freshness limit should users see? The sample configuration uses 30 minutes but is not a campus-approved policy.
- Which deadline and partner/user-recruitment process does the instructor approve?

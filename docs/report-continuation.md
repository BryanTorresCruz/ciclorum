# CicloRUM — Report Continuation Draft

**Prepared for insertion into the Fall 2026 Capstone Project Report**  
**Status date: November 7, 2026**

> Evidence note: This draft is based on the source code and documentation in this repository. It does not claim that campus image collection, training, user testing, stress testing, or model-accuracy evaluation have been completed. Replace the pending items with measured evidence before final submission.

## Required alignment edits before submission

The proposal text currently describes the intended final system as an automated photo-counting mobile application. The repository currently implements a responsive web application with a working community-reporting workflow and an experimental computer-vision endpoint. The manual workflow asks the rider to enter the observed free-position count; the image is validated and discarded. The AI workflow is separate and requires locally configured model files. No campus-trained weights or campus image dataset are included in this repository.

For accuracy, describe the deliverable as a **responsive web prototype with community reports and an experimental computer-vision analysis path** until a campus-trained model has been evaluated. The three configured rack names and capacities in `data/locations.json` are sample values, not verified campus locations. Do not claim the 100-photo target, 85% accuracy target, ten-second target, four-of-five usability target, or campus permissions as completed without evidence.

## Suggested replacement for 4(a) — Proposed solution

CicloRUM is a responsive web application that helps bicycle and scooter riders check designated parking areas before traveling to them. The current minimum viable product supports three configurable rack records and provides two ways to contribute information. In the community-report workflow, a rider selects a rack, uploads a recent photograph, and enters the number of free positions observed. The server validates the uploaded image, processes it in memory, and stores only the selected rack, rider-entered count, and server timestamp. Other users can view the latest report and a short history of earlier reports, together with a freshness label.

The application also includes an experimental computer-vision workflow. When a compatible local YOLO model, weights file, and class-name file are configured, OpenCV DNN analyzes the uploaded photograph. The detector filters for bicycle and scooter classes and applies non-maximum suppression to reduce duplicate detections. The first counting baseline subtracts the number of detected vehicles from the configured rack capacity. Since one detected vehicle is not always equivalent to one occupied rack position, the result is explicitly provisional and requires rack-specific evaluation. When no bicycle or scooter is detected, the system does not assume that the rack is completely empty; it returns an uncertain result without an availability count. The current repository does not include a campus-trained model or a labeled campus dataset.

The application does not install sensors, reserve spaces, or guarantee that a position will remain available when a rider arrives. Community reports reflect the time of submission, while an AI result reflects the time of analysis.

## Suggested replacement for 5(a) — System architecture

The implemented prototype uses a layered client-server web architecture. The presentation layer is a responsive browser interface built with HTML, CSS, and JavaScript. It allows a user to select a configured rack, upload a photograph, submit a rider report, request experimental AI analysis, and view recent reports. The application layer is a Flask backend that handles page routes, JSON endpoints, session management, request validation, and result formatting. The service layer contains the report and account operations, image checks, and computer-vision integration. The data layer uses a JSON configuration file for rack metadata and a local SQLite database for rider reports and student accounts.

Two processing paths are available. The community-report path validates the selected rack, entered count, and image, then stores the rack identifier, count, and timestamp. The image is not stored. The experimental AI path validates the image, loads the configured Darknet-format YOLO model through OpenCV DNN, decodes detections, applies class-aware non-maximum suppression, and returns either a provisional count or an uncertain result. The repository contains no trained campus model or measured campus rack capacities, so the AI path is not yet ready for operational use.

**Figure 1. Updated logical architecture.**

```text
Browser interface (HTML / CSS / JavaScript)
  -> Flask routes and session / CSRF validation
     -> Community-report path
        -> validate user-entered count and photo
        -> SQLite report history (rack, count, timestamp)
        -> latest report / history result
     -> Experimental AI path
        -> validate photo and image quality
        -> OpenCV DNN + YOLO model files
        -> class filtering + non-maximum suppression
        -> provisional estimate OR uncertain result
  -> Timestamped browser result

Rack metadata: data/locations.json (sample locations/capacities)
Student accounts: SQLite (email and one-way password hash)
Uploaded photos: processed in memory; not persisted by the app
```

## Suggested replacement for 5(d) — Engineering constraints

The project is a semester prototype and must be completed by the course deadline. The first release is therefore limited to a responsive web interface and three configured rack records rather than a campus-wide mobile deployment. The current location records are placeholders; the team must survey the selected racks, define what constitutes one usable locking position, and replace sample capacities before conducting an actual campus pilot.

**Accessibility.** The interface is browser-based and includes responsive layouts, phone navigation, labeled form controls, a skip link, visible keyboard focus, keyboard-focusable result messages, and reduced-motion handling. The design target is WCAG 2.2 AA, but the repository does not establish conformance. Before the pilot, the team must check keyboard-only operation, browser zoom, small phone viewports, text contrast, and at least one screen reader. The target test viewport should include a 360-pixel-wide phone display and a desktop browser.

**Availability and fault tolerance.** The current prototype runs as a single Flask application using a local SQLite database. It has no redundant server, cloud failover, database replication, or automatic backup, so it does not provide a production availability guarantee. It handles common request failures with explicit messages, including missing files, unsupported image types, malformed images, expired sessions, missing model configuration, and model-analysis errors. The pilot acceptance target remains that at least 90% of valid test uploads complete successfully. Database backup and restore should be demonstrated before any deployment beyond a local prototype.

**Load tolerance and response time.** The server limits each request body to 10 MB. The image validator accepts JPG, JPEG, PNG, and WEBP files, requires both image dimensions to be at least 240 pixels, and applies basic blur and brightness checks. These image-quality thresholds are heuristics and must be calibrated against the collected dataset. The interface refreshes report summaries every 60 seconds while the page is visible, and a selected rack displays up to 10 history entries. The sample freshness window is 30 minutes. The project's response-time goal is approximately 10 seconds or less, but no measured end-to-end or 95th-percentile result is available yet. For a controlled prototype stress test, the team should adopt and document a proposed load of five concurrent users and up to ten image submissions per minute for 15 minutes, then adjust the target if course or campus expectations differ.

**Privacy and security.** Uploaded report and analysis photos are decoded and processed in memory and are not saved by the application. Student account email addresses and one-way password hashes are stored in SQLite. The application uses a 10 MB request limit, image extension allowlisting, image decoding, POST-request CSRF validation, and HttpOnly/SameSite session cookies. The Secure cookie flag must be enabled when deployed over HTTPS. The prototype does not provide verified student identity, password recovery, or production-grade access controls. Dataset photographs require separate campus permission and restricted storage rules.

## Suggested replacement for 5(e) — Engineering standards and technology choices

The team will use engineering standards as development and evaluation references, not as claims of formal certification. ISO/IEC 25010 will guide software-quality evaluation, including functional suitability, performance efficiency, usability, reliability, security, and maintainability. ISO/IEC/IEEE 29119 will guide test planning, test cases, execution records, and defect tracking. WCAG 2.2 will guide accessible browser interaction, labels, focus visibility, contrast, and responsive presentation. OWASP secure-development recommendations will guide upload validation, session protection, input handling, and privacy safeguards.

The team selected a responsive client-server web application rather than a native mobile application because the browser interface can be used from common phones and computers without app-store distribution. Flask was selected for the backend because the project has a small set of routes and image-processing operations; a larger web framework would add setup and maintenance overhead for the current scope. The frontend uses standard HTML, CSS, and JavaScript rather than a heavier single-page framework because the application has a limited number of screens and interactions. SQLite was selected for local prototype storage because it requires little administration and is suitable for a small single-host pilot; it is not intended to support a multi-server production deployment. OpenCV DNN allows local model inference without sending photographs to a third-party vision service, while the YOLO model files remain external because their source, training suitability, and licenses must be verified before use.

The declared implementation stack is Python 3.10 or newer, Flask 3.x, OpenCV 4.9 or newer, NumPy 1.26 or newer, browser-standard HTML/CSS/JavaScript, JSON configuration, and SQLite. The exact model architecture and weights remain subject to the team's training, validation, and license review.

## Suggested replacement for 5(f) — Best practices adopted

The application separates routes, application services, and computer-vision post-processing into different modules. This makes the web interface, report workflow, and model logic easier to test independently. Version control is used to track source changes, and the repository excludes private photos, model weights, credentials, and local database files. The image-upload path checks the file extension, request size, whether the image can be decoded, minimum image dimensions, blur, and brightness before further processing. Uploaded images are not retained by the application.

The computer-vision path filters detections to relevant object classes and applies class-aware non-maximum suppression to reduce duplicate boxes. It reports an uncertain result when no bicycle or scooter is detected rather than treating an empty detection list as proof that the rack is empty. The detector's mean score is not presented as a calibrated probability that the final space count is correct. The team will split training, validation, and test images by capture session to reduce data leakage, manually review labels, and report difficult or excluded cases separately. Regression tests will be run after changes to the upload, report, or inference paths. The current repository includes focused unit tests for the YOLO decoder and suppression logic; full integration and user tests remain pending.

## Suggested replacement for 6(d) — Testing plan

Testing will be performed incrementally throughout development. Each product requirement will be connected to one or more test cases and an evidence item in the requirements/evidence tracker. The testing process will include the following activities:

1. **Unit testing.** Test image validation, rack and count validation, freshness calculations, report formatting, YOLO output decoding, confidence filtering, bounding-box clipping, non-maximum suppression, and the uncertain-result path. The current focused YOLO test suite contains eight tests and passes. Additional tests are required for the Flask routes, database operations, authentication, and image-validation thresholds.
2. **Functional and integration testing.** Verify the complete community-report process: select a rack, enter a count, upload a supported image, submit, and confirm that the rack summary and history update. Verify the AI process both when model files are missing and when a validated model is configured. Confirm that the correct image reaches the analysis service and that no photo is stored. Test missing files, unsupported extensions, corrupt files, files larger than 10 MB, images smaller than 240 pixels in either dimension, poor lighting, and blurry images.
3. **Computer-vision evaluation.** Use a manually reviewed and held-out test set that was not used during model training or threshold selection. Compare each predicted available-space count with the adjudicated ground truth. Report exact-count accuracy, within-one-position accuracy, mean absolute error, coverage, abstention rate, error by rack and lighting condition, and false confident counts. Include numerator and denominator and show excluded or unclear cases separately. Do not claim the 85% objective until the test is complete.
4. **User-acceptance testing.** Recruit at least five potential users. Without detailed instructions, ask each participant to select a rack, submit a report or request an AI analysis where available, and explain what the timestamp and warning mean. The target is for at least four of five users to complete the task and interpret the result without assistance. Record consent-safe observations and feedback.
5. **Stress and performance testing.** For the initial prototype, test the proposed load of five concurrent users and up to ten image submissions per minute for 15 minutes. Include files near the 10 MB limit. Record successful and failed requests, median and 95th-percentile response times, CPU/memory use where available, and database errors. The target is approximately ten seconds or less for analysis under normal test conditions and at least 90% successful processing of valid test images. These are targets, not measured results.
6. **Accessibility, privacy, and security testing.** Test keyboard-only operation, focus order, visible focus, zoom, phone layout, labels, contrast, and screen-reader announcements. Verify CSRF rejection, unsupported upload rejection, session-cookie settings for HTTPS deployment, and that uploaded photos are not written to disk or database. Confirm that faces and license plates are cropped, blurred, or discarded before dataset labeling.
7. **Regression testing.** After any significant change, rerun the previous unit and functional tests to ensure the manual-report workflow, latest-report view, image validation, AI abstention behavior, and account/session flows still work. Record defects, fixes, retest results, and any requirement that remains unmet.

The prototype will be accepted only after the complete demonstration path has been exercised, critical defects have been corrected, and measured results have been added to the report. If a test cannot be completed because the dataset, model, campus permission, or test users are unavailable, the report will identify it as pending rather than claiming success.

## 8) Results

### 8(a). Implemented functionality and current results

The current repository contains a responsive browser interface, a rack directory driven by `data/locations.json`, a community-report submission path, a local SQLite report history, a freshness indicator, student registration and sign-in, guest access, image validation, and a separate experimental AI-analysis action. The report workflow stores the rack identifier, rider-entered free-position count, and server timestamp. The uploaded report image is decoded in memory and discarded. The report history returns up to ten records for a selected rack, while the station directory displays the most recent report and its age.

The computer-vision adapter uses OpenCV DNN to load local Darknet-format YOLO files. The implementation now applies class-aware non-maximum suppression and calculates detection scores using objectness multiplied by the selected class score. The interface does not present a zero-detection result as a full rack capacity; it displays an uncertain result without a free-space count. A positive result is still provisional because the current counting baseline assumes one detected bicycle or scooter occupies one rack position.

The repository currently contains sample rack names and capacities only. It does not contain a campus-trained model, the campus image dataset, approved campus rack locations, or ground-truth evaluation results. Consequently, no computer-vision accuracy percentage, user-acceptance percentage, stress-test throughput, or ten-second performance result can yet be reported.

### 8(b). Operational demonstration

The demonstration should use a local or approved test deployment and follow these steps:

1. Open the CicloRUM web application and show the three configured sample rack records. Explain that their names and capacities must be replaced with surveyed, campus-approved data before a campus pilot.
2. Select a sample rack, enter the number of free positions observed in a test photo, and submit the community report. Show the server timestamp, latest-report summary, and report history. Explain that the app stores the count and timestamp, not the photo.
3. Select a test photo and choose **Estimate with computer vision**. If the campus model is not configured, show the explicit unavailable message. Do not substitute a manually typed or fabricated AI result.
4. Once a validated model is configured, repeat the AI step with a held-out test image. Show the estimated count, detected-object count, mean detection score, processing time, timestamp, and warning. Compare the estimate with the ground-truth label and identify any counting error.
5. Demonstrate an invalid or unclear upload and show that the user receives a warning rather than a fabricated availability count.

### 8(c). Testing evidence and measured performance

The following automated checks were executed on November 7, 2026:

| Test or check | Result | What it establishes |
|---|---:|---|
| YOLO confidence calculation | Passed | Uses objectness multiplied by class score |
| Duplicate overlapping detections | Passed | Class-aware NMS suppresses duplicate boxes of the same class |
| Overlap across different vehicle labels | Passed | Different labels are retained by class-aware NMS |
| Irrelevant class filtering | Passed | Non-bicycle/scooter labels are ignored |
| Bounding-box clipping | Passed | Boxes are clipped to image boundaries |
| Empty model output | Passed | Empty output produces no detection |
| Invalid threshold and image dimensions | Passed | Invalid decoder inputs are rejected |
| Intersection-over-union calculation | Passed | IoU calculation returns the expected value for identical boxes |
| JavaScript syntax check | Passed | `node --check app/static/app.js` completed successfully |
| Python compilation | Passed | `python -m compileall -q app scripts tests` completed successfully |

**Automated vision unit tests: 8 passed.** These tests cover the detector post-processing module only. They do not prove the accuracy of a trained model or the correctness of the application as a whole. A live Flask test-client and browser demonstration were not run in the review environment because Flask was not installed there; the repository declares Flask in `requirements.txt` and must be run in the team's configured Python environment.

The following evidence is still required before final submission:

| Performance area | Required evidence | Current status |
|---|---|---|
| Campus dataset | At least 100 authorized photographs from at least three surveyed racks, with reviewed labels and capture-session split | Pending / not included in repository |
| Model accuracy | Exact and within-one accuracy, mean absolute error, per-rack and per-condition analysis | Pending; no trained campus model included |
| Valid upload reliability | Successful valid uploads divided by total valid test uploads | Pending integrated application test |
| Response time | Median and p95 end-to-end time on named device/server | Pending |
| Usability | At least 4 of 5 participants complete and interpret task | Pending user testing |
| Stress test | Results under the proposed five-concurrent-user / ten-submission-per-minute test | Pending |
| Privacy and accessibility | Photo-retention inspection, permission record, keyboard/zoom/screen-reader checks | Partially implemented; audit pending |

## 9) Documentation

The repository contains the implementation and working documentation needed to continue development. `README.md` explains installation, current capabilities, configuration, limitations, and test commands. `docs/project-plan.md` describes scope, ownership, schedule, acceptance targets, and unresolved decisions. `docs/data-collection-and-labeling.md` defines the photo-collection and labeling process. `docs/model-and-evaluation.md` describes the inference adapter, split discipline, and evaluation metrics. `docs/requirements-evidence.md` tracks project requirements and pending evidence. `CONTRIBUTING.md` describes team workflow and review responsibilities.

The capstone rubric also requires a project website, source-code repository, elevator-pitch video, and final presentation slides. The supplied ZIP contains the source-code project, but no public repository URL was provided. No public project website, elevator-pitch video, or final presentation file was included in the supplied repository. The final report should add the actual links below once the team has published or uploaded the corresponding deliverables:

- **Project website:** [Insert the published project website URL]
- **Source-code repository:** [Insert the team's GitHub or approved repository URL]
- **Elevator-pitch video:** [Insert the published video URL]
- **Final presentation slides:** [Insert the shared or submitted slide URL]

Do not leave these placeholders in the submitted report. If a deliverable is not required to be publicly accessible, provide the instructor with the approved campus/course link instead.

---

## Citation-number audit for the existing report

Before submitting the complete report, correct these mismatches using the reference numbers already present in the bibliography:

- In Section 2(c), the YOLOv4-tiny sentence currently cites `[3], [4]`. Those numbers refer to bicycle-parking research and the King Fahd e-bike/e-scooter study. Cite the YOLO references instead (at minimum `[6]`; use `[10]` when describing the original YOLO approach).
- In Section 4(b), the Universidad Distrital bicycle-space project currently cites `[2]`; its bibliography entry is `[5]`. The King Fahd campus e-bike/e-scooter study currently cites `[1]`; its bibliography entry is `[4]`.
- In Section 5(c), add the missing in-text citations: Almeida et al. `[8]`, Grbić and Koch `[9]`, and the YOLO model discussion `[6]` and/or `[10]`.

Check every in-text citation against the numbered reference list after all edits, because inserting or deleting a reference can shift IEEE-style numbering.

## Final evidence checklist for the team

- Replace sample rack names and capacities with surveyed, approved values.
- Resolve photo permission, data retention, and user-recruitment arrangements.
- Collect and label the campus images; freeze capture-session splits.
- Train and evaluate a licensed model; include metrics and representative failure cases.
- Run the app locally with Flask installed and complete an end-to-end browser demonstration.
- Execute the functional, integration, accessibility, privacy, user-acceptance, stress, and regression tests.
- Record actual median and p95 response times; do not infer them from model inference timing alone.
- Publish the project website, source repository, elevator video, and final slides; replace all link placeholders.

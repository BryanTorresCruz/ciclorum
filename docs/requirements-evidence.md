# Requirements and evidence tracker

| ID | Requirement | Evidence to attach | Owner | Status as of Nov. 9, 2026 |
|---|---|---|---|---|
| R1 | Select one of three approved rack locations | Site approval + location config with surveyed capacity | Angel/Juan | Pending campus confirmation; bundled locations/capacities are samples |
| R2 | Upload JPG/PNG/WEBP <=10 MB | Functional walkthrough and boundary tests | Bryan | Implemented in code; runtime verification pending |
| R3 | Reject invalid, blurry, dark, or tiny images | Validation cases and messages | Bryan/Juan | Basic checks implemented; thresholds need calibration against collected data |
| R4 | Show latest community-reported free count and its age | Walkthrough with local SQLite report/history | Bryan | Implemented in code; integration evidence pending |
| R5 | Clearly label reports as user-entered, not AI/live counts | Interface screenshot | Bryan | Implemented in interface |
| R6 | >=85% within one position on clear holdout | Frozen split results with numerator/denominator and error breakdown | Juan | Pending campus dataset and trained model; do not claim accuracy yet |
| R7 | >=90% valid uploads process; approximately <=10 seconds | Pilot log; median/p95 and named hardware | Bryan | Target only; not measured with an integrated campus model |
| R8 | At least 4/5 users complete and understand result | Consent-safe observation notes | Angel/Bryan | Pending user recruitment and test sessions |
| R9 | Privacy rules and permissions documented | Campus approval + retention decision | Angel/Juan | App does not retain photos; campus photo permission and dataset retention decision pending |
| R10 | Duplicate YOLO boxes are not counted as separate objects | Unit-test results and reviewed inference examples | Juan/Bryan | Decoder/NMS implemented; focused unit tests added; real model validation pending |
| R11 | Uncertain AI output does not become a confirmed availability count | API response and UI screenshot for no-detection/model-unavailable cases | Bryan | No-detection abstention implemented; full route test pending model/runtime setup |

## Executed checks

Run `python -m pytest -q tests/test_vision.py`, `node --check app/static/app.js`, and `python -m compileall -q app scripts tests` after changes to the decoder, interface, or inference path.

These checks do not establish app-level integration, actual model accuracy, end-to-end response time, accessibility conformance, user acceptance, or stress-test performance. The full app requires installing the dependencies in `requirements.txt`. No campus model or campus-trained data is included in the repository.

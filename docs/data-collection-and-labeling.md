# Data collection and labeling guide

## Before collecting

1. Confirm written permission for each rack and any restrictions with campus Transit and Security / relevant campus authority.
2. Confirm what “capacity” means for that rack. Count independently usable locking positions, not visual gaps, unless the rack is explicitly slot-marked.
3. Use the narrowest framing that shows the whole rack. Avoid faces, license plates, residence interiors, and unrelated campus activity.
4. Keep raw images in team-approved private storage. Do not commit photographs or their metadata to this repository.

## Sampling plan

For each of three racks, collect repeated captures across empty, low, medium, and high occupancy; morning/afternoon light; front/oblique angles; and ordinary partial occlusion. Capture separate sessions on different times/days and phones if possible. The proposal's 100-photo minimum is a starting floor, not proof of sufficient model coverage. Record missing conditions rather than silently oversampling one easy condition.

## Image-level label fields

Use `data/labels/template.csv` as the inventory schema. `capture_session` identifies a visit/device burst; all images from a session must stay in the same split. Set `privacy_review` to `clear`, `cropped`, or `discard`; do not retain identifying content to keep an image usable. `available_positions` and `occupied_positions` must sum to the configured rack capacity. Mark uncertain cases `needs_review` and exclude them from the headline accuracy metric until reconciled.

## Review protocol

- One trained labeler counts positions and documents ambiguous cases.
- A second teammate independently reviews a sample from every rack and condition, plus all ambiguous labels.
- Resolve disagreements against the agreed capacity definition; preserve the adjudicated count and note the reason.
- Keep a record of label guide version, labelers, revisions, and exclusion reasons.

## Privacy and retention

Blur/crop before labeling when this can be done without hiding rack occupancy. Otherwise discard. Keep a restricted mapping from internal image ID to source only if needed for project audit, and set a deletion date with the campus before collection. The application itself does not persist uploads.

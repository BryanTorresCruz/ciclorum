# Station reference photos

Place approved station reference photos in this folder. In `data/locations.json`, point the matching station's `photo` field to `/static/stations/<filename>` and provide descriptive `photo_alt` text. Keep personal or identifiable photos out of this public static folder.

Training and labeled dataset photos do not belong here. Put those images in `data/raw/` and the label CSV in `data/labels/`. Use the location `id` values from `data/locations.json` as `rack_id`.

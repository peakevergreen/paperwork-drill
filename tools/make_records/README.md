# How the records were made

These scripts made everything in `records/`. You do not need them to run or score the test.

1. `docs.py <build>` writes one HTML page per made-up record, plus the answers and bookings.
2. `render.js <build>` (Node with Playwright) renders each page at 300 DPI, saves a print PDF, and notes where each graded value sits.
3. `photos.py <build> <out>` (Python with OpenCV and NumPy) turns each page into a scan, a phone photo, a rough photo and the blocked photos, and records which values end up hidden.
4. `export.py <build> <out> ../../records` copies the images and writes `cases.json` and `answer_key.json`.
5. `crops.py <out> <review>` cuts every graded value out of every image, so a person can check that it is still readable.

The pages use the Liberation and Carlito fonts for print and nine handwriting fonts from Google Fonts
(Caveat, Patrick Hand, Kalam, Reenie Beanie, Shadows Into Light, Nothing You Could Do, Indie Flower,
Gochi Hand, Covered By Your Grace) placed in a `fonts/` folder next to the build folder. On a machine
with other fonts the pages will look different, so the images in `records/` are the test set, not a
fresh run of these scripts.

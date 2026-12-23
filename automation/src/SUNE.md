# Original Sune example

These notes describe the separate historical Sune bundle. This code archive omits its PDF and screenshots. Use the main README for Vardag. The original, optional Sune capture keeps images on disk.

## Print

Open the PDF under `böcker\niva_3_sune_letar_och_letar`. Use A4, landscape, one PDF page per side, actual size, two-sided printing and **flip on the short edge**. Leave booklet mode off. The PDF requests short-edge duplex, but printer drivers may override it. Try pages 1–2 on one sheet first.

The 17 PDF pages use nine duplex sheets. The final reverse side is blank. The square covers are centered at the same scale as each book page in the 15 landscape spreads. The title spread has a blank left side. The publication details on PDF page 16 occupy only a small area by design. The reader numbers its 32 pages as 0 and 2 through 32.

The supplied screenshots are original cloud-browser JPEGs. Spreads are 1363 × 682 pixels, or about 121 pixels per inch at the chosen print size. Covers are 682 × 682. The PDF embeds the originals without recompressing them.

## Rebuild or capture

Use Python 3.10 or later on Windows. The launcher creates a virtual environment under automation. The first run downloads dependencies. Run these commands from PowerShell in the automation directory.

- `.\run.cmd pdf` rebuilds the PDF from the supplied screenshots. It replaces the existing PDF only after successfully building all pages. Close any PDF viewer holding a write lock first.
- `.\run.cmd capture` installs Playwright Chromium and opens a fresh browser. Sign in directly there, open the book if necessary and leave narration paused with both pages visible for interior spreads. Close any pop-ups. Return to the console and press Enter. Avoid interacting with the browser until completion. The session closes when finished. No password is stored by this script.
- A fresh capture writes PNGs and a PDF under a timestamped sibling folder when the original folder already contains files. The target spread size is 3400 × 1700 pixels. The detail in the artwork depends on the source. Use this only for content you are permitted to reproduce.
- After setup, `.\.venv\Scripts\python.exe sune.py pdf --output "..\böcker\YOUR_FOLDER" --margin-mm 8` rebuilds a chosen book folder with a different margin. Replace YOUR_FOLDER with the actual folder name.

## Checks and troubleshooting

The script is specific to this edition and its two-page viewer. It checks the title, active page numbers, frame dimensions, motion, duplicate images and final forward-button state. It stops on an unexpected layout. If a browser update or a change to the reader causes an error, inspect the last saved view before retrying. Partial screenshots remain in the capture folder.

The supplied book was captured with the signed-in cloud browser using Playwright controls. The Python PDF builder ran on those exact files. The separate Windows capture implementation was exercised with a simulated reader. It has not been run on a Windows machine. No profile, cookies, or sign-in data are included.

## Optional verification

From the automation folder, use a Python environment with the test dependencies installed. These checks use the included images and a simulated reader. None requires a Polyglutt account. Run Python without optimization so assertions are enabled.

```powershell
python -m pip install -r requirements-test.txt
python check.py
python mock_test.py
python -m playwright install chromium
python fixture.py
```

- `check.py` checks the 17 landscape pages, image placement, duplex setting and exact JPEG bytes. Use `--render previews` to save a print preview of every page.
- `mock_test.py` replays page turns and checks that missing or repeated images leave a previously built PDF intact.
- `fixture.py` tests the browser capture against a simulated reader in headless Chromium. Set the optional CHROMIUM_PATH environment variable to use an existing Chromium executable.

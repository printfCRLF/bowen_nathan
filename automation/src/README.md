# Bowen Nathan · Polyglutt automation

Copy the block below into a fresh coding session, or ask the agent to read this file and follow the restart prompt. The Markdown and text copies contain the same instructions.

## System prompt for a new session

```text
You maintain the bowen_nathan book workflow. Work from the repository’s automation
directory. Start by reading this guide and vardag_3.csv. Use paths relative to the
checkout or an explicit output folder. Inspect the actual files with workflow.py
status before reporting progress. A completed historical batch does not mean the
files are on this computer.

The saved project is Swedish Polyglutt, category Vardag, reading level 3 through 3.
On 2026-12-21 the collection had 103 books, numbered 01–103, all completed.
Preserve each manifest number, title and filename even if the site changes order.
For a migration, restore the original PDFs from the user's existing ZIPs or loose
files and verify their checksums before proposing any fresh capture. For another
category, level or edition, create a separate manifest and destination. Never
silently reuse the Vardag numbering or replace existing work.

Use the visible reader only for books the user may reproduce. Let the user sign
in directly. Never put passwords, cookies or profiles in source, logs or Git.
Confirm the category, level, title, author and edition. Pause playback. Start at
the front cover, wait for each visible spread to settle, and continue until the
forward control is disabled. Compare the pages visually. Keep intentional blank
pages, repeated endpapers and activities. If a slider disagrees with the visible
pages, investigate before saving. Stop on missing artwork, obstructed edges,
changed layouts or an uncertain page turn. Never guess or fabricate a page.

Create one PDF per book, with one full spread per landscape A4 page. Preserve
aspect ratio and Swedish metadata. Center single covers at half-spread scale.
Use 5 mm margins, actual size and short-edge duplex. Review edges, order, final
spread and page count. Keep only the finished PDFs and any requested flat ZIPs.
Clean up temporary captures after review. Resume with the first missing title.
Report the verified range, remaining gaps, output paths and any review issues.
If the requested drive is unavailable, provide downloadable ZIPs instead.
Keep the code in automation. Do not commit book files or authentication data.
```

## Set up on another computer

Extract the ZIP into the **repository root**. It contains one `automation` directory. From a clone, start at the second step. Use Python 3.10 or later. These examples use Windows PowerShell. No administrator privileges or shell activation are needed.

```powershell
# Only for initial import. Skip this line when the folder is already in Git.
Expand-Archive -LiteralPath "$HOME\Downloads\bowen_nathan_automation.zip" -DestinationPath "C:\repos\bowen_nathan"
Set-Location "C:\repos\bowen_nathan\automation"
py -3 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-test.txt
& $py test_workflow.py
& $py workflow.py status
```

In a later shell, set `$py` again from the automation folder. On macOS or Linux use `python3 -m venv .venv` and replace `& $py` with `./.venv/bin/python`. The basic tests generate synthetic pages and skip the optional browser test. The browser download is unnecessary for restoring existing PDFs.

## Restore the finished collection

The 103 original PDFs total **1,645 landscape pages**. Keep the 11 book ZIPs or the loose PDFs in private storage separate from Git. The code bundle includes a catalogue with SHA-256 checksums, filenames, original archive names and PDF page counts. It contains no book pages.

Put the ZIPs together in a folder such as Downloads. Use their original names, starting with `vardag_niva_3.zip` for books 1–5. The status command lists which archives are needed. If you have individual PDFs instead, point `--source` to their folder.

```powershell
$out = "$HOME\Downloads\misc\nathan\böcker\vardag\niva_3"
& $py workflow.py restore --source "$HOME\Downloads" --output $out
& $py workflow.py verify --output $out --exact --render
```

The example output is also the default. Override it consistently if your home or Downloads folder is redirected. Restore checks each file before saving. It skips exact matches and stops on a conflict. With a partial collection, add `--first 51 --last 60` to both commands, for example. All ranges are inclusive. Rerunning after an interruption keeps verified work. If an existing file differs, inspect it or choose a separate empty output folder.

To create a new flat ZIP of any completed range, use an unused archive name.

```powershell
& $py workflow.py pack --first 51 --last 60 --output $out --archive "$HOME\Downloads\verified_51-60.zip"
```

The packer reopens the ZIP and compares its entries with the PDFs. For printing, choose landscape A4, actual size, one PDF page per side, duplex on the short edge and booklet mode off. Test the first two pages on one sheet.

## Start a fresh supervised capture

[Open Vardag with Nivå 3–3](https://app.polyglutt.se/categories/5BHc1Nt1v393LGWGhj8tN?filter=properties.readabilityMetrics.iltLevel:%5B3+TO+3%5D&source=filter_or_sort)

The earlier run used temporary browser automation. The portable reader is a reconstruction. It needs a person to choose each book and approve the contact sheet. It uses a fresh browser session for each command. It does not depend on the old chat, a cloud tab ID or a stored login.

```powershell
& $py -m playwright install chromium
$env:TEST_BROWSER = "1"
& $py test_workflow.py
Remove-Item Env:TEST_BROWSER
& $py workflow.py scan
$fresh = "$HOME\Downloads\vardag-new"
& $py workflow.py capture --first 1 --last 1 --output $fresh
& $py workflow.py verify --first 1 --last 1 --output $fresh --render
```

1. The optional scan compares the current category’s loaded button names to the historical manifest. Sign in, check the filter and scroll through the list. A missing button can mean lazy loading, a changed label or a changed catalogue. Review the differences. The scan never changes the CSV.
2. In capture mode, open the printed title in the same Chromium tab. Check the author and edition, pause narration, select the two-page view and return to the front cover. Hide the controls. Press Enter in the terminal and leave the browser alone while it advances.
3. Review every numbered image in the preview. Check text edges, margins and the last page. Type `SAVE` only if correct. A rejection or normal exception discards that book’s temporary images. Completed PDFs stay in place. If controls overlap an image, correct the view and retry. If the site layout changes, inspect the selectors in `reader.py` before proceeding.
4. To continue, rerun capture with a larger range, such as `--first 1 --last 5`, using the same output. It skips existing PDFs with matching title, page count and paper size. A fresh PDF may have different bytes. Reserve `--exact` for the December originals. Use `verify --render` and visual checks for new captures.

The reader checks visible frame sizes, consecutive stable images and the final navigation state. The original catalogue counts sometimes differed from the reader. Books 14 and 99 end on two-page spreads. Book 99’s slider stayed at zero on the first turn. Book 97 ends on plain yellow. Matching patterned endpapers can trigger repeat warnings. Investigate unexpected repeats before delivery.

## Files and limits

| File | Purpose |
| --- | --- |
| `workflow.py`, `vardag_3.csv` | Inventory, restore, verification, numbered batches and ZIP packaging |
| `reader.py`, `test_workflow.py` | Supervised browser capture, local simulated page turns and optional headless Chromium test |
| `package_vardag.py` | Original PDF builder, extended with a separate output directory for fresh captures |
| `sune.py`, `run.cmd`, `SUNE.md` | Original single-book Windows workflow for *Sune letar och letar* |
| `check.py`, `mock_test.py`, `fixture.py` | Legacy Sune JPEG check, replay and simulated browser. The first two need the original Sune bundle. |
| `requirements.txt`, `requirements-test.txt` | Runtime dependencies and extra test tools |

The legacy Sune commands use a sibling `böcker` directory in the checkout and keep screenshots. The separate historical Sune bundle contains the original JPEGs. Use `workflow.py` for normal Vardag runs. The low-level legacy packager expects zero-based `meta{index}.json` and `{index}-{spread}.jpg` captures and can overwrite historical outputs. The original batch screenshots were removed after verification.

## Git handoff

The automation folder’s ignore rules cover local environments, caches and temporary images inside it. Keep private inputs and outputs outside the checkout. If you use the legacy tools, exclude the sibling `böcker/` folder in the repository root as well. Stage only the automation folder and inspect the staged names before committing.

```powershell
Set-Location "C:\repos\bowen_nathan"
git add -- automation
git diff --cached --name-only
```

"""Supervised Playwright port of the historical interactive reader workflow."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import urlsplit

from PIL import Image
from playwright.sync_api import sync_playwright
import pymupdf as fitz

from package_vardag import build

CATEGORY = ("https://app.polyglutt.se/categories/5BHc1Nt1v393LGWGhj8tN"
            "?filter=properties.readabilityMetrics.iltLevel:%5B3+TO+3%5D&source=filter_or_sort")
FRAMES = ".readablePageLeft iframe, .readablePageRight iframe"


def state(page):
    return page.evaluate("""() => {
        const buttons = [...document.querySelectorAll('button[aria-label^="Page "]')];
        const current = buttons.flatMap((b,i) => b.getAttribute('aria-current')==='page' ? [i] : []);
        const next = document.querySelector('#chevron-right');
        const bar = document.querySelector('.top-toolbar');
        return {current, count:buttons.length, end:next?.disabled,
            busy:!!document.querySelector('.epub-container.animated'),
            bar:bar && bar.getBoundingClientRect().bottom > 1};
    }""")


def area(page, count):
    frames = page.locator(FRAMES)
    if frames.count() != count:
        return None
    boxes = []
    for i in range(count):
        body = frames.nth(i).content_frame.locator("body")
        box = body.bounding_box(timeout=4000)
        if not box or min(box["width"], box["height"]) < 200:
            return None
        boxes.append(box)
    boxes.sort(key=lambda box: box["x"])
    if count == 2:
        a, b = boxes
        if max(abs(a["x"]+a["width"]-b["x"]), abs(a["y"]-b["y"]),
               abs(a["height"]-b["height"]), abs(a["width"]-b["width"])) > 3:
            return None
    x, y = round(boxes[0]["x"]), round(boxes[0]["y"])
    right = round(boxes[-1]["x"] + boxes[-1]["width"])
    bottom = round(boxes[0]["y"] + boxes[0]["height"])
    vp = page.viewport_size
    if min(x,y) < 0 or right > vp["width"] or bottom > vp["height"]:
        raise RuntimeError("Artwork exceeds the window. Check zoom and two-page mode.")
    return dict(x=x, y=y, width=right-x, height=bottom-y)


def spread(page, index, last, count):
    expected = [0] if not index else list(range(index*2-1, index*2-1+count))
    prior = None
    deadline = time.monotonic()+22
    while time.monotonic() < deadline:
        page.wait_for_timeout(230)
        s = state(page)
        if s["busy"] or s.get("end") != (index == last):
            prior = None
            continue
        if s["count"] and s["current"] != expected:
            prior = None
            continue
        box = area(page, count)
        if not box:
            prior = None
            continue
        if s["bar"]:
            raise RuntimeError("Close the reader toolbar and start again at the cover.")
        vp = page.viewport_size
        page.mouse.move(vp["width"]//2, vp["height"]-20)
        data = page.screenshot(type="jpeg", quality=96, clip=box, caret="hide")
        if data == prior and state(page) == s:
            return data
        prior = data
    raise RuntimeError(f"Unconfirmed view {index+1}. Check the edition and visible page pair.")


def capture_book(page, row, work):
    """Start at the front. Irregular sliders are checked by image changes and review."""
    i = row["number"]-1
    last = row["pages"]-1
    page.locator(FRAMES).first.wait_for(state="visible", timeout=15000)
    page.locator("#chevron-right").wait_for(state="attached", timeout=10000)
    # Books 14 and 99 end with a complete spread.
    final_count = 2 if row["number"] in (14, 99) else 1
    seen = {}
    for k in range(last+1):
        count = 1 if k == 0 else final_count if k == last else 2
        if k:
            page.keyboard.press("ArrowRight")
            page.wait_for_timeout(500)
        data = spread(page, k, last, count)
        digest = hashlib.sha256(data).digest()
        if seen.get(digest) == k-1:
            raise RuntimeError(f"No visible change on turn {k}. Check the previous spread.")
        if digest in seen:
            print("Check repeated artwork on views", seen[digest]+1, k+1)
        seen[digest] = k
        with Image.open(io.BytesIO(data)) as im:
            im.verify()
        (work / f"{i}-{k}.jpg").write_bytes(data)
        print(f"View {k+1}/{last+1}", flush=True)
    metadata = dict(name=row["title"], author=row["author"],
                    pages=list(range(1, 2*last + final_count)))
    (work / f"meta{i}.json").write_text(json.dumps(metadata), encoding="utf-8")
    pdf, size = build(work, i+1, output=work, filename=row["filename"])
    if size != row["pages"]:
        raise ValueError("Unexpected PDF length")
    return pdf.read_bytes()


def review(context, data):
    preview = context.new_page()
    try:
        # A local, unsaved contact sheet. No artwork is transmitted to a server.
        images = []
        with fitz.open(stream=data, filetype="pdf") as doc:
            for n, page in enumerate(doc, 1):
                pix = page.get_pixmap(matrix=fitz.Matrix(.95,.95))
                jpg = base64.b64encode(pix.tobytes("jpg")).decode("ascii")
                images.append(f'<figure>{n}<br><img src="data:image/jpeg;base64,{jpg}"></figure>')
        preview.set_content("<title>Check every spread</title><style>body{background:#ccc}"
                            "figure{display:inline-block;margin:5px}img{width:45vw}</style>"
                            + "".join(images))
        preview.bring_to_front()
        return input("Check all views for gaps, arrows and cropped edges. Type SAVE to keep: ").strip() == "SAVE"
    finally:
        preview.close()


def scan(rows):
    """Compare visible catalogue buttons with the snapshot, without renumbering."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False, executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            page = browser.new_page(locale="sv-SE")
            page.goto(CATEGORY, wait_until="domcontentloaded", timeout=90000)
            print("Sign in directly, confirm Vardag / Nivå 3–3 and load all catalogue results.")
            input("Press Enter after scrolling through the full list. ")
            if urlsplit(page.url).path != urlsplit(CATEGORY).path:
                raise RuntimeError("Return to the filtered Vardag category first.")
            missing = []
            for row in rows:
                matches = page.get_by_role("button", name=row["title"], exact=True).count()
                if matches != 1:
                    missing.append(row["number"])
                    print("Review", row["number"], row["title"], "matching buttons", matches)
            print(len(rows)-len(missing), "unique title matches out of", len(rows))
            if missing:
                raise SystemExit("Check spelling, unloaded results, duplicate buttons or catalogue changes.")
        finally:
            browser.close()


def capture(rows, out):
    from workflow import publish, validate
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False, executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            ctx = browser.new_context(viewport={"width":1700,"height":1420}, locale="sv-SE")
            page = ctx.new_page()
            for row in rows:
                page.goto(CATEGORY, wait_until="domcontentloaded", timeout=90000)
                print(f"#{row['number']}  {row['title']}  /  {row['author']}")
                print("Sign in in Chromium. Open this book in this tab, pause narration,")
                print("show the front cover in two-page mode and hide the controls.")
                input("Check title, author and edition. Press Enter when ready, Ctrl+C to stop. ")
                u = urlsplit(page.url)
                if u.scheme != "https" or u.hostname != "app.polyglutt.se" or not u.path.startswith("/play/sv/"):
                    raise RuntimeError("Expected the Swedish Polyglutt reader in the same tab.")
                print("Reader:", page.title())
                if row["title"].casefold() not in page.title().casefold():
                    if input("Title differs. If this is the same edition, type its catalogue number: ").strip() != str(row["number"]):
                        raise RuntimeError("Title not confirmed.")
                with tempfile.TemporaryDirectory(prefix="vardag-") as tmp:
                    data = capture_book(page, row, Path(tmp))
                    validate(data, row, render=True)
                    if not review(ctx, data):
                        raise RuntimeError("Review rejected. No PDF saved for this title.")
                    publish(out / row["filename"], data)
                    print("Saved", row["filename"])
        finally:
            browser.close()

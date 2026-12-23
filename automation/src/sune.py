"""Capture the visible Polyglutt reader for Sune or rebuild its A4 PDF offline."""
from __future__ import annotations

import argparse
import hashlib
import io
import os
from pathlib import Path
import tempfile
import time

from PIL import Image
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

URL = "https://app.polyglutt.se/play/sv/n3YtTjeux7tTFqtKDMmtC"
TITLE = "Sune letar och letar"
SLUG = "niva_3_sune_letar_och_letar"
HOME = Path(__file__).resolve().parent.parent
BOOK = HOME / "böcker" / SLUG
VIEWS = [(0,), *((i, i + 1) for i in range(2, 32, 2)), (32,)]
PREVIEWS = "button.pp-slide[aria-current=page]"
FRAMES = ".readablePageLeft iframe, .readablePageRight iframe"


def validate_image(source, index, seen):
    """Reject missing, cropped, duplicate or empty views before printing."""
    with Image.open(source) as image:
        image.load()
        w, h = image.size
        if h < 450 or abs(w - len(VIEWS[index]) * h) > 3:
            raise ValueError(f"Unexpected dimensions for view {index + 1}: {w} x {h}")
        gray = image.convert("L")
        if gray.getextrema()[0] > 200 or gray.getextrema()[1] < 100:
            raise ValueError(f"Blank or obscured view {index + 1}")
        fingerprint = hashlib.sha256(gray.tobytes()).digest()
        if fingerprint in seen:
            raise ValueError(f"Repeated image at view {index + 1}")
        seen.add(fingerprint)
        return w, h


def make_pdf(folder: Path, margin=5.0):
    """Embed the original images in order. Only replace a PDF after a complete build."""
    folder = Path(folder)
    source = folder / "screenshots"
    dest = folder / (SLUG + ".pdf")
    seen, items = set(), []
    for i in range(len(VIEWS)):
        matches = [source / f"{i+1:03}.{ext}" for ext in ("jpg", "png")]
        matches = [p for p in matches if p.is_file()]
        if len(matches) != 1:
            raise ValueError(f"Expected one PNG or JPG numbered {i+1:03} in {source}")
        p = matches[0]
        items.append((p, *validate_image(p, i, seen)))
    width, height = landscape(A4)
    if not 0 <= margin <= 40:
        raise ValueError("Margin must be between 0 and 40 mm")
    side = min((width - 2 * margin * mm) / 2, height - 2 * margin * mm)
    with tempfile.NamedTemporaryFile(dir=folder, suffix=".pdf", delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        pdf = Canvas(str(temp), pagesize=(width, height), pdfVersion=(1, 7),
                     pageCompression=1)
        pdf.setTitle(TITLE)
        pdf.setAuthor("Tord Nygren")
        pdf.setCreator("Sune landscape print utility")
        pdf.setViewerPreference("Duplex", "DuplexFlipShortEdge")
        pdf.setViewerPreference("PrintScaling", "None")
        for i, (path, w, h) in enumerate(items):
            scale = min(side / h, len(VIEWS[i]) * side / w)
            dw, dh = scale * w, scale * h
            pdf.drawImage(str(path), (width-dw)/2, (height-dh)/2, dw, dh)
            key = f"view{i}"
            pdf.bookmarkPage(key)
            label = {0: "Framsida", 16: "Baksida"}.get(i, f"Sidor {2*i}–{2*i+1}")
            pdf.addOutlineEntry(label, key)
            pdf.showPage()
        pdf.save()
        os.replace(temp, dest)
    finally:
        temp.unlink(missing_ok=True)
    print(f"Saved {len(items)} landscape A4 pages in {dest}")
    return dest


def selected(page):
    return tuple(int(name.split()[-1]) for name in
                 page.locator(PREVIEWS).evaluate_all("els => els.map(e=>e.ariaLabel || e.getAttribute('aria-label'))"))


def wait_view(page, pages):
    """Wait for both the active thumbnails and the transition to finish."""
    page.wait_for_function("""expected => {
        const labels = Array.from(document.querySelectorAll('button.pp-slide[aria-current=page]'),
            el => Number(el.getAttribute('aria-label').split(' ').pop()));
        return labels.join(',') === expected.join(',') &&
            !document.querySelector('.epub-container.animated') &&
            document.querySelectorAll('.readablePageLeft iframe, .readablePageRight iframe').length === expected.length;
    }""", arg=list(pages), timeout=15000)
    page.wait_for_timeout(450)


def to_front(page):
    """Use the ordinary previous button if this account resumed partway through."""
    for _ in range(len(VIEWS)):
        current = selected(page)
        if current == (0,):
            return
        if current not in VIEWS:
            raise RuntimeError(f"Unexpected page layout {current}. Select the two-page view.")
        page.locator("#chevron-left").click(timeout=5000)
        wait_view(page, VIEWS[VIEWS.index(current)-1])
    raise RuntimeError("Could not return to cover")


def book_area(page, pages):
    # The outer EPUB iframe may extend well below the painted square page.
    # Measure each visible iframe body using viewport coordinates.
    frames = page.locator(FRAMES)
    boxes = []
    for j in range(len(pages)):
        frame = frames.nth(j).content_frame
        body = frame.locator("body")
        body.wait_for(state="visible", timeout=8000)
        body.evaluate("async body => {await body.ownerDocument.fonts.ready}")
        box = body.bounding_box()
        if not box or abs(box["width"] - box["height"]) > 2:
            raise RuntimeError(f"Unexpected page bounds on {pages}: {box}")
        boxes.append(box)
    x = round(min(b["x"] for b in boxes))
    y = round(min(b["y"] for b in boxes))
    width = round(max(b["x"]+b["width"] for b in boxes)) - x
    height = round(max(b["y"]+b["height"] for b in boxes)) - y
    vp = page.viewport_size
    if min(x, y) < 0 or x+width > vp["width"]+1 or y+height > vp["height"]+1:
        raise RuntimeError(f"Page {pages} does not fit the screen. Reset browser zoom to 100%.")
    return dict(x=x, y=y, width=min(width, vp["width"]-x), height=height)


def stable_capture(page, i, seen):
    pages = VIEWS[i]
    vp = page.viewport_size
    page.mouse.move(vp["width"] // 2, vp["height"] - 88)
    wait_view(page, pages)
    # The page indicator can advance before the visible page has finished turning.
    # Compare successive renders so we never save an in-progress flip.
    previous = None
    deadline = time.monotonic() + 18
    while time.monotonic() < deadline:
        if selected(page) != pages:
            raise RuntimeError("Page changed unexpectedly. Pause narration and try again.")
        if page.locator(".epub-container.animated").count():
            wait_view(page, pages)
            previous = None
            continue
        clip = book_area(page, pages)
        data = page.screenshot(type="png", clip=clip, scale="device", caret="hide")
        if previous == data and selected(page) == pages:
            validate_image(io.BytesIO(data), i, seen)
            return data
        previous = data
        page.wait_for_timeout(350)
    raise RuntimeError(f"View {pages} did not settle")


def capture_reader(page, folder, restore=True):
    """Capture only the visible page(s) using the live reader's controls."""
    page.locator(PREVIEWS).first.wait_for(state="attached", timeout=30000)
    if TITLE.casefold() not in page.title().casefold():
        raise RuntimeError("Wrong book. Open Sune letar och letar.")
    if page.locator("button.pp-slide").count() != 32:
        raise RuntimeError("Unexpected edition or preview count")
    to_front(page)
    shots = folder / "screenshots"
    shots.mkdir(parents=True, exist_ok=False)
    seen = set()
    for i, pages in enumerate(VIEWS):
        if i:
            page.locator("#chevron-right").click(timeout=8000)
        data = stable_capture(page, i, seen)
        (shots / f"{i+1:03}.png").write_bytes(data)
        print(f"{i+1:02}/17  Reader pages {pages}", flush=True)
    if not page.locator("#chevron-right").is_disabled():
        raise RuntimeError("Expected the end of the book on page 32")
    if restore:
        try:
            to_front(page)
        except Exception as exc:
            print(f"Saved all views but could not restore the cover: {exc}")


def capture(folder, scale):
    from playwright.sync_api import sync_playwright
    if folder.exists() and any(folder.iterdir()):
        raise FileExistsError(f"Refusing to overwrite {folder}. Choose a new --output folder.")
    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=False)
        try:
            context = browser.new_context(viewport={"width": 1700, "height": 1100},
                                          device_scale_factor=scale, locale="sv-SE")
            page = context.new_page()
            page.goto(URL, wait_until="domcontentloaded", timeout=90000)
            print("Sign in directly in Chromium if prompted. Wait for the book to open.")
            print("Pause narration and close the reader controls. Do not resize the window.")
            input("Press Enter here when the book is ready. ")
            if page.url.split("?")[0].split("#")[0].rstrip("/") != URL:
                page.goto(URL, wait_until="domcontentloaded", timeout=90000)
            capture_reader(page, folder)
        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["capture", "pdf"])
    parser.add_argument("--output", type=Path, help="Book folder containing screenshots/")
    parser.add_argument("--scale", type=int, choices=[1, 2], default=2)
    parser.add_argument("--margin-mm", type=float, default=5.0)
    args = parser.parse_args()
    folder = args.output or BOOK
    if args.action == "capture":
        if not args.output and folder.exists() and any(folder.iterdir()):
            folder = BOOK.with_name(SLUG + "_" + time.strftime("%Y%m%d_%H%M%S"))
        print(f"Capture destination: {folder}")
        capture(folder, args.scale)
    make_pdf(folder, args.margin_mm)


if __name__ == "__main__":
    main()

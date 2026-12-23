"""Portable Vardag level 3 runner. Only scan and capture use the website."""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path
import tempfile
import zipfile

import pymupdf as fitz

HERE = Path(__file__).resolve().parent
DEFAULT = Path.home() / "Downloads" / "misc" / "nathan" / "böcker" / "vardag" / "niva_3"


def catalog():
    with (HERE / "vardag_3.csv").open(encoding="utf-8-sig", newline="") as src:
        rows = list(csv.DictReader(src))
    for i, row in enumerate(rows, 1):
        for key in ("number", "pages"):
            row[key] = int(row[key])
        for key in ("archive", "filename"):
            name = row[key]
            if not name or Path(name).name != name or any(c in name for c in "/\\:"):
                raise ValueError(f"Bad filename at {i}")
        if row["number"] != i or not row["filename"].startswith(f"{i:02}_"):
            raise ValueError(f"Check catalogue order at {i}")
    if len(rows) != 103 or len({r["filename"] for r in rows}) != 103:
        raise ValueError("Expected 103 distinct titles in the historical manifest")
    return rows


def validate(data, row, exact=False, render=False):
    if exact and hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError(f"Original checksum mismatch for {row['filename']}")
    with fitz.open(stream=data, filetype="pdf") as doc:
        if len(doc) != row["pages"] or doc.metadata["title"] != row["title"]:
            raise ValueError(f"Unexpected title or page count in {row['filename']}")
        seen = {}
        for n, page in enumerate(doc, 1):
            if (abs(page.rect.width - 841.89) > .1 or
                    abs(page.rect.height - 595.276) > .1):
                raise ValueError(f"Page {n} is not A4 landscape in {row['filename']}")
            if render:
                pix = page.get_pixmap()
                if pix.digest in seen:
                    print(f"Review matching pages {seen[pix.digest]} and {n} in {row['filename']}")
                seen[pix.digest] = n


def publish(dest, data):
    """Exclusive creation protects even a file created after the preflight check."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb") as f:
        try:
            f.write(data)
            f.flush()
        except BaseException:
            f.close()
            dest.unlink(missing_ok=True)
            raise


def existing(folder, row, exact=False, render=False):
    path = folder / row["filename"]
    collisions = [p for p in folder.glob(f"{row['number']:02}_*.pdf") if p != path]
    if collisions:
        raise FileExistsError(f"Conflicting number: {collisions[0]}")
    if not path.exists():
        return False
    validate(path.read_bytes(), row, exact, render)
    return True


def restore(rows, source, folder):
    # Read only trusted manifest names. Never unpack arbitrary paths.
    for row in rows:
        if existing(folder, row, exact=True):
            continue
        name = row["filename"]
        path = source / name
        if path.is_file():
            data = path.read_bytes()
        else:
            with zipfile.ZipFile(source / row["archive"]) as z:
                if z.namelist().count(name) != 1:
                    raise ValueError(f"Expected one copy of {name}")
                data = z.read(name)
        validate(data, row, exact=True)
        publish(folder / name, data)
        print("Restored", name)


def pack(rows, folder, archive):
    if archive.exists():
        raise FileExistsError(archive)
    with tempfile.TemporaryDirectory() as work:
        candidate = Path(work) / "books.zip"
        with zipfile.ZipFile(candidate, "w", zipfile.ZIP_DEFLATED) as z:
            for row in rows:
                if not existing(folder, row):
                    raise FileNotFoundError(row["filename"])
                z.write(folder / row["filename"], row["filename"])
        with zipfile.ZipFile(candidate) as z:
            if z.testzip() or z.namelist() != [r["filename"] for r in rows]:
                raise ValueError("Archive verification failed")
            for name in z.namelist():
                if z.read(name) != (folder / name).read_bytes():
                    raise ValueError(f"Changed PDF: {name}")
        publish(archive, candidate.read_bytes())
    print("Saved", archive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["status", "restore", "verify", "pack", "scan", "capture"])
    parser.add_argument("--output", type=Path, default=DEFAULT, help="Individual PDF folder")
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=103)
    parser.add_argument("--source", type=Path, help="Folder of original ZIPs or loose PDFs")
    parser.add_argument("--archive", type=Path, help="New ZIP filename")
    parser.add_argument("--exact", action="store_true", help="Require original PDF checksums")
    parser.add_argument("--render", action="store_true", help="Render and flag matching pages")
    args = parser.parse_args()
    if not 1 <= args.first <= args.last <= 103:
        parser.error("Use an inclusive range within 1–103")
    rows = catalog()[args.first - 1:args.last]
    out = args.output.resolve()
    print("PDF folder", out)
    if args.command == "scan":
        from reader import scan
        scan(rows)
        return
    if args.command == "restore":
        if not args.source:
            parser.error("restore requires --source")
        restore(rows, args.source, out)
    elif args.command == "pack":
        name = f"vardag_niva_3_{args.first:02}-{args.last:02}.zip"
        pack(rows, out, args.archive or out.parent / name)
        return
    elif args.command == "capture":
        pending = [row for row in rows if not existing(out, row)]
        if pending:
            from reader import capture
            capture(pending, out)
    missing = []
    for row in rows:
        if not existing(out, row, args.exact, args.render):
            missing.append(row)
    print(f"{len(rows)-len(missing)}/{len(rows)} PDFs validated")
    if missing:
        print("First missing:", missing[0]["filename"])
        print("Required archives:", ", ".join(dict.fromkeys(r["archive"] for r in missing)))
        if args.command != "status":
            raise SystemExit(1)
    else:
        print(sum(r["pages"] for r in rows), "PDF pages")


if __name__ == "__main__":
    main()

import pymupdf as fitz, pypdf
from pathlib import Path
from sune import BOOK, SLUG
import argparse
parser = argparse.ArgumentParser(description="Check the original Sune print PDF and its 17 JPEGs.")
parser.add_argument("--render", type=Path, help="Optional directory for print preview images")
args = parser.parse_args()
if args.render:
    args.render.mkdir(parents=True, exist_ok=True)
p = BOOK / (SLUG + ".pdf")
reader=pypdf.PdfReader(p)
prefs=reader.trailer['/Root']['/ViewerPreferences'].get_object()
print(prefs)
assert prefs['/Duplex']=='/DuplexFlipShortEdge'
doc=fitz.open(p)
assert len(doc)==17
for n,page in enumerate(doc,1):
    assert page.rotation==0 and abs(page.rect.width-841.89)<0.02 and abs(page.rect.height-595.276)<0.02
    info,=page.get_image_info(xrefs=True)
    bbox=fitz.Rect(info['bbox'])
    assert min(bbox.x0,bbox.y0)>14.16 and abs(bbox.x0+bbox.x1-page.rect.width)<.02 and abs(bbox.y0+bbox.y1-page.rect.height)<.02
    original=(p.parent/'screenshots'/f'{n:03}.jpg')
    assert doc.extract_image(info['xref'])['image']==original.read_bytes()
    if args.render:
        px = page.get_pixmap(matrix=fitz.Matrix(1.7,1.7))
        px.save(str(args.render / f'print{n:02}.png'))
    print(n,info['width'],info['height'],round(info['width']*72/bbox.width,2))
print('All 17 embedded JPEGs match byte for byte')

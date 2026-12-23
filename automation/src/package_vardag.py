"""Package numbered spreads as landscape A4 PDFs and check the resulting archive.

Usage: python package_vardag.py INPUT_DIR FIRST LAST
Input files are meta{index}.json with name, author and pages (one item per
reader page), plus {index}-{spread}.jpg. Both indices are zero-based, with
spread 0 for the front cover. FIRST and LAST are one-based book numbers.
For a spread with an obstructed right margin, side-{index}-{spread}.jpg
can supply the unobstructed rightmost 64 pixels at the same height.
Optional metadata field back_clips is a list of [filename, left, top,
right, bottom, image_left, image_top] in pixels from the top left of
the cover. Each image must show the same cover at the same scale.
Dependencies: Pillow, PyMuPDF and reportlab.
"""
import json, sys, shutil, unicodedata, re, zipfile
from pathlib import Path
import pymupdf as fitz
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm

W,H=landscape(A4)
books=Path(__file__).resolve().parents[1]/'böcker'
dest=books/'vardag'/'niva_3'


def draw_detail(pdf, src, spec, x, y, w, h, scale):
    filename, left, top, right, bottom, ox, oy = spec
    if Path(filename).name != filename:
        raise ValueError('Expected an image from the input directory')
    with Image.open(src/filename) as detail:
        iw, ih = detail.size
    if not (0 <= left < right <= w and 0 <= top < bottom <= h
            and ox <= left and oy <= top and ox+iw >= right and oy+ih >= bottom):
        raise ValueError(f'Invalid crop for {filename}')
    pdf.saveState()
    area = pdf.beginPath()
    area.rect(x+left*scale, y+(h-bottom)*scale, (right-left)*scale, (bottom-top)*scale)
    pdf.clipPath(area, stroke=0, fill=0)
    pdf.drawImage(str(src/filename), x+ox*scale, y+(h-oy-ih)*scale, iw*scale, ih*scale)
    pdf.restoreState()

def build(src,number,output=None,filename=None):
    # The original CLI keeps its historical overrides. Portable capture
    # supplies a separate work directory and always uses the new images.
    legacy = output is None
    target = dest if legacy else Path(output)
    target.mkdir(exist_ok=True,parents=True)
    if legacy and number==16:
        old=books/'niva_3_sune_letar_och_letar'/'niva_3_sune_letar_och_letar.pdf'
        if old.exists():
            f=dest/'16_sune_letar_och_letar.pdf'
            shutil.copyfile(old,f)
            return f,17
    i=number-1
    m=json.loads((src/f'meta{i}.json').read_text(encoding='utf-8'))
    slug=re.sub('[^a-z0-9]+','_',unicodedata.normalize('NFKD',m['name'].lower()).encode('ascii','ignore').decode()).strip('_')
    f=target/(filename or f'{number:02}_{slug}.pdf')
    pages=len(m['pages'])
    last=pages//2
    pdf=Canvas(str(f),pagesize=(W,H),pageCompression=1,pdfVersion=(1,7))
    pdf.setTitle(m['name'])
    pdf.setAuthor(m.get('author') or '')
    pdf.setViewerPreference('Duplex','DuplexFlipShortEdge')
    pdf.setViewerPreference('PrintScaling','None')
    for n in range(last+1):
        p=src/f'{i}-{n}.jpg'
        with Image.open(p) as im:
            w,h=im.size
            im.load()
            color=im.getpixel((w//2,h//2))
        back=n==last and pages%2==0
        cover=n==0 or back
        scale=min((W-10*mm)/(w*2 if cover else w),(H-10*mm)/h)
        x,y=(W-w*scale)/2,(H-h*scale)/2
        pdf.bookmarkPage(str(n))
        pdf.addOutlineEntry('Framsida' if not n else 'Baksida' if back else f'Uppslag {n}',str(n))
        if legacy and m['name']=='Titta och lär – Autism och ADHD' and back:
            # Solid blue endpaper. Exclude the restart control on its lower edge.
            pdf.setFillColorRGB(*(v/255 for v in color))
            pdf.rect(x,y,w*scale,h*scale,fill=1,stroke=0)
        else:
            pdf.drawImage(str(p),x,y,w*scale,h*scale)
        side = f'side-{i}-{n}.jpg'
        if not cover and (src/side).exists():
            draw_detail(pdf, src, [side,w-50,0,w,h,w-64,0],x,y,w,h,scale)
        if back and 'back_clips' in m:
            for spec in m['back_clips']:
                draw_detail(pdf,src,spec,x,y,w,h,scale)
        elif legacy and i==20 and back:
            # Clip two views of the same cover where the reader overlay moved.
            for image,top,bottom in [('corner20.jpg',867,906),('base20.jpg',905,927)]:
                pdf.saveState()
                area=pdf.beginPath()
                area.rect(x+553*scale,y+(h-bottom)*scale,(w-553)*scale,(bottom-top)*scale)
                pdf.clipPath(area,stroke=0,fill=0)
                pdf.drawImage(str(src/image),x+548*scale,y,92*scale,116*scale)
                pdf.restoreState()
        pdf.showPage()
    pdf.save()
    return f,last+1

def pack(src,first,last):
    files=[build(src,number) for number in range(first,last+1)]
    archive=Path(f'vardag_niva_3_{first:02}-{last:02}.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for f,count in files:
            z.write(f,f.name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None and z.namelist()==[f.name for f,_ in files]
        for f,count in files:
            data=z.read(f.name)
            assert data==f.read_bytes()
            with fitz.open(stream=data,filetype='pdf') as doc:
                assert len(doc)==count
                seen={}
                for j,page in enumerate(doc):
                    assert abs(page.rect.width-W)<0.1 and abs(page.rect.height-H)<0.1
                    pix=page.get_pixmap(matrix=fitz.Matrix(1,1))
                    if pix.digest in seen:
                        print('Repeated view',seen[pix.digest],j+1)
                    seen[pix.digest]=j+1
                print(f.name,count)
    print(archive,archive.stat().st_size,sum(count for _,count in files),'pages')

if __name__=='__main__':
    pack(Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]))

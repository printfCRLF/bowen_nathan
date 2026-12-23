from pathlib import Path
import tempfile, io
from unittest.mock import MagicMock
from playwright.sync_api import Page, Locator, FrameLocator
import sune
from PIL import Image
files=sorted((sune.BOOK/'screenshots').glob('*.jpg'))
page=MagicMock(spec=Page)
page.title.return_value=sune.TITLE
page.viewport_size={'width':1363,'height':936}
i=4
turns=0
def click(delta):
    global i,turns
    i+=delta
    turns+=1
    assert 0<=i<=16
def locator(selector):
    loc=MagicMock(spec=Locator)
    if selector=='button.pp-slide':
        loc.count.return_value=32
    elif selector==sune.PREVIEWS:
        loc.evaluate_all.return_value=['Page '+str(p) for p in sune.VIEWS[i]]
    elif selector=='.epub-container.animated':
        loc.count.return_value=0
    elif selector in ['#chevron-left','#chevron-right']:
        loc.click.side_effect=lambda **kw:click(1 if selector.endswith('right') else -1)
        loc.is_disabled.return_value=i==16
    elif selector==sune.FRAMES:
        def nth(j):
            frame=MagicMock(spec=Locator)
            frame.content_frame=MagicMock(spec=FrameLocator)
            frame.content_frame.locator.return_value.bounding_box.return_value={'x':681.5 if i==0 or j else 0,'y':128,'width':681.5,'height':681.5}
            return frame
        loc.nth.side_effect=nth
    else:
        raise ValueError(selector)
    return loc
page.locator.side_effect=locator
def shot(clip,**kw):
    assert clip['y']==128 and clip['height']==682
    assert abs(clip['width']-681.5*len(sune.VIEWS[i]))<=1
    buf=io.BytesIO()
    with Image.open(files[i]) as im:
        im.save(buf,format="PNG")
    return buf.getvalue()
page.screenshot.side_effect=shot
with tempfile.TemporaryDirectory() as d:
    folder=Path(d)
    sune.capture_reader(page,folder)
    assert i==0 and turns==36 and page.screenshot.call_count==34
    pdf=sune.make_pdf(folder)
    orig=pdf.read_bytes()
    (folder/'screenshots/009.png').write_bytes((folder/'screenshots/008.png').read_bytes())
    try:
        sune.make_pdf(folder)
        raise AssertionError
    except ValueError as ex:
        assert 'Repeated' in str(ex)
    assert pdf.read_bytes()==orig
    (folder/'screenshots/009.png').unlink()
    try:
        sune.make_pdf(folder)
        raise AssertionError
    except ValueError as ex:
        assert '009' in str(ex)
    assert pdf.read_bytes()==orig
    print('Passed mock Playwright replay, cover return, PNG assembly, repeated and missing image tests')

from pathlib import Path
import tempfile, os
from playwright.sync_api import sync_playwright
from sune import capture_reader, make_pdf
from PIL import Image
with sync_playwright() as pw, tempfile.TemporaryDirectory() as d:
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"),headless=True)
    page=browser.new_page(viewport={"width":1700,"height":1100}, device_scale_factor=2)
    page.set_content("""<title>Sune letar och letar - Test</title>
<style>body{margin:0}.epub-container{display:flex;position:absolute;top:125px}iframe{display:block;width:850px;height:1100px;border:none}button{height:36px}</style>
<button id="chevron-left" onclick="turn(-1)">Left</button><button id="chevron-right" onclick="turn(1)">Right</button>
<section></section><div class="epub-container"></div>
<script>
let i=2;
let ctr=document.querySelector('section'),read=document.querySelector('.epub-container');
for(let j of [0,...Array.from({length:31},(_,i)=>i+2)])ctr.innerHTML+='<button class="pp-slide" aria-label="Page '+j+'">'+j+'</button>';
function turn(step){
i+=step;
let pages=i==0?[0]:i==16?[32]:[i*2,i*2+1];
document.querySelector('#chevron-left').disabled=i==0;
document.querySelector('#chevron-right').disabled=i==16;
for(let b of ctr.children){b.removeAttribute('aria-current'); if(pages.includes(+b.textContent))b.setAttribute('aria-current','page');}
read.classList.add('animated');read.innerHTML='';read.style.left=i==0?'850px':'0px';
setTimeout(()=>{
for(let j of pages){
let el=document.createElement('div');el.className=j===0||j%2?'readablePageRight':'readablePageLeft';let fr=document.createElement('iframe');fr.srcdoc='<body style="margin:0;height:850px;font-size:72px;background:#ffe">'+j+'</body>';el.append(fr);read.append(el);}
read.classList.remove('animated');
},130);}
turn(0)
</script>""")
    page.wait_for_selector('.readablePageLeft')
    capture_reader(page,Path(d))
    assert page.locator('#chevron-left').is_disabled()
    for f in (Path(d)/'screenshots').glob('*.png'):
        assert Image.open(f).size==((1700 if int(f.stem) in [1,17] else 3400),1700)
    make_pdf(Path(d))
    browser.close()
    print('Fixture including nonzero start, two-page turns and cover restoration passed')

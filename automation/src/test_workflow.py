"""Synthetic local tests. No account, book files or network required."""
import io
import hashlib
from PIL import Image
import os
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch, MagicMock

from playwright.sync_api import sync_playwright
from reader import capture_book, review
from workflow import catalog, existing, pack, publish, restore, validate

HTML = """<!doctype html><title>Synthetic reader</title>
<style>body{margin:0} iframe{display:block;width:380px;height:420px;border:none}
main{display:flex;position:absolute;top:50px}</style>
<button id="chevron-right">Next</button><section></section><main></main>
<script>
let i=0;
const double=DOUBLE_FINAL;
const section=document.querySelector("section");
const main=document.querySelector("main");
function show(){
  document.querySelector("button").disabled=i===2;
  const pages=i===0?[0]:(i===1?[1,2]:(double?[3,4]:[3]));
  section.innerHTML="";
  if (!double) for(let j=0;j<4;j++){
    const b=document.createElement("button");
    b.setAttribute("aria-label","Page "+j);
    if(pages.includes(j))b.setAttribute("aria-current","page");
    section.append(b);
  }
  main.innerHTML="";
  for(let n of pages){
    const div=document.createElement("div"), frame=document.createElement("iframe");
    div.className=n%2?"readablePageLeft":"readablePageRight";
    frame.srcdoc='<body style="margin:0;height:420px;background:#aee;font-size:64px">'+n+'</body>';
    div.append(frame); main.append(div);
  }
}
document.addEventListener("keydown",ev=>{if(ev.key==="ArrowRight" && i<2){i++;show()}});
show();
</script>"""


class WorkflowTest(unittest.TestCase):
    def test_inventory(self):
        rows = catalog()
        self.assertEqual(sum(r["pages"] for r in rows), 1645)
        self.assertEqual(len({r["archive"] for r in rows}), 11)

    def test_synthetic_turns(self):
        for number in [1, 14, 99]:
            row = dict(number=number, title="Åäö", author="Test",
                       filename=f"{number:02}_test.pdf", pages=3, archive=f"{number}.zip")
            with tempfile.TemporaryDirectory() as d:
                root = Path(d)
                page = MagicMock()
                page.viewport_size = {"width": 1000, "height": 700}
                turn = 0

                def advance(key):
                    nonlocal turn
                    self.assertEqual(key, "ArrowRight")
                    turn += 1

                def status(script):
                    indices = [[0], [1, 2], [3]][turn] if number == 1 else []
                    return dict(busy=False, end=turn == 2, count=4 if indices else 0,
                                current=indices, bar=False)

                def snap(**kwargs):
                    buf = io.BytesIO()
                    clip = kwargs["clip"]
                    Image.new("RGB", (clip["width"], clip["height"]),
                              (80+turn*50, 124, 180)).save(buf, "JPEG")
                    return buf.getvalue()

                page.keyboard.press.side_effect = advance
                page.evaluate.side_effect = status
                page.screenshot.side_effect = snap
                frames = page.locator.return_value
                frames.count.side_effect = lambda: 1 if turn == 0 or (turn == 2 and number == 1) else 2
                def frame(j):
                    f = MagicMock()
                    f.content_frame.locator.return_value.bounding_box.return_value = dict(
                        x=j*380, y=50, width=380, height=420)
                    return f
                frames.nth.side_effect = frame
                data = capture_book(page, row, root)
                self.assertEqual(turn, 2)
                self.assertEqual(page.screenshot.call_count, 6)
                row["sha256"] = hashlib.sha256(data).hexdigest()
                validate(data, row, exact=True, render=True)
                pack([row], root, root/row["archive"])
                (root/row["filename"]).unlink()
                target = root/"test böcker"
                restore([row], root, target)
                restore([row], root, target)
                self.assertTrue(existing(target, row, exact=True))
                with self.assertRaises(FileExistsError):
                    publish(target/row["filename"], b"replacement")
                with self.assertRaises(ValueError):
                    validate(data+b"x", row, exact=True)

    @unittest.skipUnless(os.getenv("TEST_BROWSER") == "1", "Set TEST_BROWSER=1 for Chromium")
    def test_local_reader_and_restore(self):
        with sync_playwright() as pw, tempfile.TemporaryDirectory() as d:
            root = Path(d)
            browser = pw.chromium.launch(headless=True, executable_path=os.getenv("CHROMIUM_PATH"))
            ctx = browser.new_context(viewport={"width":1000, "height":700})
            page = ctx.new_page()
            for double in (False, True):
                number = 14 if double else 1
                row = dict(number=number, title="Test bok", author="Test",
                           filename=f"{number:02}_test.pdf", pages=3, archive=f"{number}.zip")
                page.set_content(HTML.replace("DOUBLE_FINAL", str(double).lower()))
                data = capture_book(page, row, root)
                validate(data, row, render=True)
                with patch("builtins.input", return_value="SAVE"):
                    self.assertTrue(review(ctx, data))
                row["sha256"] = hashlib.sha256(data).hexdigest()
                pack([row], root, root/row["archive"])
                (root/row["filename"]).unlink()
                target = root/"test böcker"
                restore([row], root, target)
                restore([row], root, target)
                self.assertTrue(existing(target, row, exact=True))
                with self.assertRaises(FileExistsError):
                    publish(target/row["filename"], b"replacement")
                with self.assertRaises(ValueError):
                    validate(data+b"x", row, exact=True)
                with zipfile.ZipFile(root/row["archive"]) as z:
                    self.assertEqual(z.namelist(), [row["filename"]])
            browser.close()


if __name__ == "__main__":
    unittest.main()

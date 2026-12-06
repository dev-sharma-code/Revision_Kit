"""Optional Chromium smoke test. Install Playwright and Chromium to run."""
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with socket.socket() as s:
    s.bind(("127.0.0.1",0))
    port=s.getsockname()[1]
base=f"http://127.0.0.1:{port}"
with tempfile.TemporaryDirectory() as temp:
    env=dict(os.environ,DB_PATH=str(Path(temp)/"test.db"),AI_MODE="demo",ACCESS_CODE="")
    server=subprocess.Popen([sys.executable,"-m","uvicorn","backend.main:app","--host","127.0.0.1","--port",str(port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        direct=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(50):
            try:
                with direct.open(base+"/health",timeout=.25) as r: break
            except Exception: time.sleep(.15)
        else: raise RuntimeError("Test server did not start")
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None,args=["--no-sandbox","--no-proxy-server"])
            page=browser.new_page(viewport={"width":1280,"height":900},accept_downloads=True)
            errors=[]
            page.on("pageerror",lambda x:errors.append(str(x)))
            page.goto(base)
            expect(page.get_by_role("heading",name="Lecture-to-Revision Kit Generator.")).to_be_visible()
            if os.getenv("QA_IMAGES"): page.screenshot(path=os.getenv("QA_IMAGES")+"/home.png",full_page=True)
            page.get_by_role("button",name="Try a sample lecture").click()
            expect(page.get_by_label("Lecture text",exact=True)).to_have_value(__import__("re").compile("Causal masking"))
            page.get_by_role("button",name="Process lecture").click()
            expect(page.get_by_text("Lecture processed successfully.",exact=False).first).to_be_visible()
            page.locator('select[name="count"]').select_option("5")
            page.get_by_role("button",name="Generate Revision Kit").click()
            expect(page.get_by_role("heading",name="Attention in Neural Networks")).to_be_visible()
            page.get_by_role("button",name="Read the summary").click()
            page.get_by_role("button",name="Detailed",exact=True).click()
            expect(page.get_by_text("A causal mask prevents",exact=False).first).to_be_visible()
            page.locator('.tabs button[data-tab="cards"]').click()
            page.locator('.flashcard').click()
            expect(page.locator('.flashcard')).to_have_attribute('aria-pressed','true')
            page.locator('.tabs button[data-tab="quiz"]').click()
            for i in range(5):
                page.locator('.option').first.click()
                expect(page.locator('.option.correct')).to_be_visible()
                if i<4:page.get_by_role("button",name="Next").click()
            page.get_by_role("button",name="Submit quiz").click()
            expect(page.get_by_role("heading",name="Quiz results")).to_be_visible()
            expect(page.get_by_role("heading",name="Needs revision")).to_be_visible()
            page.locator('.tabs button[data-tab="exam"]').click()
            page.get_by_role("button",name="Reveal model answer").first.click()
            expect(page.locator('.answer-text')).to_be_visible()
            page.locator('.tabs button[data-tab="ask"]').click()
            page.get_by_label("Ask a lecture question").fill("What is the difference between soft and hard attention?")
            page.get_by_role("button",name="Ask →").click()
            expect(page.get_by_text("weighted combination",exact=False)).to_be_visible()
            page.locator('.citation').first.click()
            expect(page.locator('.citation blockquote').first).to_be_visible()
            page.get_by_label("Ask a lecture question").fill("What is the capital of France?")
            page.get_by_role("button",name="Ask →").click()
            expect(page.get_by_text("This information was not found in the uploaded lecture material.")).to_be_visible()
            with page.expect_download() as info:
                page.get_by_role("link",name="Download PDF").click()
            assert info.value.path().read_bytes().startswith(b"%PDF")
            page.reload()
            page.get_by_role("button",name="Attention in Neural Networks").click()
            page.locator('.tabs button[data-tab="quiz"]').click()
            expect(page.get_by_role("heading",name="Quiz results")).to_be_visible()
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if os.getenv("QA_IMAGES"): page.screenshot(path=os.getenv("QA_IMAGES")+"/mobile.png",full_page=True)
            assert not errors,errors
            browser.close()
    finally:
        server.terminate();server.wait(timeout=10)
print("Chromium smoke test passed")

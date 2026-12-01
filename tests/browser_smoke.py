"""Check the published path, a custom mobile query and a static saved result."""
import json
import os
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    name = json.loads((ROOT/'tool.json').read_text())['id']
    examples = json.loads((ROOT/'config/explorer.json').read_text())['examples']
    screenshots = ROOT/'browser-checks'
    screenshots.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp:
        (Path(tmp)/name).symlink_to(ROOT/'dist',target_is_directory=True)
        server = ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=tmp))
        Thread(target=server.serve_forever,daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/{name}/'
        try:
            with sync_playwright() as client:
                browser = client.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None)
                page = browser.new_page(viewport={'width':1280,'height':950})
                errors = []
                page.on('pageerror',lambda error: errors.append(str(error)))
                page.goto(url)
                page.wait_for_function("document.querySelector('#extra').options.length > 1")
                assert page.locator('#records tr').count()
                assert page.locator('#q').input_value() == examples[0]['q']
                page.screenshot(path=screenshots/'desktop.png')
                page.set_viewport_size({'width':390,'height':844})
                city = examples[-1]['city']
                page.locator('#city').select_option(city)
                page.wait_for_function("!document.querySelector('#coverage').textContent.includes('Loading')")
                page.locator('#q').fill('no-such-counter-or-tree')
                page.get_by_role('button',name='Search',exact=True).click()
                assert page.locator('#records tr').count()==0
                page.locator('#q').fill(examples[-1]['q'])
                page.get_by_role('button',name='Search',exact=True).click()
                page.wait_for_selector('#records tr')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.screenshot(path=screenshots/'mobile.png')
                saved=browser.new_context(java_script_enabled=False).new_page()
                saved.goto(url+'results/'+examples[-1]['slug']+'/')
                assert saved.locator('#records tr').count()>0
                assert saved.locator('h1').inner_text()==examples[-1]['title']
                assert not errors,errors
                saved.goto(url+'results/burrard-bridge-wet-dry-days/')
                assert saved.locator('tbody tr').count() > 0
                assert 'Vancouver Harbour CS' in saved.locator('main').inner_text()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()

if __name__=='__main__':
    main()

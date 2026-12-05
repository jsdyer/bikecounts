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
                assert page.locator('#site').input_value() == 'Macdonald Bridge Bikeway'
                assert 'Inbound' in page.locator('#channel option:checked').inner_text()
                assert page.locator('#site option').count()>2
                page.locator('#channel').select_option(label='Outbound')
                page.locator('#extra').select_option('2024')
                page.reload()
                page.wait_for_selector('#records tr')
                assert 'Outbound' in page.locator('#records tr').first.inner_text()
                assert '2024-' in page.locator('#records tr').first.inner_text()
                page.locator('#clear').click()
                page.wait_for_function("!document.querySelector('#site').value")
                page.locator('#city').select_option('vancouver')
                page.locator('#site').select_option('Burrard at Cornwall')
                assert page.locator('#records tr').count()
                assert 'Site-wide' in page.locator('#records tr').first.inner_text()
                page.screenshot(path=screenshots/'desktop.png')
                page.set_viewport_size({'width':390,'height':844})
                city = examples[-1]['city']
                page.locator('#city').select_option(city)
                page.wait_for_function("!document.querySelector('#coverage').textContent.includes('Loading')")
                page.locator('#q').fill('no-such-counter-or-tree')
                assert page.locator('#records tr').count()==0
                page.locator('#q').fill(examples[-1]['q'])
                page.wait_for_selector('#records tr')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.goto(url+'?city=montreal&q=100001753&year=2024')
                page.wait_for_function("document.querySelector('#site').value==='Notre-Dame'")
                assert '100001753' in page.locator('#records tr').first.inner_text()
                assert page.locator('#extra').input_value()=='2024'
                page.set_viewport_size({'width':320,'height':780})
                page.locator('#q').fill('brebeuf')
                page.locator('#site').select_option('Brébeuf / Rachel')
                assert not page.locator('#q').input_value()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=screenshots/'mobile.png')
                page.goto(url+'stations/')
                page.get_by_role('link',name='Notre-Dame',exact=True).click()
                page.wait_for_function("document.querySelector('#site').value==='Notre-Dame'")
                assert 'Notre-Dame Est' not in page.locator('#records').inner_text()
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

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
                page.locator('.views a').last.click()
                page.wait_for_selector('#monthly button')
                assert page.locator('#monthly button').count()==12
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.select_option('#year','2026')
                assert page.locator('#monthly button:enabled').count() > 0
                page.select_option('#year','2025')
                page.select_option('#align','season')
                page.select_option('#days','weekends')
                page.locator('#monthly button').first.click()
                assert 'Toronto · Jan 2025' in page.locator('#period').inner_text()
                assert 'Buenos Aires · Jul 2025' in page.locator('#period').inner_text()
                page.locator('#hours button').nth(14).click()
                page.locator('#later').click()
                assert '15:00' in page.locator('#hour-readout').inner_text()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=screenshots/'share-mobile.png')
                page.set_viewport_size({'width':1280,'height':960})
                page.reload()
                page.wait_for_selector('#hours button')
                assert '15:00' in page.locator('#hour-readout').inner_text()
                assert page.locator('#days').input_value()=='weekends'
                page.select_option('#metric','rate')
                assert 'Starts per reporting day' in page.locator('#monthly-label').inner_text()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                with page.expect_download() as info:
                    page.locator('#download').click()
                assert info.value.suggested_filename.endswith('weekends-season.csv')
                page.screenshot(path=screenshots/'share-desktop.png',full_page=True)
                page.locator('.views a').first.click()
                page.wait_for_selector('#site')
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

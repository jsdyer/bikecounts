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


def night_checks(page, url, screenshots):
    page.goto(url)
    page.locator('.night-invite').click()
    page.locator('#night-tool').wait_for()
    assert '#nights' in page.url
    totals = page.locator('#night-values a')
    for width in (320, 1280):
        page.set_viewport_size({'width':width,'height':930})
        assert totals.all_text_contents()==['2,520','1,353']
        assert '365 reported dates' in page.inner_text('#night-twist')
        assert 'occurred twice' in page.inner_text('#night-clock')
        assert page.locator('#night-bars button').count()==12
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.locator('#nights').screenshot(path=screenshots/f'nights-{width}.png')
        page.click('#night-back')
        assert totals.all_text_contents()==['385','1,602']
        assert 'at=23' in page.url and 'Nov 1, 2025' in page.inner_text('#night-values')
        page.reload()
        page.locator('#night-tool').wait_for()
        assert totals.all_text_contents()==['385','1,602']
        page.click('#night-forward')
        assert 'Nov 2, 2025' in page.inner_text('#night-values')
        page.click('#night-forward')
        assert 'combined' in page.inner_text('#night-twist')
        page.locator('#night-bars button').nth(8).click()
        assert totals.all_text_contents()==['293','881']
        page.locator('#night-presets button').nth(1).click()
        assert totals.all_text_contents()==['2,520','381']
        page.locator('#night-presets button').first.click()
    totals.first.click()
    assert page.locator('#night-files a').first.get_attribute('href').endswith('bikeshare-ridership-2025.zip')
    assert '2025-11-02 00:00' in page.inner_text('#night-files')
    page.reload()
    page.wait_for_selector('#night-files')
    assert '2025-11-02 00:00' in page.inner_text('#night-files')
    assert 'TOR202511010' in page.locator('#night-context a').nth(1).get_attribute('href')
    page.click('#night-pick summary')
    page.fill('#night-a','2025-03-08')
    page.locator('#night-bars button').nth(8).click()
    assert totals.first.inner_text()=='—'
    assert 'skipped' in page.inner_text('#night-clock')
    page.get_by_role('button',name='Two New Year’s Eves').click()
    assert totals.all_text_contents()==['73','189']
    assert '2026' in page.inner_text('#night-files')
    page.set_viewport_size({'width':320,'height':880})
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.set_viewport_size({'width':1280,'height':950})


def race_checks(page, url, screenshots):
    first = url+'#sprint=toronto&view=play'
    for width, height in ((320,568), (390,844), (1280,900)):
        page.set_viewport_size({'width':width, 'height':height})
        page.goto(url)
        page.locator('.sprint-link').click()
        q = page.locator
        picks = q('#sprint-picks button')
        picks.first.wait_for()
        assert page.url == first
        assert picks.last.evaluate('e=>e.getBoundingClientRect().bottom<=innerHeight-44')
        assert q('#sp-one').inner_text() == q('#sp-all').inner_text() == '?'
        page.screenshot(path=screenshots/f'sprint-{width}.png')
        picks.first.press('Enter')
        assert 'Correct!' in q('#sprint-result').inner_text()
        assert 'by 18' in q('#sprint-title').inner_text()
        assert q('#sp-matches button').count() == 3
        q('#sp-matches button').first.click()
        page.reload()
        q('#sp-all').wait_for()
        assert 'Jan 4' in q('#sp-day').inner_text()
        assert q('#sp-all').inner_text() == '5,267'
        q('#sp-later').click()
        assert q('#sp-one').inner_text() == '4,054'
        assert 'Whole day wins' in q('#sprint-title').inner_text()
        q('a[href="#sp-custom"]').click()
        q('#sp-date').select_option('2025-03-09')
        # Deliver a late details event just as a fast date selection finishes.
        q('#sp-custom').dispatch_event('toggle')
        assert q('#sp-date').input_value() == '2025-03-09'
        assert q('#sp-at option').count() == 23
        q('#sp-at').select_option('3')
        q('#sp-rival').select_option('2025-11-02')
        q('#sp-go').click()
        assert 'All 25 hours' in q('#sp-day').inner_text()
        assert 'date=2025-03-09' in page.url
        q('#sp-again').click()
        picks.last.click()
        q('#sp-next').click()
        assert page.url == first
        picks.first.click()
        q('#sp-next').click()
        picks.last.click()
        assert 'Exactly tied' in q('#sprint-title').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        q('#sprint a[href="#main"]').click()
        q('#sprint').wait_for(state='hidden')
        assert q('#city').is_visible()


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
                browser = client.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or os.getenv('CHROME_BIN') or None)
                page = browser.new_page(viewport={'width':1280,'height':950})
                errors = []
                page.on('pageerror',lambda error: errors.append(str(error)))
                race_checks(page,url,screenshots)
                night_checks(page,url,screenshots)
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
                page.locator('.views a').nth(1).click()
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
                page.locator('.views a').last.click()
                page.wait_for_selector('#leaders button',timeout=6000)
                page.goto(url+'journeys/?year=2025&station=7033&band=0&other=7059')
                page.wait_for_selector('#leaders button')
                assert page.locator('#routes b').all_inner_texts()[:2]==['49','628']
                assert 'Blue Jays' in page.locator('#pair-title').inner_text()
                assert 'network=bixi-toronto&station=' in page.locator('#dock a').get_attribute('href')
                page.screenshot(path=screenshots/'journeys-desktop.png',full_page=True)
                key=page.locator('#dock a').get_attribute('href').split('station=')[1].split('#')[0]
                stamp=page.evaluate('new Date().toISOString()')
                reading={'schema':'coolcode.dockdiary.v1','network':{'id':'bixi-toronto'},
                         'stations':{key:{'name':'Front St W / Blue Jays Way'}},
                         'captures':[{'capturedAt':stamp,'rows':[[key,3,7,stamp,True,True]]}]}
                page.route('**/dockdiary/data/bixi-toronto.json',lambda route:route.fulfill(
                    json=reading, headers={'Access-Control-Allow-Origin':'*'}))
                page.click('#dock button')
                page.wait_for_function("document.querySelector('#dock').innerText.includes('7 return spaces')",timeout=6000)
                with page.expect_download() as info:
                    page.locator('#download').click()
                assert info.value.suggested_filename=='toronto-2025-from-7033-morning.csv'
                page.click('#direction button[data-value=to]')
                assert page.locator('#routes b').all_inner_texts()[:2]==['628','49']
                page.click('#band button[data-value="1"]')
                page.reload()
                page.wait_for_selector('#leaders button')
                assert page.locator('#routes b').all_inner_texts()[:2]==['628','49']
                for width in (800,390,320):
                    page.set_viewport_size({'width':width,'height':850})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
                page.fill('#target','7059')
                page.click('#leaders button[data-id="7059"]')
                assert page.evaluate('document.activeElement.id')=='compare'
                page.screenshot(path=screenshots/'journeys-mobile.png',full_page=True)
                page.select_option('#edition','2026')
                page.wait_for_selector('#leaders button')
                assert '2026-' in page.locator('#readout').inner_text()
                page.fill('#find','nonexistent station')
                assert not page.locator('#answers').is_visible()
                page.fill('#find','#7033')
                page.wait_for_selector('#leaders button')
                assert page.locator('#station').input_value()=='7033'
                page.route('**/data/journeys/2025/*.json',lambda route:route.fulfill(json={}))
                page.goto(url+'journeys/?year=2025&station=7033')
                page.wait_for_function("document.querySelector('#state').textContent.includes('Could not verify')",timeout=6000)
                assert not page.locator('#answers').is_visible()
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

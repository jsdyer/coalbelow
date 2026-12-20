"""Exercise the application at a project subpath in Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / "dist", Path(temporary) / "example-tool")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=temporary))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
                page = browser.new_page(viewport={"width": 1280, "height": 1000})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.route("https://tile.openstreetmap.org/**", lambda route: route.abort())
                page.goto(f"http://127.0.0.1:{server.server_port}/example-tool/")
                page.wait_for_selector("#area option[value=Springhill]", state="attached")
                page.locator("#tile-notice").wait_for()
                page.unroute("https://tile.openstreetmap.org/**")
                tile = '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><rect width="256" height="256" fill="#cadfc9"/></svg>'
                page.route("https://tile.openstreetmap.org/**", lambda route: route.fulfill(content_type="image/svg+xml", body=tile))
                page.locator("#retry-tiles").click()
                page.wait_for_selector("img.leaflet-tile-loaded")
                assert page.locator("#tile-notice").is_hidden()
                assert "mapped features" in page.locator("#summary").inner_text()
                assert page.locator("#map svg path").count() > 0
                assert page.locator("#streets").is_checked()
                assert page.locator("#map .leaflet-tile").count() > 0
                page.locator("#streets").uncheck()
                assert page.locator("#map .leaflet-tile").count() == 0
                # The picker filters locally, leaves other records on the map,
                # and can step through separate segments with the same name.
                q = page.locator
                path_count = q("#map svg path").count()
                q("#find").fill("mccarthy")
                q("#find").press("Enter")
                expect(q("#detail")).to_contain_text("McCarthy")
                assert q("#map svg path").count() == path_count
                first = q("#feature").input_value()
                q("#next").click()
                assert q("#feature").input_value() != first
                q("#prev").click()
                expect(q("#feature")).to_have_value(first)
                expect(q("#prev")).to_be_disabled()
                q("#workings").uncheck()
                expect(q("#feature")).to_have_value(first)
                q("#fit").click()
                expect(q("#feature")).to_have_value(first)
                q("#seam").uncheck()
                expect(q("#find")).to_be_disabled()
                q("#restore").click()
                expect(q("#find")).to_have_value("")
                expect(q("#workings")).to_be_checked()
                expect(q("#seam")).to_be_checked()
                q("#find").fill(first)
                q("#next").click()
                expect(q("#detail")).to_contain_text(first)
                expect(q("#next")).to_be_disabled()
                q("#find").fill("no-such-feature-34774")
                expect(q("#feature")).to_be_disabled()
                expect(q("#matches")).to_have_text("0 matches")
                q("#streets").check()
                page.locator("#area").select_option("Donkin")
                expect(q("#find")).to_have_value("")
                page.locator("#feature").select_option(index=1)
                assert "Donkin" in page.locator("#detail").inner_text()
                page.locator("#workings").uncheck()
                assert "Workings outline" not in page.locator("#feature").inner_text()
                page.locator("#seam").uncheck()
                assert page.locator("#feature").is_disabled()
                assert "0 mapped features" in page.locator("#summary").inner_text()
                page.locator("#seam").check()
                page.locator("#workings").check()
                page.screenshot(path=str(screenshots / "desktop.png"), full_page=True)
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(screenshots / "mobile.png"), full_page=True)
                # A prefilled query must take effect when the deferred script starts.
                page.add_init_script('''{
                    const observer = new MutationObserver(() => {
                        const box = document.querySelector('input#search');
                        if (box) {
                            observer.disconnect();
                            box.value = 'springhill shaft coal';
                        }
                    });
                    observer.observe(document, {childList:true, subtree:true});
                }''')
                page.get_by_role('link',name='Browse abandoned mine opening records by county and locality').click()
                expect(q('#status')).to_contain_text('matching localit')
                expect(q('tbody tr:visible').first).to_contain_text('Springhill')
                page.locator('#search').fill('springhill  shaft COAL')
                expect(page.locator('tbody tr:visible').first).to_contain_text("Springhill")
                assert page.locator('tbody tr:visible').count() < page.locator('tbody tr').count()
                assert q(".scroll").evaluate("el => el.scrollWidth <= el.clientWidth")
                page.locator('#search').fill('no-such-record-34774')
                expect(page.locator('#status')).to_contain_text('No matching localities')
                page.get_by_role('link',name='Cumberland',exact=True).click()
                expect(page.get_by_role('heading',level=1)).to_contain_text('Cumberland County')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                assert not errors, errors
                browser.close()
            print("Browser checks passed: project subpath, data interaction and mobile layout")
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()

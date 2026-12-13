"""Browser smoke test for the public console on localhost."""

import os

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route(
        "https://api.github.com/**",
        lambda r: r.fulfill(
            json={
                "workflow_runs": [
                    {
                        "id": 123,
                        "run_number": 7,
                        "head_sha": "abcdef123",
                        "conclusion": "success",
                    }
                ]
            }
        ),
    )
    page.set_default_timeout(5000)
    page.goto("http://127.0.0.1:8787")
    page.wait_for_selector("#state.ok")
    assert "success" in page.inner_text("#runs")
    for width in [1280, 375]:
        page.set_viewport_size({"width": width, "height": 920})
        for tab in ["overview", "reliability", "infrastructure", "finops"]:
            page.click(f'a[href="#{tab}"]')
            page.wait_for_selector("#" + tab)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width,
                tab,
            )
            if os.getenv("ORBIT_SCREEN"):
                page.screenshot(path=f"/tmp/{tab}{width}.png", full_page=True)
    page.fill("#price0", "0.1")
    page.fill("#price1", "0.2")
    page.fill("#idle", "100")
    assert "73.00" in page.inner_text("#estimate")
    assert "10.00" in page.inner_text("#savings")
    page.fill("#idle", "740")
    assert "cannot exceed" in page.inner_text("#estimate")
    page.click("#theme")
    page.reload()
    page.wait_for_selector("html.light")
    page.click('a[href="#infrastructure"]')
    page.click("text=Grafana")
    assert "3000" in page.inner_text("#info")
    assert page.locator("#checks .ok").count() == 7
    page.click('a[href="#reliability"]')
    page.click("text=TIMEOUT")
    page.wait_for_selector('#result:has-text("budget exceeded")')
    page.fill("#query", "error")
    assert page.is_disabled("#csv")
    page.fill("#query", "200")
    with page.expect_download() as job:
        page.click("#csv")
    assert "timestamp_utc" in job.value.path().read_text()
    page.click('a[href="#overview"]')
    page.click('[data-window="86400"]')
    page.click('[data-key="ram"]')
    page.locator("#bars button").last.click()
    assert "MiB" in page.inner_text("#detail")
    assert page.pdf().startswith(b"%PDF")
    assert not errors, errors
    browser.close()
    print("All console checks passed")

"""Browser smoke test for the public console on localhost."""

import os

from playwright.sync_api import expect, sync_playwright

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
    page.click("#savePlan")
    page.reload()
    page.wait_for_selector("#state.ok")
    assert page.input_value("#price0") == "0.1"
    assert page.input_value("#idle") == "100"
    assert "restored" in page.inner_text("#planStatus")
    page.fill("#price0", "0.05")
    assert "36.50 less" in page.inner_text("#planComparison")
    page.fill("#fixed0", "50")
    assert "13.50 more" in page.inner_text("#planComparison")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.fill("#fixed0", "0")
    page.fill("#price0", "0.1")
    with page.expect_download() as job:
        page.click("#exportPlan")
    plan_bytes = job.value.path().read_bytes()
    page.fill("#price0", "0.8")
    page.set_input_files("#importPlan", {
        "name": "plan.json", "mimeType": "application/json", "buffer": plan_bytes,
    })
    expect(page.locator("#planStatus")).to_contain_text("Plan imported")
    expect(page.locator("#price0")).to_have_value("0.1")
    page.set_input_files("#importPlan", {
        "name": "broken.json", "mimeType": "application/json",
        "buffer": b'{"version":1,"values":{"hours":"bad"}}',
    })
    expect(page.locator("#planStatus")).to_contain_text("Could not import")
    assert page.input_value("#price0") == "0.1"
    page.fill("#idle", "740")
    assert not page.inner_text("#planComparison")
    assert "cannot exceed" in page.inner_text("#estimate")
    page.click("#savePlan")
    assert "Could not save" in page.inner_text("#planStatus")
    page.click("#theme")
    page.reload()
    page.wait_for_selector("html.light")
    page.click('a[href="#infrastructure"]')
    page.click("text=Grafana")
    assert "3000" in page.inner_text("#info")
    assert page.locator("#checks .ok").count() == 7
    page.click('a[href="#reliability"]')
    page.wait_for_selector("#sustainedAlerts:has-text(\"No pending or firing sustained alerts.\")")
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

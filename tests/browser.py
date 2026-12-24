"""Optional browser smoke check. Start the app first with a freshly built web/out."""

import os

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
    page = b.new_page(viewport={"width": 390, "height": 820})
    page.set_default_timeout(10000)
    page.goto(os.getenv("BASE_URL", "http://127.0.0.1:8000"))
    page.get_by_text("Something spicy").wait_for()
    page.evaluate("document.fonts.ready")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.get_by_label("Profile", exact=True).click()
    page.get_by_label("Close", exact=True).click()
    page.get_by_text("Something spicy").click()
    page.get_by_text("Yes, confirm", exact=True).wait_for()
    page.get_by_text("New chat").click()
    page.get_by_label("Ask Genie").fill("yes")
    page.get_by_label("Send", exact=True).click()
    page.get_by_text("no current preview", exact=False).wait_for()
    page.set_viewport_size({"width": 1366, "height": 830})
    page.get_by_text("Review order", exact=True).click()
    page.get_by_text("Yes, confirm", exact=True).click()
    page.get_by_text("Order placed for", exact=False).wait_for()
    page.get_by_text("Cancel order", exact=True).click()
    page.get_by_label("Orders", exact=True).click()
    page.get_by_text("cancelled", exact=True).first.wait_for()
    page.get_by_label("Close", exact=True).click()
    page.get_by_label("Explore", exact=True).click()
    page.get_by_placeholder("Dish or restaurant").fill("dosa")
    page.get_by_role("button", name="Add Masala Dosa").first.click()
    page.get_by_text("Added to cart", exact=True).first.wait_for()
    b.close()
    print("Browser smoke passed")

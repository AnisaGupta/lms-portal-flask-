import os
from pathlib import Path

from playwright.sync_api import sync_playwright


BASE_URL = os.environ.get("LMS_BASE_URL", "http://127.0.0.1:5001")


def main():
    out_dir = Path("screenshots")
    out_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        page.goto(f"{BASE_URL}/login", wait_until="networkidle")
        page.wait_for_timeout(250)
        page.screenshot(path=str(out_dir / "01-login.png"), full_page=True)

        page.fill('input[name="student_id"]', "23CS001")
        page.fill('input[name="password"]', "Student@123")
        page.click('button[type="submit"]')
        page.wait_for_url("**/dashboard", timeout=10_000)
        page.wait_for_timeout(350)
        page.screenshot(path=str(out_dir / "02-dashboard.png"), full_page=True)

        browser.close()


if __name__ == "__main__":
    main()


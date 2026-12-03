import asyncio
import csv
import email
import imaplib
import os
import random
import re
import string
import time
from urllib.parse import urlparse
from patchright.async_api import async_playwright

# --- CONFIGURATION ---
GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")  # 16-character Google App Password
PROXY_URL = os.getenv("PROXY_URL")  # e.g., http://0.0.0x.x.x:8080
CSV_FILE = "accounts.csv"
# ---------------------

def get_proxy_config():
    if not PROXY_URL:
        print("WARNING: PROXY_URL secret is not set. Running without proxy.")
        return None
    parsed = urlparse(PROXY_URL)
    config = {
        "server": f"{parsed.scheme}://{parsed.hostname}:{parsed.port}",
    }
    if parsed.username and parsed.password:
        config["username"] = parsed.username
        config["password"] = parsed.password
    return config

def generate_credentials():
    email_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
    target_email = f"class.{email_suffix}@mailmasker.com"

    first_char = random.choice(string.ascii_lowercase)
    rest_chars = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    username = first_char + rest_chars

    password = "Aayush1337"
    return target_email, username, password

def save_to_csv(target_email, username, password):
    file_exists = os.path.isfile(CSV_FILE)
    with open(CSV_FILE, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Email", "Username", "Password"])
        writer.writerow([target_email, username, password])
    print(f"Saved credentials to {CSV_FILE}!")

def fetch_otp_from_gmail(target_alias, timeout=90):
    """Polls Gmail via IMAP for the 6-digit OTP forwarded from Mail Masker."""
    print(f"Waiting for OTP email sent to {target_alias}...")
    start_time = time.time()

    while time.time() - start_time < timeout:
        try:
            mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
            mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
            mail.select("inbox")

            status, messages = mail.search(None, f'(TO "{target_alias}")')
            email_ids = messages[0].split()

            if email_ids:
                latest_email_id = email_ids[-1]
                _, msg_data = mail.fetch(latest_email_id, "(RFC822)")
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)

                body = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        content_type = part.get_content_type()
                        if content_type in ["text/plain", "text/html"]:
                            payload = part.get_payload(decode=True)
                            if payload:
                                body += payload.decode("utf-8", errors="ignore")
                else:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        body = payload.decode("utf-8", errors="ignore")

                clean_text = re.sub(r'<[^>]+>', ' ', body)
                matches = re.findall(r'\b\d{6}\b', clean_text)
                if matches:
                    mail.logout()
                    return matches[0]

            mail.logout()
        except Exception as e:
            print(f"IMAP check error (retrying): {e}")

        time.sleep(5)

    raise TimeoutError(f"OTP email for {target_alias} did not arrive within {timeout} seconds.")

async def run_registration(browser, run_number):
    target_email, username, password = generate_credentials()
    print(f"\n--- Starting Registration #{run_number} ---")
    print(f"Generated Email: {target_email}")
    print(f"Generated Username: {username}")

    proxy_config = get_proxy_config()
    context = await browser.new_context(
        no_viewport=True,
        proxy=proxy_config
    )
    page = await context.new_page()

    try:
        # Verify the proxy is routing through your phone's IP
        await page.goto("https://ipify.org", timeout=20000)
        print("Active External IP:", (await page.inner_text("body")).strip())

        await page.goto(
            "https://stake1036.com",
            wait_until="domcontentloaded",
            timeout=60000
        )

        register_btn = page.locator(
            'button[data-analytics="unauth-homepage-signup"], button:has-text("Register")'
        ).first

        await register_btn.wait_for(state="visible", timeout=30000)
        await register_btn.click()
        print("Clicked the Register button!")

        # Dismiss the "We Use Cookies" banner if it appears
        accept_cookies_btn = page.locator(
            '[data-testid="accept-cookies-consent"], button:has-text("Accept")'
        ).first
        try:
            await accept_cookies_btn.wait_for(state="visible", timeout=5000)
            await accept_cookies_btn.click()
            print("Clicked Accept Cookies!")
        except Exception:
            print("Cookie banner not visible or already dismissed.")

        # 1. Fill Email, Username, and Password
        email_input = page.locator('[data-testid="register-email-input"]')
        await email_input.wait_for(state="visible", timeout=15000)
        await email_input.fill(target_email)

        await page.locator('[data-testid="register-name-input"]').fill(username)
        await page.locator('[data-testid="register-password-input"]').fill(password)
        print(f"Filled email ({target_email}), username ({username}), and password!")

        # 2. Check the Terms of Service checkbox
        checkbox = page.locator('input[data-testid="register-terms-of-service-checkbox"]')
        await checkbox.dispatch_event("click")
        print("Checked Terms & Service box!")

        # 3. Click the Continue / Create Account button
        continue_btn = page.locator('[data-testid="register-form-step-1-continue-button"]')
        await continue_btn.scroll_into_view_if_needed()
        await continue_btn.click()
        print("Clicked Continue!")

        await page.wait_for_timeout(5000)

        # 4. Wait for "Verify & Play" button via data-testid / id "continue-setup"
        verify_play_btn = page.locator('[data-testid="continue-setup"], #continue-setup').first
        await verify_play_btn.wait_for(state="visible", timeout=30000)
        await verify_play_btn.click()
        print("Clicked Verify & Play!")

        # 5. Wait for the OTP input field to appear
        otp_input = page.locator('[data-testid="email-code"]')
        await otp_input.wait_for(state="visible", timeout=20000)

        # Save credentials to CSV BEFORE fetching OTP
        save_to_csv(target_email, username, password)

        # Automatically fetch OTP from Gmail in a background thread so browser doesn't freeze
        otp_code = await asyncio.to_thread(fetch_otp_from_gmail, target_email, 90)
        print(f"Fetched OTP Code: {otp_code}")

        await otp_input.fill(otp_code)
        print("Filled OTP code!")

        # 6. Click the Submit Email Code button
        submit_code_btn = page.locator(
            '[data-testid="modal"] button[type="submit"], button:has-text("Submit")'
        ).first
        await submit_code_btn.click()
        print("Clicked Submit Email Code!")

        await page.wait_for_timeout(5000)

    except Exception as e:
        print(f"Error or timeout on run #{run_number}:", e)
    finally:
        await page.screenshot(path="debug.png")
        await page.close()
        await context.close()
        print(f"Closed tab and Incognito session for run #{run_number}.")

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False
        )

        run_number = 1
        try:
            for i in range(1):
                await run_registration(browser, run_number)
                run_number += 1
                await asyncio.sleep(2)
        except KeyboardInterrupt:
            print("\nStopping loop...")
        finally:
            await browser.close()
            print("Browser closed.")

try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("\nScript exited.")
                

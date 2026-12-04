        # Verify the proxy is routing through your phone's IP
        await page.goto(
            "https://api.ipify.org?format=json",
            wait_until="domcontentloaded",
            timeout=30000
        )
        print("Active External IP:", (await page.inner_text("body")).strip())

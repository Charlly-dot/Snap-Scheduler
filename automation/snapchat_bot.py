"""
automation/snapchat_bot.py

Browser-automation layer built on Playwright. Talks to Snapchat Web
through the same UI a human would use — no private/unofficial APIs.

Important: this drives a real logged-in browser session. It relies on
a persistent browser profile so the user logs in once (including 2FA)
and the session is reused on subsequent runs, the same way a normal
browser would remember a login.

Note on Terms of Service: automating a social platform's web UI to send
messages typically falls outside that platform's acceptable-use policy.
This module is provided as requested for personal/portfolio use; running
it against a production account carries a real risk of the account being
flagged or suspended.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from playwright.sync_api import (
    BrowserContext,
    Page,
    Playwright,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

from config.settings import BROWSER_PROFILE_DIR, SNAPCHAT_WEB_URL
from utils.logger import get_logger

logger = get_logger("automation")

DEFAULT_NAV_TIMEOUT_MS = 30_000
DEFAULT_ACTION_TIMEOUT_MS = 15_000


@dataclass
class SendResult:
    success: bool
    error: Optional[str] = None


class SnapchatAutomationError(Exception):
    """Raised for automation failures that the caller should treat as a failed send."""


class SnapchatBot:
    """
    Drives Snapchat Web via Playwright using a persistent browser context so
    the login session survives across scheduled runs.

    Usage:
        bot = SnapchatBot(headless=False)
        bot.start()
        bot.wait_for_login()
        result = bot.send_message("Jordan", "Hey! Happy Friday.")
        bot.stop()
    """

    def __init__(self, headless: bool = False, profile_dir: Path = BROWSER_PROFILE_DIR,
                 retry_attempts: int = 3, retry_delay_seconds: int = 5) -> None:
        self.headless = headless
        self.profile_dir = profile_dir
        self.retry_attempts = retry_attempts
        self.retry_delay_seconds = retry_delay_seconds

        self._playwright: Optional[Playwright] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #
    def start(self) -> None:
        """Launch (or reuse) a persistent browser context."""
        logger.info("Launching browser (headless=%s)", self.headless)
        self._playwright = sync_playwright().start()
        self._context = self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(self.profile_dir),
            headless=self.headless,
            viewport={"width": 1280, "height": 900},
        )
        self._page = self._context.pages[0] if self._context.pages else self._context.new_page()
        self._page.set_default_timeout(DEFAULT_ACTION_TIMEOUT_MS)
        self._page.set_default_navigation_timeout(DEFAULT_NAV_TIMEOUT_MS)
        self._page.goto(SNAPCHAT_WEB_URL)

    def stop(self) -> None:
        logger.info("Closing browser context")
        try:
            if self._context:
                self._context.close()
        finally:
            if self._playwright:
                self._playwright.stop()
            self._context = None
            self._page = None
            self._playwright = None

    def is_running(self) -> bool:
        return self._page is not None

    # ------------------------------------------------------------------ #
    # Login
    # ------------------------------------------------------------------ #
    def wait_for_login(self, timeout_seconds: int = 120) -> bool:
        """
        Blocks until Snapchat Web shows a logged-in state (chat list visible)
        or the timeout elapses. On first run the user must scan/log in
        manually in the visible browser window.
        """
        assert self._page is not None, "Call start() first"
        logger.info("Waiting for Snapchat Web login (up to %ss)...", timeout_seconds)
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if self._is_logged_in():
                logger.info("Login detected.")
                return True
            time.sleep(2)
        logger.warning("Login was not detected before timeout.")
        return False

    def _is_logged_in(self) -> bool:
        assert self._page is not None
        try:
            # Look for the conversation/search list, a good proxy for "logged in".
            return self._page.locator('[data-testid="chat-list"], [aria-label="Search"]').count() > 0
        except Exception:
            return False

    # ------------------------------------------------------------------ #
    # Messaging
    # ------------------------------------------------------------------ #
    def send_message(self, recipient: str, message: str) -> SendResult:
        """Send `message` to `recipient`, retrying transient failures."""
        last_error = "Unknown error"
        for attempt in range(1, self.retry_attempts + 1):
            try:
                self._send_once(recipient, message)
                return SendResult(success=True)
            except SnapchatAutomationError as exc:
                last_error = str(exc)
                logger.warning("Attempt %s/%s failed for %s: %s",
                                attempt, self.retry_attempts, recipient, last_error)
                self._dismiss_unexpected_popups()
                time.sleep(self.retry_delay_seconds)
            except PlaywrightTimeoutError as exc:
                last_error = f"Timed out waiting for UI: {exc}"
                logger.warning("Attempt %s/%s timed out for %s", attempt, self.retry_attempts, recipient)
                time.sleep(self.retry_delay_seconds)

        logger.error("All attempts failed for %s: %s", recipient, last_error)
        return SendResult(success=False, error=last_error)

    def _send_once(self, recipient: str, message: str) -> None:
        assert self._page is not None, "Call start() first"
        page = self._page

        if not self._is_logged_in():
            raise SnapchatAutomationError("Not logged in to Snapchat Web.")

        self._open_recipient_conversation(recipient)
        self._type_and_send(message)

    def _open_recipient_conversation(self, recipient: str) -> None:
        page = self._page
        assert page is not None

        search_box = page.locator('[aria-label="Search"]').first
        try:
            search_box.click(timeout=DEFAULT_ACTION_TIMEOUT_MS)
            search_box.fill(recipient)
        except PlaywrightTimeoutError as exc:
            raise SnapchatAutomationError("Could not find the search box.") from exc

        result_locator = page.locator(f'text="{recipient}"').first
        try:
            result_locator.wait_for(state="visible", timeout=DEFAULT_ACTION_TIMEOUT_MS)
        except PlaywrightTimeoutError as exc:
            raise SnapchatAutomationError(f"No conversation found for '{recipient}'.") from exc

        result_locator.click()

        chat_input = page.locator('[data-testid="chat-input"], [contenteditable="true"]').first
        try:
            chat_input.wait_for(state="visible", timeout=DEFAULT_ACTION_TIMEOUT_MS)
        except PlaywrightTimeoutError as exc:
            raise SnapchatAutomationError("Conversation did not open in time.") from exc

    def _type_and_send(self, message: str) -> None:
        page = self._page
        assert page is not None

        chat_input = page.locator('[data-testid="chat-input"], [contenteditable="true"]').first
        chat_input.click()
        chat_input.fill(message)

        send_button = page.locator('[data-testid="send-button"], button[aria-label="Send"]').first
        try:
            send_button.wait_for(state="visible", timeout=DEFAULT_ACTION_TIMEOUT_MS)
            send_button.click()
        except PlaywrightTimeoutError:
            # Fall back to Enter, which sends in most chat UIs.
            chat_input.press("Enter")

        self._verify_sent(message)

    def _verify_sent(self, message: str) -> None:
        """Best-effort verification: confirm the input cleared and no error toast appeared."""
        page = self._page
        assert page is not None
        try:
            chat_input = page.locator('[data-testid="chat-input"], [contenteditable="true"]').first
            chat_input.wait_for(state="visible", timeout=5_000)
            current_text = chat_input.inner_text().strip()
            if current_text == message.strip():
                raise SnapchatAutomationError("Message still in the input box; send may have failed.")
        except PlaywrightTimeoutError:
            pass  # Input may have disappeared, which is fine.

        error_toast = page.locator('[role="alert"]')
        if error_toast.count() > 0:
            logger.warning("Detected an alert/toast after sending; treating as a possible failure.")

    def _dismiss_unexpected_popups(self) -> None:
        """Best-effort dismissal of cookie banners / update prompts / modals."""
        page = self._page
        if page is None:
            return
        for selector in ('button:has-text("Close")', 'button:has-text("Not now")',
                          'button:has-text("Dismiss")', '[aria-label="Close"]'):
            try:
                locator = page.locator(selector).first
                if locator.is_visible(timeout=1_000):
                    locator.click(timeout=1_000)
                    logger.debug("Dismissed popup via selector: %s", selector)
            except Exception:
                continue

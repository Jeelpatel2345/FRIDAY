
from __future__ import annotations

import webbrowser
from collections.abc import Mapping
from urllib.parse import urlsplit

from app.automation.models import ActionResult


class WebsiteLauncher:
    """Open approved HTTPS websites in the default browser."""

    APPROVED_HOSTS: frozenset[str] = frozenset({
        "www.youtube.com",
        "youtube.com",
        "www.google.com",
        "google.com",
        "web.whatsapp.com",
        "open.spotify.com",
        "www.instagram.com",
        "instagram.com",
        "code.visualstudio.com",
    })

    def __init__(self, browser=None) -> None:
        self.browser = browser if browser is not None else webbrowser

    def open_website(
        self,
        parameters: Mapping[str, object],
    ) -> ActionResult:

        if not isinstance(parameters, Mapping):
            return ActionResult(
                success=False,
                message="Invalid website parameters.",
            )

        url = parameters.get("url")

        if not isinstance(url, str) or not url.strip():
            return ActionResult(
                success=False,
                message="A valid website URL is required.",
            )

        url = url.strip()

        if (
            len(url) > 2048
            or "\\" in url
            or any(ord(ch) < 32 or ord(ch) == 127 for ch in url)
        ):
            return ActionResult(
                success=False,
                message="Only valid HTTPS website URLs are allowed.",
            )

        try:
            parsed = urlsplit(url)
            hostname = parsed.hostname

            if (
                parsed.scheme != "https"
                or not hostname
                or "@" in parsed.netloc
                or parsed.username
                or parsed.password
                or parsed.port not in (None, 443)
            ):
                return ActionResult(
                    success=False,
                    message="Only valid HTTPS website URLs are allowed.",
                )

            normalized_host = hostname.rstrip(".").lower()
            if normalized_host not in self.APPROVED_HOSTS:
                return ActionResult(
                    success=False,
                    message="This website is not approved by FRIDAY.",
                )

            opened = self.browser.open(url, new=2)

            if not opened:
                return ActionResult(
                    success=False,
                    message="The browser could not open the website.",
                )

            return ActionResult(
                success=True,
                message=f"Opened {hostname} successfully.",
                data={"url": url},
            )

        except (ValueError, webbrowser.Error):
            return ActionResult(
                success=False,
                message="Unable to open the requested website.",
            )

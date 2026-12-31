import unittest
from unittest.mock import ANY, Mock, patch

import guided
import sources


class GuidedTests(unittest.TestCase):
    def test_login_not_previewed(self):
        for url, content in [
            ("https://example.org/ar/login/", b"Login"),
            ("https://example.org/", b"<input type='password' value='private'>"),
            ("https://example.org/", b'<input autocomplete="one-time-code">'),
        ]:
            with patch.object(sources, "get", return_value=(content, "text/html", url)):
                r = sources.snapshot("web", "https://example.org/", [])
                self.assertTrue(r["login"])
                self.assertEqual(r["docs"], [])

    def test_foreign_page_and_login(self):
        page = Mock()
        for url in (
            "https://example.org/login",
            "https://id.example.org/",
            "http://example.org/",
        ):
            page.url = url
            self.assertTrue(guided.capture(page, "example.org")["waiting"])
        page.evaluate.assert_not_called()
        page.url = "https://example.org/"
        page.evaluate.return_value = {"login": True}
        self.assertTrue(guided.capture(page, "example.org")["waiting"])

    def test_session_bound(self):
        with patch.object(guided, "window", guided.Window("a", "https://example.org")):
            self.assertTrue(guided.command("b", "capture")["expired"])
            self.assertTrue(guided.command("b", "close")["expired"])
            self.assertFalse(guided.window.stop.is_set())
            self.assertTrue(guided.command("a", "close")["closed"])

    def test_both_sizes_and_redaction(self):
        page = Mock()
        page.url = "https://example.org/home?session=hidden"
        page.viewport_size = {"width": 1366, "height": 850}
        page.evaluate.side_effect = [
            dict(
                origin="https://example.org",
                path="/home",
                ready="complete",
                rows=["H1 Orders", "test@example.org", "123456"],
                width=w,
            )
            for w in (1366, 390)
        ]
        sample = guided.check_views(page, "example.org")["docs"][0]["text"]
        for k in ("Orders", "1366", "390"):
            self.assertIn(k, sample)
        for k in ("hidden", "test@example.org", "123456"):
            self.assertNotIn(k, sample)
        page.set_viewport_size.assert_called_with(page.viewport_size)

    @patch.object(guided.sys, "platform", "win32")
    def test_windows_prefers_edge(self):
        engine = Mock()
        guided.launch(engine)
        engine.chromium.launch.assert_called_once_with(
            channel="msedge", headless=False, chromium_sandbox=True, env=ANY
        )

    @patch.object(guided.sys, "platform", "win32")
    def test_windows_uses_chrome_without_edge(self):
        engine = Mock()
        engine.chromium.launch.side_effect = [RuntimeError(), "chrome"]
        self.assertEqual(guided.launch(engine), "chrome")
        self.assertEqual(engine.chromium.launch.call_args.kwargs["channel"], "chrome")

    @patch.object(guided.sys, "platform", "win32")
    def test_windows_can_still_use_cached_chromium(self):
        engine = Mock()
        engine.chromium.launch.side_effect = [RuntimeError(), RuntimeError(), "cached"]
        self.assertEqual(guided.launch(engine), "cached")
        engine.chromium.launch.assert_called_with(headless=False, chromium_sandbox=True, env=ANY)

    @patch.dict(guided.os.environ, OPENAI_API_KEY="example", XR_SIGNUP_KEY="example")
    def test_browser_environment(self):
        engine = Mock()
        guided.launch(engine)
        env = engine.chromium.launch.call_args.kwargs["env"]
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertNotIn("XR_SIGNUP_KEY", env)

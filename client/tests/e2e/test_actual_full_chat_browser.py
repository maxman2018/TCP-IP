"""Two real browsers -> Flask -> actual Type 3 TLS peer; disposable MySQL only."""
import os
from queue import Queue
from threading import Event, Thread
from time import monotonic
import unittest
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect
from server.deployment import RuntimeDatabase, CI_DB
from client.nonchat_runtime import LaunchSettings, run_service


@unittest.skipUnless(os.environ.get("TCPIP_TEST_MYSQL") == "1", "explicit disposable MySQL required")
class ActualFullChatBrowser(unittest.TestCase):
    def test_chat_candidate_dom_push_and_existing_services(self):
        self.assertEqual(os.environ.get("TCPIP_DB_NAME"), CI_DB)
        settings = LaunchSettings(RuntimeDatabase.from_env(), chat_enabled=True)
        stop, events, results = Event(), Queue(), []
        owner = Thread(target=lambda: results.append(run_service(settings, stop, events.put, disposable_ci=True)))
        owner.start()
        def cleanup():
            stop.set()
            owner.join(45)
            self.assertFalse(owner.is_alive(), "service owner did not stop")
            self.assertEqual(results, [0])
        self.addCleanup(cleanup)
        end = monotonic() + 40
        while True:
            event = events.get(timeout=max(.1, end - monotonic()))
            if event.code == "READY":
                base = f"http://127.0.0.1:{event.http_port}"
                break
            self.assertIn(event.code, ("PREPARE", "DATABASE_TCP", "HTTP", "STOPPING"))
            self.assertLess(monotonic(), end)
        accounts = ["chat_" + uuid4().hex for _ in range(2)]
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, timeout=30000)
            try:
                contexts, pages, errors = [], [], []
                for width, account in zip((1280, 375), accounts):
                    ctx = browser.new_context(viewport={"width": width, "height": 800})
                    ctx.route("**/*", lambda route: route.continue_()
                              if route.request.url.startswith(base + "/") else route.abort())
                    contexts.append(ctx)
                    page = ctx.new_page()
                    page.on("pageerror", lambda _error: errors.append("PAGE_ERROR"))
                    pages.append(page)
                    page.set_default_timeout(10000)
                    page.goto(base + "/ui")
                    expect(page.locator("#environment-notice")).to_have_attribute("data-chat", "true")
                    expect(page.locator("#auth-view")).to_contain_text("即時聊天室")
                    expect(page.locator("#auth-view")).not_to_contain_text("聊天室暫不開放")
                    expect(page.locator("#login-form button")).to_be_enabled()
                    for form, switch, label in (("register-form", "show-register", "測試帳號註冊完成"),
                                                ("login-form", "show-login", "TLS 登入成功")):
                        page.locator("#" + switch).click()
                        page.locator(f"#{form} [name=account]").fill(account)
                        page.locator(f"#{form} [name=password]").fill("synthetic-chat-browser")
                        page.locator(f"#{form} button").click()
                        expect(page.locator("#status")).to_have_text(label)
                    expect(page.locator("#overview")).to_contain_text("TCP/TLS 即時傳送訊息")
                    expect(page.locator("#overview")).not_to_contain_text("尚待 Server 整合")
                    page.locator('.sidebar-nav a[href="#chat"]').click()
                    expect(page.locator("#chat-form button")).to_be_disabled()
                    page.locator("#poll-start").click()
                    expect(page.locator("#chat-receive-state")).to_contain_text("TCP/TLS")
                    expect(page.locator("#chat-form button")).to_be_enabled()
                a, b = pages
                a.locator("#chat-online-refresh").click()
                expect(a.locator("#chat-online")).to_contain_text(accounts[1])
                a.locator("#chat-message").fill("中文即時 <b>語法</b>")
                a.locator("#chat-form button").click()
                expect(a.locator("#status")).to_contain_text("訊息已發送")
                for page in pages:
                    expect(page.locator("#chat-messages")).to_contain_text("中文即時 <b>語法</b>")
                    self.assertEqual(page.locator("#chat-messages b").count(), 0)
                    expect(page.locator("#chat-messages li").filter(has_text="中文即時")).to_have_count(1)
                b.locator('.sidebar-nav a[href="#knowledge"]').click()
                b.locator("#knowledge-form [name=query]").fill("TCP")
                b.locator("#knowledge-form button").click()
                expect(b.locator("#knowledge-result .knowledge-card").first).to_be_visible()
                b.locator('.sidebar-nav a[href="#chat"]').click()
                b.locator("#poll-start").click()
                expect(b.locator("#chat-messages")).to_contain_text("中文即時")
                a.locator("#logout").click()
                expect(a.locator("#auth-view")).to_be_visible()
                expect(b.locator("#chat-messages")).to_contain_text("left the chatroom")
                b.locator("#chat-online-refresh").click()
                expect(b.locator("#chat-online")).not_to_contain_text(accounts[0])
                b.locator("#poll-stop").click()
                expect(b.locator("#chat-receive-state")).to_have_text("已離開聊天室")
                expect(b.locator("#chat-form button")).to_be_disabled()
                expect(b.locator("#workspace-view")).to_be_visible()
                self.assertTrue(b.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
                self.assertEqual(errors, [])
            finally:
                browser.close()

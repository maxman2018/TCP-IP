"""ACC-001-A: real browser DOM against the disposable MySQL/TLS launcher, not Preview."""
import base64
import hashlib
import json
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
class ActualNonChatBrowser(unittest.TestCase):
    def test_nonchat_dom_and_independent_sessions(self):
        self.assertEqual(os.environ.get("TCPIP_DB_NAME"), CI_DB)
        settings = LaunchSettings(RuntimeDatabase.from_env())
        stop, events, results = Event(), Queue(), []
        owner = Thread(target=lambda: results.append(run_service(settings, stop, events.put, disposable_ci=True)))
        owner.start()

        def cleanup():
            stop.set()
            owner.join(45)
            self.assertFalse(owner.is_alive(), "service owner did not stop")
            self.assertEqual(results, [0], "service did not confirm clean stop")
        self.addCleanup(cleanup)

        past = []
        end = monotonic() + 40
        while True:
            event = events.get(timeout=max(0.1, end - monotonic()))
            past.append(event.code)
            if event.code == "READY":
                base = f"http://127.0.0.1:{event.http_port}"
                break
            self.assertIn(event.code, {"PREPARE", "DATABASE_TCP", "HTTP", "STOPPING"}, past)
            self.assertLess(monotonic(), end)

        account_a, account_b = ("browser_" + uuid4().hex for _ in range(2))
        password = "synthetic-browser-fixture"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, timeout=30000)
            try:
                def new_page(width):
                    context = browser.new_context(viewport={"width": width, "height": 800})
                    context.set_default_timeout(10000)
                    context.set_default_navigation_timeout(15000)
                    context.route("**/*", lambda route: route.continue_()
                                  if route.request.url.startswith(base + "/") else route.abort())
                    page = context.new_page()
                    errors = []
                    page.on("pageerror", lambda _err: errors.append("PAGE_ERROR"))
                    return context, page, errors

                a_ctx, a, a_errors = new_page(1280)
                b_ctx, b, b_errors = new_page(375)
                try:
                    def auth(page, form, account, secret):
                        page.locator("#show-register" if form == "register-form" else "#show-login").click()
                        page.locator(f"#{form} [name=account]").fill(account)
                        page.locator(f"#{form} [name=password]").fill(secret)
                        page.locator(f"#{form} button").click()

                    def module(page, ident):
                        page.locator(f'.sidebar-nav a[href="#{ident}"]').click()
                        expect(page.locator(f"#{ident}")).to_be_visible()
                        expect(page.locator(f'.sidebar-nav a[href="#{ident}"]')).to_have_attribute(
                            "aria-current", "page")

                    for page, account in ((a, account_a), (b, account_b)):
                        page.goto(base + "/ui")
                        expect(page.locator("#environment-notice")).to_have_attribute("data-peer", "true")
                        expect(page.locator("#login-form button")).to_be_enabled()
                        auth(page, "register-form", account, password)
                        expect(page.locator("#status")).to_have_text("測試帳號註冊完成")
                        auth(page, "login-form", account, password)
                        expect(page.locator("#status")).to_have_text("TLS 登入成功")
                        expect(page.locator("#workspace-view")).to_be_visible()
                        expect(page.locator("#login-form [name=password]")).to_have_value("")

                    module(a, "knowledge")
                    a.locator("#knowledge-form [name=query]").fill("TCP")
                    a.locator("#knowledge-form button").click()
                    expect(a.locator("#knowledge-result .knowledge-card").first).to_be_visible()
                    a.locator("#knowledge-result a[href='/ui/knowledge/tcpip-tls-001']").click()
                    expect(a).to_have_url(base + "/ui/knowledge/tcpip-tls-001")
                    expect(a.locator(".wiki-body")).to_contain_text("機密性")
                    expect(a.locator(".wiki-toc a")).to_have_count(4)
                    a.goto(base + "/ui/knowledge/python-asyncio-drain-001")
                    expect(a.locator(".wiki-toc a")).to_have_count(5)
                    expect(a.locator(".wiki-code")).to_contain_text("await writer.drain()")
                    expect(a.locator("#wiki-related + .wiki-links li")).to_have_count(1)
                    a.locator(".wiki-toc a").filter(has_text="程式範例").click()
                    expect(a).to_have_url(base + "/ui/knowledge/python-asyncio-drain-001#wiki-chapter-3")
                    a.locator(".wiki-back").click()
                    module(a, "knowledge")
                    a.get_by_role("link", name="開啟知識百科").click()
                    expect(a.locator(".wiki-entries article")).to_have_count(12)
                    a.locator(".wiki-sidebar").get_by_role("link", name="TCP/IP 網路技術").click()
                    expect(a.locator(".wiki-entries article")).to_have_count(9)
                    a.locator(".wiki-tabs").get_by_role("link", name="字詞索引").click()
                    a.locator(".wiki-index a").filter(has_text="UDP").click()
                    expect(a.locator(".wiki-entries article")).to_have_count(1)
                    a.locator(".wiki-back").click()
                    expect(a.locator("#workspace-view")).to_be_visible()

                    module(a, "password-tools")
                    plain, secret = "TCP/IP 測試 fixture", "Synthetic-1!"
                    result = a.locator("#crypto-result")

                    def action(op, text=None, key=None, mode=None, algo=None):
                        a.locator("#crypto-action").select_option(op)
                        if text is not None:
                            a.locator("#crypto-text").fill(text)
                        if key is not None:
                            a.locator("#crypto-secret").fill(key)
                        if mode is not None:
                            a.locator("#crypto-mode").select_option(mode)
                        if algo is not None:
                            a.locator("#crypto-algo").select_option(algo)
                        a.locator("#crypto-form button").click()
                        expect(a.locator("#status")).to_have_text("密碼學操作完成")

                    for mode in ("gcm", "cbc"):
                        action("encrypt", plain, secret, mode=mode)
                        encrypted = result.input_value()
                        self.assertEqual(json.loads(encrypted)["mode"], mode)
                        a.locator("#crypto-action").select_option("decrypt")
                        expect(a.locator("#crypto-text")).to_have_value(encrypted)
                        expect(a.locator("#crypto-secret")).to_have_value("")
                        expect(a.locator("#crypto-status")).to_contain_text("已帶入完整密文")
                        a.locator("#crypto-form button").click()
                        expect(a.locator("#crypto-status")).to_have_text("請輸入測試口令。")
                        a.locator("#crypto-secret").fill("incorrect-fixture")
                        a.locator("#crypto-form button").click()
                        expect(a.locator("#crypto-status")).to_contain_text("解密或驗證失敗")
                        expect(result).to_have_value("")
                        action("decrypt", encrypted, secret)
                        expect(result).to_have_value(plain)
                        expect(a.locator("#crypto-status")).to_have_text("密碼學操作完成")
                    # Manually pasted malformed and authenticated-but-tampered CBC
                    # data must produce visible local feedback, not a silent click.
                    a.locator("#crypto-text").fill("{invalid")
                    a.locator("#crypto-secret").fill(secret)
                    a.locator("#crypto-form button").click()
                    expect(a.locator("#crypto-status")).to_contain_text("密文格式")
                    expect(result).to_have_value("")
                    tampered = json.loads(encrypted)
                    tag = tampered["mac_tag"]
                    tampered["mac_tag"] = ("0" if tag[0] != "0" else "1") + tag[1:]
                    a.locator("#crypto-text").fill(json.dumps(tampered))
                    a.locator("#crypto-secret").fill(secret)
                    a.locator("#crypto-form button").click()
                    expect(a.locator("#crypto-status")).to_contain_text("解密或驗證失敗")
                    expect(result).to_have_value("")
                    action("decrypt", encrypted, secret)
                    expect(result).to_have_value(plain)
                    for mode in ("ctr", "ecb"):
                        action("encrypt", plain, secret, mode=mode)
                        envelope = result.input_value()
                        self.assertEqual(json.loads(envelope)["mode"], mode)
                        a.locator("#crypto-action").select_option("decrypt")
                        a.locator("#crypto-secret").fill(secret)
                        a.locator("#crypto-form button").click()
                        expect(a.locator("#crypto-status")).to_contain_text("無完整性驗證")
                        a.locator("#crypto-legacy").check()
                        a.locator("#crypto-secret").fill(secret)
                        a.locator("#crypto-form button").click()
                        expect(result).to_have_value(plain)
                        expect(a.locator("#crypto-status")).to_have_text("密碼學操作完成")
                    for algo in ("sha256", "sha512", "md5"):
                        action("hash", plain, algo=algo)
                        expect(result).to_have_value(hashlib.new(algo, plain.encode()).hexdigest())
                    action("base64_encode", plain)
                    encoded = base64.b64encode(plain.encode()).decode()
                    expect(result).to_have_value(encoded)
                    action("base64_decode", encoded)
                    expect(result).to_have_value(plain)
                    action("check_strength", key=secret)
                    self.assertIn("符合 4/4 項規則", result.input_value())
                    a.locator("#password-form [name=length]").fill("24")
                    a.locator("#password-form button").click()
                    expect(a.locator("#password-result")).not_to_be_empty()
                    self.assertEqual(len(a.locator("#password-result").inner_text()), 24)
                    module(a, "chat")
                    expect(a.locator("#chat")).to_contain_text("聊天室已由 Launcher 停用")
                    expect(a.locator("#chat-form")).to_be_hidden()
                    expect(a.locator("#poll-start")).to_be_hidden()
                    expect(a.locator("#crypto-result")).to_have_value("")
                    expect(a.locator("#crypto-text")).to_have_value("")
                    expect(a.locator("#crypto-status")).to_have_text("")

                    old = a_ctx.cookies()
                    a.locator("#logout").click()
                    expect(a.locator("#auth-view")).to_be_visible()
                    a_ctx.add_cookies(old)
                    a.reload()
                    expect(a.locator("#auth-view")).to_be_visible()

                    b.reload()
                    expect(b.locator("#workspace-view")).to_be_visible()
                    module(b, "knowledge")
                    b.locator("#knowledge-form [name=query]").fill("Python")
                    b.locator("#knowledge-form button").click()
                    expect(b.locator("#knowledge-result .knowledge-card").first).to_be_visible()
                    self.assertTrue(b.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
                    b.locator("#logout").click()
                    expect(b.locator("#auth-view")).to_be_visible()
                    self.assertEqual(a_errors + b_errors, [])
                finally:
                    a_ctx.close()
                    b_ctx.close()
            finally:
                browser.close()

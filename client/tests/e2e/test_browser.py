"""E2E-001：真實瀏覽器、HTTP 與隔離 TLS 合成服務。

不使用真實帳密、不探測同儕 Server、不保留含工作階段的 trace 或截圖。
由環境變數 E2E_BROWSER 選擇單一瀏覽器；缺少瀏覽器視為測試失敗。
"""
from contextlib import contextmanager, ExitStack
import os
import json
import faulthandler
import re
from threading import Thread
import unittest

from playwright.sync_api import sync_playwright, expect

from client.demo import demo_environment
from client.sim_demo import simulation_environment


@contextmanager
def stage(name):
    """固定階段名稱，不輸出 URL 參數、帳密或瀏覽器內容。"""
    print(f"E2E_STAGE begin {name}", flush=True)
    try:
        yield
    except BaseException:
        print(f"E2E_STAGE failed {name}", flush=True)
        raise
    else:
        print(f"E2E_STAGE end {name}", flush=True)


@contextmanager
def running(environment):
    """使用 OS 指派的本機埠；不啟動其他專案程序。"""
    with environment(0) as (http, directory):
        worker = Thread(target=http.serve_forever, kwargs={"poll_interval": 0.05})
        worker.start()
        try:
            yield f"http://127.0.0.1:{http.server_port}"
        finally:
            with stage("http.shutdown"):
                http.shutdown()
                worker.join(5)
            if worker.is_alive():
                raise RuntimeError("HTTP test server failed to stop")
    print("E2E_STAGE environment.closed", flush=True)
    if directory.exists():
        raise RuntimeError("temporary TLS directory was not cleaned")


class BrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.playwright = stack.enter_context(sync_playwright())
        name = os.getenv("E2E_BROWSER", "chromium")
        if name not in ("chromium", "firefox", "webkit"):
            raise ValueError("unsupported E2E_BROWSER")
        cls.browser = getattr(cls.playwright, name).launch(headless=True, timeout=30000)
        def close_browser():
            with stage("browser.close"):
                cls.browser.close()
        stack.callback(close_browser)
        expect.set_options(timeout=5000)
        print(f"E2E engine={name} version={cls.browser.version}", flush=True)

    def page(self, base, *, javascript=True, narrow=False, context=None):
        """每個使用者獨立 Cookie；拒絕測試頁意外請求其他網站。"""
        if context is None:
            context = self.browser.new_context(java_script_enabled=javascript,
                viewport={"width": 375 if narrow else 1280, "height": 800})
            def close_context():
                with stage("context.close"):
                    context.close()
            self.addCleanup(close_context)
            context.set_default_timeout(10000)
            context.set_default_navigation_timeout(15000)
            context.route("**/*", lambda route: route.continue_()
                          if route.request.url.startswith(base + "/") else route.abort())
        page = context.new_page()
        page.set_default_timeout(10000)
        page.set_default_navigation_timeout(15000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(errors, [], "browser JavaScript error"))
        return page

    @staticmethod
    def fill_auth(page, form, account, password):
        page.locator("#show-register" if form == "register-form" else "#show-login").click()
        page.locator(f"#{form} [name=account]").fill(account)
        page.locator(f"#{form} [name=password]").fill(password)
        page.locator(f"#{form} button").click()

    @staticmethod
    def expect_tools(page, enabled):
        """檢查 fieldset DOM 狀態及實際互動元件，而非容器 ARIA 群組。"""
        expect(page.locator("#tools")).to_have_js_property("disabled", not enabled)
        for selector in ("#knowledge-form button", "#chat-form button", "#poll-start",
                         "#poll-stop", "#password-form button", "#crypto-form button"):
            assertion = expect(page.locator(selector))
            if enabled:
                assertion.to_be_enabled()
            else:
                assertion.to_be_disabled()

    @staticmethod
    def open_module(page, name):
        page.locator(f'.sidebar-nav a[href="#{name}"]').click()
        expect(page.locator(f"#{name}")).to_be_visible()
        expect(page.locator(f"#{name} h2")).to_be_focused()
        expect(page.locator(f'.sidebar-nav a[href="#{name}"]')).to_have_attribute(
            "aria-current", "page")
        for other in ("overview", "knowledge", "chat", "password-tools"):
            if other != name:
                expect(page.locator(f"#{other}")).to_be_hidden()

    def sim_login(self, page, base, account="demo", password="demo"):
        page.goto(base + "/ui")
        expect(page.locator("#login-form button")).to_be_enabled()
        self.fill_auth(page, "login-form", account, password)
        expect(page.locator("#status")).to_have_text("合成登入成功")
        self.expect_tools(page, True)
        expect(page.locator("#login-form [name=password]")).to_have_value("")

    def test_formal_tls_login_logout_and_cookie_replay(self):
        """正式模板以 TLS demo 後端驗證；撤銷後重放舊 Cookie 仍失敗。"""
        with running(demo_environment) as base:
            page = self.page(base)
            page.goto(base + "/dashboard")
            expect(page).to_have_url(base + "/login")
            page.locator("#account").fill("demo")
            page.locator("#password").fill("demo")
            page.get_by_role("button", name="登入", exact=True).click()
            expect(page).to_have_url(base + "/dashboard")
            expect(page.get_by_text("你好，demo。")).to_be_visible()
            expect(page.get_by_role("button", name="尚未開放")).to_have_count(4)
            # Verify the HTTP boundary explicitly (including on Windows).
            asset = page.request.get(base + "/static/js/workspace_nav.mjs")
            try:
                self.assertEqual(asset.status, 200)
                self.assertTrue(asset.headers["content-type"].startswith("text/javascript"))
                self.assertEqual(asset.headers["x-content-type-options"], "nosniff")
            finally:
                asset.dispose()
            # The initial current link proves the deferred module has bound its
            # listeners; subsequent activation must not schedule native navigation.
            expect(page.locator('.sidebar-nav a[href="#overview"]')).to_have_attribute(
                "aria-current", "location")
            page.locator('.sidebar-nav a[href="#service-knowledge"]').click()
            expect(page).to_have_url(base + "/dashboard#service-knowledge")
            expect(page.locator('.sidebar-nav a[href="#service-knowledge"]')).to_have_attribute(
                "aria-current", "location")
            expect(page.locator('.sidebar-nav a[aria-current]')).to_have_count(1)
            page.evaluate("history.back()")
            expect(page).to_have_url(base + "/dashboard")
            expect(page.locator('.sidebar-nav a[href="#overview"]')).to_have_attribute(
                "aria-current", "location")
            page.evaluate("history.forward()")
            expect(page).to_have_url(base + "/dashboard#service-knowledge")
            expect(page.locator('.sidebar-nav a[href="#service-knowledge"]')).to_have_attribute(
                "aria-current", "location")
            old = page.context.cookies()
            page.get_by_role("button", name="登出", exact=True).click()
            expect(page).to_have_url(base + "/login")
            page.context.add_cookies(old)
            page.goto(base + "/dashboard")
            expect(page).to_have_url(base + "/login")

    def test_selection_feedback_and_initialization_retry(self):
        """Recovery repeats only the session GET; active state follows selection."""
        with running(simulation_environment) as base:
            page = self.page(base)
            methods = []

            def intercept(route):
                methods.append(route.request.method)
                if len(methods) == 1:
                    route.abort()
                else:
                    route.continue_()

            page.route("**/sim/api/session", intercept)
            page.goto(base + "/ui")
            expect(page.locator("#status")).to_contain_text("初始化失敗")
            expect(page.locator("#retry-init")).to_be_visible()
            page.locator("#retry-init").click()
            expect(page.locator("#login-form button")).to_be_enabled()
            expect(page.locator("#retry-init")).to_be_hidden()
            self.assertEqual(methods, ["GET", "GET"])
            page.locator("#show-register").click()
            expect(page.locator("#show-register")).to_have_attribute("aria-pressed", "true")
            expect(page.locator("#show-login")).to_have_attribute("aria-pressed", "false")
            expect(page.locator("#show-register")).to_have_css("background-color", "rgb(80, 201, 220)")
            page.locator("#theme-toggle").click()
            expect(page.locator("#show-register")).to_have_css("background-color", "rgb(8, 110, 131)")
            self.fill_auth(page, "login-form", "demo", "demo")
            expect(page.locator("#status")).to_have_text("合成登入成功")
            self.open_module(page, "chat")
            expect(page.locator('.sidebar-nav a[href="#chat"]')).to_have_css(
                "background-color", "rgb(8, 110, 131)")
            self.open_module(page, "password-tools")
            expect(page.locator('.sidebar-nav a[aria-current]')).to_have_count(1)

    def test_simulation_register_knowledge_password_and_reload(self):
        """窄視窗下透過真正 DOM 執行註冊、登入、查詢、密碼生成與重新載入。"""
        with running(simulation_environment) as base:
            page = self.page(base, narrow=True)
            page.goto(base + "/ui")
            expect(page.locator("#show-register")).to_be_enabled()
            expect(page.locator("#auth-view")).to_be_visible()
            expect(page.locator("#workspace-view")).to_be_hidden()
            expect(page.locator("#register-form")).to_be_hidden()
            expect(page.locator("#theme-toggle")).to_be_visible()
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            page.locator("#theme-toggle").click()
            expect(page.locator("html")).to_have_attribute("data-theme", "light")
            self.expect_tools(page, False)
            self.fill_auth(page, "register-form", "browser-peer", "synthetic-pass")
            expect(page.locator("#status")).to_have_text("合成帳號註冊完成")
            expect(page.locator("#register-form [name=password]")).to_have_value("")
            expect(page.locator("#login-form")).to_be_visible()
            expect(page.locator("#workspace-view")).to_be_hidden()
            self.fill_auth(page, "login-form", "browser-peer", "wrong-pass")
            expect(page.locator("#status")).to_have_text("操作失敗：SIM_AUTH")
            self.fill_auth(page, "login-form", "browser-peer", "synthetic-pass")
            self.expect_tools(page, True)
            expect(page.locator("#workspace-view")).to_be_visible()
            expect(page.locator("#auth-view")).to_be_hidden()
            expect(page.get_by_role("navigation", name="工作站導覽")).to_be_visible()
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
            expect(page.locator("#overview")).to_be_visible()
            self.open_module(page, "knowledge")
            page.locator("#knowledge-form [name=query]").fill("TCP")
            page.locator("#knowledge-form button").click()
            expect(page.locator("#knowledge-result")).to_contain_text("TCP")
            expect(page.locator("#knowledge-result .knowledge-card").first).to_be_visible()
            expect(page.locator("#knowledge-count")).to_have_text(re.compile(r"^共 [1-9][0-9]* 筆結果$"))
            link = page.locator("#knowledge-result a[href='/ui/knowledge/tcpip-tls-001']")
            expect(link).to_be_visible()
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
            link.click()
            expect(page).to_have_url(base + "/ui/knowledge/tcpip-tls-001")
            expect(page.locator(".wiki-body")).to_contain_text("機密性")
            page.locator(".wiki-back").click()
            self.expect_tools(page, True)
            self.open_module(page, "password-tools")
            expect(page.locator("#crypto-form")).to_be_visible()
            page.locator("#crypto-text").fill("synthetic TCP/IP")
            page.locator("#crypto-secret").fill("Synthetic fixture")
            page.locator("#crypto-form button").click()
            expect(page.locator("#crypto-result")).to_have_value(re.compile(r'"mode": "gcm"'))
            encrypted = page.locator("#crypto-result").input_value()
            page.locator("#crypto-action").select_option("decrypt")
            page.locator("#crypto-text").fill(encrypted)
            page.locator("#crypto-secret").fill("Synthetic fixture")
            page.locator("#crypto-form button").click()
            expect(page.locator("#crypto-result")).to_have_value("synthetic TCP/IP")
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
            page.locator("#password-form [name=length]").fill("24")
            page.locator("#password-form button").click()
            expect(page.locator("#password-result")).to_have_text(re.compile(r"^.{24}$"))
            password = page.locator("#password-result").inner_text()
            for category in (r"[a-z]", r"[A-Z]", r"[0-9]", r"[^a-zA-Z0-9]"):
                self.assertRegex(password, category)
            page.reload()
            self.expect_tools(page, True)
            expect(page.locator("html")).to_have_attribute("data-theme", "light")
            expect(page.locator("#password-tools")).to_be_visible()
            page.locator("#theme-toggle").click()
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            expect(page.locator("#password-result")).to_be_empty()
            self.open_module(page, "knowledge")
            page.go_back()
            expect(page.locator("#password-tools")).to_be_visible()
            page.evaluate("window.location.hash = '#unknown-module'")
            expect(page.locator("#overview")).to_be_visible()
            page.locator("#logout").click()
            expect(page.locator("#login-form button")).to_be_enabled()
            expect(page.locator("#auth-view")).to_be_visible()
            expect(page.locator("#workspace-view")).to_be_hidden()
            self.expect_tools(page, False)

    def test_sqlite_wiki_discovery_without_prespecified_query(self):
        """Browse and follow topics in the actual SQLite snapshot on a narrow screen."""
        with running(simulation_environment) as base:
            page = self.page(base, narrow=True)
            self.sim_login(page, base)
            self.open_module(page, "knowledge")
            page.get_by_role("link", name="開啟知識百科").click()
            expect(page).to_have_url(base + "/ui/knowledge")
            expect(page.locator(".wiki-entries article")).to_have_count(12)
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
            expect(page.locator(".wiki-catalog")).to_contain_text("共 24 個已審查條目")
            page.get_by_role("link", name="下一頁").click()
            expect(page.locator(".wiki-entries article")).to_have_count(12)
            expect(page.locator(".wiki-entries a[href='/ui/knowledge/tcpip-tls-001']").first).to_be_visible()
            page.get_by_role("link", name="上一頁").click()
            expect(page.locator(".wiki-entries article")).to_have_count(12)
            page.locator(".wiki-sidebar").get_by_role("link", name="TCP/IP 網路技術").click()
            expect(page.locator(".wiki-entries article")).to_have_count(9)
            category = page.locator(".wiki-sidebar").get_by_role("link", name="TCP/IP 網路技術")
            expect(category).to_have_attribute("aria-current", "page")
            expect(page.locator(".wiki-scope")).to_contain_text("TCP/IP 網路技術")
            page.locator(".wiki-tabs").get_by_role("link", name="字詞索引").click()
            expect(category).to_have_attribute("aria-current", "location")
            expect(page.locator(".wiki-tabs").get_by_role("link", name="字詞索引")).to_have_attribute(
                "aria-current", "page")
            page.locator(".wiki-index a").filter(has_text="UDP").click()
            expect(page.locator(".wiki-entries article")).to_have_count(1)
            page.locator(".wiki-entries h2 a").click()
            expect(page).to_have_url(base + "/ui/knowledge/tcpip-udp-001")
            expect(category).to_have_attribute("aria-current", "location")
            expect(page.locator(".wiki-body")).to_contain_text("資料報")
            expect(page.get_by_role("heading", name="參考來源")).to_be_visible()
            page.locator(".wiki-section").first.get_by_role("link").first.click()
            expect(page.locator(".wiki-article h1")).to_be_visible()
            page.locator(".wiki-sidebar").get_by_role("link", name="全部條目").click()
            page.locator("#wiki-query").fill("sqlite")
            page.get_by_role("button", name="搜尋", exact=True).click()
            expect(page.locator(".wiki-entries article")).to_have_count(4)
            page.get_by_role("link", name="清除篩選").click()
            expect(page.locator(".wiki-entries article")).to_have_count(12)
            page.locator("#theme-toggle").click()
            expect(page.locator("html")).to_have_attribute("data-theme", "light")
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))

    def test_two_users_chat_literal_text_and_stop(self):
        """雙瀏覽器工作階段、文字而非 HTML 渲染，以及停止輪詢的負向觀測。"""
        with running(simulation_environment) as base:
            a, b = self.page(base), self.page(base)
            self.sim_login(a, base)
            b.goto(base + "/ui")
            expect(b.locator("#show-register")).to_be_enabled()
            self.fill_auth(b, "register-form", "peer", "synthetic-pass")
            expect(b.locator("#status")).to_have_text("合成帳號註冊完成")
            self.fill_auth(b, "login-form", "peer", "synthetic-pass")
            self.expect_tools(b, True)
            self.open_module(a, "chat")
            self.open_module(b, "chat")
            # 無害的測試標記：若錯用 innerHTML，將建立 img 元素。
            marker = '<img src=x onerror="window.__e2e_marker=1">'
            a.locator("#chat-form [name=message]").fill(marker)
            a.locator("#chat-form button").click()
            expect(a.locator("#status")).to_have_text("訊息已發送")
            polls = []
            b.on("request", lambda request: polls.append(request.url)
                 if request.url.endswith("/sim/api/chat/poll") else None)
            b.locator("#poll-start").click()
            expect(b.locator("#chat-messages li")).to_have_text(["demo： " + marker])
            expect(b.locator("#chat-messages img")).to_have_count(0)
            self.assertIsNone(b.evaluate("window.__e2e_marker || null"))
            expect(b.locator("#chat-receive-state")).to_have_text("正在接收（合成）")
            expect(b.locator("#poll-start")).to_have_attribute("aria-pressed", "true")
            expect(b.locator("#poll-stop")).to_have_attribute("aria-pressed", "false")
            b.locator("#poll-start").click()
            expect(b.locator("#chat-messages li")).to_have_text(["demo： " + marker])
            b.locator("#poll-stop").click()
            expect(b.locator("#poll-start")).to_have_attribute("aria-pressed", "false")
            expect(b.locator("#poll-stop")).to_have_attribute("aria-pressed", "true")
            expect(b.locator("#chat-receive-state")).to_have_text("接收已停止")
            count = len(polls)
            # 負向測試：超過原 1.5 秒週期仍無下一筆請求。
            b.wait_for_timeout(1900)
            self.assertEqual(len(polls), count)
            b.locator("#chat-form [name=message]").fill("reply")
            b.locator("#chat-form button").click()
            expect(b.locator("#status")).to_have_text("訊息已發送")
            a.locator("#poll-start").click()
            expect(a.locator("#chat-messages li").last).to_have_text("peer： reply")
            b.locator("#poll-start").click()
            expect(b.locator("#chat-messages li").last).to_have_text("peer： reply")
            self.open_module(b, "overview")
            expect(b.locator("#chat-receive-state")).to_have_text("接收已停止")
            count = len(polls)
            b.wait_for_timeout(1900)
            self.assertEqual(len(polls), count)
            a.locator("#logout").click()
            self.expect_tools(a, False)
            expect(a.locator("#chat-messages")).to_be_empty()
            self.expect_tools(b, True)

    def test_knowledge_cards_literal_empty_and_reset(self):
        """合法合成結果以文字呈現；空結果清除卡片，reload 清除結果。"""
        with running(simulation_environment) as base:
            page = self.page(base, narrow=True)
            self.sim_login(page, base)
            self.open_module(page, "knowledge")
            marker = '<img src=x onerror="window.__e2e_marker=1">'
            items = [{"title": marker, "content": "第一行\\n第二行 " + marker}]
            def respond(route):
                route.fulfill(status=200, content_type="application/json",
                              body=json.dumps({"simulation": True, "ok": True,
                                               "data": {"items": items}}))
            page.route("**/sim/api/knowledge/search", respond)
            page.locator("#knowledge-query").fill("synthetic")
            page.locator("#knowledge-form button").click()
            expect(page.locator("#knowledge-result h4")).to_have_text(marker)
            expect(page.locator("#knowledge-result p")).to_contain_text(marker)
            expect(page.locator("#knowledge-result img")).to_have_count(0)
            self.assertIsNone(page.evaluate("window.__e2e_marker || null"))
            items.clear()
            page.locator("#knowledge-form button").click()
            expect(page.locator("#knowledge-count")).to_have_text("查無符合的資料")
            expect(page.locator("#knowledge-result")).to_be_empty()
            page.reload()
            self.expect_tools(page, True)
            expect(page.locator("#knowledge-count")).to_have_text("尚未查詢")
            expect(page.locator("#knowledge-result")).to_be_empty()

    def test_stale_tab_resyncs_without_replay(self):
        """同一瀏覽器另一分頁登出後，舊頁拒絕且同步登入狀態。"""
        with running(simulation_environment) as base:
            a = self.page(base)
            self.sim_login(a, base)
            b = self.page(base, context=a.context)
            b.goto(base + "/ui")
            self.expect_tools(b, True)
            a.locator("#logout").click()
            expect(a.locator("#login-form button")).to_be_enabled()
            sent = []
            b.on("request", lambda request: sent.append(request.url)
                 if request.url.endswith("/sim/api/password/generate") else None)
            self.open_module(b, "password-tools")
            b.locator("#password-form button").click()
            expect(b.locator("#login-form button")).to_be_enabled()
            self.expect_tools(b, False)
            expect(b.locator("#password-result")).to_be_empty()
            self.assertEqual(len(sent), 1)

    def test_malformed_operation_response_resyncs_without_replay(self):
        """合成異常 HTTP success 不可寫入 UI，僅同步目前 session、不重送 POST。"""
        with running(simulation_environment) as base:
            page = self.page(base)
            self.sim_login(page, base)
            sent = []
            def malformed(route):
                sent.append(route.request.method)
                route.fulfill(status=200, content_type="application/json",
                              body='{"simulation":true,"ok":true,"data":{"password":123}}')
            page.route("**/sim/api/password/generate", malformed)
            self.open_module(page, "password-tools")
            page.locator("#password-form button").click()
            expect(page.locator("#status")).to_have_text(
                "操作結果未確認：UI_RESPONSE；未重送原操作；合成工作階段已登入")
            expect(page.locator("#password-result")).to_be_empty()
            self.expect_tools(page, True)
            self.assertEqual(sent, ["POST"])

    def test_uncertain_post_recovery_only_get(self):
        """A failed recovery GET can be retried without repeating the original operation."""
        with running(simulation_environment) as base:
            page = self.page(base)
            self.sim_login(page, base)
            self.open_module(page, "chat")
            requests = []

            def fail_send(route):
                requests.append(route.request.method)
                route.abort()

            def fail_first_session(route):
                requests.append(route.request.method)
                if requests.count("GET") == 1:
                    route.abort()
                else:
                    route.continue_()

            page.route("**/sim/api/chat/send", fail_send)
            page.route("**/sim/api/session", fail_first_session)
            page.locator("#chat-message").fill("synthetic recovery")
            page.locator("#chat-form button").click()
            expect(page.locator("#retry-init")).to_be_visible()
            expect(page.locator("#status")).to_contain_text("未重送原操作")
            page.locator("#retry-init").click()
            expect(page.locator("#status")).to_have_text(
                "操作結果未確認：UI_NETWORK；未重送原操作；合成工作階段已登入")
            self.expect_tools(page, True)
            self.assertEqual(requests, ["POST", "GET", "GET"])

    def test_without_javascript_remains_disabled(self):
        """JS 未載入時不把測試帳密以 GET 傳送；原始表單 POST 僅拒絕。"""
        with running(simulation_environment) as base:
            with stage("nojs.context"):
                page = self.page(base, javascript=False)
            with stage("nojs.navigation"):
                page.goto(base + "/ui", timeout=15000)
            with stage("nojs.notice"):
                expect(page.locator("#nojs-notice")).to_be_visible()
                expect(page.locator("#workspace-view")).to_be_hidden()
                expect(page.locator("#theme-toggle")).to_be_hidden()
            with stage("nojs.login.disabled"):
                expect(page.locator("#login-form button")).to_be_disabled()
            with stage("nojs.register.disabled"):
                expect(page.locator("#register-form button")).to_be_disabled()
            with stage("nojs.fieldset.property"):
                # Firefox 停用 JS 時，to_have_js_property 的非同步比較可能無限等待。
                # 使用瀏覽器除錯介面的同步原生 DOM 讀取，不重新啟用頁面腳本。
                # 同時確認唯一 fieldset、原生布林 property 及原始 disabled 屬性。
                state = page.evaluate("""() => {
                    const nodes = document.querySelectorAll("#tools");
                    const element = nodes[0];
                    return {
                        count: nodes.length,
                        fieldset: element instanceof HTMLFieldSetElement,
                        disabled: element?.disabled === true,
                        attribute: element?.hasAttribute("disabled") === true
                    };
                }""")
                self.assertEqual(state, {
                    "count": 1, "fieldset": True, "disabled": True, "attribute": True,
                })
            for selector in ("#knowledge-form button", "#chat-form button", "#poll-start",
                             "#poll-stop", "#password-form button", "#crypto-form button"):
                with stage("nojs.tool." + selector):
                    expect(page.locator(selector)).to_be_disabled()
            with stage("nojs.forms"):
                for selector in ("#login-form", "#register-form", "#knowledge-form",
                                 "#chat-form", "#password-form", "#crypto-form"):
                    expect(page.locator(selector)).to_have_attribute("method", "post")
                    expect(page.locator(selector)).to_have_attribute("action", "/ui")
            with stage("nojs.post"):
                response = page.request.post(base + "/ui", timeout=10000,
                                             form={"account":"synthetic", "password":"synthetic"})
                try:
                    self.assertEqual(response.status, 405)
                    self.assertEqual(response.url, base + "/ui")
                finally:
                    response.dispose()
            with stage("nojs.url"):
                self.assertEqual(page.url, base + "/ui")


if __name__ == "__main__":
    # 獨立程序執行時提供不含變數值的堆疊診斷。
    faulthandler.dump_traceback_later(45, repeat=True)
    try:
        unittest.main(verbosity=2)
    finally:
        faulthandler.cancel_dump_traceback_later()

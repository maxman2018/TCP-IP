/** WEB-004：語意化測試頁的事件綁定，所有回應只當文字，不使用 innerHTML。 */
import {UiApi, ChatPoller} from "./ui_api.mjs";

const api = new UiApi("simulation");
const poller = new ChatPoller(api);
const el = id => document.getElementById(id);
const status = text => { el("status").textContent = text; };
let authenticated = false;
let ready = false;
let busy = false;

function refreshControls() {
  for (const id of ["register-form", "login-form"])
    el(id).querySelector("button").disabled = !ready || authenticated || busy;
  el("logout").disabled = !ready || !authenticated || busy;
  el("tools").disabled = !ready || !authenticated || busy;
}

function clearResults() {
  poller.stop();
  for (const id of ["knowledge-result", "chat-messages", "password-result"])
    el(id).replaceChildren();
}

function showError(err) {
  // 其他分頁登入/登出會輪替 CSRF；先清除舊畫面再重新同步，不重送操作。
  if ((err?.status === 401 && authenticated) || err?.code === "SIM_CSRF") {
    authenticated = false;
    clearResults();
    ready = false;
    // 過期後重新取得 CSRF；不重送原操作。
    void initialize();
  }
  status("操作失敗：" + (err?.code || "UI_ERROR"));
}

async function initialize() {
  try {
    const state = await api.session();
    authenticated = state.authenticated;
    ready = true;
    status(authenticated ? "合成工作階段已登入" : "合成環境就緒");
  } catch (err) {
    ready = false;
    status("初始化失敗：" + (err?.code || "UI_ERROR"));
  }
  refreshControls();
}

async function run(action) {
  if (busy || !ready) return;
  busy = true;
  refreshControls();
  try { await action(); }
  catch (err) { showError(err); }
  finally { busy = false; refreshControls(); }
}

function bind(id, handler) {
  el(id).addEventListener("submit", event => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    // 密碼欄位立即清除，避免在 UI 保留原始密碼。
    for (const field of form.querySelectorAll('input[type="password"]')) field.value = "";
    void run(() => handler(data));
  });
}

bind("register-form", async data => {
  await api.invoke("auth/register", {account: data.get("account"), password: data.get("password")});
  status("合成帳號註冊完成");
});
bind("login-form", async data => {
  await api.invoke("auth/login", {account: data.get("account"), password: data.get("password")});
  authenticated = true;
  clearResults();
  status("合成登入成功");
});
el("logout").addEventListener("click", () => void run(async () => {
  clearResults();
  await api.invoke("auth/logout");
  authenticated = false;
  ready = false;
  await initialize();
}));
bind("knowledge-form", async data => {
  const result = await api.invoke("knowledge/search", {query: data.get("query")});
  el("knowledge-result").textContent = JSON.stringify(result.items, null, 2);
  status("查詢完成");
});
bind("chat-form", async data => {
  await api.invoke("chat/send", {message: data.get("message")});
  el("chat-form").reset();
  status("訊息已發送");
});
el("poll-start").addEventListener("click", () => {
  if (!authenticated || busy || !ready) return;
  el("chat-messages").replaceChildren();
  poller.start((messages, gap) => {
    for (const message of messages) {
      const item = document.createElement("li");
      item.textContent = message.sender + "： " + message.message;
      el("chat-messages").append(item);
    }
    while (el("chat-messages").children.length > 100)
      el("chat-messages").firstElementChild.remove();
    if (gap) status("部分較舊訊息已被淘汰");
  }, showError);
});
el("poll-stop").addEventListener("click", () => poller.stop());
bind("password-form", async data => {
  el("password-result").textContent = "";
  const result = await api.invoke("password/generate", {
    length: Number(data.get("length")), categories: data.getAll("categories")
  });
  el("password-result").textContent = result.password;
  status("合成密碼已生成");
});
window.addEventListener("pagehide", () => { clearResults(); });
void initialize();

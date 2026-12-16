/** WEB-004 / TDR-001-B2：語意化合成頁；只呈現文字，隔離舊工作階段回應。 */
import {UiApi, ChatPoller} from "./ui_api.mjs";
import {createWorkspaceNavigation} from "./workspace_nav.mjs";

const api = new UiApi("simulation");
const poller = new ChatPoller(api);
const el = id => document.getElementById(id);
const navigation = createWorkspaceNavigation(el("workspace-view"), previous => {
  if (previous === "chat") poller.stop();
});
const status = text => { el("status").textContent = text; };
let authenticated = false;
let ready = false;
let busy = false;
let active = true;
let generation = 0;
const current = epoch => active && generation === epoch;

function setAuthMode(mode) {
  const login = mode !== "register";
  el("login-form").hidden = !login;
  el("register-form").hidden = login;
  el("show-login").setAttribute("aria-pressed", String(login));
  el("show-register").setAttribute("aria-pressed", String(!login));
  for (const id of ["login-form", "register-form"])
    for (const field of el(id).querySelectorAll('input[type="password"]')) field.value = "";
}

function refreshControls() {
  el("auth-view").hidden = !active || (ready && authenticated);
  el("workspace-view").hidden = !active || !ready || !authenticated;
  navigation.setEnabled(active && ready && authenticated);
  for (const id of ["show-login", "show-register"])
    el(id).disabled = !active || !ready || authenticated || busy;
  for (const id of ["register-form", "login-form"])
    el(id).querySelector("button").disabled = !active || !ready || authenticated || busy;
  el("logout").disabled = !active || !ready || !authenticated || busy;
  el("tools").disabled = !active || !ready || !authenticated || busy;
}

function clearResults() {
  poller.stop();
  for (const id of ["knowledge-result", "chat-messages", "password-result"])
    el(id).replaceChildren();
}

function showError(err, epoch, operation = false) {
  if (!current(epoch) || err?.code === "UI_STALE" || err?.name === "AbortError") return;
  const code = err?.code || "UI_ERROR";
  if ((err?.status === 401 && authenticated) || code === "SIM_CSRF" ||
      code === "SIM_ALREADY_AUTHENTICATED") {
    void initialize("工作階段已變更；未重送原操作");
    return;
  }
  if (operation && (["UI_TIMEOUT", "UI_NETWORK", "UI_RESPONSE", "SIM_TRANSPORT"].includes(code) ||
      (code === "UI_HTTP" && err.status >= 500))) {
    // POST 可能已執行；僅重新 GET 狀態，不把逾時當成未執行，也不自動重送。
    void initialize("操作結果未確認：" + code + "；未重送原操作");
    return;
  }
  status("操作失敗：" + code);
}

async function initialize(reason = "") {
  const epoch = ++generation;
  setAuthMode("login");
  authenticated = false;
  ready = false;
  busy = false;
  clearResults();
  refreshControls();
  status("正在初始化");
  try {
    const state = await api.session();
    if (!current(epoch)) return;
    authenticated = state.authenticated;
    ready = true;
    const label = authenticated ? "合成工作階段已登入" : "合成環境就緒";
    status(reason ? reason + "；" + label : label);
  } catch (err) {
    if (!current(epoch)) return;
    ready = false;
    status((reason ? reason + "；" : "") + "初始化失敗：" + (err?.code || "UI_ERROR"));
  }
  refreshControls();
}

async function run(operation, args, onSuccess) {
  if (!active || busy || !ready) return;
  const epoch = generation;
  busy = true;
  refreshControls();
  try {
    const result = await api.invoke(operation, args);
    if (current(epoch)) onSuccess(result);
  } catch (err) {
    showError(err, epoch, true);
  } finally {
    if (current(epoch)) {
      busy = false;
      refreshControls();
    }
  }
}

function bind(id, operation, argumentsFor, onSuccess) {
  el(id).addEventListener("submit", event => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    for (const field of form.querySelectorAll('input[type="password"]')) field.value = "";
    if (!active || !ready || busy) return;
    void run(operation, argumentsFor(data), onSuccess);
  });
}

const credentials = data => ({account:data.get("account"), password:data.get("password")});
for (const [id, mode] of [["show-login", "login"], ["show-register", "register"]]) {
  el(id).addEventListener("click", () => {
    if (active && ready && !authenticated && !busy) setAuthMode(mode);
  });
}
bind("register-form", "auth/register", credentials, () => {
  setAuthMode("login");
  status("合成帳號註冊完成");
});
bind("login-form", "auth/login", credentials, () => {
  authenticated = true;
  navigation.home();
  clearResults();
  status("合成登入成功");
});
el("logout").addEventListener("click", () => {
  if (!active || !ready || busy || !authenticated) return;
  clearResults();
  void run("auth/logout", {}, () => { void initialize(); });
});
bind("knowledge-form", "knowledge/search", data => ({query:data.get("query")}), result => {
  el("knowledge-result").textContent = JSON.stringify(result.items, null, 2);
  status("查詢完成");
});
bind("chat-form", "chat/send", data => ({message:data.get("message")}), () => {
  el("chat-form").reset();
  status("訊息已發送");
});
el("poll-start").addEventListener("click", () => {
  if (!active || !authenticated || busy || !ready || navigation.current() !== "chat") return;
  const epoch = generation;
  el("chat-messages").replaceChildren();
  poller.start((messages, gap) => {
    if (!current(epoch) || !authenticated) return;
    for (const message of messages) {
      const item = document.createElement("li");
      item.textContent = message.sender + "： " + message.message;
      el("chat-messages").append(item);
    }
    while (el("chat-messages").children.length > 100)
      el("chat-messages").firstElementChild.remove();
    if (gap) status("部分較舊訊息已被淘汰");
  }, err => showError(err, epoch));
});
el("poll-stop").addEventListener("click", () => poller.stop());
bind("password-form", "password/generate", data => {
  el("password-result").textContent = "";
  return {length:Number(data.get("length")), categories:data.getAll("categories")};
}, result => {
  el("password-result").textContent = result.password;
  status("合成密碼已生成");
});
window.addEventListener("pagehide", () => {
  active = false;
  generation++;
  ready = false;
  authenticated = false;
  busy = false;
  api.invalidate();
  setAuthMode("login");
  clearResults();
  refreshControls();
});
window.addEventListener("pageshow", event => {
  if (event.persisted || !active) {
    active = true;
    void initialize();
  }
});
void initialize();

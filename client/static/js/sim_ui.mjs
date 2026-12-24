/** WEB-004 / TDR-001-B2：語意化合成頁；只呈現文字，隔離舊工作階段回應。 */
import {UiApi, ChatPoller} from "./ui_api.mjs";
import {createWorkspaceNavigation, setPressedChoice} from "./workspace_nav.mjs";

const api = new UiApi("simulation");
const poller = new ChatPoller(api);
const el = id => document.getElementById(id);
const peerIntegration = el("environment-notice")?.dataset.peer === "true";
const fullChat = el("environment-notice")?.dataset.chat === "true";
const navigation = createWorkspaceNavigation(el("workspace-view"), previous => {
  if (previous === "chat") stopReceiving();
  if (previous === "password-tools") clearCrypto();
});
const status = text => { el("status").textContent = text; };
let authenticated = false;
let ready = false;
let busy = false;
let active = true;
let generation = 0;
let receiving = false;
let chatJoined = false;
let reconnectReason = "";
let cryptoVersion = 0;
let lastEncrypted = "";
const cryptoStatus = text => { el("crypto-status").textContent = text; };
const current = epoch => active && generation === epoch;

function setAuthMode(mode) {
  const login = mode !== "register";
  el("login-form").hidden = !login;
  el("register-form").hidden = login;
  setPressedChoice([el("show-login"), el("show-register")],
    el(login ? "show-login" : "show-register"));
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
  if (fullChat) {
    const blocked = !active || !ready || !authenticated || busy;
    el("poll-start").disabled = blocked || receiving;
    el("poll-stop").disabled = blocked || !chatJoined;
    el("chat-form").querySelector("button").disabled = blocked || !chatJoined || !receiving;
    el("chat-online-refresh").disabled = blocked || !chatJoined;
  }
}

function stopReceiving(label = fullChat && chatJoined ? "畫面更新暫停；仍在聊天室" : "接收已停止") {
  poller.stop();
  receiving = false;
  setPressedChoice([el("poll-start"), el("poll-stop")], el("poll-stop"));
  el("chat-receive-state").textContent = label;
  if (fullChat) refreshControls();
}

function clearResults() {
  chatJoined = false;
  if (fullChat) el("chat-online").textContent = "尚未加入聊天室";
  stopReceiving();
  clearCrypto();
  el("knowledge-count").textContent = "尚未查詢";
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
  if (el("knowledge-count").textContent === "正在查詢")
    el("knowledge-count").textContent = "查詢未完成";
  status(code === "SIM_CRYPTO_DENIED" ? "解密或驗證失敗；請確認口令及資料。" : code === "SIM_KB_UNAVAILABLE" ? "知識資料暫時無法讀取；其他功能仍可使用" : "操作失敗：" + code);
}

async function initialize(reason = "") {
  const epoch = ++generation;
  el("retry-init").hidden = true;
  reconnectReason = reason;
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
    const label = peerIntegration ? (authenticated ? "TLS 工作階段已登入" : "整合介面就緒") :
      (authenticated ? "合成工作階段已登入" : "合成環境就緒");
    status(reason ? reason + "；" + label : label);
  } catch (err) {
    if (!current(epoch)) return;
    ready = false;
    el("retry-init").hidden = false;
    status((reason ? reason + "；" : "") + "初始化失敗：" + (err?.code || "UI_ERROR"));
  }
  refreshControls();
}

async function run(operation, args, onSuccess, onError = () => {}) {
  if (!active || busy || !ready) return;
  const epoch = generation;
  busy = true;
  refreshControls();
  status("處理中，請稍候");
  try {
    const result = await api.invoke(operation, args);
    if (current(epoch)) onSuccess(result);
  } catch (err) {
    if (current(epoch)) onError(err);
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

el("retry-init").addEventListener("click", () => {
  if (active && !ready && !busy && !el("retry-init").hidden)
    void initialize(reconnectReason || "手動重新連線");
});

const credentials = data => ({account:data.get("account"), password:data.get("password")});
for (const [id, mode] of [["show-login", "login"], ["show-register", "register"]]) {
  el(id).addEventListener("click", () => {
    if (active && ready && !authenticated && !busy) setAuthMode(mode);
  });
}
bind("register-form", "auth/register", credentials, () => {
  setAuthMode("login");
  status(peerIntegration ? "測試帳號註冊完成" : "合成帳號註冊完成");
});
bind("login-form", "auth/login", credentials, () => {
  authenticated = true;
  navigation.home();
  clearResults();
  status(peerIntegration ? "TLS 登入成功" : "合成登入成功");
});
el("logout").addEventListener("click", () => {
  if (!active || !ready || busy || !authenticated) return;
  clearResults();
  void run("auth/logout", {}, () => { void initialize(); });
});
bind("knowledge-form", "knowledge/search", data => {
  el("knowledge-result").replaceChildren();
  el("knowledge-count").textContent = "正在查詢";
  return {query:data.get("query")};
}, result => {
  const cards = result.items.map(entry => {
    const card = document.createElement("article");
    card.className = "knowledge-card";
    const heading = document.createElement("h4");
    heading.textContent = entry.title;
    const content = document.createElement("p");
    content.textContent = entry.content;
    card.append(heading, content);
    if (entry.id) {
      const link = document.createElement("a");
      link.href = "/ui/knowledge/" + encodeURIComponent(entry.id);
      link.textContent = "閱讀百科條目";
      card.append(link);
    }
    return card;
  });
  el("knowledge-result").replaceChildren(...cards);
  el("knowledge-count").textContent = cards.length ?
    (result.has_more ? `已顯示 ${cards.length} 筆；更多結果請使用百科搜尋或縮小關鍵字` :
      `共 ${cards.length} 筆結果`) : "查無符合的資料";
  status("查詢完成");
});
bind("chat-form", "chat/send", data => ({message:data.get("message")}), result => {
  el("chat-form").reset();
  status(fullChat ? "訊息已發送；已推送至 " + result.delivered + " 條其他連線" : "訊息已發送");
});
function updateOnline(users) {
  if (fullChat) el("chat-online").textContent = "在線（" + users.length + "）： " + users.join("、");
}
function beginReceive() {
  if (navigation.current() !== "chat") return;
  const epoch = generation;
  el("chat-messages").replaceChildren();
  receiving = true;
  setPressedChoice([el("poll-start"), el("poll-stop")], el("poll-start"));
  el("chat-receive-state").textContent = fullChat ? "正在接收（TCP/TLS 推播）" : "正在接收（合成）";
  if (fullChat) refreshControls();
  poller.start((messages, gap) => {
    if (!current(epoch) || !authenticated) return;
    const log = el("chat-messages");
    const follow = log.scrollHeight - log.clientHeight - log.scrollTop <= 24;
    for (const message of messages) {
      const item = document.createElement("li");
      const sender = document.createElement("span");
      sender.className = "chat-sender";
      sender.textContent = message.system === true ? "系統通知" : message.sender;
      if (message.timestamp) item.title = message.timestamp;
      item.append(sender, document.createTextNode("： " + message.message));
      el("chat-messages").append(item);
    }
    while (el("chat-messages").children.length > 100)
      el("chat-messages").firstElementChild.remove();
    if (follow) log.scrollTop = log.scrollHeight;
    if (gap) status("部分較舊訊息已被淘汰");
  }, err => {
    if (!current(epoch) || !authenticated) return;
    stopReceiving("接收中止；請手動重新開始");
    showError(err, epoch);
  });
}
el("poll-start").addEventListener("click", () => {
  if (!active || !authenticated || busy || !ready || receiving || navigation.current() !== "chat") return;
  if (!fullChat) { beginReceive(); return; }
  void run("chat/join", {}, result => {
    chatJoined = true;
    updateOnline(result.online);
    beginReceive();
    status("已加入聊天室");
  });
});
el("poll-stop").addEventListener("click", () => {
  if (!fullChat) { stopReceiving(); return; }
  if (!active || !authenticated || busy || !ready || !chatJoined) return;
  stopReceiving("正在離開聊天室");
  void run("chat/leave", {}, () => {
    chatJoined = false;
    el("chat-online").textContent = "尚未加入聊天室";
    stopReceiving("已離開聊天室");
    el("chat-messages").replaceChildren();
    status("已離開聊天室");
  }, () => stopReceiving("離開結果未確認；可重新加入確認"));
});
if (fullChat) el("chat-online-refresh").addEventListener("click", () => {
  if (chatJoined) void run("chat/online", {}, result => {
    updateOnline(result.online);
    status("在線名單已更新");
  });
});
let generatorVersion = 0;
bind("password-form", "password/generate", data => {
  generatorVersion = cryptoVersion;
  el("password-result").textContent = "";
  return {length:Number(data.get("length")), categories:data.getAll("categories")};
}, result => {
  if (generatorVersion !== cryptoVersion || navigation.current() !== "password-tools") return;
  el("password-result").textContent = result.password;
  status(peerIntegration ? "密碼已生成" : "合成密碼已生成");
});
function refreshCryptoFields() {
  const action = el("crypto-action").value;
  const show = (group, field, visible, required = false) => {
    el(group).hidden = !visible;
    el(field).disabled = !visible;
    el(field).required = visible && required;
  };
  show("crypto-mode-group", "crypto-mode", action === "encrypt");
  show("crypto-legacy-group", "crypto-legacy", action === "decrypt");
  el("crypto-legacy").checked = false;
  show("crypto-algo-group", "crypto-algo", action === "hash");
  show("crypto-text-group", "crypto-text", action !== "check_strength", true);
  show("crypto-secret-group", "crypto-secret", ["encrypt", "decrypt", "check_strength"].includes(action), true);
  el("crypto-text").maxLength = action === "decrypt" ? 6000 : action === "base64_decode" ? 2732 : 2048;
  el("crypto-text-label").textContent = action === "decrypt" ? "加密結果 JSON" : action === "base64_decode" ? "Base64 資料" : "文字";
  el("crypto-hint").textContent = {
    encrypt: "AES-GCM 預設推薦；CBC + HMAC 提供驗證。CTR／ECB 僅供教學，不具完整性驗證；ECB 會暴露重複區塊。",
    decrypt: "輸入完整加密 JSON（含 IV／驗證碼等欄位），並重新輸入原本口令。",
    hash: "SHA-256／SHA-512 摘要；MD5 有碰撞風險，僅供教學。雜湊不提供反向解碼。",
    base64_encode: "Base64 是編碼，不是加密。",
    base64_decode: "解碼 UTF-8 文字；Base64 不提供機密性。",
    check_strength: "檢查長度、大小寫與數字四項規則，不代表實際破解難度。"
  }[action];
}

function clearCrypto() {
  cryptoVersion++;
  lastEncrypted = "";
  cryptoStatus("");
  el("crypto-form").reset();
  el("crypto-text").value = "";
  el("crypto-secret").value = "";
  el("crypto-result").value = "";
  el("password-result").textContent = "";
  refreshCryptoFields();
}

el("crypto-action").addEventListener("change", () => {
  cryptoVersion++;
  const carry = el("crypto-action").value === "decrypt" ? lastEncrypted : "";
  lastEncrypted = "";
  el("crypto-secret").value = "";
  el("crypto-result").value = "";
  refreshCryptoFields();
  el("crypto-text").value = carry;
  cryptoStatus(carry ? "已帶入完整密文；請重新輸入原本口令，再按執行。" : "");
});
// Native required-field validation prevents the submit event from firing.
// Mirror it beside the form so that an invalid click is never silent.
el("crypto-form").addEventListener("invalid", event => {
  cryptoStatus(event.target.id === "crypto-secret" ? "請輸入測試口令。" :
    el("crypto-action").value === "decrypt" ? "請輸入完整加密 JSON。" : "請輸入文字。");
}, true);
el("crypto-form").addEventListener("submit", event => {
  event.preventDefault();
  if (!active || !ready || busy || !authenticated) return;
  const action = el("crypto-action").value;
  lastEncrypted = "";
  cryptoStatus("處理中，請稍候");
  const plaintext = el("crypto-text").value;
  const password = el("crypto-secret").value;
  if (action === "decrypt") {
    let mode;
    try { mode = JSON.parse(plaintext)?.mode; } catch { /* strict API reports malformed JSON */ }
    if (["ctr", "ecb"].includes(mode) && !el("crypto-legacy").checked) {
      cryptoStatus("CTR／ECB 無完整性驗證；請先勾選教學密文確認。");
      el("crypto-secret").value = "";
      el("crypto-result").value = "";
      return;
    }
  }
  el("crypto-secret").value = "";
  el("crypto-result").value = "";
  const args = {
    encrypt: {plaintext, password, mode:el("crypto-mode").value},
    decrypt: {data:plaintext, password},
    hash: {text:plaintext, algo:el("crypto-algo").value},
    base64_encode: {text:plaintext},
    base64_decode: {text:plaintext},
    check_strength: {password}
  }[action];
  const version = ++cryptoVersion;
  void run("password/" + action, args, result => {
    if (version !== cryptoVersion || navigation.current() !== "password-tools") return;
    el("crypto-result").value = action === "encrypt" ? JSON.stringify(result.data, null, 2) :
      action === "decrypt" ? result.plaintext : action === "hash" ? result.digest :
      action === "check_strength" ? `符合 ${result.score}/4 項規則
` +
        Object.entries({uppercase:"大寫", lowercase:"小寫", length_8:"至少 8 字元", digit:"數字"})
          .map(([key, label]) => label + "：" + (result.details[key] ? "符合" : "未符合")).join("\n") : result.result;
    if (action === "encrypt") lastEncrypted = el("crypto-result").value;
    cryptoStatus("密碼學操作完成");
    status("密碼學操作完成");
  }, err => {
    if (version !== cryptoVersion || navigation.current() !== "password-tools") return;
    const code = err?.code || "UI_ERROR";
    cryptoStatus(code === "SIM_CRYPTO_DENIED" ? "解密或驗證失敗；請確認口令及資料。" :
      code === "SIM_INPUT" ? (action === "decrypt" ? "密文格式或口令不符；請輸入完整加密 JSON。" : "輸入格式或長度不符。") :
      "操作未完成：" + code);
  });
});
window.addEventListener("pagehide", () => {
  active = false;
  el("retry-init").hidden = true;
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

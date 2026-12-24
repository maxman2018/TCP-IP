/** WEB-004 / TDR-001-B2：同源功能適配器、期限、工作階段世代及回應驗證。 */
const OPERATIONS = new Set([
  "auth/register", "auth/login", "auth/logout", "knowledge/search",
  "chat/send", "chat/poll", "chat/join", "chat/leave", "chat/online", "password/generate", "password/encrypt", "password/decrypt",
  "password/hash", "password/base64_encode", "password/base64_decode", "password/check_strength"
]);

export class UiError extends Error {
  constructor(code, status = 0) {
    super(code);
    this.code = code;
    this.status = status;
  }
}

function object(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function fields(value, names) {
  return object(value) && Object.keys(value).length === names.length &&
    names.every(name => Object.hasOwn(value, name));
}

function text(value, max) {
  return typeof value === "string" && value.length > 0 &&
    Array.from(value).length <= max && !/[\uD800-\uDFFF]/u.test(value);
}

function csrf(value) {
  return typeof value === "string" && /^[A-Za-z0-9_-]{1,256}$/.test(value);
}

function requireResponse(valid) {
  if (!valid) throw new UiError("UI_RESPONSE");
}

/** 同一分頁規則供 HTTP adapter 及獨立 poller 共用；保持既有 ID 去重。 */
function validatePage(page, cursor) {
  requireResponse(Number.isSafeInteger(cursor) && cursor >= 0 &&
    fields(page, ["messages", "next_after_id", "has_more", "history_gap"]) &&
    Array.isArray(page.messages) && page.messages.length <= 10 &&
    typeof page.has_more === "boolean" && typeof page.history_gap === "boolean" &&
    Number.isSafeInteger(page.next_after_id) && page.next_after_id >= cursor);
  let last = cursor;
  const fresh = [];
  for (const m of page.messages) {
    const peer = fields(m, ["id", "sender", "message", "system", "timestamp"]) &&
      typeof m.system === "boolean" && typeof m.timestamp === "string" &&
      /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(m.timestamp);
    requireResponse((peer || fields(m, ["id", "sender", "message"])) &&
      Number.isSafeInteger(m.id) && m.id > 0 && text(m.sender, 128) && text(m.message, 500));
    if (m.id > last) { fresh.push(m); last = m.id; }
  }
  requireResponse(page.next_after_id === last && !(page.has_more && last === cursor));
  return {messages: fresh, next_after_id: last, has_more: page.has_more, history_gap: page.history_gap};
}

/** 僅驗證既有合成 HTTP response，不推定正式 wire 或授權。 */
function validateOperation(operation, data, args) {
  switch (operation) {
    case "auth/register":
      requireResponse(fields(data, ["ok"]) && data.ok === true);
      break;
    case "auth/login":
      requireResponse(fields(data, ["authenticated", "csrf"]) && data.authenticated === true && csrf(data.csrf));
      break;
    case "auth/logout":
      requireResponse(fields(data, ["authenticated"]) && data.authenticated === false);
      break;
    case "knowledge/search": {
      const snapshot = fields(data, ["items", "has_more"]);
      // Keep the old in-memory fixture shape separate from snapshot results.
      requireResponse((snapshot || fields(data, ["items"])) && Array.isArray(data.items) &&
        data.items.length <= (snapshot ? 20 : 32));
      if (snapshot) {
        requireResponse(typeof data.has_more === "boolean" && (!data.has_more || data.items.length > 0) &&
          data.items.every(item => fields(item, ["id", "title", "content"]) &&
            typeof item.id === "string" && /^[a-z0-9][a-z0-9_-]{0,63}$/.test(item.id) &&
            text(item.title, 256) && text(item.content, 8192)) &&
          new Set(data.items.map(item => item.id)).size === data.items.length);
      } else {
        requireResponse(data.items.every(item => fields(item, ["title", "content"]) &&
          text(item.title, 128) && text(item.content, 4096)));
      }
      break;
    }
    case "chat/join":
    case "chat/online":
      requireResponse(fields(data, ["online"]) && Array.isArray(data.online) && data.online.length <= 32 &&
        data.online.every(name => text(name, 128)) && new Set(data.online).size === data.online.length);
      break;
    case "chat/leave":
      requireResponse(fields(data, ["ok"]) && data.ok === true);
      break;
    case "chat/send":
      requireResponse((fields(data, ["id"]) || (fields(data, ["id", "delivered"]) &&
        Number.isSafeInteger(data.delivered) && data.delivered >= 0 && data.delivered <= 32)) &&
        Number.isSafeInteger(data.id) && data.id > 0);
      break;
    case "chat/poll":
      return validatePage(data, args?.after_id);
    case "password/encrypt": {
      const c = data?.data;
      const mode = args?.mode;
      const hex = (v, length) => typeof v === "string" && v.length === length && /^[0-9a-f]+$/.test(v);
      const size = typeof args?.plaintext === "string" ? new TextEncoder().encode(args.plaintext).length : 0;
      requireResponse(fields(data, ["data"]) && ["gcm", "cbc", "ctr", "ecb"].includes(mode) &&
        size >= 1 && size <= 2048 && c?.mode === mode && hex(c.salt, 32) &&
        (mode === "gcm" ? fields(c, ["mode", "salt", "ciphertext", "nonce", "tag"]) &&
          hex(c.nonce, 24) && hex(c.tag, 32) && hex(c.ciphertext, 2 * size) :
          mode === "cbc" ? fields(c, ["mode", "salt", "ciphertext", "iv", "mac_tag"]) &&
          hex(c.iv, 32) && hex(c.mac_tag, 64) && hex(c.ciphertext, 32 * (Math.floor(size / 16) + 1)) :
          mode === "ctr" ? fields(c, ["mode", "salt", "ciphertext", "iv"]) &&
          hex(c.iv, 32) && hex(c.ciphertext, 2 * size) :
          fields(c, ["mode", "salt", "ciphertext"]) && hex(c.ciphertext, 32 * (Math.floor(size / 16) + 1))));;
      break;
    }
    case "password/decrypt":
      requireResponse(fields(data, ["plaintext"]) && text(data.plaintext, 2048) &&
        new TextEncoder().encode(data.plaintext).length <= 2048);
      break;
    case "password/hash":
      requireResponse(fields(data, ["algo", "digest"]) && ["sha256", "sha512", "md5"].includes(data.algo) &&
        args?.algo === data.algo && typeof data.digest === "string" &&
        data.digest.length === ({sha256:64, sha512:128, md5:32}[data.algo]) && /^[0-9a-f]+$/.test(data.digest));
      break;
    case "password/base64_encode":
      requireResponse(fields(data, ["result"]) && text(data.result, 2732) &&
        /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(data.result));
      break;
    case "password/base64_decode":
      requireResponse(fields(data, ["result"]) && text(data.result, 2048) &&
        new TextEncoder().encode(data.result).length <= 2048);
      break;
    case "password/check_strength": {
      const keys = ["uppercase", "lowercase", "length_8", "digit"];
      requireResponse(fields(data, ["details", "score", "strong"]) && fields(data.details, keys) &&
        keys.every(k => typeof data.details[k] === "boolean") &&
        data.score === keys.filter(k => data.details[k]).length && data.strong === (data.score === 4));
      break;
    }
    case "password/generate": {
      const classes = {lowercase: /[a-z]/, uppercase: /[A-Z]/, numbers: /[0-9]/, symbols: /[!@#$%^&*_\-+=?]/};
      const categories = args?.categories;
      requireResponse(fields(data, ["password"]) && typeof data.password === "string" &&
        Number.isSafeInteger(args?.length) && args.length >= 8 && args.length <= 64 &&
        data.password.length === args.length && Array.isArray(categories) &&
        categories.length >= 1 && categories.length <= 4 && new Set(categories).size === categories.length &&
        categories.every(c => typeof c === "string" && Object.hasOwn(classes, c)) &&
        categories.every(c => classes[c].test(data.password)) &&
        Array.from(data.password).every(ch => categories.some(c => classes[c].test(ch))));
      break;
    }
    default:
      throw new UiError("UI_OPERATION");
  }
  return data;
}

/** 固定本機相對路徑；不允許 UI 任意指定後端 URL、Type 或權杖。 */
export class UiApi {
  #mode;
  #fetch;
  #csrf = null;
  #timeoutMs;
  #generation = 0;
  #pending = new Set();

  constructor(mode, fetcher = globalThis.fetch.bind(globalThis), {timeoutMs = 10000} = {}) {
    if (!["formal", "simulation"].includes(mode)) throw new UiError("UI_MODE");
    if (!Number.isSafeInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 60000)
      throw new UiError("UI_TIMEOUT_CONFIG");
    this.#mode = mode;
    this.#fetch = fetcher;
    this.#timeoutMs = timeoutMs;
  }

  /** 僅失效本 JS 實例；不宣稱撤銷伺服器端工作階段或已送出的操作。 */
  invalidate() {
    this.#generation++;
    this.#csrf = null;
    for (const cancel of this.#pending) cancel(new UiError("UI_STALE"));
  }

  #checkGeneration(generation) {
    if (generation !== this.#generation) throw new UiError("UI_STALE");
  }

  /** 期限涵蓋 fetch 與 body 解析；race 防止忽略 AbortSignal 的 adapter 阻塞 UI。 */
  async #json(path, options = {}) {
    const {signal, ...requestOptions} = options;
    const aborted = () => new DOMException("Request cancelled", "AbortError");
    if (signal?.aborted) throw aborted();
    const controller = new AbortController();
    let rejectInterrupted;
    const interrupted = new Promise((_, reject) => { rejectInterrupted = reject; });
    const cancel = error => {
      if (controller.signal.aborted) return;
      rejectInterrupted(error);
      controller.abort(error);
    };
    const onAbort = () => cancel(aborted());
    signal?.addEventListener("abort", onAbort, {once:true});
    this.#pending.add(cancel);
    const timer = setTimeout(() => cancel(new UiError("UI_TIMEOUT")), this.#timeoutMs);
    const request = async () => {
      let response;
      try {
        response = await this.#fetch(path, {
          ...requestOptions, signal:controller.signal, credentials:"same-origin", mode:"same-origin",
          cache:"no-store", redirect:"error"
        });
      } catch (err) {
        if (controller.signal.aborted) throw controller.signal.reason;
        if (err?.name === "AbortError") throw err;
        throw new UiError("UI_NETWORK");
      }
      if (controller.signal.aborted) throw controller.signal.reason;
      let result;
      try {
        result = await response.json();
      } catch {
        if (controller.signal.aborted) throw controller.signal.reason;
        throw new UiError("UI_RESPONSE", response.status);
      }
      if (controller.signal.aborted) throw controller.signal.reason;
      if (!object(result)) throw new UiError("UI_RESPONSE", response.status);
      if (!response.ok) {
        const allowed = new Set(["AUTH_REQUIRED", "SIM_INPUT", "SIM_AUTH", "SIM_UNKNOWN",
          "SIM_CSRF", "SIM_ACCOUNT_EXISTS", "SIM_CAPACITY", "SIM_ALREADY_AUTHENTICATED",
          "SIM_TRANSPORT", "SIM_KB_UNAVAILABLE", "SIM_CRYPTO_DENIED", "SIM_CHAT_STATE", "SIM_CHAT_BUSY"]);
        throw new UiError(allowed.has(result.error) ? result.error : "UI_HTTP", response.status);
      }
      return result;
    };
    try {
      return await Promise.race([request(), interrupted]);
    } finally {
      clearTimeout(timer);
      this.#pending.delete(cancel);
      signal?.removeEventListener("abort", onAbort);
    }
  }

  /** 正式環境目前只有唯讀服務目錄，登入/登出沿用原生表單。 */
  async catalog() {
    if (this.#mode !== "formal") throw new UiError("UI_MODE");
    const generation = this.#generation;
    const result = await this.#json("/api/services");
    this.#checkGeneration(generation);
    if (result.schema_version !== 1 || !Array.isArray(result.services))
      throw new UiError("UI_RESPONSE");
    return result.services;
  }

  /** 合成 session：CSRF 僅存於 JS 實例，Cookie 由瀏覽器管理。 */
  async session() {
    if (this.#mode !== "simulation") throw new UiError("UI_MODE");
    this.invalidate();
    const generation = this.#generation;
    const result = await this.#json("/sim/api/session");
    this.#checkGeneration(generation);
    requireResponse(fields(result, ["simulation", "schema_version", "csrf", "authenticated"]) &&
      result.simulation === true && result.schema_version === 1 &&
      csrf(result.csrf) && typeof result.authenticated === "boolean");
    this.#csrf = result.csrf;
    return {authenticated: result.authenticated};
  }

  /** 不自動重送 POST；拒絕未初始化 CSRF 或未核定正式操作。 */
  async invoke(operation, args = {}, signal) {
    if (this.#mode !== "simulation") throw new UiError("UI_MODE");
    if (!OPERATIONS.has(operation)) throw new UiError("UI_OPERATION");
    if (!this.#csrf) throw new UiError("UI_SESSION");
    const generation = this.#generation;
    // 與實際送出的 JSON snapshot 核對，不讀取送出後遭修改的 args。
    const body = JSON.stringify(args);
    const snapshot = JSON.parse(body);
    const result = await this.#json("/sim/api/" + operation, {
      method:"POST", headers:{"Content-Type":"application/json", "X-CSRF-Token":this.#csrf},
      body, signal
    });
    this.#checkGeneration(generation);
    requireResponse(fields(result, ["simulation", "ok", "data"]) &&
      result.simulation === true && result.ok === true);
    const data = validateOperation(operation, result.data, snapshot);
    if (operation === "auth/login") {
      this.invalidate();
      this.#csrf = data.csrf;
      return {authenticated:true};
    }
    if (operation === "auth/logout") this.invalidate();
    return data;
  }
}

/** 合成聊天短輪詢：不重疊、可取消、以遞增 ID 去重，失敗停止。 */
export class ChatPoller {
  #api;
  #timer = null;
  #abort = null;
  #epoch = 0;
  #cursor = 0;
  #running = false;
  #interval;

  constructor(api, interval = 1500) {
    if (!Number.isFinite(interval) || interval < 1000) throw new UiError("UI_INTERVAL");
    this.#api = api;
    this.#interval = interval;
  }

  start(onMessages, onError) {
    this.stop();
    this.#cursor = 0;
    this.#running = true;
    const epoch = this.#epoch;
    const tick = async () => {
      if (!this.#running || epoch !== this.#epoch) return;
      const controller = new AbortController();
      this.#abort = controller;
      try {
        const page = await this.#api.invoke("chat/poll", {after_id: this.#cursor}, controller.signal);
        if (epoch !== this.#epoch) return;
        const validated = validatePage(page, this.#cursor);
        this.#cursor = validated.next_after_id;
        onMessages(validated.messages, validated.history_gap);
        if (epoch === this.#epoch && this.#running)
          this.#timer = setTimeout(tick, this.#interval);
      } catch (err) {
        if (epoch !== this.#epoch) return;
        this.stop();
        onError(err);
      }
    };
    void tick();
  }

  stop() {
    this.#epoch++;
    this.#running = false;
    if (this.#timer !== null) clearTimeout(this.#timer);
    this.#timer = null;
    this.#abort?.abort();
    this.#abort = null;
  }
}

/** WEB-004：同源功能適配器。正式服務與合成 API 不混用，不儲存帳密。 */
const OPERATIONS = new Set([
  "auth/register", "auth/login", "auth/logout", "knowledge/search",
  "chat/send", "chat/poll", "password/generate"
]);

export class UiError extends Error {
  constructor(code, status = 0) {
    super(code);
    this.code = code;
    this.status = status;
  }
}

/** 固定本機相對路徑；不允許 UI 任意指定後端 URL、Type 或權杖。 */
export class UiApi {
  #mode;
  #fetch;
  #csrf = null;

  constructor(mode, fetcher = globalThis.fetch.bind(globalThis)) {
    if (!["formal", "simulation"].includes(mode)) throw new UiError("UI_MODE");
    this.#mode = mode;
    this.#fetch = fetcher;
  }

  async #json(path, options = {}) {
    let response;
    try {
      response = await this.#fetch(path, {
        ...options, credentials: "same-origin", mode: "same-origin",
        cache: "no-store", redirect: "error"
      });
    } catch (err) {
      if (err?.name === "AbortError") throw err;
      throw new UiError("UI_NETWORK");
    }
    let result;
    try {
      result = await response.json();
    } catch {
      throw new UiError("UI_RESPONSE", response.status);
    }
    if (!result || typeof result !== "object" || Array.isArray(result))
      throw new UiError("UI_RESPONSE", response.status);
    if (!response.ok) {
      const allowed = new Set(["AUTH_REQUIRED", "SIM_INPUT", "SIM_AUTH", "SIM_UNKNOWN",
        "SIM_CSRF", "SIM_ACCOUNT_EXISTS", "SIM_CAPACITY", "SIM_ALREADY_AUTHENTICATED",
        "SIM_TRANSPORT"]);
      throw new UiError(allowed.has(result.error) ? result.error : "UI_HTTP", response.status);
    }
    return result;
  }

  /** 正式環境目前只有唯讀服務目錄，登入/登出沿用原生表單。 */
  async catalog() {
    if (this.#mode !== "formal") throw new UiError("UI_MODE");
    const result = await this.#json("/api/services");
    if (result.schema_version !== 1 || !Array.isArray(result.services))
      throw new UiError("UI_RESPONSE");
    return result.services;
  }

  /** 合成 session：CSRF 僅存於 JS 實例，Cookie 由瀏覽器管理。 */
  async session() {
    if (this.#mode !== "simulation") throw new UiError("UI_MODE");
    this.#csrf = null;
    const result = await this.#json("/sim/api/session");
    if (result.simulation !== true || result.schema_version !== 1 ||
        typeof result.csrf !== "string" || typeof result.authenticated !== "boolean")
      throw new UiError("UI_RESPONSE");
    this.#csrf = result.csrf;
    return {authenticated: result.authenticated};
  }

  /** 不自動重送 POST；拒絕未初始化 CSRF 或未核定正式操作。 */
  async invoke(operation, args = {}, signal) {
    if (this.#mode !== "simulation") throw new UiError("UI_MODE");
    if (!OPERATIONS.has(operation)) throw new UiError("UI_OPERATION");
    if (!this.#csrf) throw new UiError("UI_SESSION");
    const result = await this.#json("/sim/api/" + operation, {
      method: "POST", headers: {"Content-Type": "application/json", "X-CSRF-Token": this.#csrf},
      body: JSON.stringify(args), signal
    });
    if (result.simulation !== true || result.ok !== true || !result.data ||
        typeof result.data !== "object" || Array.isArray(result.data))
      throw new UiError("UI_RESPONSE");
    if (operation === "auth/login") {
      if (typeof result.data.csrf !== "string" || result.data.authenticated !== true)
        throw new UiError("UI_RESPONSE");
      this.#csrf = result.data.csrf;
      return {authenticated: true};
    }
    if (operation === "auth/logout") this.#csrf = null;
    return result.data;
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
        if (!Array.isArray(page.messages) || page.messages.length > 10 ||
            typeof page.has_more !== "boolean" || typeof page.history_gap !== "boolean" ||
            !Number.isSafeInteger(page.next_after_id) || page.next_after_id < this.#cursor)
          throw new UiError("UI_RESPONSE");
        let last = this.#cursor;
        const fresh = [];
        for (const m of page.messages) {
          if (!m || !Number.isSafeInteger(m.id) || m.id <= 0 ||
              typeof m.sender !== "string" || typeof m.message !== "string")
            throw new UiError("UI_RESPONSE");
          if (m.id > last) { fresh.push(m); last = m.id; }
        }
        if (page.next_after_id !== last || (page.has_more && last === this.#cursor))
          throw new UiError("UI_RESPONSE");
        this.#cursor = last;
        onMessages(fresh, page.history_gap);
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

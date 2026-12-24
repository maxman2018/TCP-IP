/** WEB-004：Node 內建測試，使用合成 fetch，不需要瀏覽器或 npm 依賴。 */
import test from "node:test";
import assert from "node:assert/strict";
import {UiApi, ChatPoller} from "../../static/js/ui_api.mjs";

const reply = (data, status = 200) => new Response(JSON.stringify(data), {status});
const session = (csrf = "first") => ({simulation:true, schema_version:1, csrf, authenticated:false});
const ok = data => ({simulation:true, ok:true, data});

test("formal only catalog; no arbitrary operation", async () => {
  const calls = [];
  const api = new UiApi("formal", async (path, options) => {
    calls.push([path, options]);
    return reply({schema_version:1, services:[]});
  });
  assert.deepEqual(await api.catalog(), []);
  await assert.rejects(api.invoke("auth/login", {}), {code:"UI_MODE"});
  await assert.rejects(api.session(), {code:"UI_MODE"});
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], "/api/services");
  assert.equal(calls[0][1].credentials, "same-origin");
  assert.equal(calls[0][1].redirect, "error");
});

test("simulation csrf rotation and logout", async () => {
  const calls = [];
  const api = new UiApi("simulation", async (path, options) => {
    calls.push([path, options]);
    if (path.endsWith("/session")) return reply(session());
    if (path.endsWith("/login")) return reply(ok({csrf:"second", authenticated:true}));
    return reply(ok({authenticated:false}));
  });
  await assert.rejects(api.invoke("auth/login", {}), {code:"UI_SESSION"});
  await api.session();
  await assert.rejects(api.invoke("https://example.com", {}), {code:"UI_OPERATION"});
  assert.deepEqual(await api.invoke("auth/login", {account:"demo", password:"demo"}), {authenticated:true});
  await api.invoke("auth/logout");
  assert.equal(calls[1][1].headers["X-CSRF-Token"], "first");
  assert.equal(calls[2][1].headers["X-CSRF-Token"], "second");
  await assert.rejects(api.invoke("auth/logout"), {code:"UI_SESSION"});
  assert.equal(calls.length, 3);
});

test("reject non-json and unknown error without leaking payload", async () => {
  const api = new UiApi("formal", async () => new Response("private", {status:503}));
  await assert.rejects(api.catalog(), {code:"UI_RESPONSE", status:503});
  const other = new UiApi("formal", async () => reply({error:"secret"}, 401));
  await assert.rejects(other.catalog(), {code:"UI_HTTP", status:401});
});

test("reject mismatched simulation response; no retry", async () => {
  let count = 0;
  const api = new UiApi("simulation", async () => {
    count++;
    return count === 1 ? reply(session()) : reply({ok:true, data:{}});
  });
  await api.session();
  await assert.rejects(api.invoke("chat/send", {message:"synthetic"}), {code:"UI_RESPONSE"});
  assert.equal(count, 2);
});

test("poller stops and discards late result", async () => {
  let complete, signal, delivered = 0;
  const api = {invoke: (_op, _args, s) => {
    signal = s;
    return new Promise(resolve => { complete = resolve; });
  }};
  const poller = new ChatPoller(api);
  poller.start(() => delivered++, () => delivered++);
  poller.stop();
  assert.equal(signal.aborted, true);
  complete({messages:[], next_after_id:0, has_more:false, history_gap:false});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(delivered, 0);
});

test("poller deduplicates and stops inside callback", async () => {
  const m = {id:1, sender:"demo", message:"synthetic"};
  const api = {invoke: async () => ({messages:[m,m], next_after_id:1, has_more:false, history_gap:false})};
  const poller = new ChatPoller(api);
  await new Promise((resolve, reject) => poller.start(messages => {
    poller.stop();
    try { assert.deepEqual(messages,[m]); resolve(); } catch (e) { reject(e); }
  }, reject));
});

test("poller rejects invalid pagination", async () => {
  const api = {invoke: async () => ({messages:[], next_after_id:0, has_more:true, history_gap:false})};
  const poller = new ChatPoller(api);
  const err = await new Promise(resolve => poller.start(() => {}, resolve));
  assert.equal(err.code, "UI_RESPONSE");
});


test("deadline covers a fetch that ignores abort; no replay", async () => {
  let signal, calls = 0, complete;
  const api = new UiApi("simulation", async (path, options) => {
    if (path.endsWith("/session")) return reply(session());
    calls++;
    signal = options.signal;
    return new Promise(resolve => { complete = resolve; });
  }, {timeoutMs:25});
  await api.session();
  await assert.rejects(api.invoke("auth/register", {}), {code:"UI_TIMEOUT"});
  assert.equal(signal.aborted, true);
  complete(reply(ok({ok:true})));
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls, 1);
});

test("deadline covers response body parsing", async () => {
  let signal, complete;
  const api = new UiApi("formal", async (_path, options) => {
    signal = options.signal;
    return {ok:true, status:200, json:() => new Promise(resolve => { complete = resolve; })};
  }, {timeoutMs:25});
  await assert.rejects(api.catalog(), {code:"UI_TIMEOUT"});
  assert.equal(signal.aborted, true);
  complete({schema_version:1, services:[]});
});

test("caller cancellation covers pending body and pre-aborted request", async () => {
  let calls = 0, inner, complete;
  const api = new UiApi("simulation", async (path, options) => {
    if (path.endsWith("/session")) return reply(session());
    calls++;
    inner = options.signal;
    return {ok:true, status:200, json:() => new Promise(resolve => { complete = resolve; })};
  });
  await api.session();
  const stopped = new AbortController();
  stopped.abort();
  await assert.rejects(api.invoke("chat/send", {}, stopped.signal), {name:"AbortError"});
  assert.equal(calls, 0);
  const controller = new AbortController();
  const pending = api.invoke("chat/send", {}, controller.signal);
  await new Promise(resolve => setImmediate(resolve));
  controller.abort();
  await assert.rejects(pending, {name:"AbortError"});
  assert.equal(inner.aborted, true);
  complete(ok({id:1}));
  assert.equal(calls, 1);
});

test("new session invalidates old session response without replacing csrf", async () => {
  let first, calls = 0, used;
  const api = new UiApi("simulation", async (path, options) => {
    if (path.endsWith("/session")) {
      if (++calls === 1) return new Promise(resolve => { first = resolve; });
      return reply(session("fresh"));
    }
    used = options.headers["X-CSRF-Token"];
    return reply(ok({ok:true}));
  });
  const old = api.session();
  const rejected = assert.rejects(old, {code:"UI_STALE"});
  await api.session();
  first(reply(session("obsolete")));
  await rejected;
  await api.invoke("auth/register", {});
  assert.equal(used, "fresh");
});

test("invalidate cancels a late login and requires a new session", async () => {
  let finish, signal;
  const api = new UiApi("simulation", async (path, options) => {
    if (path.endsWith("/session")) return reply(session());
    signal = options.signal;
    return new Promise(resolve => { finish = resolve; });
  });
  await api.session();
  const old = api.invoke("auth/login", {});
  const rejected = assert.rejects(old, {code:"UI_STALE"});
  api.invalidate();
  finish(reply(ok({authenticated:true, csrf:"late"})));
  await rejected;
  assert.equal(signal.aborted, true);
  await assert.rejects(api.invoke("chat/send", {}), {code:"UI_SESSION"});
});

test("successful logout invalidates outstanding operation", async () => {
  let finish;
  const api = new UiApi("simulation", async path => {
    if (path.endsWith("/session")) return reply(session());
    if (path.endsWith("/logout")) return reply(ok({authenticated:false}));
    return new Promise(resolve => { finish = resolve; });
  });
  await api.session();
  const old = api.invoke("knowledge/search", {});
  const rejected = assert.rejects(old, {code:"UI_STALE"});
  await api.invoke("auth/logout");
  finish(reply(ok({items:[]})));
  await rejected;
});

test("all seven operations reject malformed success data", async () => {
  const bad = [
    ["auth/register", {}, {ok:false}],
    ["auth/login", {}, {authenticated:true, csrf:""}],
    ["auth/logout", {}, {authenticated:true}],
    ["knowledge/search", {}, {items:[{title:"TCP",content:123}]}],
    ["chat/send", {}, {id:0}],
    ["chat/poll", {after_id:0}, {messages:[],next_after_id:1,has_more:false,history_gap:false}],
    ["password/generate", {length:8,categories:["numbers"]}, {password:"aaaaaaaa"}]
  ];
  for (const [operation,args,data] of bad) {
    const api = new UiApi("simulation", async path =>
      path.endsWith("/session") ? reply(session()) : reply(ok(data)));
    await api.session();
    await assert.rejects(api.invoke(operation,args), {code:"UI_RESPONSE"});
  }
});

test("valid operation response shapes preserve unicode and password requirements", async () => {
  const cases = [
    ["auth/register", {}, {ok:true}],
    ["auth/login", {}, {authenticated:true,csrf:"fresh"}, {authenticated:true}],
    ["auth/logout", {}, {authenticated:false}],
    ["knowledge/search", {}, {items:[{title:"網路",content:"繁體中文 🌐"}]}],
    ["chat/send", {}, {id:1}],
    ["chat/poll", {after_id:0}, {messages:[{id:1,sender:"測試",message:"🌐"}],next_after_id:1,has_more:false,history_gap:false}],
    ["password/generate", {length:8,categories:["lowercase","uppercase","numbers","symbols"]}, {password:"aB1!aB1!"}]
  ];
  for (const [operation,args,data,expected=data] of cases) {
    const api = new UiApi("simulation", async path =>
      path.endsWith("/session") ? reply(session()) : reply(ok(data)));
    await api.session();
    assert.deepEqual(await api.invoke(operation,args), expected);
  }
});

test("response validation uses the original serialized request", async () => {
  let complete;
  const api = new UiApi("simulation", async path => {
    if (path.endsWith("/session")) return reply(session());
    return new Promise(resolve => { complete = resolve; });
  });
  await api.session();
  const args = {length:8,categories:["numbers"]};
  const pending = api.invoke("password/generate", args);
  args.length = 16;
  args.categories[0] = "symbols";
  complete(reply(ok({password:"12345678"})));
  assert.deepEqual(await pending,{password:"12345678"});
});

test("malformed extra response fields and lone surrogate are rejected", async () => {
  for (const data of [{id:1, token:"synthetic"}, {items:[{title:"\ud800",content:"test"}]}]) {
    const api = new UiApi("simulation", async path =>
      path.endsWith("/session") ? reply(session()) : reply(ok(data)));
    await api.session();
    await assert.rejects(api.invoke("id" in data ? "chat/send" : "knowledge/search", {}), {code:"UI_RESPONSE"});
  }
});

import * as navigation from "../../static/js/workspace_nav.mjs";
function control(href) {
  const attrs = new Map([["href", href]]);
  return {
    getAttribute: name => attrs.get(name) ?? null,
    setAttribute: (name, value) => attrs.set(name, value),
    removeAttribute: name => attrs.delete(name)
  };
}
test("formal fragment navigation selects exactly one known location", () => {
  const links = [control("#overview"), control("#service-chat"), control("#service-password")];
  const root = {querySelectorAll: () => links};
  assert.equal(typeof navigation.syncAnchorNavigation, "function");
  const selected = () => links.map(link => link.getAttribute("aria-current"));
  navigation.syncAnchorNavigation(root, "");
  assert.deepEqual(selected(), ["location", null, null]);
  navigation.syncAnchorNavigation(root, "#service-chat");
  assert.deepEqual(selected(), [null, "location", null]);
  navigation.syncAnchorNavigation(root, "#main-content");
  assert.deepEqual(selected(), [null, "location", null]);
  navigation.syncAnchorNavigation(root, "#unknown");
  assert.deepEqual(selected(), ["location", null, null]);
});
test("exclusive pressed controls switch persistently", () => {
  const buttons = [control(""), control("")];
  assert.equal(typeof navigation.setPressedChoice, "function");
  navigation.setPressedChoice(buttons, buttons[0]);
  assert.deepEqual(buttons.map(b => b.getAttribute("aria-pressed")), ["true", "false"]);
  navigation.setPressedChoice(buttons, buttons[1]);
  assert.deepEqual(buttons.map(b => b.getAttribute("aria-pressed")), ["false", "true"]);
});

test("formal link activation does not wait for native hash navigation", () => {
  const links = [control("#overview"), control("#service-knowledge"), control("#service-chat")];
  const handlers = new Map();
  const windowHandlers = new Map();
  const scrolls = [];
  const root = {
    querySelectorAll: () => links,
    querySelector: selector => ({scrollIntoView: () => scrolls.push(selector)}),
    addEventListener: (name, listener) => handlers.set(name, listener)
  };
  const browser = {
    location: {hash:""},
    history: {state:null, pushState: (_, __, href) => { browser.location.hash = href; }},
    addEventListener: (name, listener) => windowHandlers.set(name, listener)
  };
  assert.equal(typeof navigation.bindAnchorNavigation, "function");
  navigation.bindAnchorNavigation(root, browser);
  const selected = () => links.map(link => link.getAttribute("aria-current"));
  assert.deepEqual(selected(), ["location", null, null]);
  let prevented = false;
  const event = {target:{closest: () => links[1]}, button:0,
    preventDefault: () => { prevented = true; }};
  handlers.get("click")(event);
  assert.equal(prevented, true);
  assert.equal(browser.location.hash, "#service-knowledge");
  assert.deepEqual(selected(), [null, "location", null]);
  assert.deepEqual(scrolls, ["#service-knowledge"]);
  // Modified clicks and non-sidebar anchors retain native semantics.
  prevented = false;
  handlers.get("click")({...event, ctrlKey:true});
  assert.equal(prevented, false);
  handlers.get("click")({...event, target:{closest: () => control("#service-chat")}});
  assert.equal(prevented, false);
  browser.location.hash = "#overview";
  windowHandlers.get("popstate")();
  assert.deepEqual(selected(), ["location", null, null]);
});

test("SQLite search validates stable IDs and explicit overflow", async () => {
  const item = {id:"tcpip-tls-001", title:"TLS", content:"安全通道"};
  let data = {items:[item], has_more:false};
  const api = new UiApi("simulation", async path =>
    path.endsWith("/session") ? reply(session()) : reply(ok(data)));
  await api.session();
  assert.deepEqual(await api.invoke("knowledge/search", {query:"TLS"}), data);
  for (const id of ["../login", "https://example.org", "", "x".repeat(65)]) {
    data = {items:[{...item,id}], has_more:false};
    await assert.rejects(api.invoke("knowledge/search", {query:"TLS"}), {code:"UI_RESPONSE"});
  }
  data = {items:[item,item], has_more:false};
  await assert.rejects(api.invoke("knowledge/search", {query:"TLS"}), {code:"UI_RESPONSE"});
  data = {items:[], has_more:true};
  await assert.rejects(api.invoke("knowledge/search", {query:"TLS"}), {code:"UI_RESPONSE"});
  data = {items:[item], has_more:"true"};
  await assert.rejects(api.invoke("knowledge/search", {query:"TLS"}), {code:"UI_RESPONSE"});
});

test("crypto response shapes reject weak mode, malformed envelope and rule score", async () => {
  let payload = ok({});
  const api = new UiApi("simulation", async path =>
    path.endsWith("/session") ? reply(session()) : reply(payload));
  await api.session();
  const args = {plaintext:"x", password:"synthetic", mode:"gcm"};
  const envelope = {mode:"gcm", salt:"ab".repeat(16), nonce:"cd".repeat(12),
    ciphertext:"ef", tag:"12".repeat(16)};
  payload = ok({data:envelope});
  assert.deepEqual(await api.invoke("password/encrypt", args), {data:envelope});
  payload = ok({data:{...envelope, tag:"bad"}});
  await assert.rejects(api.invoke("password/encrypt", args), {code:"UI_RESPONSE"});
  payload = ok({data:{...envelope, mode:"ecb"}});
  await assert.rejects(api.invoke("password/encrypt", args), {code:"UI_RESPONSE"});
  payload = ok({details:{uppercase:true, lowercase:true, length_8:true, digit:false}, score:4, strong:true});
  await assert.rejects(api.invoke("password/check_strength",{password:"Synthetic"}), {code:"UI_RESPONSE"});
});

test("opt-in chat validates join, leave, presence and final peer acknowledgement", async () => {
  const values = {join:{online:["alice","bob"]}, leave:{ok:true},
    online:{online:["alice"]}, send:{id:7,delivered:1}};
  const api = new UiApi("simulation", async path => path.endsWith("/session") ?
    reply(session()) : reply(ok(values[path.split("/").at(-1)])));
  await api.session();
  assert.deepEqual(await api.invoke("chat/join"), {online:["alice","bob"]});
  assert.deepEqual(await api.invoke("chat/send",{message:"fixture"}), {id:7,delivered:1});
  assert.deepEqual(await api.invoke("chat/online"), {online:["alice"]});
  assert.deepEqual(await api.invoke("chat/leave"), {ok:true});
  values.send.delivered = -1;
  await assert.rejects(api.invoke("chat/send",{message:"fixture"}), {code:"UI_RESPONSE"});
  values.online.online = ["alice","alice"];
  await assert.rejects(api.invoke("chat/online"), {code:"UI_RESPONSE"});
});

test("educational CTR ECB and MD5 require their exact response contracts", async () => {
  let data;
  const api = new UiApi("simulation", async path =>
    path.endsWith("/session") ? reply(session()) : reply(ok(data)));
  await api.session();
  for (const mode of ["ctr", "ecb"]) {
    const args = {plaintext:"x", password:"synthetic", mode};
    const envelope = {mode, salt:"ab".repeat(16), ciphertext:"ef".repeat(mode === "ctr" ? 1 : 16),
      ...(mode === "ctr" ? {iv:"cd".repeat(16)} : {})};
    data = {data:envelope};
    assert.deepEqual(await api.invoke("password/encrypt", args), data);
    data = {data:{...envelope, tag:"00".repeat(16)}};
    await assert.rejects(api.invoke("password/encrypt", args), {code:"UI_RESPONSE"});
  }
  data = {algo:"md5",digest:"0".repeat(32)};
  assert.deepEqual(await api.invoke("password/hash",{text:"x",algo:"md5"}), data);
  data = {algo:"md5",digest:"0".repeat(64)};
  await assert.rejects(api.invoke("password/hash",{text:"x",algo:"md5"}), {code:"UI_RESPONSE"});
});

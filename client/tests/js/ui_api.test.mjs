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

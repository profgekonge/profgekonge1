// Run: node --test pay-worker/
import { test } from "node:test";
import assert from "node:assert/strict";
import worker from "./worker.js";

const env = { PAYSTACK_SECRET_KEY: "sk_test_x" };
const ORIGIN = "https://profgekonge.github.io";
let calls = [];
function mockPaystack(reply) {
  calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url, init, body: init.body ? JSON.parse(init.body) : null });
    return new Response(JSON.stringify(reply(url)), { status: 200 });
  };
}
const post = (path, body, origin = ORIGIN) =>
  new Request("https://w.example" + path, { method: "POST", headers: { Origin: origin, "Content-Type": "application/json" }, body: JSON.stringify(body) });

test("M-Pesa sends an STK prompt through /charge, no popup", async () => {
  mockPaystack(() => ({ status: true, data: { status: "pay_offline", display_text: "Please complete authorization process on your mobile phone" } }));
  const res = await worker.fetch(post("/mpesa", { amount: 300, email: "a@b.co", phone: "254712345678" }), env);
  const data = await res.json();
  assert.equal(res.status, 200);
  assert.equal(data.status, "pending");
  assert.match(data.reference, /^coffee_/);
  assert.equal(calls[0].url, "https://api.paystack.co/charge");
  assert.deepEqual(calls[0].body.mobile_money, { phone: "+254712345678", provider: "mpesa" });
  assert.equal(calls[0].body.amount, 30000);
  assert.equal(calls[0].init.headers.Authorization, "Bearer sk_test_x");
  assert.equal(res.headers.get("Access-Control-Allow-Origin"), ORIGIN);
});

test("custom amounts outside KES 10 to 150,000 are refused", async () => {
  mockPaystack(() => ({}));
  for (const amount of [5, 150001, 12.5, "abc"]) {
    const res = await worker.fetch(post("/mpesa", { amount, email: "a@b.co", phone: "254712345678" }), env);
    assert.equal(res.status, 400);
  }
  assert.equal(calls.length, 0);
});

test("bad phone numbers never reach Paystack", async () => {
  mockPaystack(() => ({}));
  const res = await worker.fetch(post("/mpesa", { amount: 100, email: "a@b.co", phone: "0712345678" }), env);
  assert.equal(res.status, 400);
  assert.equal(calls.length, 0);
});

test("status maps Paystack verify results", async () => {
  for (const [state, want] of [["success", "success"], ["failed", "failed"], ["abandoned", "pending"], ["ongoing", "pending"]]) {
    mockPaystack(() => ({ status: true, data: { status: state } }));
    const res = await worker.fetch(new Request("https://w.example/status?reference=coffee_1_ab", { headers: { Origin: ORIGIN } }), env);
    assert.equal((await res.json()).status, want, state);
    assert.equal(calls[0].url, "https://api.paystack.co/transaction/verify/coffee_1_ab");
  }
});

test("card goes to Paystack's hosted page, card channel only", async () => {
  mockPaystack(() => ({ status: true, data: { authorization_url: "https://checkout.paystack.com/abc" } }));
  const res = await worker.fetch(post("/card", { amount: 250, email: "a@b.co" }), env);
  assert.equal((await res.json()).authorization_url, "https://checkout.paystack.com/abc");
  assert.deepEqual(calls[0].body.channels, ["card"]);
  assert.equal(calls[0].body.callback_url, "https://profgekonge.github.io/profgekonge1/success-page.html");
});

test("other websites are refused", async () => {
  mockPaystack(() => ({}));
  const res = await worker.fetch(post("/mpesa", { amount: 100, email: "a@b.co", phone: "254712345678" }, "https://evil.example"), env);
  assert.equal(res.status, 403);
  assert.equal(calls.length, 0);
});

test("anonymous gifts use the owner's receipt address and are marked anonymous", async () => {
  mockPaystack(() => ({ status: true, data: { status: "pay_offline" } }));
  const res = await worker.fetch(post("/mpesa", { amount: 100, anonymous: true, phone: "254712345678" }), { ...env, ANON_EMAIL: "owner+anon@example.com" });
  assert.equal(res.status, 200);
  assert.equal(calls[0].body.email, "owner+anon@example.com");
  assert.equal(calls[0].body.metadata.anonymous, true);
});

test("browser preflight gets 204 with CORS headers", async () => {
  const res = await worker.fetch(new Request("https://w.example/mpesa", {
    method: "OPTIONS",
    headers: { Origin: ORIGIN, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type" },
  }), env);
  assert.equal(res.status, 204);
  assert.equal(res.headers.get("Access-Control-Allow-Origin"), ORIGIN);
  assert.match(res.headers.get("Access-Control-Allow-Headers"), /Content-Type/i);
});

// Run: node --test pay-worker/worker.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import worker from "./worker.js";
import { PDFDocument } from "pdf-lib";

const env = { PAYSTACK_SECRET_KEY: "sk_test_x" };
const ORIGIN = "https://prof.vumakua.com";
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
  assert.match(data.reference, /^COFFEE-[0-9A-F]{6}$/);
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
    const res = await worker.fetch(new Request("https://w.example/status?reference=COFFEE-98DA80", { headers: { Origin: ORIGIN } }), env);
    assert.equal((await res.json()).status, want, state);
    assert.equal(calls[0].url, "https://api.paystack.co/transaction/verify/COFFEE-98DA80");
  }
});

test("card goes to Paystack's hosted page, card channel only", async () => {
  mockPaystack(() => ({ status: true, data: { authorization_url: "https://checkout.paystack.com/abc" } }));
  const res = await worker.fetch(post("/card", { amount: 250, email: "a@b.co" }), env);
  assert.equal((await res.json()).authorization_url, "https://checkout.paystack.com/abc");
  assert.deepEqual(calls[0].body.channels, ["card"]);
  assert.equal(calls[0].body.callback_url, "https://prof.vumakua.com/success-page.html");
});

test("the old GitHub address still works and gets its payers back", async () => {
  mockPaystack(() => ({ status: true, data: { authorization_url: "https://checkout.paystack.com/abc" } }));
  const old = "https://profgekonge.github.io";
  const res = await worker.fetch(post("/card", { amount: 250, email: "a@b.co" }, old), env);
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("Access-Control-Allow-Origin"), old);
  assert.equal(calls[0].body.callback_url, old + "/profgekonge1/success-page.html");
  assert.equal(calls[0].body.metadata.cancel_action, old + "/profgekonge1/success-page.html?cancelled=1");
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

const PAID = {
  status: "success", reference: "COFFEE-98DA80", amount: 30000, currency: "KES", paid_at: "2026-12-06T09:15:00.000Z",
  channel: "mobile_money", receipt_number: "tlk4ab12cd",
  authorization: { mobile_money_number: "254712345678" },
  customer: { email: "jane@example.com" }, metadata: { purpose: "coffee", anonymous: false },
};
const get = (path) => new Request("https://w.example" + path, { headers: { Origin: ORIGIN } });

test("receipt details come from Paystack's verified record", async () => {
  mockPaystack(() => ({ status: true, data: PAID }));
  const res = await worker.fetch(get("/receipt?reference=COFFEE-98DA80"), env);
  const r = await res.json();
  assert.equal(res.status, 200);
  assert.equal(calls[0].url, "https://api.paystack.co/transaction/verify/COFFEE-98DA80");
  assert.equal(r.reference, "COFFEE-98DA80");
  assert.equal(r.amount, 300);
  assert.equal(r.method, "M-Pesa");
  assert.equal(r.mpesa_receipt, "TLK4AB12CD");
  assert.equal(r.paid_by, "ja••@example.com");          // masked, never the full email
  assert.equal(r.account, "+254 7•• ••• 678");            // masked phone
});

test("anonymous receipts name nobody", async () => {
  mockPaystack(() => ({ status: true, data: { ...PAID, metadata: { anonymous: true } } }));
  const r = await (await worker.fetch(get("/receipt?reference=COFFEE-98DA80"), env)).json();
  assert.equal(r.paid_by, "Anonymous");
});

test("receipt PDF is a real PDF", async () => {
  mockPaystack(() => ({ status: true, data: PAID }));
  const res = await worker.fetch(get("/receipt.pdf?reference=COFFEE-98DA80"), env);
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("Content-Type"), "application/pdf");
  assert.match(res.headers.get("Content-Disposition"), /COFFEE-98DA80\.pdf/);
  const bytes = new Uint8Array(await res.arrayBuffer());
  assert.equal(new TextDecoder().decode(bytes.slice(0, 5)), "%PDF-");
});

test("no receipt for unpaid or foreign payments", async () => {
  mockPaystack(() => ({ status: true, data: { ...PAID, status: "abandoned" } }));
  assert.equal((await worker.fetch(get("/receipt?reference=COFFEE-98DA80"), env)).status, 404);
  mockPaystack(() => ({ status: true, data: PAID }));
  assert.equal((await worker.fetch(get("/receipt?reference=ISP-123"), env)).status, 400);
  assert.equal(calls.length, 0);
});

test("receipt PDF opens in the browser from a plain link", async () => {
  mockPaystack(() => ({ status: true, data: PAID }));
  const res = await worker.fetch(new Request("https://w.example/receipt.pdf?reference=COFFEE-98DA80"), env); // no Origin: a link in a new tab
  assert.equal(res.status, 200);
  assert.match(res.headers.get("Content-Disposition"), /^inline; filename="COFFEE-98DA80\.pdf"/);
});

test("receipt names the drink and carries a QR back to its own page", async () => {
  mockPaystack(() => ({ status: true, data: { ...PAID, amount: 25000 } }));
  const r = await (await worker.fetch(get("/receipt?reference=COFFEE-98DA80"), env)).json();
  assert.equal(r.item, "Cappuccino");
  assert.ok(r.qr.size >= 21);
  assert.match(r.qr.path, /^M\d+ \d+h1v1h-1z/);
  mockPaystack(() => ({ status: true, data: { ...PAID, amount: 73000 } }));
  const own = await (await worker.fetch(get("/receipt?reference=COFFEE-98DA80"), env)).json();
  assert.equal(own.item, "Coffee, your size");
});

test("receipt PDF is a narrow till slip", async () => {
  mockPaystack(() => ({ status: true, data: PAID }));
  const res = await worker.fetch(get("/receipt.pdf?reference=COFFEE-98DA80"), env);
  const pdf = await PDFDocument.load(new Uint8Array(await res.arrayBuffer()));
  const { width, height } = pdf.getPage(0).getSize();
  assert.equal(width, 226); // 80 mm till roll
  assert.ok(height > width * 2);
});

test("a prompt cancelled on the phone is reported as failed at once, with the reason", async () => {
  for (const [state, why] of [["abandoned", "Transaction cancelled by user"], ["failed", "Insufficient funds"], ["ongoing", "The request timed out"]]) {
    mockPaystack(() => ({ status: true, data: { status: state, gateway_response: why } }));
    const data = await (await worker.fetch(new Request("https://w.example/status?reference=COFFEE-98DA80", { headers: { Origin: ORIGIN } }), env)).json();
    assert.equal(data.status, "failed", why);
    assert.equal(data.message, why);
  }
  mockPaystack(() => ({ status: true, data: { status: "ongoing", gateway_response: "Pending" } }));
  const still = await (await worker.fetch(new Request("https://w.example/status?reference=COFFEE-98DA80", { headers: { Origin: ORIGIN } }), env)).json();
  assert.equal(still.status, "pending");
});

test("cancelling on Paystack's card page comes back to the site", async () => {
  mockPaystack(() => ({ status: true, data: { authorization_url: "https://checkout.paystack.com/abc" } }));
  await worker.fetch(post("/card", { amount: 250, email: "a@b.co" }), env);
  assert.equal(calls[0].body.metadata.cancel_action, "https://prof.vumakua.com/success-page.html?cancelled=1");
});

// Coffee payments for profgekonge.github.io/profgekonge1, as a Cloudflare Worker.
//
// The site is static, so it cannot hold the Paystack secret key. This Worker does, as the
// secret PAYSTACK_SECRET_KEY, and makes the same calls as Vumakua ISP:
//   POST /mpesa   {amount, email | anonymous, phone: "2547XXXXXXXX"}  -> Paystack /charge with mobile_money (STK prompt)
//   GET  /status?reference=coffee_...                    -> Paystack /transaction/verify
//   POST /card    {amount, email | anonymous}                      -> Paystack /transaction/initialize, card only
// Only the portfolio's origin may call it (plus any listed in EXTRA_ORIGINS, for local testing).

const PAYSTACK = "https://api.paystack.co";
const SITE = "https://profgekonge.github.io/profgekonge1/";
const ORIGINS = ["https://profgekonge.github.io"];
const MIN_KES = 10;
const MAX_KES = 150000;

function allowedOrigin(request, env) {
  const origin = request.headers.get("Origin") || "";
  const extra = (env.EXTRA_ORIGINS || "").split(",").map((o) => o.trim()).filter(Boolean);
  return ORIGINS.concat(extra).includes(origin) ? origin : "";
}

function corsHeaders(origin) {
  const headers = { "Cache-Control": "no-store", Vary: "Origin" };
  if (origin) {
    headers["Access-Control-Allow-Origin"] = origin;
    headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS";
    headers["Access-Control-Allow-Headers"] = "Content-Type";
    headers["Access-Control-Max-Age"] = "86400";
  }
  return headers;
}

function reply(data, status, origin) {
  return new Response(JSON.stringify(data), { status, headers: { ...corsHeaders(origin), "Content-Type": "application/json" } });
}

async function paystack(env, path, body) {
  const response = await fetch(PAYSTACK + path, {
    method: body ? "POST" : "GET",
    headers: { Authorization: "Bearer " + env.PAYSTACK_SECRET_KEY, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const json = await response.json().catch(() => ({}));
  return { ok: response.ok && json.status === true, json, data: json.data || {} };
}

function checkAmount(value) {
  const amount = Number(value);
  if (!Number.isInteger(amount) || amount < MIN_KES || amount > MAX_KES) {
    return "Choose an amount from KES " + MIN_KES + " to KES " + MAX_KES.toLocaleString("en-KE") + ".";
  }
  return "";
}

// Paystack needs an email on every payment. Anonymous givers leave theirs out, so the
// receipt goes to the site owner's address (ANON_EMAIL) and the payment is marked anonymous.
function payerEmail(input, env) {
  const email = input.anonymous ? env.ANON_EMAIL || "" : input.email || "";
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ? email : "";
}

function newReference() {
  return "coffee_" + Date.now() + "_" + crypto.randomUUID().slice(0, 8);
}

async function mpesa(input, env) {
  const problem = checkAmount(input.amount);
  if (problem) return [{ message: problem }, 400];
  const email = payerEmail(input, env);
  if (!email) return [{ message: "Enter a valid email for the receipt." }, 400];
  if (!/^254[71]\d{8}$/.test(input.phone || "")) return [{ message: "Enter a Safaricom number like 0712 345 678." }, 400];
  const reference = newReference();
  const result = await paystack(env, "/charge", {
    email,
    amount: input.amount * 100,
    currency: "KES",
    reference,
    mobile_money: { phone: "+" + input.phone, provider: "mpesa" },
    metadata: { purpose: "coffee", anonymous: Boolean(input.anonymous) },
  });
  const state = result.data.status;
  if (result.ok && ["pay_offline", "pending", "send_otp", "success"].includes(state)) {
    return [{
      reference,
      status: state === "success" ? "success" : "pending",
      display_text: result.data.display_text || "Enter your M-Pesa PIN on the prompt to finish paying.",
    }, 200];
  }
  return [{ message: result.json.message || result.data.message || "M-Pesa could not send the prompt. Try again." }, 502];
}

async function status(reference, env) {
  if (!/^coffee_[\w-]+$/.test(reference || "")) return [{ message: "Unknown payment." }, 400];
  const result = await paystack(env, "/transaction/verify/" + encodeURIComponent(reference));
  if (!result.ok) return [{ status: "pending" }, 200]; // not recorded yet: keep waiting
  const state = result.data.status;
  if (state === "success") return [{ status: "success" }, 200];
  if (state === "failed" || state === "reversed") {
    return [{ status: "failed", message: result.data.gateway_response || "M-Pesa didn't complete the payment." }, 200];
  }
  return [{ status: "pending" }, 200]; // ongoing, pending, or abandoned while the prompt is still open
}

async function card(input, env) {
  const problem = checkAmount(input.amount);
  if (problem) return [{ message: problem }, 400];
  const email = payerEmail(input, env);
  if (!email) return [{ message: "Enter a valid email for the receipt." }, 400];
  const result = await paystack(env, "/transaction/initialize", {
    email,
    amount: input.amount * 100,
    currency: "KES",
    reference: newReference(),
    channels: ["card"],
    callback_url: SITE + "success-page.html",
    metadata: { purpose: "coffee", anonymous: Boolean(input.anonymous) },
  });
  if (result.ok && result.data.authorization_url) return [{ authorization_url: result.data.authorization_url }, 200];
  return [{ message: result.json.message || "Paystack could not start the card payment." }, 502];
}

export default {
  async fetch(request, env) {
    const origin = allowedOrigin(request, env);
    if (!origin) return reply({ message: "Not allowed." }, 403, "");
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders(origin) }); // a 204 cannot carry a body
    if (!env.PAYSTACK_SECRET_KEY) return reply({ message: "Payments are not set up yet." }, 503, origin);
    const url = new URL(request.url);
    try {
      let out;
      if (request.method === "POST" && url.pathname === "/mpesa") out = await mpesa(await request.json(), env);
      else if (request.method === "POST" && url.pathname === "/card") out = await card(await request.json(), env);
      else if (request.method === "GET" && url.pathname === "/status") out = await status(url.searchParams.get("reference"), env);
      else out = [{ message: "Not found." }, 404];
      return reply(out[0], out[1], origin);
    } catch (err) {
      return reply({ message: "Couldn't reach Paystack. Try again." }, 502, origin);
    }
  },
};

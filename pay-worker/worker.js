// Coffee payments for profgekonge.github.io/profgekonge1, as a Cloudflare Worker.
//
// The site is static, so it cannot hold the Paystack secret key. This Worker does, as the
// secret PAYSTACK_SECRET_KEY, and makes the same calls as Vumakua ISP:
//   POST /mpesa   {amount, email | anonymous, phone: "2547XXXXXXXX"}  -> Paystack /charge with mobile_money (STK prompt)
//   GET  /status?reference=coffee_...                    -> Paystack /transaction/verify
//   POST /card    {amount, email | anonymous}
//   GET  /receipt?reference=COFFEE-98DA80                  -> verified receipt details (masked payer)
//   GET  /receipt.pdf?reference=COFFEE-98DA80              -> the same receipt as a PDF                      -> Paystack /transaction/initialize, card only
// Only the portfolio's origin may call it (plus any listed in EXTRA_ORIGINS, for local testing).

import { PDFDocument, StandardFonts, rgb } from "pdf-lib";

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

// References look like COFFEE-98DA80. Paystack refuses a reused reference, so a clash
// (1 in 16 million) is retried once with a fresh one.
const REFERENCE = /^COFFEE-[0-9A-F]{6}$/;
function newReference() {
  const bytes = crypto.getRandomValues(new Uint8Array(3));
  return "COFFEE-" + Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("").toUpperCase();
}
async function startPayment(env, path, body) {
  let reference = newReference();
  let result = await paystack(env, path, { ...body, reference });
  if (!result.ok && /duplicate/i.test(result.json.message || "")) {
    reference = newReference();
    result = await paystack(env, path, { ...body, reference });
  }
  return { reference, result };
}

async function mpesa(input, env) {
  const problem = checkAmount(input.amount);
  if (problem) return [{ message: problem }, 400];
  const email = payerEmail(input, env);
  if (!email) return [{ message: "Enter a valid email for the receipt." }, 400];
  if (!/^254[71]\d{8}$/.test(input.phone || "")) return [{ message: "Enter a Safaricom number like 0712 345 678." }, 400];
  const { reference, result } = await startPayment(env, "/charge", {
    email,
    amount: input.amount * 100,
    currency: "KES",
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
  if (!REFERENCE.test(reference || "")) return [{ message: "Unknown payment." }, 400];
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
  const { result } = await startPayment(env, "/transaction/initialize", {
    email,
    amount: input.amount * 100,
    currency: "KES",
    channels: ["card"],
    callback_url: SITE + "success-page.html",
    metadata: { purpose: "coffee", anonymous: Boolean(input.anonymous) },
  });
  if (result.ok && result.data.authorization_url) return [{ authorization_url: result.data.authorization_url }, 200];
  return [{ message: result.json.message || "Paystack could not start the card payment." }, 502];
}

// ---------------------------------------------------------------- receipts

function maskEmail(email) {
  const [user, domain] = String(email || "").split("@");
  return domain ? user.slice(0, 2) + "••@" + domain : "";
}

function maskPhone(raw) {
  const d = String(raw || "").replace(/\D/g, "");
  return /^254\d{9}$/.test(d) ? "+254 " + d[3] + "•• ••• " + d.slice(-3) : "";
}

// The M-Pesa code the payer got by SMS, found the same way as in Vumakua ISP.
function mpesaCode(data) {
  const auth = data.authorization || {};
  return String(data.receipt_number || auth.receipt_number || "").trim().toUpperCase().slice(0, 50);
}

function receiptFrom(data) {
  const auth = data.authorization || {};
  const mpesa = data.channel === "mobile_money";
  const brand = String(auth.card_type || "Card").trim();
  return {
    reference: data.reference,
    amount: Number(data.amount) / 100,
    currency: data.currency || "KES",
    paid_at: data.paid_at || data.paidAt || data.transaction_date,
    method: mpesa ? "M-Pesa" : data.channel === "card" ? "Card" : String(data.channel || "Paystack"),
    account: mpesa ? maskPhone(auth.mobile_money_number || (data.customer || {}).phone)
      : auth.last4 ? brand.charAt(0).toUpperCase() + brand.slice(1) + " •••• " + auth.last4 : "",
    mpesa_receipt: mpesa ? mpesaCode(data) : "",
    paid_by: (data.metadata || {}).anonymous ? "Anonymous" : maskEmail((data.customer || {}).email) || "Anonymous",
  };
}

async function receipt(reference, env) {
  if (!REFERENCE.test(reference || "")) return [{ message: "Unknown payment." }, 400];
  const result = await paystack(env, "/transaction/verify/" + encodeURIComponent(reference));
  if (!result.ok || result.data.status !== "success" || result.data.reference !== reference) {
    return [{ message: "No completed payment has that reference." }, 404];
  }
  return [receiptFrom(result.data), 200];
}

function nairobiTime(iso) {
  const when = new Date(iso);
  if (isNaN(when)) return "";
  return new Intl.DateTimeFormat("en-KE", {
    timeZone: "Africa/Nairobi", day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit",
  }).format(when) + " (Nairobi time)";
}

const LOGO_GREEN = "M294 100 354 48 359 283 300 308 132 400 360 402 360 406 0 452 0 425 299 300Z";
const LOGO_INK = "M360 172 585 55 367 55 360 48 720 0 720 22 419 150 422 352 361 406Z";
const INK = rgb(0x23 / 255, 0x1f / 255, 0x20 / 255);
const GREEN = rgb(0x0f / 255, 0xa3 / 255, 0x4c / 255);
const MUTED = rgb(0x54 / 255, 0x5a / 255, 0x55 / 255);
const SOFT = rgb(0xe6 / 255, 0xec / 255, 0xe5 / 255);

async function receiptPdf(r) {
  const pdf = await PDFDocument.create();
  pdf.setTitle("Receipt " + r.reference);
  pdf.setAuthor("Fidelis Gekonge");
  const page = pdf.addPage([420, 595]); // A5
  const font = await pdf.embedFont(StandardFonts.Helvetica);
  const bold = await pdf.embedFont(StandardFonts.HelveticaBold);
  const W = 420;

  // Header band with the logo on a light tile
  page.drawRectangle({ x: 0, y: 495, width: W, height: 100, color: INK });
  page.drawRectangle({ x: 28, y: 515, width: 76, height: 60, color: rgb(0.953, 0.965, 0.949) });
  page.drawSvgPath(LOGO_GREEN, { x: 36, y: 564, scale: 0.083, color: GREEN });
  page.drawSvgPath(LOGO_INK, { x: 36, y: 564, scale: 0.083, color: INK });
  page.drawText("Payment receipt", { x: 120, y: 553, size: 20, font: bold, color: rgb(1, 1, 1) });
  page.drawText("Fidelis Gekonge (Prof Gekonge1)", { x: 120, y: 534, size: 10.5, font, color: rgb(0.79, 0.82, 0.78) });

  // Amount and PAID stamp
  const amount = r.currency + " " + r.amount.toLocaleString("en-KE", { minimumFractionDigits: 2 });
  page.drawText("Amount paid", { x: 28, y: 455, size: 10, font, color: MUTED });
  page.drawText(amount, { x: 28, y: 422, size: 28, font: bold, color: INK });
  page.drawRectangle({ x: W - 108, y: 422, width: 80, height: 30, borderColor: GREEN, borderWidth: 2, color: rgb(0.9, 0.97, 0.92) });
  page.drawText("PAID", { x: W - 87, y: 431, size: 14, font: bold, color: GREEN });

  // Details
  const rows = [
    ["Receipt number", r.reference],
    ["Date", nairobiTime(r.paid_at)],
    ["Paid with", r.method + (r.account ? "  " + r.account : "")],
  ];
  if (r.mpesa_receipt) rows.push(["M-Pesa code", r.mpesa_receipt]);
  rows.push(["Paid by", r.paid_by], ["For", "A coffee for Prof Gekonge1"]);
  let y = 380;
  for (const [label, value] of rows) {
    page.drawLine({ start: { x: 28, y: y + 18 }, end: { x: W - 28, y: y + 18 }, thickness: 0.6, color: SOFT });
    page.drawText(label, { x: 28, y, size: 10, font, color: MUTED });
    page.drawText(String(value || "-"), { x: 150, y, size: 11, font: bold, color: INK });
    y -= 34;
  }

  page.drawText("Thank you for keeping the free apps free.", { x: 28, y: y - 6, size: 12, font: bold, color: GREEN });
  page.drawRectangle({ x: 0, y: 0, width: W, height: 58, color: SOFT });
  page.drawText("Processed by Paystack and checked against Paystack's record.", { x: 28, y: 33, size: 8.5, font, color: MUTED });
  page.drawText("profgekonge.github.io/profgekonge1", { x: 28, y: 19, size: 8.5, font: bold, color: INK });
  return pdf.save();
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // The PDF opens from a plain link in a new tab, which sends no Origin. It only shows a
    // verified, masked receipt for a reference the payer already has, so it is open to links.
    if (request.method === "GET" && url.pathname === "/receipt.pdf") {
      if (!env.PAYSTACK_SECRET_KEY) return reply({ message: "Payments are not set up yet." }, 503, "");
      try {
        const [data, code] = await receipt(url.searchParams.get("reference"), env);
        if (code !== 200) return reply(data, code, "");
        return new Response(await receiptPdf(data), { status: 200, headers: {
          "Content-Type": "application/pdf",
          "Content-Disposition": 'inline; filename="' + data.reference + '.pdf"',
          "Cache-Control": "private, max-age=300",
        } });
      } catch (err) {
        return reply({ message: "Couldn't make the receipt. Try again." }, 502, "");
      }
    }
    const origin = allowedOrigin(request, env);
    if (!origin) return reply({ message: "Not allowed." }, 403, "");
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: corsHeaders(origin) }); // a 204 cannot carry a body
    if (!env.PAYSTACK_SECRET_KEY) return reply({ message: "Payments are not set up yet." }, 503, origin);
    try {
      let out;
      if (request.method === "POST" && url.pathname === "/mpesa") out = await mpesa(await request.json(), env);
      else if (request.method === "POST" && url.pathname === "/card") out = await card(await request.json(), env);
      else if (request.method === "GET" && url.pathname === "/status") out = await status(url.searchParams.get("reference"), env);
      else if (request.method === "GET" && url.pathname === "/receipt") out = await receipt(url.searchParams.get("reference"), env);
      else out = [{ message: "Not found." }, 404];
      return reply(out[0], out[1], origin);
    } catch (err) {
      return reply({ message: "Couldn't reach Paystack. Try again." }, 502, origin);
    }
  },
};

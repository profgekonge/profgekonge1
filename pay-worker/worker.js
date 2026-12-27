// Coffee payments for prof.vumakua.com, as a Cloudflare Worker.
//
// The site is static, so it cannot hold the Paystack secret key. This Worker does, as the
// secret PAYSTACK_SECRET_KEY, and makes the same calls as Vumakua ISP:
//   POST /mpesa   {amount, email | anonymous, phone: "2547XXXXXXXX"}  -> Paystack /charge with mobile_money (STK prompt)
//   GET  /status?reference=coffee_...                    -> Paystack /transaction/verify
//   POST /card    {amount, email | anonymous}                -> Paystack /transaction/initialize, card only
//   GET  /receipt?reference=COFFEE-98DA80                  -> verified receipt details (masked payer)
//   GET  /receipt.pdf?reference=COFFEE-98DA80              -> the same receipt as a till-slip PDF
// Only the portfolio's origin may call it (plus any listed in EXTRA_ORIGINS, for local testing).

import { PDFDocument, StandardFonts, rgb, degrees } from "pdf-lib";
import qrcode from "qrcode-generator";

const PAYSTACK = "https://api.paystack.co";
const SITE = "https://prof.vumakua.com/";
// The old GitHub address still works, so payments carry on while the site moves.
const SITES = { "https://prof.vumakua.com": SITE, "https://profgekonge.github.io": "https://profgekonge.github.io/profgekonge1/" };
const siteFor = (origin) => SITES[origin] || SITE; // send payers back to the address they came from
const MIN_KES = 10;
const MAX_KES = 150000;

function allowedOrigin(request, env) {
  const origin = request.headers.get("Origin") || "";
  const extra = (env.EXTRA_ORIGINS || "").split(",").map((o) => o.trim()).filter(Boolean);
  return Object.keys(SITES).concat(extra).includes(origin) ? origin : "";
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

const FINAL_FAILURE = /cancel|declin|insufficient|timed? ?out|expired|rejected|wrong pin|invalid pin/i;

async function status(reference, env) {
  if (!REFERENCE.test(reference || "")) return [{ message: "Unknown payment." }, 400];
  const result = await paystack(env, "/transaction/verify/" + encodeURIComponent(reference));
  if (!result.ok) return [{ status: "pending" }, 200]; // not recorded yet: keep waiting
  const state = result.data.status;
  const why = String(result.data.gateway_response || "");
  if (state === "success") return [{ status: "success" }, 200];
  // A prompt cancelled on the phone, a short balance or an expired prompt is over: say so now
  // instead of waiting out the countdown.
  if (state === "failed" || state === "reversed" || FINAL_FAILURE.test(why)) {
    return [{ status: "failed", message: why || "M-Pesa didn't complete the payment." }, 200];
  }
  return [{ status: "pending" }, 200]; // ongoing, pending, or abandoned while the prompt is still open
}

async function card(input, env, site) {
  const problem = checkAmount(input.amount);
  if (problem) return [{ message: problem }, 400];
  const email = payerEmail(input, env);
  if (!email) return [{ message: "Enter a valid email for the receipt." }, 400];
  const { result } = await startPayment(env, "/transaction/initialize", {
    email,
    amount: input.amount * 100,
    currency: "KES",
    channels: ["card"],
    callback_url: site + "success-page.html",
    metadata: { purpose: "coffee", anonymous: Boolean(input.anonymous), cancel_action: site + "success-page.html?cancelled=1" },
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

// The cup sizes on the checkout. Any other amount is the giver's own size.
const DRINKS = { 100: "Espresso", 250: "Cappuccino", 500: "Large latte", 1000: "Coffee for the team" };

// A QR code as one SVG path in module units (one 1x1 square per dark module), so both
// the success page and the PDF can draw it without another library.
function qrPath(text) {
  const q = qrcode(0, "M");
  q.addData(text);
  q.make();
  const size = q.getModuleCount();
  let path = "";
  for (let r = 0; r < size; r++) for (let c = 0; c < size; c++) if (q.isDark(r, c)) path += "M" + c + " " + r + "h1v1h-1z";
  return { size, path };
}

function receiptFrom(data) {
  const auth = data.authorization || {};
  const mpesa = data.channel === "mobile_money";
  const brand = String(auth.card_type || "Card").trim();
  const amount = Number(data.amount) / 100;
  return {
    reference: data.reference,
    amount,
    item: DRINKS[amount] || "Coffee, your size",
    currency: data.currency || "KES",
    paid_at: data.paid_at || data.paidAt || data.transaction_date,
    method: mpesa ? "M-Pesa" : data.channel === "card" ? "Card" : String(data.channel || "Paystack"),
    account: mpesa ? maskPhone(auth.mobile_money_number || (data.customer || {}).phone)
      : auth.last4 ? brand.charAt(0).toUpperCase() + brand.slice(1) + " •••• " + auth.last4 : "",
    mpesa_receipt: mpesa ? mpesaCode(data) : "",
    paid_by: (data.metadata || {}).anonymous ? "Anonymous" : maskEmail((data.customer || {}).email) || "Anonymous",
    qr: qrPath(SITE + "success-page.html?reference=" + data.reference),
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

function slipTime(iso) {
  const when = new Date(iso);
  if (isNaN(when)) return "";
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Nairobi", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false,
  }).format(when) + " EAT";
}

const LOGO_GREEN = "M294 100 354 48 359 283 300 308 132 400 360 402 360 406 0 452 0 425 299 300Z";
const LOGO_INK = "M360 172 585 55 367 55 360 48 720 0 720 22 419 150 422 352 361 406Z";
const hex = (h) => rgb(parseInt(h.slice(0, 2), 16) / 255, parseInt(h.slice(2, 4), 16) / 255, parseInt(h.slice(4, 6), 16) / 255);
const INK = hex("231f20");
const GREEN = hex("0fa34c");
const MUTED = hex("6b6660");
const PAPER = hex("fffdf7");
const TABLE = hex("e9e4da");
const COFFEE = hex("5b3a29");

// An 80 mm café till slip: zigzag torn edges, a coffee ring, a rubber PAID stamp and a QR
// back to the verified receipt page.
async function receiptPdf(r) {
  const pdf = await PDFDocument.create();
  pdf.setTitle("Receipt " + r.reference);
  pdf.setAuthor("Fidelis Gekonge");
  const W = 226, H = 544;
  const page = pdf.addPage([W, H]);
  const mono = await pdf.embedFont(StandardFonts.Courier);
  const bold = await pdf.embedFont(StandardFonts.CourierBold);
  const L = 26, R = W - 26; // text margins on the slip
  let y = 0;                // distance from the top of the page

  const text = (t, x, size, font = mono, color = INK) => page.drawText(t, { x, y: H - y, size, font, color });
  const centre = (t, size, font = mono, color = INK) => text(t, (W - font.widthOfTextAtSize(t, size)) / 2, size, font, color);
  const row = (label, value, size = 7.5, font = mono) => {
    value = String(value || "-");
    text(label, L, size, font === bold && size > 9 ? bold : mono, font === bold && size > 9 ? INK : MUTED);
    text(value, R - font.widthOfTextAtSize(value, size), size, font);
  };
  const rule = () => page.drawLine({ start: { x: L, y: H - y }, end: { x: R, y: H - y }, thickness: 0.7, color: MUTED, dashArray: [2, 2] });

  // Table and torn paper
  page.drawRectangle({ x: 0, y: 0, width: W, height: H, color: TABLE });
  const top = 14, bottom = H - 14, x0 = 12, x1 = W - 12, tooth = 6;
  let edge = "M" + x0 + " " + (top + 4);
  for (let x = x0; x < x1; x += tooth) edge += "L" + Math.min(x + tooth / 2, x1) + " " + top + "L" + Math.min(x + tooth, x1) + " " + (top + 4);
  edge += "L" + x1 + " " + (bottom - 4);
  for (let x = x1; x > x0; x -= tooth) edge += "L" + Math.max(x - tooth / 2, x0) + " " + bottom + "L" + Math.max(x - tooth, x0) + " " + (bottom - 4);
  edge += "Z";
  page.drawSvgPath(edge, { x: 2, y: H - 2, color: hex("cfc8bb"), opacity: 0.6 }); // shadow
  page.drawSvgPath(edge, { x: 0, y: H, color: PAPER });

  // A faint coffee ring, as if the cup sat on the slip
  page.drawCircle({ x: 168, y: H - 118, size: 30, borderColor: COFFEE, borderWidth: 3.5, borderOpacity: 0.09 });
  page.drawCircle({ x: 171, y: H - 120, size: 27, borderColor: COFFEE, borderWidth: 1.2, borderOpacity: 0.07 });

  // Header
  const s = 0.062; // logo is 720 x 455 units
  page.drawSvgPath(LOGO_GREEN, { x: (W - 720 * s) / 2, y: H - 34, scale: s, color: GREEN });
  page.drawSvgPath(LOGO_INK, { x: (W - 720 * s) / 2, y: H - 34, scale: s, color: INK });
  y = 80; centre("PROF GEKONGE1 CAFÉ", 11, bold);
  y = 93; centre("Brewed in Kisii, Kenya", 7.5);
  y = 103; centre("prof.vumakua.com", 6.5, mono, MUTED);
  y = 116; rule();

  y = 132; row("Ref", r.reference, 7.5, bold);
  y = 144; row("Date", slipTime(r.paid_at));
  y = 156; rule();

  y = 174; text("1 x " + r.item, L, 8.5, bold);
  const each = r.currency + " " + r.amount.toLocaleString("en-KE", { minimumFractionDigits: 2 });
  y = 186; row("", each, 8);
  y = 198; rule();
  y = 216; row("TOTAL", each, 11, bold);
  y = 226; rule();

  y = 242; row("Paid with", r.method);
  if (r.account) { y += 12; row("Account", r.account); }
  if (r.mpesa_receipt) { y += 12; row("M-Pesa code", r.mpesa_receipt, 7.5, bold); }
  y += 12; row("Paid by", r.paid_by);
  y += 12; rule();

  // The rubber stamp, tilted, with the logo
  const ox = 62, oy = H - (y + 56), a = 9, rad = (a * Math.PI) / 180;
  const at = (lx, ly) => ({ x: ox + lx * Math.cos(rad) - ly * Math.sin(rad), y: oy + lx * Math.sin(rad) + ly * Math.cos(rad) });
  const ink = { color: GREEN, opacity: 0.82, rotate: degrees(a) };
  page.drawRectangle({ x: ox, y: oy, width: 104, height: 38, borderColor: GREEN, borderWidth: 2.2, borderOpacity: 0.82, rotate: degrees(a) });
  page.drawRectangle({ ...at(3, 3), width: 98, height: 32, borderColor: GREEN, borderWidth: 0.7, borderOpacity: 0.82, rotate: degrees(a) });
  page.drawSvgPath(LOGO_GREEN, { ...at(9, 30), scale: 0.032, ...ink });
  page.drawSvgPath(LOGO_INK, { ...at(9, 30), scale: 0.032, ...ink });
  page.drawText("PAID", { ...at(38, 12), size: 17, font: bold, ...ink });
  page.drawText("thank you", { ...at(41, 5), size: 5.5, font: mono, ...ink });
  y += 72;

  // QR back to this receipt's verified page
  const q = 64;
  page.drawSvgPath(r.qr.path, { x: (W - q) / 2, y: H - y, scale: q / r.qr.size, color: INK });
  y += q + 12; centre("Scan to check this receipt", 6.5, mono, MUTED);
  y += 20; centre("Barista: Fidelis", 8, bold);
  y += 14; centre("Thank you for keeping", 7.5);
  y += 10; centre("the free apps free.", 7.5);
  y += 18; centre("Paid through Paystack and checked", 5.8, mono, MUTED);
  y += 8; centre("against Paystack's own record.", 5.8, mono, MUTED);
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
      else if (request.method === "POST" && url.pathname === "/card") out = await card(await request.json(), env, siteFor(origin));
      else if (request.method === "GET" && url.pathname === "/status") out = await status(url.searchParams.get("reference"), env);
      else if (request.method === "GET" && url.pathname === "/receipt") out = await receipt(url.searchParams.get("reference"), env);
      else out = [{ message: "Not found." }, 404];
      return reply(out[0], out[1], origin);
    } catch (err) {
      return reply({ message: "Couldn't reach Paystack. Try again." }, 502, origin);
    }
  },
};

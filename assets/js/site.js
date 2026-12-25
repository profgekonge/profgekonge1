(function () {
  "use strict";
  var doc = document.documentElement;
  // Pages live at different depths; <html data-root="../"> says how to reach the site root.
  var ROOT = doc.getAttribute("data-root") || "";
  // Payment server (pay-worker/): holds the Paystack secret key, sends M-Pesa prompts, makes receipts.
  var PAY_API = "https://prof-coffee-pay.profgekonge.workers.dev";
  doc.classList.add("js");

  // Central loader: lift it once the page and its images are in, but keep it up long
  // enough to read as a moment rather than a flicker. CSS removes it after 3.5s regardless.
  // Long enough for the logo's halves to fold in once; CSS still clears it after 3.5s.
  var started = Date.now();
  var lift = function () {
    setTimeout(function () { doc.classList.add("is-loaded"); }, Math.max(0, 1200 - (Date.now() - started)));
  };
  if (document.readyState === "complete") lift(); else window.addEventListener("load", lift);

  // Theme: the <head> applies a saved choice before paint; this handles the toggle.
  function saveTheme(value) {
    try { localStorage.setItem("theme", value); } catch (e) { /* private mode: keep for this visit only */ }
  }
  var themeBtn = document.querySelector(".theme-btn");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var current = doc.getAttribute("data-theme") ||
        (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
      var next = current === "dark" ? "light" : "dark";
      doc.setAttribute("data-theme", next);
      saveTheme(next);
    });
  }

  // Mobile menu
  var menuBtn = document.querySelector(".menu-btn");
  var nav = document.getElementById("nav");
  if (menuBtn && nav) {
    menuBtn.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", String(open));
      menuBtn.textContent = open ? "Close" : "Menu";
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && nav.classList.contains("open")) { menuBtn.click(); menuBtn.focus(); }
    });
  }

  // Floating WhatsApp: a small card with a chat button, a call link and email
  var waBtn = document.querySelector(".wa-fab");
  var waPanel = document.getElementById("wa-panel");
  if (waBtn && waPanel) {
    var setWa = function (open) {
      waPanel.hidden = !open;
      waBtn.setAttribute("aria-expanded", String(open));
      if (open) waPanel.querySelector(".wa-start").focus();
    };
    waBtn.addEventListener("click", function () { setWa(waPanel.hidden); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !waPanel.hidden) { setWa(false); waBtn.focus(); }
    });
    document.addEventListener("click", function (e) {
      if (!waPanel.hidden && !e.target.closest(".wa-float")) setWa(false);
    });
  }

  // Copy email
  document.querySelectorAll("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (!navigator.clipboard) return;
      navigator.clipboard.writeText(btn.getAttribute("data-copy")).then(function () {
        btn.textContent = "Copied";
        setTimeout(function () { btn.textContent = "Copy email"; }, 2000);
      }, function () {});
    });
  });

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Home hero: screenshots of the work crossfade behind the headline
  var hero = document.querySelector("[data-carousel]");
  if (hero) {
    var slides = hero.querySelectorAll(".hero-slide");
    var dots = hero.querySelectorAll("[data-slide]");
    var slideLink = hero.querySelector("[data-slide-link]");
    var toggle = hero.querySelector("[data-carousel-toggle]");
    var mark = reduceMotion ? null : hero.querySelector(".hero-mark");
    var current = 0, timer = null, paused = reduceMotion;
    // Hidden slides wait in data-src/data-srcset so they don't slow the first paint
    var load = function (img) {
      if (img.hasAttribute("data-srcset")) { img.srcset = img.getAttribute("data-srcset"); img.removeAttribute("data-srcset"); }
      if (img.hasAttribute("data-src")) { img.src = img.getAttribute("data-src"); img.removeAttribute("data-src"); }
    };
    var loadAll = function () { slides.forEach(load); };
    if (document.readyState === "complete") loadAll(); else window.addEventListener("load", loadAll);
    var show = function (n) {
      slides[current].classList.remove("is-active");
      dots[current].removeAttribute("aria-current");
      current = (n + slides.length) % slides.length;
      load(slides[current]);
      slides[current].classList.add("is-active");
      if (mark) {
        mark.classList.remove("is-folding");
        void mark.offsetWidth; // restart, so the halves crisscross back in with each new slide
        mark.classList.add("is-folding");
      }
      dots[current].setAttribute("aria-current", "true");
      slideLink.href = slides[current].getAttribute("data-href");
      slideLink.querySelector("b").textContent = slides[current].getAttribute("data-name");
    };
    var stop = function () { clearInterval(timer); timer = null; };
    var start = function () {
      if (timer || paused || document.hidden) return;
      timer = setInterval(function () { show(current + 1); }, 5500);
    };
    toggle.setAttribute("aria-pressed", String(paused));
    toggle.addEventListener("click", function () {
      paused = !paused;
      toggle.setAttribute("aria-pressed", String(paused));
      if (paused) stop(); else start();
    });
    dots.forEach(function (dot) {
      dot.addEventListener("click", function () {
        stop();
        show(parseInt(dot.getAttribute("data-slide"), 10));
        start();
      });
    });
    // Hold still while someone is using the controls or the tab is in the background
    hero.addEventListener("focusin", stop);
    hero.addEventListener("focusout", start);
    document.addEventListener("visibilitychange", function () { if (document.hidden) stop(); else start(); });
    start();
  }

  // Reveal sections as they scroll into view
  var reveals = document.querySelectorAll(".reveal");
  if (reduceMotion || !("IntersectionObserver" in window)) {
    reveals.forEach(function (el) { el.classList.add("in"); });
  } else {
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("in");
          seen.unobserve(entry.target);
        }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.12 });
    reveals.forEach(function (el) { seen.observe(el); });
  }

  // Work page filter
  var chips = document.querySelectorAll("[data-filter]");
  var rows = document.querySelectorAll(".rows .row");
  var count = document.querySelector(".filter-count");
  function applyFilter(group) {
    var shown = 0;
    rows.forEach(function (row) {
      var match = group === "all" || row.getAttribute("data-groups").split(" ").indexOf(group) !== -1;
      row.hidden = !match;
      if (match) shown += 1;
    });
    chips.forEach(function (chip) {
      chip.setAttribute("aria-pressed", String(chip.getAttribute("data-filter") === group));
    });
    if (count) count.textContent = group === "all" ? "" : "Showing " + shown + " of " + rows.length + " projects";
  }
  chips.forEach(function (chip) {
    chip.addEventListener("click", function () { applyFilter(chip.getAttribute("data-filter")); });
  });

  // Contact page: turn the answers into a brief, sent by email or WhatsApp
  var brief = document.getElementById("brief");
  if (brief) {
    var preview = document.getElementById("brief-text");
    var compose = function () {
      var needs = Array.prototype.map.call(brief.querySelectorAll('input[name="need"]:checked'), function (i) { return i.value; });
      var about = brief.elements.about.value.trim();
      var name = brief.elements.name.value.trim();
      var lines = ["Hello Fidelis,", ""];
      lines.push("I need: " + (needs.length ? needs.join(", ") : "not sure yet"));
      lines.push("When: " + brief.elements.when.value);
      lines.push("Budget: " + brief.elements.budget.value);
      if (about) lines.push("", about);
      lines.push("", name ? "From " + name : "");
      return lines.join("\n").trim();
    };
    var update = function () { preview.textContent = compose(); };
    // One step at a time when JavaScript runs; without it all three steps stay on the page.
    var steps = brief.querySelectorAll(".step");
    var marks = brief.querySelectorAll(".brief-progress li");
    brief.classList.add("is-wizard");
    var goTo = function (n, focus) {
      steps.forEach(function (step) { step.hidden = step.getAttribute("data-step") !== String(n); });
      marks.forEach(function (li) {
        var k = Number(li.getAttribute("data-for"));
        if (k === n) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
        li.classList.toggle("is-done", k < n);
      });
      if (focus) {
        brief.querySelector('[data-step="' + n + '"] legend').focus();
        brief.scrollIntoView({ block: "start", behavior: reduceMotion ? "auto" : "smooth" });
      }
    };
    var currentStep = function () {
      var shown = brief.querySelector(".step:not([hidden])");
      return shown ? Number(shown.getAttribute("data-step")) : 1;
    };
    brief.querySelectorAll("[data-next]").forEach(function (b) {
      b.addEventListener("click", function () { update(); goTo(currentStep() + 1, true); });
    });
    brief.querySelectorAll("[data-back]").forEach(function (b) {
      b.addEventListener("click", function () { goTo(currentStep() - 1, true); });
    });
    goTo(1, false);
    brief.addEventListener("input", update);
    brief.addEventListener("change", update);
    brief.addEventListener("submit", function (e) { e.preventDefault(); });
    update();
    brief.querySelectorAll("[data-send]").forEach(function (link) {
      link.addEventListener("click", function (e) {
        e.preventDefault();
        var text = compose();
        if (link.getAttribute("data-send") === "email") {
          window.location.href = link.getAttribute("href").split("?")[0] +
            "?subject=" + encodeURIComponent("Project brief") + "&body=" + encodeURIComponent(text);
        } else {
          window.open("https://wa.me/" + link.getAttribute("href").split("wa.me/")[1].split("?")[0] +
            "?text=" + encodeURIComponent(text), "_blank", "noopener");
        }
      });
    });
  }

  // Success page: show Paystack's verified record and offer the PDF receipt
  var receiptCard = document.getElementById("receipt");
  if (receiptCard) {
    var params = new URLSearchParams(window.location.search);
    var payRef = (params.get("reference") || params.get("trxref") || "").trim();
    var states = document.querySelectorAll(".thanks-state");
    var showState = function (name) {
      states.forEach(function (el) { el.hidden = el.getAttribute("data-state") !== name; });
    };
    var fill = function (key, value) {
      document.querySelectorAll('[data-r="' + key + '"]').forEach(function (el) { el.textContent = value; });
    };
    var checkPayment = function (tries) {
      showState("checking");
      if (params.get("cancelled")) return showState("failed"); // cancelled on Paystack's card page
      if (!payRef) { fill("why", "This page needs a payment reference. Open it from the payment dialog."); return showState("unknown"); }
      fetch(PAY_API + "/receipt?reference=" + encodeURIComponent(payRef)).then(function (r) {
        return r.json().then(function (data) { return { ok: r.ok, data: data }; });
      }).then(function (res) {
        if (!res.ok) {
          // A card payment can take a few seconds to show as complete
          if (tries > 1) return setTimeout(function () { checkPayment(tries - 1); }, 3000);
          if (res.data.message) fill("why", res.data.message + " If you just paid, wait a minute and check again.");
          return showState("unknown");
        }
        var d = res.data;
        fill("amount", d.currency + " " + Number(d.amount).toLocaleString("en-KE", { minimumFractionDigits: 2 }));
        fill("item", "1 x " + (d.item || "Coffee"));
        fill("reference", d.reference);
        fill("date", new Date(d.paid_at).toLocaleString("en-GB", {
          timeZone: "Africa/Nairobi", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false
        }) + " EAT");
        fill("method", d.method);
        fill("account", d.account);
        fill("mpesa_receipt", d.mpesa_receipt);
        fill("paid_by", d.paid_by);
        document.querySelector('[data-row="account"]').hidden = !d.account;
        document.querySelector('[data-row="mpesa"]').hidden = !d.mpesa_receipt;
        // The QR comes from the server as one path in module units
        var qr = document.querySelector("[data-qr]");
        if (d.qr && d.qr.path) {
          qr.setAttribute("d", d.qr.path);
          qr.parentNode.setAttribute("viewBox", "-2 -2 " + (d.qr.size + 4) + " " + (d.qr.size + 4));
        } else {
          qr.closest("figure").hidden = true;
        }
        showState("paid"); // the slip prints out of the till (CSS)
      }).catch(function () {
        fill("why", "Couldn't reach the payment server. Check your connection and try again.");
        showState("unknown");
      });
    };
    document.querySelector("[data-receipt-retry]").addEventListener("click", function () { checkPayment(1); });
    // The PDF opens in a new tab straight from the payment server
    document.querySelector("[data-receipt-link]").href = PAY_API + "/receipt.pdf?reference=" + encodeURIComponent(payRef);
    checkPayment(4);
  }

  // Buy me a coffee, in our own dialog: M-Pesa sends a PIN prompt to the phone, card goes to
  // Paystack's hosted page. Both need a small server that holds the Paystack secret key
  // (the same calls as Vumakua ISP: POST /charge with mobile_money, and transaction/initialize).
  // That server answers:
  //   POST {PAY_API}/mpesa   {amount, email, phone: "2547XXXXXXXX"} -> {reference, display_text}
  //   GET  {PAY_API}/status?reference=...                        -> {status: "success"|"pending"|"failed", message}
  //   POST {PAY_API}/card    {amount, email}                      -> {authorization_url}
  // The server is pay-worker/worker.js (a Cloudflare Worker). Paste its URL into PAY_API once it is deployed.
  var PAYSTACK_KEY = "pk_live_8a364e85699350340d7651891a6d8afe5f922957"; // a pk_ key is public by design
  var dialog = document.getElementById("coffee");
  var openers = document.querySelectorAll('[data-open="coffee"]');
  if (!dialog || !openers.length) return;
  var form = dialog.querySelector("form");
  var errorEl = dialog.querySelector(".coffee-error");
  var payBtn = document.getElementById("coffee-pay");
  var payLabel = payBtn.querySelector("[data-pay-label]");
  var body = dialog.querySelector(".pay-body");
  var wait = dialog.querySelector(".pay-wait");
  var waitText = dialog.querySelector(".pay-wait-text");
  var done = dialog.querySelector(".pay-done");
  var fail = dialog.querySelector(".pay-fail");
  var failTitle = fail.querySelector("[data-fail-title]");
  var failText = fail.querySelector(".pay-fail-text");
  var retryBtn = fail.querySelector("[data-retry]");
  var lastPrompt = null; // the M-Pesa payment to send again from Try again
  var ownCup = dialog.querySelector(".own-cup");
  var stkAmount = dialog.querySelector("[data-stk-amount]");
  var clockBar = dialog.querySelector(".pay-clock-bar");
  var clockText = dialog.querySelector("[data-countdown]");
  var clock = null;
  var WAIT_SECONDS = 120; // matches the polling below: 30 checks, 4 seconds apart
  var phoneInput = document.getElementById("coffee-phone");
  var poller = null;

  function picked(name) {
    var el = form.querySelector('input[name="' + name + '"]:checked');
    return el ? el.value : "";
  }
  function showError(msg) {
    errorEl.textContent = msg;
    errorEl.hidden = !msg;
  }
  // A gentle countdown under the phone while the PIN prompt is open
  function startClock() {
    stopClock();
    var started = Date.now();
    var tick = function () {
      var left = Math.max(0, WAIT_SECONDS - Math.floor((Date.now() - started) / 1000));
      clockText.textContent = Math.floor(left / 60) + ":" + String(left % 60).padStart(2, "0");
      clockBar.style.transform = "scaleX(" + (left / WAIT_SECONDS) + ")";
      if (!left) stopClock();
    };
    tick();
    clock = setInterval(tick, 1000);
  }
  function stopClock() {
    clearInterval(clock);
    clock = null;
  }
  function setWaiting(on, text) {
    body.hidden = on;
    wait.hidden = !on;
    done.hidden = true;
    fail.hidden = true;
    payBtn.hidden = on;
    if (!on) { stopClock(); wait.classList.remove("is-prompted"); }
    if (text) waitText.textContent = text;
  }
  function reset() {
    clearTimeout(poller);
    poller = null;
    setWaiting(false);
    showError("");
    payBtn.disabled = false;
  }
  // Amount: one of the four tiles, or whatever is typed in the KES box (typing clears the tiles).
  var customInput = document.getElementById("coffee-custom");
  var amountHint = document.getElementById("amount-hint");
  var HINT = amountHint.textContent;
  function customKes() {
    var raw = customInput.value.trim();
    if (!raw) return { empty: true, kes: 0 };
    var v = Number(raw);
    if (!Number.isInteger(v)) return { kes: 0, msg: "Use a whole number of shillings." };
    if (v < 10) return { kes: 0, msg: "The smallest amount is KES 10." };
    if (v > 150000) return { kes: 0, msg: "The largest amount is KES 150,000." };
    return { kes: v };
  }
  function amountKes() {
    var tile = picked("pay-amount");
    return tile ? parseInt(tile, 10) : customKes().kes;
  }
  function syncForm() {
    var method = picked("pay-method");
    dialog.querySelectorAll("[data-panel]").forEach(function (panel) {
      panel.hidden = panel.getAttribute("data-panel") !== method;
    });
    var own = customKes();
    amountHint.textContent = own.msg || HINT;
    amountHint.classList.toggle("is-error", Boolean(own.msg));
    customInput.setAttribute("aria-invalid", String(Boolean(own.msg)));
    var kes = amountKes();
    payLabel.textContent = kes ? "Pay KES " + kes.toLocaleString("en-KE") : "Pay";
    payBtn.disabled = !kes;
    stkAmount.textContent = "KES " + (kes || 0).toLocaleString("en-KE");
    pourOwnCup(own.kes);
  }
  // The mug beside the KES box fills as the amount grows (log scale: KES 10 is a splash,
  // KES 2,000 is full) and overflows from KES 5,000. Empty when nothing valid is typed.
  function pourOwnCup(kes) {
    var level = kes ? 0.1 + 0.9 * Math.min(1, Math.log(kes / 10) / Math.log(200)) : 0;
    ownCup.style.setProperty("--level", level.toFixed(3));
    ownCup.classList.toggle("is-overflow", kes >= 5000);
  }
  customInput.addEventListener("input", function () {
    if (customInput.value.trim()) {
      form.querySelectorAll('input[name="pay-amount"]').forEach(function (r) { r.checked = false; });
    }
    syncForm();
  });
  form.querySelectorAll('input[name="pay-amount"]').forEach(function (r) {
    r.addEventListener("change", function () { customInput.value = ""; syncForm(); });
  });
  // Anonymous: no email asked for. Paystack still needs one, so the server (or, for the card
  // popup, the page) uses the owner's receipt address and marks the gift anonymous.
  var anon = document.getElementById("coffee-anon");
  var emailBox = dialog.querySelector(".pay-email");
  anon.addEventListener("change", function () { emailBox.hidden = anon.checked; });
  form.addEventListener("change", syncForm);

  // 0712 345 678, 712345678, +254 712 345 678 and 254712345678 all become 254712345678
  function mpesaNumber(raw) {
    var d = raw.replace(/\D/g, "");
    if (/^0[71]\d{8}$/.test(d)) d = "254" + d.slice(1);
    else if (/^[71]\d{8}$/.test(d)) d = "254" + d;
    return /^254[71]\d{8}$/.test(d) ? d : "";
  }

  // Paid: steam rises and the logo folds onto the cup, then the receipt page opens.
  function succeed(reference) {
    var go = function () { window.location.href = ROOT + "success-page.html?reference=" + encodeURIComponent(reference); };
    if (!dialog.open) return go();
    clearTimeout(poller);
    stopClock();
    body.hidden = true;
    wait.hidden = true;
    payBtn.hidden = true;
    done.hidden = false;
    setTimeout(go, reduceMotion ? 900 : 2200);
  }

  function api(path, payload) {
    return fetch(PAY_API + path, payload ? {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload)
    } : {}).catch(function () {
      throw new Error("Couldn't reach the payment server. Check your connection and try again.");
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) {
        if (!r.ok) throw new Error(data.message || "The payment server said no (" + r.status + ").");
        return data;
      });
    });
  }

  // Not paid: a spilled cup, the reason in plain words, and Try again / Start over.
  function showFail(title, text) {
    clearTimeout(poller);
    poller = null;
    stopClock();
    wait.classList.remove("is-prompted");
    body.hidden = true;
    wait.hidden = true;
    done.hidden = true;
    payBtn.hidden = true;
    fail.hidden = false;
    failTitle.textContent = title;
    failText.textContent = text;
    retryBtn.focus();
  }
  function failReason(message) {
    var m = String(message || "");
    if (/cancel/i.test(m)) return "The M-Pesa prompt was cancelled on the phone, so nothing was charged.";
    if (/insufficient/i.test(m)) return "There wasn't enough money in the M-Pesa account. Top up, or try a smaller cup.";
    if (/timed? ?out|expired/i.test(m)) return "The prompt expired before the PIN was entered. Nothing was charged.";
    if (/pin/i.test(m)) return "M-Pesa didn't accept the PIN. Nothing was charged.";
    return m ? m.replace(/\.?$/, ".") + " Nothing was charged." : "M-Pesa didn't complete the payment. Nothing was charged.";
  }
  var NO_ANSWER = "M-Pesa didn't confirm in time. If you entered your PIN, check for the M-Pesa SMS before trying again.";

  function poll(reference, tries) {
    poller = setTimeout(function () {
      api("/status?reference=" + encodeURIComponent(reference)).then(function (data) {
        if (data.status === "success") return succeed(reference);
        if (data.status === "failed") return showFail("Payment not completed", failReason(data.message));
        if (tries > 1) return poll(reference, tries - 1);
        showFail("No confirmation yet", NO_ANSWER);
      }, function () {
        if (tries > 1) return poll(reference, tries - 1);
        showFail("No confirmation yet", NO_ANSWER);
      });
    }, 4000);
  }

  // Send the PIN prompt (also used by Try again, with the same number and amount)
  function sendPrompt(p) {
    lastPrompt = p;
    payBtn.disabled = true;
    setWaiting(true, "Sending the prompt to " + p.shown + "...");
    api("/mpesa", { amount: p.amount, email: p.email, anonymous: p.anonymous, phone: p.phone }).then(function (data) {
      if (data.status === "success") return succeed(data.reference);
      setWaiting(true, data.display_text || "Enter your M-Pesa PIN on the prompt to finish paying.");
      wait.classList.add("is-prompted"); // the prompt slides onto the drawn phone
      startClock();
      poll(data.reference, WAIT_SECONDS / 4); // about two minutes
    }).catch(function (err) {
      showFail("The prompt didn't go out", err.message || "Couldn't reach the payment server. Check your connection and try again.");
    });
  }
  retryBtn.addEventListener("click", function () { if (lastPrompt) sendPrompt(lastPrompt); });
  fail.querySelector("[data-restart]").addEventListener("click", function () {
    reset();
    syncForm();
    phoneInput.focus();
  });

  function loadPaystack(cb) {
    if (window.PaystackPop) return cb();
    var s = document.createElement("script");
    s.src = "https://js.paystack.co/v1/inline.js";
    s.onload = cb;
    s.onerror = function () {
      showError("Paystack didn't load. Check your connection and try again.");
      payBtn.disabled = false;
    };
    document.head.appendChild(s);
  }

  // Card only, and only while PAY_API is not set: Paystack's popup with just the card form.
  // M-Pesa never goes through a popup; it needs the server so the prompt goes straight to the phone.
  function payWithPopup(email, amount, anonymous) {
    loadPaystack(function () {
      try {
        var handler = window.PaystackPop.setup({
          key: PAYSTACK_KEY,
          email: email,
          amount: amount * 100,
          currency: "KES",
          channels: ["card"],
          metadata: { purpose: "coffee", anonymous: Boolean(anonymous) },
          ref: "COFFEE-" + Math.random().toString(16).slice(2, 8).toUpperCase(),
          label: "Buy Coffee for Prof Gekonge1",
          callback: function (response) { succeed(response.reference); },
          onClose: function () { payBtn.disabled = false; }
        });
        dialog.close();
        handler.openIframe();
      } catch (err) {
        showError("Paystack couldn't start the payment. Check the email address and try again.");
        payBtn.disabled = false;
      }
    });
  }

  openers.forEach(function (opener) {
    opener.addEventListener("click", function () {
      reset();
      syncForm();
      if (dialog.showModal) dialog.showModal(); else dialog.setAttribute("open", "");
    });
  });

  dialog.querySelector("[data-close]").addEventListener("click", function () {
    reset();
    dialog.close();
  });
  dialog.addEventListener("close", reset);

  form.addEventListener("submit", function (e) {
    e.preventDefault(); // Cancel is type="button", so every submit (button or Enter) means pay
    var email = document.getElementById("coffee-email").value.trim();
    var amount = amountKes();
    if (!amount) { customInput.focus(); return; } // the hint under the KES box says what's wrong
    var method = picked("pay-method");
    var phone = "";
    if (method === "mpesa") {
      phone = mpesaNumber(phoneInput.value);
      if (!phone) { phoneInput.focus(); return showError("Enter the Safaricom number that will pay, like 0712 345 678."); }
    }
    var anonymous = anon.checked;
    if (!anonymous && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return showError("Enter your email so Paystack can send your receipt, or tick Give anonymously.");
    showError("");
    payBtn.disabled = true;

    if (!PAY_API) {
      if (method === "card") return payWithPopup(anonymous ? dialog.getAttribute("data-anon-email") : email, amount, anonymous);
      payBtn.disabled = false;
      return showError("M-Pesa prompts are not switched on yet. Choose Card, or try M-Pesa again soon.");
    }

    if (method === "card") {
      return api("/card", { amount: amount, email: email, anonymous: anonymous }).then(function (data) {
        window.location.href = data.authorization_url;
      }).catch(function (err) {
        showError(err.message || "Couldn't reach the payment server. Try again.");
        payBtn.disabled = false;
      });
    }
    sendPrompt({ amount: amount, email: email, anonymous: anonymous, phone: phone, shown: phoneInput.value.trim() });
  });
})();

/* Try a live project inside its case page. The site loads only when asked for. */
(function () {
  document.querySelectorAll("[data-live]").forEach(function (box) {
    var opener = box.querySelector("[data-live-open]");
    var picture = box.querySelector(".frame");
    var start = box.querySelector(".live-start");
    var url = box.getAttribute("data-live");
    var name = box.getAttribute("data-name");

    function button(label, action) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      b.addEventListener("click", action);
      return b;
    }

    function site() {
      var frame = document.createElement("iframe");
      frame.title = name + ", the live site";
      // No allow-top-navigation: the site cannot take the visitor away from this page.
      frame.setAttribute("sandbox", "allow-scripts allow-same-origin allow-forms allow-modals allow-downloads allow-popups allow-popups-to-escape-sandbox");
      frame.setAttribute("allow", "fullscreen; autoplay");
      frame.src = url;
      return frame;
    }

    opener.addEventListener("click", function (e) {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return; // they asked for a new tab
      e.preventDefault();
      var win = document.createElement("div");
      win.className = "live-window";
      win.setAttribute("role", "region");
      win.setAttribute("aria-label", name + ", live");
      var bar = document.createElement("div");
      bar.className = "live-bar";
      var address = document.createElement("span");
      address.className = "live-address";
      address.textContent = url.replace("https://", "");
      var wait = document.createElement("p");
      wait.className = "live-wait";
      wait.setAttribute("role", "status");
      wait.textContent = "Opening " + name + "...";
      var frame;
      function show() {
        if (frame) frame.remove();
        wait.hidden = false;
        frame = site();
        frame.addEventListener("load", function () { wait.hidden = true; });
        win.appendChild(frame);
      }
      function close() {
        if (document.fullscreenElement === win) document.exitFullscreen();
        win.remove();
        picture.hidden = start.hidden = false;
        opener.focus();
      }
      bar.appendChild(address);
      bar.appendChild(button("Start again", show));
      if (win.requestFullscreen) {
        var full = button("Full screen", function () {
          if (document.fullscreenElement) document.exitFullscreen(); else win.requestFullscreen();
        });
        win.addEventListener("fullscreenchange", function () { full.textContent = document.fullscreenElement ? "Smaller" : "Full screen"; });
        bar.appendChild(full);
      }
      var tab = document.createElement("a");
      tab.href = url;
      tab.target = "_blank";
      tab.rel = "noopener";
      tab.textContent = "New tab";
      bar.appendChild(tab);
      var shut = button("Close", close);
      bar.appendChild(shut);
      win.appendChild(bar);
      win.appendChild(wait);
      picture.hidden = start.hidden = true;
      box.appendChild(win);
      show();
      shut.focus({ preventScroll: true });
      win.scrollIntoView({ block: "start" });
    });
  });
})();

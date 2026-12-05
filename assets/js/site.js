(function () {
  "use strict";
  var root = document.documentElement;
  root.classList.add("js");

  // Theme: follow the system until the visitor picks one, then remember it.
  function loadTheme() {
    try { return localStorage.getItem("theme"); } catch (e) { return null; }
  }
  function saveTheme(value) {
    try { localStorage.setItem("theme", value); } catch (e) { /* private mode: keep for this visit only */ }
  }
  var saved = loadTheme();
  if (saved === "light" || saved === "dark") root.setAttribute("data-theme", saved);

  var themeBtn = document.querySelector(".theme-btn");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var current = root.getAttribute("data-theme") ||
        (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
      var next = current === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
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
    nav.addEventListener("click", function (e) {
      if (e.target.tagName === "A" && nav.classList.contains("open")) menuBtn.click();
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

  // Buy me a coffee (Paystack, KES). A pk_ key is public by design.
  var PAYSTACK_KEY = "pk_live_8a364e85699350340d7651891a6d8afe5f922957";
  var dialog = document.getElementById("coffee");
  var opener = document.querySelector('[data-open="coffee"]');
  if (!dialog || !opener) return;
  var form = dialog.querySelector("form");
  var errorEl = dialog.querySelector(".coffee-error");
  var payBtn = document.getElementById("coffee-pay");

  function showError(msg) {
    errorEl.textContent = msg;
    errorEl.hidden = !msg;
  }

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

  opener.addEventListener("click", function () {
    showError("");
    payBtn.disabled = false;
    if (dialog.showModal) dialog.showModal(); else dialog.setAttribute("open", "");
  });

  dialog.querySelector("[data-close]").addEventListener("click", function () {
    dialog.close();
  });

  form.addEventListener("submit", function (e) {
    e.preventDefault(); // Cancel is type="button", so every submit (button or Enter) means pay
    var email = document.getElementById("coffee-email").value.trim();
    var amount = parseInt(document.getElementById("coffee-amount").value, 10);
    if (!email) return showError("Enter your email so Paystack can send your receipt.");
    showError("");
    payBtn.disabled = true;
    loadPaystack(function () {
      var handler = window.PaystackPop.setup({
        key: PAYSTACK_KEY,
        email: email,
        amount: amount * 100,
        currency: "KES",
        ref: "coffee_" + Date.now() + "_" + Math.random().toString(36).slice(2, 11),
        label: "Buy Coffee for Prof. Gekonge",
        callback: function (response) {
          window.location.href = "success-page.html?reference=" + encodeURIComponent(response.reference);
        },
        onClose: function () {
          payBtn.disabled = false;
        }
      });
      dialog.close();
      handler.openIframe();
    });
  });
})();

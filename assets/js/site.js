(function () {
  "use strict";
  var doc = document.documentElement;
  // Pages live at different depths; <html data-root="../"> says how to reach the site root.
  var ROOT = doc.getAttribute("data-root") || "";
  doc.classList.add("js");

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

  // Buy me a coffee (Paystack, KES). A pk_ key is public by design.
  var PAYSTACK_KEY = "pk_live_8a364e85699350340d7651891a6d8afe5f922957";
  var dialog = document.getElementById("coffee");
  var openers = document.querySelectorAll('[data-open="coffee"]');
  if (!dialog || !openers.length) return;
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

  openers.forEach(function (opener) {
    opener.addEventListener("click", function () {
      showError("");
      payBtn.disabled = false;
      if (dialog.showModal) dialog.showModal(); else dialog.setAttribute("open", "");
    });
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
      try {
        var handler = window.PaystackPop.setup({
          key: PAYSTACK_KEY,
          email: email,
          amount: amount * 100,
          currency: "KES",
          ref: "coffee_" + Date.now() + "_" + Math.random().toString(36).slice(2, 11),
          label: "Buy Coffee for Prof. Gekonge",
          callback: function (response) {
            window.location.href = ROOT + "success-page.html?reference=" + encodeURIComponent(response.reference);
          },
          onClose: function () {
            payBtn.disabled = false;
          }
        });
        dialog.close();
        handler.openIframe();
      } catch (err) {
        showError("Paystack couldn't start the payment. Check the email address and try again.");
        payBtn.disabled = false;
      }
    });
  });
})();

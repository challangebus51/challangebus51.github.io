window.__CB6 = (function () {
  "use strict";
  var CFG = {
    dayZeroDate: "2026-12-12",
    totalDays: 60,
    goal: 70000,
    minSupport: 1,
    maxLocalPreview: 5000,
    brandName: "ChallengeBus51",
    upiId: "yaaroffical234-3@okaxis",
    instaUser: "challangebus51",
    ghEditUrl: "https://github.com/challangebus51/challangebus51.github.io/edit/main/data.json"
  };

  var _p1 = String.fromCharCode(72, 97, 114, 115, 104);
  var _p2 = String.fromCharCode(82, 97, 110, 106, 97, 110);
  var PERSONAL_NAME_RE = new RegExp("\\b" + _p1 + "(?:\\s+" + _p2 + ")?\\b|\\b" + _p2 + "\\b", "gi");

  var ESC_UPI = CFG.upiId.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  var UPI_RE = new RegExp(ESC_UPI, "gi");
  var UPI_ONLY_RE = new RegExp("^(?:upi\\s*(?:id)?\\s*[:\\-–•|]?\\s*)?" + ESC_UPI + "$", "i");

  var RESERVED = new Set(["aapka_insta_id", "instagram", "insta_id", "username", "your_insta_id", "admin"]);
  var IS_INAPP = /Instagram|FBAN|FBAV/i.test(navigator.userAgent || "");

  var state = {
    selectedAmt: 1,
    lockQrAmt: true,
    verifiedList: [],
    displayList: [],
    activeRange: "1-10",
    lbQuery: "",
    lastUri: "",
    lastQrUrl: "",
    lastClaimPayload: "",
    isSyncing: false
  };

  function $(id) { return document.getElementById(id); }

  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (_) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, String(v)); } catch (_) {} },
    del: function (k) { try { localStorage.removeItem(k); } catch (_) {} }
  };

  function inr(n) { return Math.round(Number(n) || 0).toLocaleString("en-IN"); }
  function esc(s) {
    return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function cleanHandle(raw) {
    if (!raw) return "";
    var s = String(raw).trim();
    var m = s.match(/instagram\.com\/([a-zA-Z0-9._]+)/i);
    if (m && m[1]) s = m[1];
    s = s.replace(/^@+/, "").replace(/[^a-zA-Z0-9._]/g, "").replace(/^\.+|\.+$/g, "").toLowerCase();
    if (!s || !/[a-z0-9]/.test(s) || RESERVED.has(s)) return "";
    return "@" + s.slice(0, 30);
  }

  function parseAmt(v) {
    var n = parseFloat(String(v || "").replace(/[^0-9.]/g, ""));
    return Number.isFinite(n) ? Math.round(n) : 0;
  }

  function copyStr(txt) {
    try {
      var ta = document.createElement("textarea");
      ta.value = txt; ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0;";
      document.body.appendChild(ta); ta.focus(); ta.select();
      if (ta.setSelectionRange) ta.setSelectionRange(0, txt.length);
      document.execCommand("copy"); document.body.removeChild(ta);
    } catch (_) {}
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).catch(function () {});
    } catch (_) {}
  }

  function showMsg(msg) {
    var t = $("toast");
    if (!t) return;
    t.textContent = String(msg || "").replace(UPI_RE, "Verified UPI").replace(PERSONAL_NAME_RE, CFG.brandName);
    t.style.display = "block";
    clearTimeout(t._v6tm);
    t._v6tm = setTimeout(function () { t.style.display = "none"; }, 3400);
  }

  function enforcePrivacyAndHideUpi() {
    if (document.title && PERSONAL_NAME_RE.test(document.title)) {
      document.title = document.title.replace(PERSONAL_NAME_RE, CFG.brandName);
    }
    document.querySelectorAll("meta[content]").forEach(function (m) {
      var c = m.getAttribute("content") || "";
      if (PERSONAL_NAME_RE.test(c) || UPI_RE.test(c)) {
        m.setAttribute("content", c.replace(PERSONAL_NAME_RE, CFG.brandName).replace(UPI_RE, "Verified UPI"));
      }
    });
    document.querySelectorAll("input, textarea").forEach(function (inp) {
      if (UPI_RE.test(inp.value || "")) { inp.classList.add("cb-upi-hidden"); inp.value = ""; }
      if (inp.placeholder && UPI_RE.test(inp.placeholder)) inp.placeholder = inp.placeholder.replace(UPI_RE, "Verified UPI");
    });
    document.querySelectorAll("button, a, [role='button']").forEach(function (btn) {
      if (UPI_RE.test(btn.textContent || "")) {
        btn.textContent = "📋 Copy UPI ID";
        btn.dataset.cbCopyUpi = "1";
      }
    });
    document.querySelectorAll("span, b, strong, code, p, div, small, label, li, h1, h2, h3, h4, h5, h6, footer").forEach(function (el) {
      if (el.classList.contains("cb-upi-hidden")) return;
      if (el.querySelector("button, a, img, canvas, form, svg")) return;
      var txt = (el.textContent || "").trim();
      if (!txt) return;
      if (UPI_ONLY_RE.test(txt)) {
        el.classList.add("cb-upi-hidden");
        if (el.parentElement && el.parentElement.querySelector("button")) {
          el.parentElement.classList.add("cb-upi-clean-wrap");
          Array.from(el.parentElement.childNodes).forEach(function (cn) {
            if (cn.nodeType === 3 && /^\s*upi\s*(?:id)?\s*[:\-–•|]?\s*$/i.test(cn.nodeValue || "")) cn.nodeValue = "";
          });
        }
        return;
      }
      if (/Verified\s*UPI/i.test(txt) && txt !== (CFG.brandName + " • Verified UPI") && txt.length < 70 && !/Auto\s*₹/i.test(txt)) {
        el.textContent = CFG.brandName + " • Verified UPI";
      }
    });
    document.querySelectorAll("[title], [aria-label]").forEach(function (el) {
      ["title", "aria-label"].forEach(function (attr) {
        var v = el.getAttribute(attr);
        if (v && (UPI_RE.test(v) || PERSONAL_NAME_RE.test(v))) {
          el.setAttribute(attr, v.replace(PERSONAL_NAME_RE, CFG.brandName).replace(UPI_RE, "Verified UPI"));
        }
      });
    });
    var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    var n;
    while ((n = w.nextNode())) {
      var p = n.parentElement;
      if (!p || p.tagName === "SCRIPT" || p.tagName === "STYLE" || p.tagName === "NOSCRIPT") continue;
      var o = n.nodeValue || "", u = o;
      if (PERSONAL_NAME_RE.test(u)) u = u.replace(PERSONAL_NAME_RE, CFG.brandName);
      if (UPI_RE.test(u)) u = u.replace(UPI_RE, "Verified UPI").replace(/UPI\s*ID\s*[:\-–]?\s*Verified UPI/gi, "Verified UPI");
      if (/₹\s*10\+/.test(u)) u = u.replace(/₹\s*10\+/g, "₹1+");
      if (/Kya\s*₹10\s*se/i.test(u)) u = u.replace(/Kya\s*₹10\s*se/gi, "Kya ₹1 se");
      if (/Top-20 Leaderboard/i.test(u)) u = u.replace(/Top-20 Leaderboard/gi, "Live Leaderboard (All Ranks)");
      if (u !== o) n.nodeValue = u;
    }
  }

  document.addEventListener("click", function (e) {
    var btn = e.target && e.target.closest("button, a, [role='button'], [onclick]");
    if (!btn) return;
    var idCls = ((btn.id || "") + " " + (typeof btn.className === "string" ? btn.className : "")).toLowerCase();
    var txt = (btn.textContent || "").toLowerCase();
    var isCopyUpi =
      btn.dataset.cbCopyUpi === "1" ||
      (idCls.indexOf("copy") !== -1 && idCls.indexOf("upi") !== -1) ||
      (txt.indexOf("copy") !== -1 && txt.indexOf("upi") !== -1) ||
      (txt.indexOf("upi") !== -1 && txt.indexOf("copied") !== -1);
    if (!isCopyUpi) return;
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    copyStr(CFG.upiId);
    showMsg("✅ UPI ID copy ho gaya! Ab GPay / PhonePe / Paytm mein paste karke pay karein.");
    if (!btn.dataset.cbOrigLabel) btn.dataset.cbOrigLabel = (btn.textContent || "").trim() || "📋 Copy UPI ID";
    btn.textContent = "✅ UPI ID Copied!";
    clearTimeout(btn._cbCopyTm);
    btn._cbCopyTm = setTimeout(function () { btn.textContent = btn.dataset.cbOrigLabel || "📋 Copy UPI ID"; }, 2200);
  }, true);

  function getISTStats() {
    var now = new Date(), ty = 0, tm = 0, td = 0;
    try {
      var parts = new Intl.DateTimeFormat("en-US", { timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(now);
      var getP = function (t) { return Number((parts.find(function (p) { return p.type === t; }) || {}).value || 0); };
      ty = getP("year"); tm = getP("month"); td = getP("day");
    } catch (_) {}
    if (!ty) {
      var d = new Date(now.getTime() + now.getTimezoneOffset() * 60000 + 19800000);
      ty = d.getFullYear(); tm = d.getMonth() + 1; td = d.getDate();
    }
    var sp = CFG.dayZeroDate.split("-").map(Number);
    var elapsed = Math.floor((Date.UTC(ty, tm - 1, td) - Date.UTC(sp[0], sp[1] - 1, sp[2])) / 86400000);
    var currentDay = Math.max(0, Math.min(CFG.totalDays, elapsed));
    return { currentDay: currentDay, daysLeft: Math.max(0, CFG.totalDays - currentDay) };
  }

  function getLocalClaims() {
    try {
      var arr = JSON.parse(store.get("cb_instant_claims") || "[]");
      return Array.isArray(arr) ? arr.filter(function (c) { return c && Date.now() - (c.ts || 0) < 172800000; }) : [];
    } catch (_) { return []; }
  }

  function saveLocalClaim(handle, amt, utr) {
    var h = cleanHandle(handle);
    var a = Math.min(CFG.maxLocalPreview, Math.max(CFG.minSupport, parseAmt(amt) || CFG.minSupport));
    if (!h) return;
    var list = getLocalClaims();
    var ex = list.find(function (x) { return x.handle === h; });
    if (ex) { ex.amount = Math.min(CFG.maxLocalPreview, ex.amount + a); ex.utr = utr || ex.utr || ""; ex.ts = Date.now(); }
    else list.push({ handle: h, amount: a, utr: utr || "", ts: Date.now() });
    store.set("cb_instant_claims", JSON.stringify(list));
    store.set("cb_handle", h);
  }

  function rebuildData(rawVerified) {
    var map = new Map();
    (Array.isArray(rawVerified) ? rawVerified : []).forEach(function (item, idx) {
      if (!item || typeof item !== "object") return;
      var h = cleanHandle(item.handle || item.insta || item.username || item.name);
      var a = parseAmt(item.amount != null ? item.amount : (item.amt != null ? item.amt : item.rupees));
      if (!h || a < CFG.minSupport) return;
      if (map.has(h)) map.get(h).amount += a;
      else map.set(h, { handle: h, amount: a, idx: Number(item.ts) || idx, instant: false });
    });
    state.verifiedList = Array.from(map.values()).sort(function (a, b) { return (b.amount - a.amount) || (a.idx - b.idx); });
    var dMap = new Map();
    state.verifiedList.forEach(function (s) { dMap.set(s.handle, Object.assign({}, s)); });
    var activePending = [];
    getLocalClaims().forEach(function (c, idx) {
      var h = cleanHandle(c.handle); if (!h) return;
      var a = Math.max(CFG.minSupport, parseAmt(c.amount));
      var v = map.get(h); if (v && v.amount >= a) return;
      activePending.push({ handle: h, amount: a, utr: c.utr || "", ts: c.ts || Date.now() });
      if (dMap.has(h)) { var d = dMap.get(h); if (a > d.amount) d.amount = a; d.instant = true; }
      else dMap.set(h, { handle: h, amount: a, idx: 100000 + idx, instant: true });
    });
    store.set("cb_instant_claims", JSON.stringify(activePending));
    if ($("btn-reset-pending")) $("btn-reset-pending").style.display = activePending.length ? "block" : "none";
    state.displayList = Array.from(dMap.values()).filter(function (s) { return s.amount >= CFG.minSupport; })
      .sort(function (a, b) { return (b.amount - a.amount) || (a.idx - b.idx); });
  }

  function syncQR() {
    var topEl = $("top-handle"), clmEl = $("claim-handle");
    var raw = (topEl && topEl.value) || (clmEl && clmEl.value) || "";
    var h = cleanHandle(raw);
    if (!raw.trim()) { store.del("cb_handle"); h = ""; }
    var amt = Math.max(CFG.minSupport, state.selectedAmt);
    var locked = state.lockQrAmt && amt <= 2000;
    var note = h ? ("IG " + h.slice(1)) : "Mission Support";
    var uri = "upi://pay?pa=" + encodeURIComponent(CFG.upiId) + "&pn=" + encodeURIComponent(CFG.brandName) + "&cu=INR&tn=" + encodeURIComponent(note);
    if (locked) uri += "&am=" + amt;
    if (uri !== state.lastUri && window.__CB_QR) {
      state.lastUri = uri;
      state.lastQrUrl = window.__CB_QR.encode(uri);
    }
    if (state.lastQrUrl) {
      if ($("live-qr-img") && $("live-qr-img").src !== state.lastQrUrl) $("live-qr-img").src = state.lastQrUrl;
      if ($("modal-qr-img") && $("modal-qr-img").src !== state.lastQrUrl) $("modal-qr-img").src = state.lastQrUrl;
      if ($("modal-download-qr") && $("modal-download-qr").href !== state.lastQrUrl) $("modal-download-qr").href = state.lastQrUrl;
    }
    if ($("btn-toggle-amt")) $("btn-toggle-amt").textContent = locked ? ("QR Amount: ₹" + inr(amt) + " (Tap for Any)") : "QR Amount: Any (Tap to Lock)";
    if ($("qr-note-badge")) $("qr-note-badge").textContent = h ? ("Auto Note: IG " + h.slice(1) + (locked ? (" • ₹" + inr(amt)) : "")) : ("Upar @insta_id likhein" + (locked ? (" • Auto ₹" + inr(amt)) : ""));
    if ($("modal-qr-sub")) $("modal-qr-sub").textContent = CFG.brandName + " • Verified UPI" + (locked ? (" • Auto ₹" + inr(amt)) : "");
  }

  return {
    CFG: CFG, IS_INAPP: IS_INAPP, state: state, $: $, store: store, inr: inr, esc: esc,
    cleanHandle: cleanHandle, parseAmt: parseAmt, copyStr: copyStr, showMsg: showMsg,
    enforcePrivacyAndHideUpi: enforcePrivacyAndHideUpi, getISTStats: getISTStats,
    saveLocalClaim: saveLocalClaim, rebuildData: rebuildData, syncQR: syncQR
  };
})();
      

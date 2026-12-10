(function () {
  "use strict";
  if (window.__CB_V10_LIVE) return;
  window.__CB_V10_LIVE = true;

  const CFG = {
    startDate: "2026-12-10",
    totalDays: 60,
    goal: 70000,
    minSupport: 10,
    maxInstantClaim: 5000,
    sygilUrl: "https://sygil.app/challangebus51/support",
    shareUrl: "https://challangebus51.github.io",
    upiHandle: "@challangebus51"
  };

  let SELECTED_AMT = 10;
  let VERIFIED_LIST = [];
  let DISPLAY_LIST = [];
  let LAST_RAISED = 0;
  let isSyncing = false;
  let syncQueued = false;
  let obs = null;

  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (_) { return null; } },
    set(k, v) { try { localStorage.setItem(k, String(v)); } catch (_) {} },
    del(k) { try { localStorage.removeItem(k); } catch (_) {} }
  };

  function parseJSONSafe(s) {
    try { return JSON.parse(s); } catch (_) { return null; }
  }

  function inr(n) {
    return Math.round(Number(n) || 0).toLocaleString("en-IN");
  }

  function esc(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function normHandle(raw) {
    if (!raw) return "";
    let s = String(raw).trim();
    const m = s.match(/instagram\.com\/([a-zA-Z0-9._]+)/i);
    if (m && m[1]) s = m[1];
    s = s.replace(/^@+/, "").replace(/[^a-zA-Z0-9._]/g, "").replace(/^\.+|\.+$/g, "").toLowerCase();
    return s && /[a-z0-9]/.test(s) ? "@" + s.slice(0, 30) : "";
  }

  function parseAmt(v) {
    if (typeof v === "number") return Number.isFinite(v) ? Math.round(v) : 0;
    const n = parseFloat(String(v || "").replace(/[^0-9.]/g, ""));
    return Number.isFinite(n) ? Math.round(n) : 0;
  }

  function safeInstaUrl(url, user) {
    const cleanUser = String(user || "").replace(/[^a-zA-Z0-9._]/g, "");
    if (typeof url === "string" && /^https?:\/\/(www\.)?instagram\.com\//i.test(url.trim())) {
      return url.trim();
    }
    return `https://instagram.com/${cleanUser}`;
  }

  function getSavedHandle() {
    return normHandle(store.get("cb_saved_handle") || "");
  }

  function setSavedHandle(h) {
    const clean = normHandle(h);
    if (clean) store.set("cb_saved_handle", clean);
  }

  function universalCopy(txt) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).catch(() => {});
      }
    } catch (_) {}
    try {
      const ta = document.createElement("textarea");
      ta.value = txt;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;left:-9999px;top:0;";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    } catch (_) {}
  }

  function toast(msg) {
    let box = document.getElementById("cb-v10-toast");
    if (!box) {
      box = document.createElement("div");
      box.id = "cb-v10-toast";
      box.style.cssText = "position:fixed;bottom:84px;left:50%;transform:translateX(-50%);background:#0c2631;border:1px solid #18e6c1;color:#fff;padding:10px 14px;border-radius:12px;font-size:12.5px;font-weight:700;z-index:10010;max-width:92%;text-align:center;box-shadow:0 10px 28px rgba(0,0,0,0.6);";
      document.body.appendChild(box);
    }
    box.textContent = msg;
    box.style.display = "block";
    clearTimeout(box._tm);
    box._tm = setTimeout(() => { box.style.display = "none"; }, 3400);
    }
    function findQRImg() {
    return document.querySelector(".qr-left img, img[src*='qr' i], img[alt*='qr' i], img[src*='Screenshot' i], img[src*='upi' i]");
  }

  function findCard(el) {
    let cur = el;
    for (let i = 0; cur && cur !== document.body && i < 6; i++) {
      const cls = String(cur.className || "");
      if (/\b(card|box|panel|sec|section|qr-card|claim)\b/i.test(cls)) return cur;
      try {
        const cs = getComputedStyle(cur);
        if (parseFloat(cs.borderRadius) >= 10 && cs.backgroundColor !== "rgba(0, 0, 0, 0)" && cur.offsetHeight < 1000) return cur;
      } catch (_) {}
      cur = cur.parentElement;
    }
    return el ? el.parentElement : null;
  }

  function injectStyles() {
    if (document.getElementById("cb-v10-css")) return;
    const st = document.createElement("style");
    st.id = "cb-v10-css";
    st.textContent = `
      @keyframes cbPulse { 0%,100%{box-shadow:0 0 0 0 rgba(24,230,193,0.45);} 50%{box-shadow:0 0 0 8px rgba(24,230,193,0);} }
      .cb-glow-cta { animation: cbPulse 2.2s infinite; }
    `;
    document.head.appendChild(st);
  }

  function getISTStats() {
    let todayStr;
    try {
      todayStr = new Intl.DateTimeFormat("en-CA", {
        timeZone: "Asia/Kolkata",
        year: "numeric",
        month: "2-digit",
        day: "2-digit"
      }).format(new Date());
    } catch (_) {
      const d = new Date(Date.now() + new Date().getTimezoneOffset() * 60000 + 19800000);
            todayStr = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
    }
    const [ty, tm, td] = todayStr.split("-").map(Number);
    const [sy, sm, sd] = CFG.startDate.split("-").map(Number);
    const elapsed = Math.floor((Date.UTC(ty, tm - 1, td) - Date.UTC(sy, sm - 1, sd)) / 86400000);
    return {
      currentDay: elapsed < 0 ? 1 : Math.min(CFG.totalDays, elapsed + 1),
      daysLeft: elapsed < 0 ? CFG.totalDays : Math.max(0, CFG.totalDays - elapsed),
      isEnded: elapsed >= CFG.totalDays
    };
  }

  function fixTextSweep(dayLabel) {
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) {
      const p = n.parentElement;
      if (!p || p.tagName === "SCRIPT" || p.tagName === "STYLE") continue;
      const o = n.nodeValue;
      const u = o
        .replace(/DAY\s*\d+\s*\/\s*\d+/gi, dayLabel)
        .replace(/30-DAY/g, "60-DAY")
        .replace(/30\s*Din/gi, "60 Din")
        .replace(/₹\s*35,000/g, "₹70,000")
        .replace(/\b35,000\b/g, "70,000")
        .replace(/[\u20B9₹]\s*1\+/g, "₹10+")
        .replace(/(?:Rs\.?|INR)\s*1\+/gi, "₹10+")
        .replace(/[\u20B9₹]\s*1(?=\s*(?:bhej|support|se|ka|mein|wala|tier|minimum|min))/gi, "₹10");
      if (u !== o) n.nodeValue = u;
    }
    document.querySelectorAll("button").forEach((b) => {
      if (/Support\s*₹.*Claim/i.test(b.textContent) && !b.classList.contains("cb-glow-cta")) {
        b.classList.add("cb-glow-cta");
      }
    });
  }

  function openQRModal() {
    const img = findQRImg();
    const src = img && img.src
      ? img.src
      : "https://api.qrserver.com/v1/create-qr-code/?size=420x420&data=" + encodeURIComponent(CFG.sygilUrl);
    
                                                                                                                                                                                                                                                                                              
                                                                                                                                                                                                                                                                                        }`;
   let m = document.getElementById("cb-v10-qr-modal");
    if (!m) {
      m = document.createElement("div");
      m.id = "cb-v10-qr-modal";
      m.style.cssText = "position:fixed;inset:0;background:rgba(4,12,16,0.95);z-index:10008;display:flex;align-items:center;justify-content:center;padding:18px;text-align:center;";
      m.innerHTML = `
        <div style="background:#0c1f27;border:1px solid #18e6c1;border-radius:18px;padding:16px;max-width:340px;width:100%;">
          <div style="font-size:15px;font-weight:800;color:#fff;margin-bottom:5px;">QR Save Ya Screenshot Lein</div>
          <div style="font-size:11.5px;color:#94a3b8;margin-bottom:10px;">QR par 2 second daba kar Save/Download karein ya screenshot lekar GPay/PhonePe mein scan karein.</div>
          <div style="background:#ffffff;padding:16px;border-radius:14px;margin-bottom:10px;">
            <img id="cb-v10-qr-img" src="${esc(src)}" alt="Payment QR" style="width:100%;max-height:260px;object-fit:contain;display:block;margin:0 auto;" />
          </div>
          <a href="${esc(src)}" download="challangebus51-qr.png" style="display:block;width:100%;padding:10px;background:rgba(24,230,193,0.16);border:1px solid #18e6c1;color:#18e6c1;font-size:12.5px;font-weight:800;border-radius:10px;text-decoration:none;margin-bottom:8px;">⬇️ Direct Download QR</a>
          <button id="cb-v10-qr-close" type="button" style="width:100%;min-height:42px;background:#18e6c1;color:#042f2e;font-weight:800;border:none;border-radius:10px;cursor:pointer;">Band Karein</button>
        </div>`;
      document.body.appendChild(m);
      m.querySelector("#cb-v10-qr-close").addEventListener("click", () => { m.style.display = "none"; });
      m.addEventListener("click", (e) => { if (e.target === m) m.style.display = "none"; });
    } else {
      m.querySelector("#cb-v10-qr-img").src = src;
      m.style.display = "flex";
    }
  }

  function bindDirectQRTap() {
    const img = findQRImg();
    if (!img || img.dataset.cbTap) return;
    img.dataset.cbTap = "1";
    img.style.cursor = "zoom-in";
    img.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      openQRModal();
    });
  }

  function injectAttractiveLinks() {
    if (document.getElementById("cb-link-hub")) return;
    const qrHeading = Array.from(document.querySelectorAll("h2,h3,div")).find(
      (e) => e.children.length === 0 && /Direct UPI\s*\/\s*QR/i.test(e.textContent)
    );
    const targetCard = findCard(qrHeading) || findCard(findQRImg());
    if (!targetCard) return;

    const hub = document.createElement("div");
    hub.id = "cb-link-hub";
    hub.style.cssText = "margin-top:11px;display:grid;grid-template-columns:1fr;gap:7px;";
    hub.innerHTML = `
      <a href="${esc(CFG.sygilUrl)}" target="_blank" rel="noopener noreferrer" data-cb-sygil-cta="1" style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;border-radius:12px;text-decoration:none;font-size:12px;font-weight:800;background:linear-gradient(135deg,rgba(24,230,193,0.16),rgba(14,165,233,0.14));border:1px solid rgba(24,230,193,0.48);color:#fff;">
        <span>⚡ <strong>Sygil Official Link</strong> <span style="display:block;font-size:10.5px;font-weight:600;color:#94a3b8;">UPI / GPay / PhonePe / Card • @handle auto-copied</span></span>
        <span style="background:#18e6c1;color:#042f2e;padding:5px 9px;border-radius:8px;font-size:11px;font-weight:800;white-space:nowrap;">Pay ₹10+ ↗</span>
      </a>
      <button type="button" data-cb-copy-link="1" style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;border-radius:12px;font-size:12px;font-weight:800;width:100%;background:#08161c;border:1px solid #183a48;color:#cbd5e1;cursor:pointer;text-align:left;">
        <span>🔗 <strong style="color:#18e6c1;">challangebus51.github.io</strong> <span style="display:block;font-size:10.5px;font-weight:600;color:#94a3b8;">Story ya WhatsApp par share karne ke liye 1-tap copy</span></span>
        <span style="background:rgba(255,255,255,0.08);color:#fff;padding:5px 9px;border-radius:8px;font-size:11px;white-space:nowrap;">📋 Copy Link</span>
      </button>`;
    targetCard.appendChild(hub);
    }
    function animateHeroAmount(el, target) {
    if (!el) return;
    const goalHtml = ` <span style="font-size:18px;opacity:0.72;">/ ₹${inr(CFG.goal)}</span>`;
    if (target === LAST_RAISED) {
      el.innerHTML = `₹${inr(target)}${goalHtml}`;
      return;
    }
    const start = LAST_RAISED;
    LAST_RAISED = target;
    const t0 = performance.now();
    function step(now) {
      const p = Math.min(1, (now - t0) / 500);
      const val = Math.round(start + (target - start) * (1 - Math.pow(1 - p, 3)));
      el.innerHTML = `₹${inr(val)}${goalHtml}`;
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  function getLocalClaims() {
    try {
      const a = parseJSONSafe(store.get("cb_instant_claims") || "[]");
      return Array.isArray(a) ? a.filter((c) => c && Date.now() - (c.ts || 0) < 86400000) : [];
    } catch (_) { return []; }
  }

  function saveLocalClaim(handle, amt) {
    const h = normHandle(handle);
    const a = Math.min(CFG.maxInstantClaim, Math.max(CFG.minSupport, parseAmt(amt) || CFG.minSupport));
    if (!h) return;
    const list = getLocalClaims();
    const ex = list.find((x) => x.handle === h);
    if (ex) {
      ex.amount = Math.min(CFG.maxInstantClaim, ex.amount + a);
      ex.count = (ex.count || 1) + 1;
      ex.ts = Date.now();
    } else {
      list.push({ handle: h, amount: a, count: 1, ts: Date.now() });
    }
    store.set("cb_instant_claims", JSON.stringify(list));
    setSavedHandle(h);
  }

  function rebuildLists(rawVerified) {
    const map = new Map();
    (Array.isArray(rawVerified) ? rawVerified : []).forEach((item, idx) => {
      if (!item || typeof item !== "object") return;
      const h = normHandle(item.handle || item.insta || item.username || item.name);
      const a = parseAmt(item.amount ?? item.amt ?? item.rupees);
      if (!h || a <= 0) return;
      const user = h.slice(1);
      if (map.has(h)) {
        const p = map.get(h);
        p.amount += a;
        p.count += 1;
        if (item.link) p.link = safeInstaUrl(item.link, user);
      } else {
        map.set(h, { handle: h, amount: a, count: 1, idx: Number(item.ts) || idx, instant: false, link: safeInstaUrl(item.link, user) });
      }
    });

    VERIFIED_LIST = Array.from(map.values())
      .filter((s) => s.amount >= CFG.minSupport)
      .sort((a, b) => (b.amount - a.amount) || (a.idx - b.idx));

    const dMap = new Map(VERIFIED_LIST.map((s) => [s.handle, { ...s }]));
    const active = [];
    getLocalClaims().forEach((c, cIdx) => {
      const h = normHandle(c.handle);
      if (!h) return;
      const vObj = map.get(h);
      if (vObj && vObj.amount >= c.amount) return;
      active.push(c);
      if (dMap.has(h)) {
        const d = dMap.get(h);
        if (c.amount > d.amount) d.amount = c.amount;
        d.instant = true;
      } else {
        dMap.set(h, { handle: h, amount: c.amount, count: c.count || 1, idx: 100000 + cIdx, instant: true, link: `https://instagram.com/${h.slice(1)}` });
      }
    });
    store.set("cb_instant_claims", JSON.stringify(active));
    DISPLAY_LIST = Array.from(dMap.values())
      .filter((s) => s.amount >= CFG.minSupport)
      .sort((a, b) => (b.amount - a.amount) || (a.idx - b.idx));
  }

  function handleClaimScroll() {
    const inp = document.querySelector("input[placeholder*='insta' i], input[type='text']");
    const h = normHandle(inp && inp.value);
    store.set("cb_went_to_pay", String(Date.now()));
    if (h) {
      inp.value = h;
      inp.style.borderColor = "#18e6c1";
      setSavedHandle(h);
      store.set("cb_pending_handle", h);
      store.set("cb_pending_amt", String(SELECTED_AMT));
      const qh = document.getElementById("cb-quick-handle");
      if (qh) qh.value = h;
      universalCopy(h);
      toast(`✅ ${h} copy ho gaya! Neeche QR scan ya Sygil se ₹${SELECTED_AMT}+ bhejein.`);
    } else if (inp) {
      inp.style.borderColor = "#fbbf24";
      inp.focus();
      toast("✍️ Apna @instagram_id likhein (ya neeche QR scan karein)");
    }
    const card = findCard(findQRImg());
    if (card) window.scrollTo({ top: Math.max(0, card.getBoundingClientRect().top + scrollY - 74), behavior: "smooth" });
  }

  function updateTierPreview() {
    const el = document.getElementById("cb-tier-preview");
    if (!el) return;
    const projRank = DISPLAY_LIST.filter((s) => s.amount >= SELECTED_AMT).length + 1;
    const perks = SELECTED_AMT >= 500
      ? "👑 VIP Partner + Clickable Insta + Top-20 + Wall"
      : (SELECTED_AMT >= 50 ? "🏆 Top-20 Lifetime Pro Access + Wall + Reel" : "🧱 Founding Wall + Reel Shoutout");
    el.innerHTML = `<span style="color:#18e6c1;font-weight:800;">Projected Rank: #${projRank}</span> • <span style="color:#cbd5e1;">${perks}</span>`;
  }

  function updateCtaButtons() {
    document.querySelectorAll("button").forEach((b) => {
      if (/Support\s*₹.*Claim/i.test(b.textContent)) {
        b.textContent = SELECTED_AMT >= 500
          ? "Support ₹500 👑 VIP & Naam Claim Karein →"
          : `Support ₹${SELECTED_AMT}+ & Apna Naam Claim Karein →`;
      } else if (/^Support\s*₹\d+\+?\s*(?:👑\s*)?→$/i.test(b.textContent.trim())) {
        b.textContent = SELECTED_AMT >= 500 ? "Support ₹500 👑 →" : `Support ₹${SELECTED_AMT}+ →`;
        if (!b.dataset.cbStickyBound) {
          b.dataset.cbStickyBound = "1";
          b.addEventListener("click", (ev) => {
            ev.preventDefault();
            ev.stopImmediatePropagation();
            handleClaimScroll();
          }, true);
        }
      }
    });
    updateTierPreview();
  }

  window.cleanHandle = (v) => normHandle(v);
  window.copySiteLink = () => { universalCopy(CFG.shareUrl); toast("🔗 Mission link copy ho gaya!"); };
  window.copyAndPay = () => handleClaimScroll();
  window.updateCtaLabel = updateCtaButtons;

  if (typeof window.switchTab === "function" && !window.switchTab._cbW) {
    const orig = window.switchTab;
    window.switchTab = function () { orig.apply(this, arguments); schedSync(); };
    window.switchTab._cbW = true;
 }
    function upgradeClaimBox() {
    const inp = document.querySelector("input[placeholder*='insta' i], input[type='text']");
    if (!inp) return;
    inp.setAttribute("autocapitalize", "none");
    inp.setAttribute("autocorrect", "off");
    inp.setAttribute("spellcheck", "false");
    inp.style.fontSize = "16px";
    if (document.getElementById("cb-tier-pills")) return;

    const saved = getSavedHandle();
    if (saved && !inp.value) inp.value = saved;
    inp.addEventListener("input", () => {
      const qh = document.getElementById("cb-quick-handle");
      if (qh) qh.value = inp.value;
    });
    inp.addEventListener("focus", () => {
      setTimeout(() => inp.scrollIntoView({ behavior: "smooth", block: "center" }), 250);
    });
    inp.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") { ev.preventDefault(); handleClaimScroll(); }
    });

    const tiers = [
      { a: 10, top: "₹10", sub: "Wall" },
      { a: 50, top: "₹50", sub: "Top-20" },
      { a: 100, top: "₹100", sub: "Pro" },
      { a: 500, top: "₹500 👑", sub: "VIP" }
    ];
    const wrap = document.createElement("div");
    wrap.id = "cb-tier-pills";
    wrap.style.cssText = "display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-bottom:8px;";
    wrap.innerHTML = tiers.map((t) => {
      const active = t.a === SELECTED_AMT;
      return `<button type="button" data-a="${t.a}" style="min-height:46px;background:${active ? "rgba(24,230,193,0.18)" : "#08161c"};border:1px solid ${active ? "#18e6c1" : "#183a48"};color:${t.a >= 500 ? "#fbbf24" : "#f1f5f9"};font-size:11px;font-weight:800;padding:6px 2px;border-radius:10px;cursor:pointer;line-height:1.25;white-space:nowrap;"><div>${t.top}</div><div style="font-size:10px;opacity:0.85;">${t.sub}</div></button>`;
    }).join("");
    inp.parentNode.insertBefore(wrap, inp);

    const preview = document.createElement("div");
    preview.id = "cb-tier-preview";
    preview.style.cssText = "font-size:11px;background:rgba(8,22,28,0.85);border:1px solid rgba(24,230,193,0.22);padding:6px 9px;border-radius:9px;margin-bottom:9px;text-align:center;";
    inp.parentNode.insertBefore(preview, inp);
    updateTierPreview();

    wrap.addEventListener("click", (e) => {
      const b = e.target.closest("button[data-a]");
      if (!b) return;
      wrap.querySelectorAll("button").forEach((x) => { x.style.background = "#08161c"; x.style.borderColor = "#183a48"; });
      b.style.background = "rgba(24,230,193,0.18)";
      b.style.borderColor = "#18e6c1";
      SELECTED_AMT = Number(b.dataset.a) || 10;
      const qa = document.getElementById("cb-quick-amt");
      if (qa) qa.value = SELECTED_AMT;
      updateCtaButtons();
      toast(SELECTED_AMT >= 500 ? "👑 VIP Tier: Permanent Name + Clickable Link!" : `⚡ ₹${SELECTED_AMT} selected — Note mein @handle likhein!`);
    });

    document.querySelectorAll("button").forEach((cta) => {
      if (/Support\s*₹.*Claim/i.test(cta.textContent) && !cta.dataset.cbB) {
        cta.dataset.cbB = "1";
        cta.addEventListener("click", (e) => { e.preventDefault(); e.stopImmediatePropagation(); handleClaimScroll(); }, true);
      }
    });
    updateCtaButtons();
  }

  function renderLbRows(list, box) {
    const spotlight = normHandle(new URLSearchParams(location.search || "").get("supporter") || "");
    const topAmt = DISPLAY_LIST.length ? DISPLAY_LIST[0].amount : 0;
    const cutoff20 = DISPLAY_LIST.length >= 20 ? DISPLAY_LIST[19].amount + 10 : CFG.minSupport;
    if (!list.length) {
      box.innerHTML = `<div style="font-size:12px;color:#94a3b8;padding:8px 0;">Koi matching @handle nahi mila.</div>`;
      return;
    }
    const headerNote = DISPLAY_LIST.length >= 20
      ? `<div style="font-size:11px;color:#94a3b8;margin-top:6px;">🔥 Top-20 mein entry ke liye abhi ₹${inr(cutoff20)}+ chahiye</div>`
      : "";
    box.innerHTML = headerNote + list.slice(0, 20).map((s) => {
      const r = DISPLAY_LIST.indexOf(s) + 1;
      const isSpot = spotlight && s.handle === spotlight;
      const medal = r === 1 ? "🥇 #1" : r === 2 ? "🥈 #2" : r === 3 ? "🥉 #3" : `#${r}`;
      const gap = r > 1 ? `<span style="display:block;font-size:10.5px;color:#94a3b8;">#1 ke liye ₹${inr(topAmt - s.amount + 10)} aur</span>` : "";
      const tag = s.instant
        ? `<span style="font-size:10px;background:rgba(24,230,193,0.18);color:#18e6c1;padding:2px 6px;border-radius:6px;margin-left:5px;">⚡ Live</span>`
        : (s.count > 1 ? `<span style="font-size:10px;background:rgba(24,230,193,0.15);color:#18e6c1;padding:2px 6px;border-radius:6px;margin-left:5px;">${s.count}x</span>` : "");
      return `<div data-supporter-row="${esc(s.handle)}" style="display:flex;justify-content:space-between;align-items:center;background:${isSpot ? "rgba(24,230,193,0.14)" : "rgba(0,0,0,0.34)"};border:1px solid ${isSpot ? "#18e6c1" : (r === 1 ? "rgba(245,158,11,0.5)" : "rgba(255,255,255,0.08)")};padding:9px 11px;border-radius:11px;margin-top:8px;">
        <div><b style="color:${r === 1 ? "#fbbf24" : "#18e6c1"};margin-right:6px;">${medal}</b><a href="${esc(s.link)}" target="_blank" rel="noopener noreferrer" style="color:#fff;font-weight:700;text-decoration:none;">${esc(s.handle)}</a>${tag}${gap}</div>
        <div style="display:flex;align-items:center;gap:7px;"><b style="color:#34d399;font-size:14px;">₹${inr(s.amount)}</b><button type="button" data-share-rank="${esc(s.handle)}|${r}|${s.amount}" style="background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.12);color:#cbd5e1;font-size:11px;padding:5px 7px;border-radius:7px;cursor:pointer;">📋</button></div>
      </div>`;
    }).join("");
  }

  function injectQuickClaimBox() {
    const card = findCard(findQRImg());
    if (!card || document.getElementById("cb-quick-claim")) return;
    const saved = getSavedHandle();
    const box = document.createElement("div");
    box.id = "cb-quick-claim";
    box.style.cssText = "margin-top:12px;background:#08161c;border:1px solid rgba(24,230,193,0.35);border-radius:14px;padding:12px;transition:box-shadow 0.3s;";
    box.innerHTML = `
      <div style="font-size:12.5px;font-weight:800;color:#18e6c1;margin-bottom:4px;">⚡ QR Scan / Save Karke Pay Kar Diya?</div>
      <div style="font-size:11px;color:#94a3b8;margin-bottom:8px;">Apna @instagram_id aur paid amount daalein — aapka naam <strong>turant live</strong> wall & leaderboard par dikhne lagega:</div>
      <div style="display:grid;grid-template-columns:1fr 86px;gap:6px;margin-bottom:6px;">
        <input type="text" id="cb-quick-handle" value="${esc(saved)}" autocapitalize="none" autocorrect="off" spellcheck="false" placeholder="@aapka_insta_id" style="width:100%;background:#0c1f27;border:1px solid #183a48;color:#fff;padding:9px 10px;border-radius:10px;font-size:16px;outline:none;" />
        <input type="number" id="cb-quick-amt" value="${SELECTED_AMT}" min="10" max="70000" inputmode="numeric" placeholder="₹10" style="width:100%;background:#0c1f27;border:1px solid #183a48;color:#34d399;font-weight:800;padding:9px 8px;border-radius:10px;font-size:16px;outline:none;text-align:center;" />
      </div>
      <div id="cb-vip-nudge" style="font-size:10.5px;color:#fbbf24;margin-bottom:7px;display:none;"></div>
      <button id="cb-quick-submit" type="button" style="width:100%;min-height:42px;background:#18e6c1;color:#042f2e;font-size:12.5px;font-weight:800;border:none;border-radius:10px;cursor:pointer;">✅ Payment Done — Naam Turant Live Karein</button>`;
    card.appendChild(box);

    const hInp = box.querySelector("#cb-quick-handle");
    const aInp = box.querySelector("#cb-quick-amt");
    const nudge = box.querySelector("#cb-vip-nudge");
    const submitBtn = box.querySelector("#cb-quick-submit");

    hInp.addEventListener("input", () => {
      const heroInp = document.querySelector("input[placeholder*='insta' i], input[type='text']");
      if (heroInp && heroInp !== hInp) heroInp.value = hInp.value;
    });
    hInp.addEventListener("focus", () => setTimeout(() => box.scrollIntoView({ behavior: "smooth", block: "center" }), 250));
    aInp.addEventListener("focus", () => setTimeout(() => box.scrollIntoView({ behavior: "smooth", block: "center" }), 250));
    hInp.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); aInp.focus(); } });
    aInp.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); submitBtn.click(); } });
    aInp.addEventListener("input", () => {
      const v = parseAmt(aInp.value);
      if (v >= 100 && v < 500) {
        nudge.style.display = "block";
        nudge.textContent = `👑 ₹${500 - v} aur add karne par Permanent VIP Slot unlock hoga!`;
      } else if (v > CFG.maxInstantClaim) {
        nudge.style.display = "block";
        nudge.textContent = `ℹ️ ₹${inr(CFG.maxInstantClaim)} tak turant live hoga; baki ledger verify hote hi jud jayega.`;
      } else {
        nudge.style.display = "none";
      }
    });

    submitBtn.addEventListener("click", () => {
      const h = normHandle(hInp.value);
      const a = parseAmt(aInp.value);
      if (!h) { hInp.style.borderColor = "#fbbf24"; hInp.focus(); toast("✍️ Pehle apna @instagram_id likhein!"); return; }
      if (a < CFG.minSupport) { aInp.style.borderColor = "#fbbf24"; aInp.focus(); toast(`⚠️ Minimum support ₹${CFG.minSupport} hai!`); return; }
      const appliedAmt = Math.min(a, CFG.maxInstantClaim);
      hInp.value = h;
      aInp.value = appliedAmt;
      hInp.style.borderColor = "#18e6c1";
      aInp.style.borderColor = "#18e6c1";
      store.del("cb_went_to_pay");
      const bar = document.getElementById("cb-return-bar");
      if (bar) bar.remove();
      saveLocalClaim(h, appliedAmt);
      rebuildLists(VERIFIED_LIST);
      syncAll();
      const personalLink = `${CFG.shareUrl}/?supporter=${encodeURIComponent(h)}`;
      universalCopy(`Main @challangebus51 ke 60-Day Live Build mission ka Founding Supporter ban gaya! 🔥 Live Proof dekhein: ${personalLink}`);
      toast(`🎉 ${h} (₹${inr(appliedAmt)}) live wall par add + shoutout link copy ho gaya!`);
      const lb = document.getElementById("cb-lb-wrap") || document.getElementById("cb-wall-wrap");
      if (lb) window.scrollTo({ top: Math.max(0, lb.getBoundingClientRect().top + scrollY - 90), behavior: "smooth" });
    });
  }

  function injectViralShareStrip(wallCard) {
    if (!wallCard || wallCard.querySelector("#cb-viral-strip")) return;
    const waText = encodeURIComponent(`Bina laptop sirf phone se code karke 60 din mein ₹70,000 ka live mission! 🔥 ₹10+ se apna naam Founding Wall par claim karein: ${CFG.shareUrl}`);
    const strip = document.createElement("div");
    strip.id = "cb-viral-strip";
    strip.style.cssText = "margin-top:10px;padding-top:9px;border-top:1px solid rgba(255,255,255,0.08);display:grid;grid-template-columns:1fr 1fr;gap:7px;";
    strip.innerHTML = `
      <a href="https://api.whatsapp.com/send?text=${waText}" target="_blank" rel="noopener noreferrer" style="min-height:38px;background:rgba(37,211,102,0.14);border:1px solid rgba(37,211,102,0.42);color:#4ade80;font-size:11.5px;font-weight:800;border-radius:9px;text-decoration:none;display:flex;align-items:center;justify-content:center;gap:5px;">📲 WhatsApp Share</a>
      <button type="button" data-cb-copy-link="1" style="min-height:38px;background:rgba(24,230,193,0.12);border:1px solid rgba(24,230,193,0.38);color:#18e6c1;font-size:11.5px;font-weight:800;border-radius:9px;cursor:pointer;">🔗 Copy Story Link</button>`;
    wallCard.appendChild(strip);
  }

  function showReturnConfirmBar() {
    const h = normHandle(store.get("cb_pending_handle") || getSavedHandle());
    const a = parseAmt(store.get("cb_pending_amt")) || SELECTED_AMT || 10;
    if (!h || document.getElementById("cb-return-bar")) return;
    const bar = document.createElement("div");
    bar.id = "cb-return-bar";
    bar.style.cssText = "position:fixed;top:64px;left:50%;transform:translateX(-50%);width:92%;max-width:440px;background:#0c2631;border:1px solid #18e6c1;border-radius:14px;padding:11px 13px;z-index:10005;box-shadow:0 12px 30px rgba(0,0,0,0.65);display:flex;align-items:center;justify-content:space-between;gap:8px;";
    bar.innerHTML = `
      <div style="font-size:12px;color:#fff;line-height:1.3;">⚡ <b>${esc(h)}</b> ka <b>₹${inr(a)}</b> payment ho gaya?</div>
      <div style="display:flex;gap:6px;flex-shrink:0;">
        <button id="cb-ret-yes" type="button" style="background:#18e6c1;color:#042f2e;font-weight:800;font-size:11.5px;border:none;padding:7px 11px;border-radius:9px;cursor:pointer;">Haan, Live Karo</button>
        <button id="cb-ret-no" type="button" style="background:rgba(255,255,255,0.1);color:#cbd5e1;font-weight:700;font-size:11.5px;border:none;padding:7px 9px;border-radius:9px;cursor:pointer;">✕</button>
      </div>`;
    document.body.appendChild(bar);
    bar.querySelector("#cb-ret-yes").addEventListener("click", () => {
      saveLocalClaim(h, a);
      store.del("cb_pending_handle");
      store.del("cb_pending_amt");
      bar.remove();
      rebuildLists(VERIFIED_LIST);
      syncAll();
      toast(`🎉 ${h} (₹${inr(a)}) live wall par add ho gaya!`);
    });
    bar.querySelector("#cb-ret-no").addEventListener("click", () => bar.remove());
  }
    function syncAll() {
    if (isSyncing) return;
    isSyncing = true;
    if (obs) obs.disconnect();
    try {
      injectStyles();
      upgradeClaimBox();
      injectQuickClaimBox();
      injectAttractiveLinks();
      bindDirectQRTap();

      const list = DISPLAY_LIST;
      const { currentDay, daysLeft, isEnded } = getISTStats();
      fixTextSweep(`DAY ${String(currentDay).padStart(2, "0")} / ${CFG.totalDays}`);

      const raised = list.reduce((sum, s) => sum + s.amount, 0);
      const rem = Math.max(0, CFG.goal - raised);
      const extra = Math.max(0, raised - CFG.goal);
      const pct = Math.min(100, (raised / CFG.goal) * 100);
      const daily = daysLeft > 0 ? Math.ceil(rem / daysLeft) : rem;
      const open = Math.max(0, 20 - list.slice(0, 20).length);
      const vips = list.filter((s) => s.amount >= 500);

      const bVal = document.getElementById("backersVal");
      if (bVal) bVal.textContent = String(list.length);
      const sSub = document.getElementById("stickySub");
      if (sSub) sSub.textContent = `₹${inr(raised)} raised • ₹${inr(rem)} baaki • ${open} Pro spots open`;
      const tTag = document.getElementById("topCountTag");
      if (tTag) tTag.textContent = `${open} Spots Open`;

      const msBox = document.getElementById("msBox");
      if (msBox && raised > 0) {
        Array.from(msBox.children).forEach((row) => {
          const m = row.textContent.match(/₹\s*([0-9,]+)/);
          const targetAmt = m ? parseAmt(m[1]) : 0;
          if (targetAmt > 0 && raised >= targetAmt && /Locked/i.test(row.innerHTML)) {
            row.innerHTML = row.innerHTML.replace(/Locked/gi, "✅ Unlocked");
          }
        });
      }

      let hAmt = document.querySelector("[data-cb-hamt='1']");
      if (!hAmt) {
        const gs = Array.from(document.querySelectorAll("span,div")).find((e) => e.children.length === 0 && /\/\s*₹\s*70,000/.test(e.textContent));
        if (gs && gs.parentElement) { hAmt = gs.parentElement; hAmt.dataset.cbHamt = "1"; }
      }
      if (hAmt) animateHeroAmount(hAmt, raised);

      let hSub = document.querySelector("[data-cb-hsub='1']");
      if (!hSub) {
        hSub = Array.from(document.querySelectorAll("div,p,span")).find((e) => e.children.length === 0 && /Poora\s*•\s*Daily/i.test(e.textContent));
        if (hSub) hSub.dataset.cbHsub = "1";
      }
      if (hSub) {
        const remTxt = rem > 0 ? `₹${inr(rem)} Aur Chahiye` : (extra > 0 ? `🎉 Goal Poora (+₹${inr(extra)} Extra!)` : "🎉 Goal Poora!");
        hSub.innerHTML = `${pct.toFixed(1)}% Poora • <strong style="color:#fbbf24;">${remTxt}</strong> • ${isEnded ? "Mission Ended" : `Daily: ₹${inr(daily)}/din`}`;
        const trk = hSub.nextElementSibling;
        if (trk && trk.firstElementChild && trk.offsetHeight <= 24) trk.firstElementChild.style.width = `${pct}%`;
      }

      document.querySelectorAll("div,span").forEach((el) => {
        if (el.children.length !== 0) return;
        const t = el.textContent.trim();
        if (t === "Din Baaki" && el.previousElementSibling) el.previousElementSibling.textContent = daysLeft;
        else if (t === "Pro Spots" && el.previousElementSibling) el.previousElementSibling.textContent = `${open} / 20`;
        else if (t === "Supporters" && el.previousElementSibling) el.previousElementSibling.textContent = list.length;
        else if (/^\d+\s*VIPs?$/i.test(t)) el.textContent = `${vips.length} VIP${vips.length === 1 ? "" : "s"}`;
        else if (/^\d+\s*LEFT$/i.test(t)) el.textContent = `${open} LEFT`;
        else if (/^\d+\s*Supporters?$/i.test(t)) el.textContent = `${list.length} Supporter${list.length === 1 ? "" : "s"}`;
        else if (/raised\s*•/i.test(t)) el.textContent = `₹${inr(raised)} raised • ₹${inr(rem)} baaki • ${open} Pro spots open`;
      });

      document.querySelectorAll("h2,h3,div").forEach((hd) => {
        if (hd.children.length > 0) return;
        const t = hd.textContent.trim();
        const card = findCard(hd);
        if (!card) return;

        if (t.includes("Top-20 Leaderboard")) {
          if (list.length === 0) {
            const p = card.querySelector("p");
            if (p && !p.dataset.cbPioneer) {
              p.dataset.cbPioneer = "1";
              p.innerHTML = `🥇 <strong style="color:#fbbf24;">#1 Pioneer Slot Khali Hai!</strong> ₹10+ se mission ke pehle supporter banein.`;
            }
          } else {
            let box = card.querySelector("#cb-lb-wrap");
            if (!box) {
              const p = card.querySelector("p");
              if (p) {
                box = document.createElement("div");
                box.id = "cb-lb-wrap";
                box.innerHTML = `<input type="text" id="cb-rank-search" autocapitalize="none" autocorrect="off" placeholder="🔍 Apna @insta_id search karke rank dekhein..." style="width:100%;background:#08161c;border:1px solid #183a48;color:#fff;padding:9px 11px;border-radius:10px;font-size:16px;margin-top:8px;outline:none;" /><div id="cb-lb-list"></div>`;
                p.replaceWith(box);
                box.querySelector("#cb-rank-search").addEventListener("input", (ev) => {
                  const q = ev.target.value.trim().toLowerCase();
                  renderLbRows(q ? DISPLAY_LIST.filter((s) => s.handle.includes(q)) : DISPLAY_LIST, box.querySelector("#cb-lb-list"));
                });
              }
            }
            if (box) {
              const q = (box.querySelector("#cb-rank-search")?.value || "").trim().toLowerCase();
              renderLbRows(q ? list.filter((s) => s.handle.includes(q)) : list, box.querySelector("#cb-lb-list"));
            }
          }
        }

        if (t.includes("Founding Wall")) {
          injectViralShareStrip(card);
          if (list.length > 0) {
            let w = card.querySelector("#cb-wall-wrap");
            if (!w) {
              const p = card.querySelector("p");
              if (p) { w = document.createElement("div"); w.id = "cb-wall-wrap"; w.style.cssText = "display:flex;flex-wrap:wrap;gap:7px;margin-top:9px;"; p.replaceWith(w); }
            }
            if (w) {
              w.innerHTML = list.map((s) => `<a href="${esc(s.link)}" target="_blank" rel="noopener noreferrer" style="background:rgba(0,0,0,0.34);border:1px solid rgba(255,255,255,0.1);padding:5px 10px;border-radius:999px;font-size:12px;color:#fff;text-decoration:none;font-weight:700;">${esc(s.handle)} <span style="color:#18e6c1;">₹${inr(s.amount)}</span></a>`).join("");
            }
          }
        }

        if (t.includes("VIP Founding Partners") && vips.length > 0) {
          card.querySelectorAll("div").forEach((b) => { if (b !== card && /VIP Slot #01/i.test(b.textContent) && b.offsetHeight < 90) b.remove(); });
          let vw = card.querySelector("#cb-vip-wrap");
          if (!vw) { const p = card.querySelector("p"); if (p) { vw = document.createElement("div"); vw.id = "cb-vip-wrap"; p.replaceWith(vw); } }
          if (vw) {
            vw.innerHTML = vips.map((v) => `<div style="display:flex;justify-content:space-between;align-items:center;background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.45);padding:9px 12px;border-radius:10px;margin-top:8px;"><div>👑 <a href="${esc(v.link)}" target="_blank" rel="noopener noreferrer" style="color:#fff;font-weight:700;text-decoration:none;">${esc(v.handle)}</a></div><b style="color:#fbbf24;">₹${inr(v.amount)}</b></div>`).join("");
          }
        }
      });

      updateCtaButtons();
    } finally {
      isSyncing = false;
      if (obs) obs.observe(document.body, { childList: true, subtree: true });
    }
  }

  function schedSync() {
    if (syncQueued) return;
    syncQueued = true;
    requestAnimationFrame(() => { syncQueued = false; syncAll(); });
  }
    document.addEventListener("click", (e) => {
    const copyBtn = e.target.closest("[data-cb-copy-link]");
    if (copyBtn) {
      e.preventDefault();
      universalCopy(CFG.shareUrl);
      toast("🔗 Website link copy ho gaya! Story ya WhatsApp par paste karein.");
      return;
    }
    const sygilBtn = e.target.closest("[data-cb-sygil-cta]");
    if (sygilBtn) {
      store.set("cb_went_to_pay", String(Date.now()));
      const h = getSavedHandle();
      if (h) universalCopy(h);
      return;
    }
    const shareRank = e.target.closest("[data-share-rank]");
    if (shareRank) {
      e.preventDefault();
      const [h, r, amt] = shareRank.dataset.shareRank.split("|");
      const link = `${CFG.shareUrl}/?supporter=${encodeURIComponent(h)}`;
      universalCopy(`${h} is Rank #${r} (₹${inr(amt)}) on @challangebus51's 60-Day Live Mission! 🔥 ${link}`);
      toast(`📋 ${h} ka Rank #${r} link copy ho gaya!`);
      return;
    }
    const btn = e.target.closest("button,a");
    if (btn && /save\s*qr/i.test(btn.textContent)) {
      e.preventDefault();
      e.stopImmediatePropagation();
      openQRModal();
    }
  }, true);

  function applyJSON(d) {
    if (!d || typeof d !== "object") return;
    if (d.startDate) CFG.startDate = String(d.startDate);
    if (d.sygil_url) CFG.sygilUrl = String(d.sygil_url);
    rebuildLists([
      ...(Array.isArray(d.supporters) ? d.supporters : []),
      ...(Array.isArray(d.vip_500) ? d.vip_500 : []),
      ...(Array.isArray(d.top_20) ? d.top_20 : []),
      ...(Array.isArray(d.supporters_1plus) ? d.supporters_1plus : [])
    ]);
    syncAll();
  }

  function fetchJSON() {
    fetch("data.json?t=" + Date.now(), { cache: "no-store" })
      .then((r) => (r.ok ? r.text() : null))
      .then((txt) => { if (txt) { store.set("cb_cached_json", txt); applyJSON(parseJSONSafe(txt)); } })
      .catch(() => { rebuildLists(VERIFIED_LIST); syncAll(); });
  }

  function init() {
    try {
      const hashQuery = (location.hash || "").includes("?") ? location.hash.split("?")[1] : "";
      const p1 = new URLSearchParams(location.search || "");
      const p2 = new URLSearchParams(hashQuery);
      const spot = normHandle(p1.get("supporter") || p2.get("supporter") || "");
      if (spot) {
        setTimeout(() => {
          toast(`🔥 ${spot} — Verified Founding Supporter!`);
          const row = document.querySelector(`[data-supporter-row="${spot}"]`);
          if (row) row.scrollIntoView({ behavior: "smooth", block: "center" });
        }, 950);
      }
      if (p1.get("paid") === "1" || p2.get("paid") === "1" || p1.get("claim") || p2.get("claim")) {
        const h = normHandle(p1.get("handle") || p2.get("handle") || p1.get("claim") || p2.get("claim") || store.get("cb_pending_handle"));
        const a = parseAmt(p1.get("amt") || p2.get("amt") || store.get("cb_pending_amt")) || CFG.minSupport;
        if (h) {
          saveLocalClaim(h, a);
          store.del("cb_pending_handle");
          store.del("cb_pending_amt");
          toast(`🎉 Welcome back ${h}! ₹${inr(a)} live wall par add ho gaya!`);
          history.replaceState({}, document.title, location.pathname);
        }
      }
    } catch (_) {}

    try { const c = store.get("cb_cached_json"); if (c) applyJSON(parseJSONSafe(c)); } catch (_) {}
    obs = new MutationObserver(schedSync);
    rebuildLists(VERIFIED_LIST);
    syncAll();
    fetchJSON();

    window.addEventListener("storage", (ev) => {
      if (ev.key === "cb_instant_claims") { rebuildLists(VERIFIED_LIST); syncAll(); }
    });

    let lastDay = getISTStats().currentDay;
    let tid = setInterval(() => {
      fetchJSON();
      const nowDay = getISTStats().currentDay;
      if (nowDay !== lastDay) { lastDay = nowDay; syncAll(); }
    }, 90000);

    document.addEventListener("visibilitychange", () => {
      if (document.hidden) clearInterval(tid);
      else {
        fetchJSON();
        tid = setInterval(fetchJSON, 90000);
        const went = Number(store.get("cb_went_to_pay") || 0);
        if (went && Date.now() - went > 8000) {
          store.del("cb_went_to_pay");
          showReturnConfirmBar();
          const qc = document.getElementById("cb-quick-claim");
          if (qc) qc.style.boxShadow = "0 0 0 2px #18e6c1, 0 10px 28px rgba(24,230,193,0.25)";
        }
      }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
        
                                                                                                                                                    }
  
                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    

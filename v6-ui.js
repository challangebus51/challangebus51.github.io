(function () {
  "use strict";
  var C = window.__CB6;
  if (!C || window.__CB_V6_UI) return;
  window.__CB_V6_UI = true;

  var CFG = C.CFG, S = C.state, $ = C.$, store = C.store, inr = C.inr, esc = C.esc;
  var cleanHandle = C.cleanHandle, parseAmt = C.parseAmt, copyStr = C.copyStr, showMsg = C.showMsg;
  var IS_INAPP = C.IS_INAPP;

  function ensureProfileModal() {
    if ($("cb-profile-modal")) return;
    var m = document.createElement("div");
    m.id = "cb-profile-modal"; m.setAttribute("role", "dialog"); m.setAttribute("aria-modal", "true");
    m.innerHTML =
      '<div class="pm-card">' +
      '<div class="pm-avatar" id="pm-av">S</div><div class="pm-rank-pill" id="pm-rank">RANK #1</div>' +
      '<div class="pm-handle" id="pm-handle">@supporter</div><div class="pm-stats" id="pm-stats">★ ₹1 • Founding Backer</div>' +
      '<a id="pm-open-ig" href="#" target="_blank" rel="noopener noreferrer" class="cta-btn" style="display:flex;align-items:center;justify-content:center;text-decoration:none;margin-bottom:8px;animation:none;">📸 Open Instagram Profile</a>' +
      '<div class="btn-row" style="margin-bottom:0;"><button type="button" class="sec-btn accent" id="pm-copy-id">📋 Copy Insta ID</button><button type="button" class="sec-btn" id="pm-close">Band Karein</button></div>' +
      '</div>';
    document.body.appendChild(m);
    $("pm-close").addEventListener("click", function () { m.classList.remove("open"); });
    m.addEventListener("click", function (e) { if (e.target === m) m.classList.remove("open"); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { m.classList.remove("open"); if ($("proof-modal")) $("proof-modal").classList.remove("open"); }
    });
    $("pm-copy-id").addEventListener("click", function () { var h = $("pm-handle").textContent; copyStr(h); showMsg("📋 " + h + " copy ho gaya!"); });
    $("pm-open-ig").addEventListener("click", function (e) {
      var u = $("pm-handle").textContent.replace(/^@/, "");
      if (IS_INAPP && u) {
        e.preventDefault(); copyStr("@" + u); showMsg("📸 @" + u + " copy ho gaya! Instagram app mein khol rahe hain...");
        try { window.location.href = "instagram://user?username=" + encodeURIComponent(u); } catch (_) {}
      }
    });
  }

  function openProfile(sup, rank) {
    ensureProfileModal();
    var u = sup.handle.slice(1);
    $("pm-av").textContent = (u[0] || "S").toUpperCase();
    $("pm-rank").textContent = "RANK #" + rank + (rank <= 3 ? " 🏆" : (rank <= 20 ? " 🔥 TOP-20" : " 🧱 WALL"));
    $("pm-handle").textContent = sup.handle;
    var tierTxt = sup.amount >= 500 ? "👑 VIP Partner" : (rank <= 20 ? "🚀 Top-20 Pro" : "🧱 Founding Backer");
    $("pm-stats").textContent = "★ ₹" + inr(sup.amount) + " • " + tierTxt + (sup.instant ? " (Pending)" : " • Verified");
    $("pm-open-ig").href = "https://www.instagram.com/" + encodeURIComponent(u) + "/";
    $("cb-profile-modal").classList.add("open");
  }

  function buildFFRow(sup, rank, isMe) {
    var cls = rank === 1 ? "tier-r1" : rank === 2 ? "tier-r2" : rank === 3 ? "tier-r3" : sup.amount >= 500 ? "tier-vip" : rank <= 20 ? "tier-pro" : "";
    var sub = rank === 1 ? "👑 #1 Leader • Tap for Insta" : rank === 2 ? "🥈 #2 Top Backer • Tap for Insta" : rank === 3 ? "🥉 #3 Top Backer • Tap for Insta" : sup.amount >= 500 ? "👑 VIP Partner • Tap for Insta" : rank <= 20 ? "🚀 Top-20 Pro • Tap for Insta" : "🧱 Founding Backer • Tap for Insta";
    var rankHtml = rank <= 3 ? '<span class="ff-crest c' + rank + '">' + rank + '</span>' : '<span>' + rank + '</span>';
    var av = esc((sup.handle.slice(1)[0] || "S").toUpperCase());
    return '<button type="button" class="ff-row ' + cls + (isMe ? ' is-me' : '') + '" data-ff-handle="' + esc(sup.handle) + '">' +
      '<div class="ff-rank">' + rankHtml + '</div><div class="ff-user"><div class="ff-avatar">' + av + '</div>' +
      '<div class="ff-meta"><div class="ff-name">' + esc(sup.handle) + '</div><div class="ff-sub">' + sub + (sup.instant ? ' <span class="p-dot">• Pending</span>' : '') + '</div></div></div>' +
      '<div class="ff-score"><span class="ff-star">★</span> ₹' + inr(sup.amount) + '</div></button>';
  }

  function renderFFLeaderboard() {
    var host = $("top20-list"); if (!host) return;
    var myHandle = cleanHandle(($("top-handle") && $("top-handle").value) || ($("claim-handle") && $("claim-handle").value) || store.get("cb_handle"));
    var total = S.displayList.length, startIdx = 0, endIdx = total;
    if (!S.lbQuery) {
      if (S.activeRange === "1-10") { startIdx = 0; endIdx = 10; }
      else if (S.activeRange === "11-25") { startIdx = 10; endIdx = 25; }
      else if (S.activeRange === "26-50") { startIdx = 25; endIdx = 50; }
    }
    var rowsHtml = "";
    for (var i = 0; i < total; i++) {
      var s = S.displayList[i];
      if (S.lbQuery) { if (s.handle.indexOf(S.lbQuery) === -1) continue; }
      else if (i < startIdx || i >= endIdx) continue;
      rowsHtml += buildFFRow(s, i + 1, myHandle && s.handle === myHandle);
    }
    if (!rowsHtml) {
      rowsHtml = S.lbQuery ? '<div class="ff-empty">Koi matching @insta_id nahi mila.</div>'
        : (total === 0 ? '<div class="ff-empty">Rank #1 abhi open hai — ₹1+ support karke Leaderboard par sabse upar aayein!</div>'
          : '<div class="ff-empty">Is range (#' + (startIdx + 1) + '–#' + endIdx + ') mein abhi slots open hain!</div>');
    }
    var myIdx = myHandle ? S.displayList.findIndex(function (x) { return x.handle === myHandle; }) : -1;
    var pinRight = "", pinRowHtml = "";
    if (myIdx >= 0) {
      var me = S.displayList[myIdx], myRank = myIdx + 1, nextUp = myIdx > 0 ? S.displayList[myIdx - 1] : null;
      pinRight = nextUp ? ("Rank #" + (myRank - 1) + " ke liye ₹" + inr(Math.max(1, nextUp.amount - me.amount + 1)) + " aur") : "👑 Top #1 Leader";
      pinRowHtml = buildFFRow(me, myRank, true);
    } else {
      var projRank = S.displayList.filter(function (x) { return x.amount >= S.selectedAmt; }).length + 1;
      pinRight = "₹" + inr(S.selectedAmt) + " par Rank #" + projRank;
      pinRowHtml = '<button type="button" class="ff-row is-me" id="ff-pin-join"><div class="ff-rank">#' + projRank + '</div><div class="ff-user">' +
        '<div class="ff-avatar">' + (myHandle ? esc(myHandle.slice(1)[0].toUpperCase()) : "?") + '</div>' +
        '<div class="ff-meta"><div class="ff-name">' + (myHandle ? esc(myHandle) : "Apni Position Claim Karein") + '</div><div class="ff-sub">₹1+ support karte hi aapki position live hogi</div></div></div>' +
        '<div class="ff-score"><span class="ff-star">★</span> ₹' + inr(S.selectedAmt) + '</div></button>';
    }
    if (!$("cb-ff-lb")) {
      host.innerHTML =
        '<div class="ff-lb" id="cb-ff-lb"><div class="ff-top-bar"><span class="ff-top-title">🏆 LEADERBOARD</span><span class="ff-top-count" id="ff-total-pill">0 Supporters</span></div>' +
        '<div class="ff-ranges" id="ff-range-bar"><button type="button" class="ff-range-btn active" data-rng="1-10">Top 1–10</button><button type="button" class="ff-range-btn" data-rng="11-25">11–25</button><button type="button" class="ff-range-btn" data-rng="26-50">26–50</button><button type="button" class="ff-range-btn" data-rng="all">All</button></div>' +
        '<div class="ff-search-wrap"><input type="text" id="ff-lb-search" class="ff-search-inp" placeholder="🔍 Apni Position / @insta_id search karein..." autocapitalize="none" autocorrect="off" /></div>' +
        '<div class="ff-col-head"><span>Rank</span><span>Supporter (Tap for Insta)</span><span>Support</span></div>' +
        '<div class="ff-rows" id="ff-rows-body"></div>' +
        '<div class="ff-my-pin"><div class="ff-my-label"><span>Aapki Position</span><span id="ff-pin-hint"></span></div><div id="ff-pin-slot"></div></div></div>';
      $("ff-range-bar").addEventListener("click", function (e) {
        var b = e.target.closest("button[data-rng]"); if (!b) return;
        S.activeRange = b.dataset.rng; S.lbQuery = "";
        if ($("ff-lb-search")) $("ff-lb-search").value = "";
        $("ff-range-bar").querySelectorAll(".ff-range-btn").forEach(function (x) { x.classList.toggle("active", x === b); });
        renderFFLeaderboard();
      });
      $("ff-lb-search").addEventListener("input", function () { S.lbQuery = String($("ff-lb-search").value || "").trim().toLowerCase(); renderFFLeaderboard(); });
      $("cb-ff-lb").addEventListener("click", function (e) {
        if (e.target.closest("#ff-pin-join")) { if ($("pay-section")) $("pay-section").scrollIntoView({ behavior: "smooth", block: "start" }); return; }
        var row = e.target.closest("button[data-ff-handle]"); if (!row) return;
        var idx = S.displayList.findIndex(function (x) { return x.handle === row.dataset.ffHandle; });
        if (idx >= 0) openProfile(S.displayList[idx], idx + 1);
      });
    }
    $("ff-total-pill").textContent = total + (total === 1 ? " Supporter" : " Supporters");
    $("ff-rows-body").innerHTML = rowsHtml;
    $("ff-pin-hint").textContent = pinRight;
    $("ff-pin-slot").innerHTML = pinRowHtml;
  }

  function renderAllV6() {
    if (S.isSyncing) return;
    S.isSyncing = true;
    try {
      var firstTier = document.querySelector("#tier-wrap button[data-amt='10'], #tier-wrap button[data-amt='1']");
      if (firstTier) { firstTier.dataset.amt = "1"; firstTier.innerHTML = '₹1<small>Wall</small>'; }
      if ($("claim-amt")) $("claim-amt").min = "1";
      if ($("claim-utr") && $("claim-utr").placeholder !== "UTR Last 4") $("claim-utr").placeholder = "UTR Last 4";
      C.enforcePrivacyAndHideUpi();

      var stats = C.getISTStats();
      var raised = S.displayList.reduce(function (sum, s) { return sum + s.amount; }, 0);
      var pctRaw = (raised / CFG.goal) * 100;
      var pctLabel = raised > 0 && pctRaw < 0.1 ? "<0.1%" : (Math.min(100, pctRaw).toFixed(1) + "%");
      var remaining = Math.max(0, CFG.goal - raised);
      var dailyNeed = stats.daysLeft > 0 ? Math.ceil(remaining / stats.daysLeft) : remaining;
      var spotsLeft = Math.max(0, 20 - Math.min(20, S.displayList.length));
      var bCount = S.displayList.length;

      if ($("day-badge")) $("day-badge").textContent = "DAY " + stats.currentDay + " / " + CFG.totalDays + " • BINA LAPTOP • 100% PHONE-CODED";
      if ($("hero-raised")) $("hero-raised").textContent = "₹" + inr(raised);
      if ($("hero-sub")) $("hero-sub").textContent = pctLabel + " Poora • ₹" + inr(remaining) + " Aur Chahiye • Daily: ₹" + inr(dailyNeed) + "/din";
      if ($("progress-fill")) $("progress-fill").style.width = Math.max(2, Math.min(100, pctRaw)) + "%";
      if ($("ms-1")) $("ms-1").classList.toggle("hit", raised >= 15000);
      if ($("ms-2")) $("ms-2").classList.toggle("hit", raised >= 45000);
      if ($("ms-3")) $("ms-3").classList.toggle("hit", raised >= 70000);
      if ($("stat-days")) $("stat-days").textContent = String(stats.daysLeft);
      if ($("stat-spots")) $("stat-spots").textContent = spotsLeft + " / 20";
      if ($("stat-supporters")) $("stat-supporters").textContent = String(bCount);
      if ($("reward-spots-left")) $("reward-spots-left").textContent = spotsLeft + " LEFT";
      if ($("lb-spots-badge")) $("lb-spots-badge").textContent = spotsLeft + (spotsLeft === 1 ? " Spot Open" : " Spots Open");
      if ($("wall-count-badge")) $("wall-count-badge").textContent = bCount + (bCount === 1 ? " Backer" : " Backers");
      if ($("sticky-raised")) $("sticky-raised").textContent = "₹" + inr(raised) + " / ₹" + inr(CFG.goal);

      var vips = S.displayList.filter(function (s) { return s.amount >= 500; });
      if ($("vip-list")) {
        $("vip-list").innerHTML = vips.length ? vips.map(function (s, i) {
          return '<button type="button" class="sup-row vip-row" style="width:100%;cursor:pointer;" data-vip-handle="' + esc(s.handle) + '"><div class="sup-left"><span class="rank-num" style="color:#fbbf24;">👑 #' + (i + 1) + '</span><span class="sup-handle">' + esc(s.handle) + '</span>' + (s.instant ? '<span class="pending-tag">Pending</span>' : '') + '</div><span class="sup-amt">₹' + inr(s.amount) + ' ↗</span></button>';
        }).join("") : '<div class="empty-slot"><strong style="color:#fbbf24;">👑 VIP Slot #01 — Open</strong><br/>₹500+ support karte hi 24h mein aapka permanent naam aur clickable Instagram link yahan live ho jayega.</div>';
      }
      renderFFLeaderboard();
      if ($("wall-list")) {
        $("wall-list").innerHTML = S.displayList.length ? '<div class="wall-chips">' + S.displayList.map(function (s) {
          return '<button type="button" class="wall-chip" style="cursor:pointer;" data-wall-handle="' + esc(s.handle) + '">' + esc(s.handle) + ' <span>₹' + inr(s.amount) + '</span>' + (s.instant ? ' ⏳' : '') + '</button>';
        }).join("") + '</div>' : '<div class="empty-slot">Founding Wall ka pehla slot open hai — ₹1+ support karke apna naam yahan amar karein.</div>';
      }

      if ($("tier-wrap")) $("tier-wrap").querySelectorAll(".tier-btn").forEach(function (b) { b.classList.toggle("active", Number(b.dataset.amt) === S.selectedAmt); });
      var myHandle = cleanHandle(($("top-handle") && $("top-handle").value) || ($("claim-handle") && $("claim-handle").value));
      var myIdx = myHandle ? S.displayList.findIndex(function (s) { return s.handle === myHandle; }) : -1;
      var projRank = myIdx >= 0 ? (myIdx + 1) : (S.displayList.filter(function (s) { return s.amount >= S.selectedAmt; }).length + 1);
      var perk = S.selectedAmt >= 500 ? "👑 VIP Partner + Clickable Insta + Top-20" : (S.selectedAmt >= 50 ? "🏆 Top-20 Pro Access + Wall + Reel" : "🧱 Founding Wall + Reel Shoutout");
      if ($("tier-preview")) $("tier-preview").innerHTML = "<strong>" + (myIdx >= 0 ? ("Current Rank #" + projRank) : ("Rank #" + projRank + " Open")) + "</strong> • " + perk;
      if ($("main-cta")) $("main-cta").textContent = S.selectedAmt >= 500 ? ("Support ₹" + inr(S.selectedAmt) + " 👑 VIP & Naam Claim Karein ↓") : ("Support ₹" + inr(S.selectedAmt) + "+ & Apna Naam Claim Karein ↓");
      if ($("sticky-cta")) $("sticky-cta").textContent = S.selectedAmt >= 500 ? ("Support ₹" + inr(S.selectedAmt) + " 👑 ↓") : ("Support ₹" + inr(S.selectedAmt) + "+ ↓");

      C.syncQR();
      C.enforcePrivacyAndHideUpi();
    } finally { S.isSyncing = false; }
  }

  function fetchLiveJSON() {
    fetch("data.json?t=" + Date.now(), { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if ($("sync-status")) $("sync-status").textContent = d ? "Live" : "Cached";
        if (d && typeof d === "object") {
          if (d.dayZeroDate && /^\d{4}-\d{2}-\d{2}$/.test(String(d.dayZeroDate))) CFG.dayZeroDate = String(d.dayZeroDate);
          C.rebuildData([].concat(d.supporters || [], d.vip_500 || [], d.top_20 || [], d.supporters_1plus || []));
        } else C.rebuildData(S.verifiedList);
        renderAllV6();
      })
      .catch(function () { if ($("sync-status")) $("sync-status").textContent = "Offline"; C.rebuildData(S.verifiedList); renderAllV6(); });
  }

  function bindHandleSync(srcId, dstId) {
    var src = $(srcId); if (!src) return;
    src.addEventListener("input", function () {
      var dst = $(dstId);
      if (dst && dst.value !== src.value) dst.value = src.value;
      if (!src.value.trim()) store.del("cb_handle");
      renderAllV6();
    });
  }
  bindHandleSync("top-handle", "claim-handle");
  bindHandleSync("claim-handle", "top-handle");

  if ($("tier-wrap")) {
    $("tier-wrap").addEventListener("click", function (e) {
      var b = e.target.closest("button[data-amt]"); if (!b) return;
      e.stopImmediatePropagation();
      S.selectedAmt = Math.max(1, Number(b.dataset.amt) || 1);
      if ($("claim-amt")) $("claim-amt").value = String(S.selectedAmt);
      renderAllV6();
    }, true);
  }
  if ($("claim-amt")) {
    $("claim-amt").value = "1";
    $("claim-amt").addEventListener("input", function (e) {
      e.stopImmediatePropagation();
      S.selectedAmt = Math.max(1, parseAmt($("claim-amt").value) || 1);
      renderAllV6();
    }, true);
  }
  if ($("btn-toggle-amt")) {
    $("btn-toggle-amt").addEventListener("click", function (e) {
      e.stopImmediatePropagation();
      S.lockQrAmt = !S.lockQrAmt; C.syncQR();
      showMsg(S.lockQrAmt ? ("🔒 QR mein ₹" + inr(S.selectedAmt) + " auto-set ho gaya") : "🔓 QR open amount par set ho gaya");
    }, true);
  }
  if ($("btn-submit-claim")) {
    $("btn-submit-claim").addEventListener("click", function (e) {
      e.stopImmediatePropagation();
      var h = cleanHandle(($("claim-handle") && $("claim-handle").value) || ($("top-handle") && $("top-handle").value));
      var amt = parseAmt($("claim-amt") && $("claim-amt").value);
      var utr = String(($("claim-utr") && $("claim-utr").value) || "").replace(/[^a-zA-Z0-9]/g, "").slice(-12);
      if (!h) { if ($("claim-handle")) $("claim-handle").focus(); showMsg("✍️ Apna asli @instagram_id likhein"); return; }
      if (amt < CFG.minSupport) { if ($("claim-amt")) $("claim-amt").focus(); showMsg("Minimum support ₹" + CFG.minSupport + " hai"); return; }
      if ($("top-handle")) $("top-handle").value = h;
      if ($("claim-handle")) $("claim-handle").value = h;
      C.saveLocalClaim(h, amt, utr); C.rebuildData(S.verifiedList); renderAllV6();
      S.lastClaimPayload = "Mission Support Claim\nInsta: " + h + "\nAmount: ₹" + amt + (utr ? "\nUTR: " + utr : "") + '\nJSON: {"handle":"' + h + '","amount":' + amt + '}';
      copyStr(S.lastClaimPayload);
      if ($("proof-summary")) $("proof-summary").textContent = h + " (₹" + inr(amt) + ") preview mein add ho gaya hai! Permanent live karne ke liye payment screenshot Instagram DM (@" + CFG.instaUser + ") par bhej dein — details copy ho chuki hain.";
      if ($("proof-modal")) $("proof-modal").classList.add("open");
    }, true);
  }
  if ($("btn-reset-pending")) {
    $("btn-reset-pending").addEventListener("click", function (e) {
      e.stopImmediatePropagation(); store.del("cb_instant_claims"); C.rebuildData(S.verifiedList); renderAllV6(); showMsg("🧹 Pending preview hata diya gaya");
    }, true);
  }
  if ($("btn-copy-claim-txt")) {
    $("btn-copy-claim-txt").addEventListener("click", function (e) {
      if (!S.lastClaimPayload) return; e.stopImmediatePropagation(); copyStr(S.lastClaimPayload); showMsg("📋 Claim + JSON line copy ho gayi!");
    }, true);
  }
  ["vip-list", "wall-list"].forEach(function (id) {
    var el = $(id); if (!el) return;
    el.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-vip-handle], button[data-wall-handle]"); if (!b) return;
      var h = b.dataset.vipHandle || b.dataset.wallHandle;
      var idx = S.displayList.findIndex(function (x) { return x.handle === h; });
      if (idx >= 0) openProfile(S.displayList[idx], idx + 1);
    });
  });

  if (IS_INAPP && $("btn-insta-dm")) {
    var dm = $("btn-insta-dm");
    dm.textContent = "📩 Details Copy Karein & Back (✕) Se DM Bhejein";
    dm.removeAttribute("target"); dm.setAttribute("href", "#");
    dm.addEventListener("click", function (e) {
      e.preventDefault(); e.stopImmediatePropagation();
      if (S.lastClaimPayload) copyStr(S.lastClaimPayload);
      showMsg("📋 Details copy ho gayi! Upar left (✕) dabakar @" + CFG.instaUser + " ko DM mein paste karein.");
      setTimeout(function () { try { window.location.href = "instagram://user?username=" + CFG.instaUser; } catch (_) {} }, 250);
    }, true);
  }
    if (IS_INAPP && $("btn-direct-upi") && !$("cb-v6-inapp-tip")) {
    $("btn-direct-upi").style.display = "none";
    var tip = document.createElement("div");
    tip.id = "cb-v6-inapp-tip";
    tip.style.cssText = "background:rgba(251,191,36,0.10);border:1px solid rgba(251,191,36,0.35);color:#fde68a;font-size:11px;font-weight:700;border-radius:10px;padding:8px 10px;margin-bottom:10px;line-height:1.4;";
    tip.innerHTML = "📸 <strong>Instagram Browser Tip:</strong> Upar <strong>Copy UPI ID</strong> ya <strong>Zoom / Save QR</strong> use karein, phir GPay / PhonePe / Paytm se ₹1+ pay karein.";
    $("btn-direct-upi").parentNode.insertBefore(tip, $("btn-direct-upi").nextSibling);
  }
  if ("IntersectionObserver" in window && $("pay-section") && document.querySelector(".sticky-bar")) {
    var sBar = document.querySelector(".sticky-bar");
    new IntersectionObserver(function (entries) {
      sBar.classList.toggle("cb-hide-sticky", entries[0] && entries[0].isIntersecting);
    }, { threshold: 0.18 }).observe($("pay-section"));
  }

  (function setupAdmin() {
    var isAdmin = false;
    try { isAdmin = new URLSearchParams(location.search || "").get("admin") === "1"; } catch (_) {}
    var hero = document.querySelector(".hero-card");
    if (!isAdmin || !hero || $("cb-admin-bar")) return;
    var bar = document.createElement("div");
    bar.id = "cb-admin-bar"; bar.className = "show";
    bar.innerHTML = '<h4>⚡ Admin Quick-Approve Mode</h4><p>Supporter ka @insta_id aur ₹1+ amount dalein — poora updated <strong>data.json</strong> auto-copy hoga aur GitHub editor khul jayega.</p><div class="two-col-inp"><input id="adm-h" class="inp" type="text" placeholder="@supporter_id" autocapitalize="none" /><input id="adm-a" class="inp" type="number" min="1" value="1" placeholder="Amount ₹" /></div><button type="button" id="adm-go" class="cta-btn" style="min-height:42px;animation:none;">📋 Copy Full data.json &amp; Open GitHub ↗</button>';
    hero.parentNode.insertBefore(bar, hero);
    $("adm-go").addEventListener("click", function () {
      var h = cleanHandle($("adm-h").value), a = parseAmt($("adm-a").value);
      if (!h || a < 1) { showMsg("✍️ Sahi @insta_id aur ₹1+ amount dalein"); return; }
      var list = S.verifiedList.map(function (x) { return { handle: x.handle, amount: x.amount }; });
      var ex = list.find(function (x) { return x.handle === h; });
      if (ex) ex.amount += a; else list.push({ handle: h, amount: a });
      copyStr(JSON.stringify({ dayZeroDate: CFG.dayZeroDate, supporters: list }, null, 2));
      showMsg("✅ Poora data.json copy ho gaya! GitHub mein paste karke Commit karein.");
      setTimeout(function () { window.open(CFG.ghEditUrl, "_blank"); }, 450);
    });
  })();

  var guardTimer = null;
  new MutationObserver(function () {
    if (S.isSyncing) return;
    clearTimeout(guardTimer);
    guardTimer = setTimeout(function () {
      if (S.isSyncing) return;
      var curDayTxt = "DAY " + C.getISTStats().currentDay + " /";
      if (!$("cb-ff-lb") || ($("day-badge") && $("day-badge").textContent.indexOf(curDayTxt) === -1)) renderAllV6();
      else { S.isSyncing = true; try { C.enforcePrivacyAndHideUpi(); } finally { S.isSyncing = false; } }
    }, 35);
  }).observe(document.body, { childList: true, subtree: true, characterData: true });

  C.rebuildData([]);
  renderAllV6();
  fetchLiveJSON();
  setInterval(fetchLiveJSON, 90000);
})();

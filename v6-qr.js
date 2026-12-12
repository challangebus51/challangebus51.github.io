window.__CB_QR = (function () {
  "use strict";
  var EXP = new Uint8Array(512), LOG = new Uint8Array(256), x = 1;
  for (var i = 0; i < 255; i++) { EXP[i] = x; LOG[x] = i; x <<= 1; if (x & 256) x ^= 285; }
  for (var j = 255; j < 512; j++) EXP[j] = EXP[j - 255];
  function mul(a, b) { return (a === 0 || b === 0) ? 0 : EXP[LOG[a] + LOG[b]]; }
  function rs(data, nsym) {
    var g = [1];
    for (var i = 0; i < nsym; i++) {
      var ng = new Array(g.length + 1).fill(0);
      for (var j = 0; j < g.length; j++) { ng[j] ^= g[j]; ng[j + 1] ^= mul(g[j], EXP[i]); }
      g = ng;
    }
    var res = data.concat(new Array(nsym).fill(0));
    for (var i = 0; i < data.length; i++) {
      var c = res[i];
      if (c !== 0) for (var j = 1; j < g.length; j++) res[i + j] ^= mul(g[j], c);
    }
    return res.slice(data.length);
  }
  var CFGS = [
    [1,21,16,10,[[1,16]],[]],[2,25,28,16,[[1,28]],[6,18]],[3,29,44,26,[[1,44]],[6,22]],
    [4,33,64,18,[[2,32]],[6,26]],[5,37,86,24,[[2,43]],[6,30]],[6,41,108,16,[[4,27]],[6,34]],
    [7,45,124,18,[[4,31]],[6,22,38]],[8,49,154,22,[[2,38],[2,39]],[6,24,42]],
    [9,53,182,22,[[3,36],[2,37]],[6,26,46]],[10,57,216,26,[[4,43],[1,44]],[6,28,50]]
  ];
  var FMT = [0x5412,0x5125,0x5E7C,0x5B4B,0x45F9,0x40CE,0x4F97,0x4AA0];
  var VINF = {7:0x07C94,8:0x085BC,9:0x09A99,10:0x0A4D3};

  function encode(txt) {
    var raw = new TextEncoder().encode(txt);
    var cfg = CFGS.find(function (c) { return raw.length + (c[0] <= 9 ? 2 : 3) <= c[2]; });
    if (!cfg) return "";
    var ver = cfg[0], sz = cfg[1], totCw = cfg[2], eccCw = cfg[3], bSpec = cfg[4], aligns = cfg[5];
    var ccB = ver <= 9 ? 8 : 16, bits = [0,1,0,0];
    for (var i = ccB - 1; i >= 0; i--) bits.push((raw.length >> i) & 1);
    for (var k = 0; k < raw.length; k++) for (var i = 7; i >= 0; i--) bits.push((raw[k] >> i) & 1);
    var term = Math.min(4, totCw * 8 - bits.length);
    for (var i = 0; i < term; i++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);
    var cw = [];
    for (var i = 0; i < bits.length; i += 8) {
      var v = 0; for (var j = 0; j < 8; j++) v = (v << 1) | bits[i + j]; cw.push(v);
    }
    for (var p = 0; cw.length < totCw; p++) cw.push(p & 1 ? 0x11 : 0xEC);
    var dBlks = [], eBlks = [], off = 0;
    for (var s = 0; s < bSpec.length; s++) {
      for (var c = 0; c < bSpec[s][0]; c++) {
        var blk = cw.slice(off, off + bSpec[s][1]); off += bSpec[s][1];
        dBlks.push(blk); eBlks.push(rs(blk, eccCw));
      }
    }
    var all = [], maxD = Math.max.apply(null, dBlks.map(function (b) { return b.length; }));
    for (var i = 0; i < maxD; i++) for (var b = 0; b < dBlks.length; b++) if (i < dBlks[b].length) all.push(dBlks[b][i]);
    for (var i = 0; i < eccCw; i++) for (var e = 0; e < eBlks.length; e++) all.push(eBlks[e][i]);

    var mat = Array.from({length: sz}, function () { return new Int8Array(sz).fill(-1); });
    var fn = Array.from({length: sz}, function () { return new Uint8Array(sz); });
    function setF(r, c, v) { mat[r][c] = v ? 1 : 0; fn[r][c] = 1; }
    [[0,0],[0,sz-7],[sz-7,0]].forEach(function (pt) {
      for (var dr = -1; dr <= 7; dr++) for (var dc = -1; dc <= 7; dc++) {
        var r = pt[0] + dr, c = pt[1] + dc;
        if (r >= 0 && r < sz && c >= 0 && c < sz) setF(r, c, dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6 && (dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4)));
      }
    });
    aligns.forEach(function (ar) { aligns.forEach(function (ac) {
      if (fn[ar][ac]) return;
      for (var dr = -2; dr <= 2; dr++) for (var dc = -2; dc <= 2; dc++) setF(ar + dr, ac + dc, Math.max(Math.abs(dr), Math.abs(dc)) !== 1);
    }); });
    for (var i = 8; i < sz - 8; i++) { if (!fn[6][i]) setF(6, i, i % 2 === 0); if (!fn[i][6]) setF(i, 6, i % 2 === 0); }
    setF(sz - 8, 8, 1);
    for (var i = 0; i < 9; i++) { if (!fn[8][i]) { fn[8][i] = 1; mat[8][i] = 0; } if (!fn[i][8]) { fn[i][8] = 1; mat[i][8] = 0; } }
    for (var i = 0; i < 8; i++) { fn[8][sz-1-i] = 1; mat[8][sz-1-i] = 0; if (i < 7) { fn[sz-1-i][8] = 1; mat[sz-1-i][8] = 0; } }
    if (ver >= 7) {
      var vi = VINF[ver];
      for (var i = 0; i < 18; i++) { var b = (vi >> i) & 1, r = Math.floor(i / 3), c = sz - 11 + (i % 3); setF(r, c, b); setF(c, r, b); }
    }
    var dB = [];
    for (var i = 0; i < all.length; i++) for (var b = 7; b >= 0; b--) dB.push((all[i] >> b) & 1);
    var idx = 0, up = true, col = sz - 1;
    while (col > 0) {
      if (col === 6) col--;
      for (var st = 0; st < sz; st++) {
        var r = up ? (sz - 1 - st) : st;
        for (var dc = 0; dc >= -1; dc--) { var c = col + dc; if (!fn[r][c]) mat[r][c] = idx < dB.length ? dB[idx++] : 0; }
      }
      up = !up; col -= 2;
    }
    var best = null, bestSc = 1e9;
    for (var m = 0; m < 8; m++) {
      var g = mat.map(function (row) { return Int8Array.from(row); });
      for (var r = 0; r < sz; r++) for (var c = 0; c < sz; c++) {
        if (fn[r][c]) continue;
        var inv = m===0?(r+c)%2===0:m===1?r%2===0:m===2?c%3===0:m===3?(r+c)%3===0:m===4?((r>>1)+Math.floor(c/3))%2===0:m===5?((r*c)%2+(r*c)%3)===0:m===6?(((r*c)%2+(r*c)%3)%2)===0:(((r+c)%2+(r*c)%3)%2)===0;
        if (inv) g[r][c] ^= 1;
      }
      var fmt = FMT[m], hc = [0,1,2,3,4,5,7,8], vc = [7,5,4,3,2,1,0];
      for (var i = 0; i < 8; i++) g[8][hc[i]] = (fmt >> (14 - i)) & 1;
      for (var i = 0; i < 7; i++) g[vc[i]][8] = (fmt >> (6 - i)) & 1;
      for (var i = 0; i < 7; i++) g[sz - 1 - i][8] = (fmt >> (14 - i)) & 1;
      for (var i = 0; i < 8; i++) g[8][sz - 8 + i] = (fmt >> (7 - i)) & 1;
      var sc = 0, dk = 0;
      for (var r = 0; r < sz; r++) {
        var run = 1;
        for (var c = 0; c < sz; c++) { dk += g[r][c]; if (c > 0) { if (g[r][c] === g[r][c-1]) { run++; if (run === 5) sc += 3; else if (run > 5) sc += 1; } else run = 1; } }
      }
      sc += Math.abs(Math.floor((dk * 100) / (sz * sz)) - 50) * 10;
      if (sc < bestSc) { bestSc = sc; best = g; }
    }
    var scale = 8, margin = 4, dim = (sz + margin * 2) * scale;
    var cv = document.createElement("canvas"); cv.width = dim; cv.height = dim;
    var ctx = cv.getContext("2d"); if (!ctx) return "";
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, dim, dim);
    ctx.fillStyle = "#000";
    for (var r = 0; r < sz; r++) for (var c = 0; c < sz; c++) if (best[r][c]) ctx.fillRect((c + margin) * scale, (r + margin) * scale, scale, scale);
    return cv.toDataURL("image/png");
  }
  return { encode: encode };
})();
      

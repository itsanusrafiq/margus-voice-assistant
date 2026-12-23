<script>
/* MARGUS MIND MAP (2026-12-10) - Neural web ka naya roop.
   Beech me character ka core; har hissa (kaam, skills, yaadein...) ek daire me barabar faasle par,
   us ke items sunflower-tarteeb me. Hover = naam, click = qareeb + baen panel me poori fehrist.
   Margus koi tool chalaye to core se us hisse tak roshni ki lehar. Sirf jab page dikhe tab chalta hai. */
(function () {
  var css = document.createElement('style');
  css.textContent = [
    '#vGraph>.float,#vGraph>div[style*="bottom:28px"]{display:none!important}',
    '#mmPanel{position:absolute;left:40px;top:16px;bottom:30px;width:268px;display:flex;flex-direction:column;padding:18px 18px 14px;border-radius:18px;background:rgba(14,13,20,.72);border:1px solid var(--edge);backdrop-filter:blur(14px);color:var(--tx);font:13.5px/1.5 var(--ft);z-index:2}',
    '#mmPanel h3{margin:0;font:600 19px/1.25 var(--f)}#mmPanel .sub{color:var(--mu);font-size:12.5px;margin:4px 0 12px}',
    '#mmRows{overflow:auto;flex:1;margin:0 -6px;padding:0 6px}',
    '.mmRow{display:grid;grid-template-columns:10px 1fr auto;gap:10px;align-items:start;width:100%;text-align:left;padding:9px 8px;border:0;border-radius:11px;background:none;color:var(--tx);cursor:pointer;font:inherit}',
    '.mmRow:hover,.mmRow.on{background:rgba(255,255,255,.06)}.mmRow i{width:10px;height:10px;border-radius:50%;margin-top:5px}',
    '.mmRow b{font-weight:600}.mmRow small{display:block;color:var(--mu);font-size:12px}.mmRow em{font-style:normal;font-variant-numeric:tabular-nums;color:var(--mu)}',
    '.mmItem{padding:6px 8px;border-radius:8px;font-size:13px;color:#D9D6E0;cursor:default;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.mmItem:hover{background:rgba(255,255,255,.05)}',
    '#mmBack{align-self:flex-start;margin-bottom:8px;padding:5px 10px;border-radius:9px;border:1px solid var(--edge2);background:none;color:var(--mu);cursor:pointer;font:12.5px var(--ft)}#mmBack:hover{color:var(--tx)}',
    '#mmHint{position:absolute;right:44px;bottom:26px;font-size:12px;color:var(--fa);z-index:2}',
    '@media (max-width:820px){#mmPanel{width:210px}}'
  ].join('');
  document.head.appendChild(css);

  function hexA(hex, a) { var n = parseInt(hex.slice(1), 16); return 'rgba(' + (n >> 16 & 255) + ',' + (n >> 8 & 255) + ',' + (n & 255) + ',' + a + ')'; }
  var esc = function (t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };

  window.createMindMap = function (canvas, opts) {
    opts = opts || {};
    var C = (opts.clusters || []).filter(function (c) { return c && (c.nodes.length || parseInt(c.count, 10)); });
    var ctx = canvas.getContext('2d'), W = 0, H = 0, DPR = 1, raf = 0, on = false, dead = false, t0 = performance.now();
    var RM = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    var mouse = { x: -1e4, y: -1e4 }, hover = null, focus = -1, cam = { s: 1, x: 0, y: 0 }, camT = { s: 1, x: 0, y: 0 };
    var pulses = [], lastAmb = 0;
    var view = canvas.parentElement;

    // ---- panel ----
    var panel = document.createElement('div'); panel.id = 'mmPanel';
    var hint = document.createElement('div'); hint.id = 'mmHint'; hint.textContent = 'Hover to see a name. Click a part to look closer.';
    view.appendChild(panel); view.appendChild(hint);
    var total = 0; C.forEach(function (c) { total += parseInt(c.count, 10) || c.nodes.length; });
    function panelHome() {
      panel.innerHTML = '<h3>Margus\'s mind</h3><div class="sub">' + total + ' things he can do and knows, at a glance.</div><div id="mmRows">' +
        C.map(function (c, i) { return '<button type="button" class="mmRow" data-i="' + i + '"><i style="background:' + c.color + '"></i><span><b>' + esc(c.name) + '</b><small>' + esc(c.desc || '') + '</small></span><em>' + esc(c.count || c.nodes.length) + '</em></button>'; }).join('') + '</div>';
      panel.querySelectorAll('.mmRow').forEach(function (b) { b.onclick = function () { setFocus(+b.dataset.i); }; b.onmouseenter = function () { hoverHub = +b.dataset.i; }; b.onmouseleave = function () { hoverHub = -1; }; });
    }
    function panelCluster(i) {
      var c = C[i];
      panel.innerHTML = '<button type="button" id="mmBack">&#8249; All parts</button><h3 style="color:' + c.color + '">' + esc(c.name) + '</h3><div class="sub">' + esc(c.desc || '') + (c.nodes.length < (parseInt(c.count, 10) || 0) ? ' Showing ' + c.nodes.length + ' of ' + c.count + '.' : '') + '</div><div id="mmRows">' +
        (c.nodes.length ? c.nodes.map(function (n) { return '<div class="mmItem" title="' + esc(n) + '">' + esc(n) + '</div>'; }).join('') : '<div class="mmItem">Nothing here yet.</div>') + '</div>';
      panel.querySelector('#mmBack').onclick = function () { setFocus(-1); };
    }
    var hoverHub = -1;

    // ---- layout ----
    var core = { x: 0, y: 0 }, hubs = [];
    function layout() {
      var r = canvas.getBoundingClientRect(); DPR = Math.min(2, window.devicePixelRatio || 1);
      W = Math.max(10, r.width); H = Math.max(10, r.height);
      canvas.width = W * DPR; canvas.height = H * DPR;
      var left = Math.min(330, W * 0.3);                    // panel ki jagah chhor kar beech
      core.x = left + (W - left) / 2; core.y = (H - 20) / 2;
      var half = Math.min((W - left) / 2, (H - 40) / 2);      // har daira + naam screen ke andar
      var ring = Math.max(46, half * 0.34), R = Math.max(60, half - ring - 30);
      hubs = C.map(function (c, i) {
        var a = -Math.PI / 2 + i * 2 * Math.PI / C.length;
        var hx = core.x + Math.cos(a) * R, hy = core.y + Math.sin(a) * R;
        var k = Math.min(c.nodes.length || 0, 60), pts = [];
        var sp = Math.max(4.5, Math.min(12, (ring - 26) / Math.sqrt(Math.max(1, k))));
        for (var j = 0; j < k; j++) { var rr = 26 + sp * Math.sqrt(j + 1), aa = j * 2.39996; pts.push({ r: rr, a: aa, label: c.nodes[j], size: 2.1 + ((j * 7) % 5) * 0.35 }); }
        return { x: hx, y: hy, a: a, c: c, pts: pts, spin: (i % 2 ? -1 : 1) * 0.035 };
      });
    }
    function nodePos(h, p, t) { var a = p.a + (RM ? 0 : t * h.spin); return { x: h.x + Math.cos(a) * p.r, y: h.y + Math.sin(a) * p.r }; }

    function setFocus(i) {
      focus = i;
      if (i < 0) { camT = { s: 1, x: 0, y: 0 }; panelHome(); }
      else { var h = hubs[i]; camT = { s: 1.7, x: h.x - core.x, y: h.y - core.y }; panelCluster(i); }
      if (opts.onPick && i >= 0) opts.onPick({ label: C[i].name, hub: true });
    }

    function toWorld(sx, sy) { return { x: (sx - core.x) / cam.s + core.x + cam.x, y: (sy - core.y) / cam.s + core.y + cam.y }; }

    // ---- draw ----
    function draw(now) {
      raf = 0; if (!on || dead) return;
      var t = (now - t0) / 1000;
      cam.s += (camT.s - cam.s) * 0.1; cam.x += (camT.x - cam.x) * 0.1; cam.y += (camT.y - cam.y) * 0.1;
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0); ctx.clearRect(0, 0, W, H);
      ctx.save(); ctx.translate(core.x, core.y); ctx.scale(cam.s, cam.s); ctx.translate(-core.x - cam.x, -core.y - cam.y);
      var ch = (getComputedStyle(document.documentElement).getPropertyValue('--ch') || '#F9A8D4').trim();
      if (ch[0] !== '#') ch = '#F9A8D4';
      // links core -> hub (halka mor)
      hubs.forEach(function (h, i) {
        var dim = focus >= 0 && focus !== i ? 0.25 : 1, mx = (core.x + h.x) / 2 + (h.y - core.y) * 0.12, my = (core.y + h.y) / 2 - (h.x - core.x) * 0.12;
        h.mx = mx; h.my = my;
        var g = ctx.createLinearGradient(core.x, core.y, h.x, h.y); g.addColorStop(0, hexA(ch, 0.35 * dim)); g.addColorStop(1, hexA(h.c.color, 0.45 * dim));
        ctx.strokeStyle = g; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(core.x, core.y); ctx.quadraticCurveTo(mx, my, h.x, h.y); ctx.stroke();
      });
      // pulses
      if (!RM && now - lastAmb > 2600 && hubs.length) { lastAmb = now; pulses.push({ i: Math.floor(Math.random() * hubs.length), t: 0, amb: true }); }
      pulses = pulses.filter(function (p) { return p.t <= 1; });
      pulses.forEach(function (p) {
        var h = hubs[p.i]; if (!h) { p.t = 2; return; } p.t += p.amb ? 0.012 : 0.022;
        var u = p.t, x = (1 - u) * (1 - u) * core.x + 2 * (1 - u) * u * h.mx + u * u * h.x, y = (1 - u) * (1 - u) * core.y + 2 * (1 - u) * u * h.my + u * u * h.y;
        var rad = p.amb ? 2.2 : 4, al = p.amb ? 0.55 : 1;
        var gl = ctx.createRadialGradient(x, y, 0, x, y, rad * 5); gl.addColorStop(0, hexA(h.c.color, al)); gl.addColorStop(1, hexA(h.c.color, 0));
        ctx.fillStyle = gl; ctx.beginPath(); ctx.arc(x, y, rad * 5, 0, 6.283); ctx.fill();
        if (!p.amb && p.t > 0.98) h.flash = now;
      });
      // hubs + nodes
      hover = null; var wm = toWorld(mouse.x, mouse.y), best = 14 / cam.s;
      hubs.forEach(function (h, i) {
        var dim = focus >= 0 && focus !== i ? 0.22 : 1, hot = hoverHub === i || focus === i, fl = h.flash ? Math.max(0, 1 - (now - h.flash) / 900) : 0;
        h.pts.forEach(function (p) {
          var q = nodePos(h, p, t), d = Math.hypot(q.x - wm.x, q.y - wm.y);
          if (d < best && dim === 1) { best = d; hover = { x: q.x, y: q.y, label: p.label, c: h.c }; }
          ctx.strokeStyle = hexA(h.c.color, 0.07 * dim); ctx.lineWidth = 0.8; ctx.beginPath(); ctx.moveTo(h.x, h.y); ctx.lineTo(q.x, q.y); ctx.stroke();
          var hl = p.hit && now - p.hit < 1500 ? 1 - (now - p.hit) / 1500 : 0;
          ctx.fillStyle = hexA(h.c.color, (0.55 + 0.35 * Math.sin(t * 1.4 + p.a * 3)) * dim + hl * 0.4);
          ctx.beginPath(); ctx.arc(q.x, q.y, p.size + hl * 3, 0, 6.283); ctx.fill();
        });
        var hr = 15 + (hot ? 3 : 0) + fl * 6, gg = ctx.createRadialGradient(h.x, h.y, 0, h.x, h.y, hr * 3.2);
        gg.addColorStop(0, hexA(h.c.color, (0.42 + fl * 0.4) * dim)); gg.addColorStop(1, hexA(h.c.color, 0));
        ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(h.x, h.y, hr * 3.2, 0, 6.283); ctx.fill();
        ctx.fillStyle = hexA(h.c.color, 0.95 * dim); ctx.beginPath(); ctx.arc(h.x, h.y, hr * 0.55, 0, 6.283); ctx.fill();
        if (Math.hypot(h.x - wm.x, h.y - wm.y) < 26 / cam.s) { hover = { hub: i }; }
        ctx.textAlign = 'center'; ctx.fillStyle = 'rgba(243,241,238,' + 0.92 * dim + ')'; ctx.font = '600 13px "Segoe UI Variable Display","Segoe UI",sans-serif';
        var rr = h.pts.length ? h.pts[h.pts.length - 1].r : 14, ly = Math.sin(h.a) < -0.5 ? h.y - rr - 20 : h.y + Math.min(rr + 18, 40);
        if (ly < 16) ly = h.y + 36;
        ctx.fillText(h.c.name, h.x, ly); ctx.fillStyle = 'rgba(154,151,160,' + dim + ')'; ctx.font = '12px "Segoe UI Variable Text","Segoe UI",sans-serif';
        ctx.fillText(String(h.c.count || h.c.nodes.length), h.x, ly + 16);
      });
      // core
      var br = 1 + (RM ? 0 : 0.06 * Math.sin(t * 1.6)), cg = ctx.createRadialGradient(core.x, core.y, 0, core.x, core.y, 70 * br);
      cg.addColorStop(0, hexA(ch, 0.55)); cg.addColorStop(0.35, hexA(ch, 0.18)); cg.addColorStop(1, hexA(ch, 0));
      ctx.fillStyle = cg; ctx.beginPath(); ctx.arc(core.x, core.y, 70 * br, 0, 6.283); ctx.fill();
      var cg2 = ctx.createRadialGradient(core.x - 6, core.y - 7, 2, core.x, core.y, 20); cg2.addColorStop(0, '#fff'); cg2.addColorStop(0.5, ch); cg2.addColorStop(1, hexA(ch, 0.6));
      ctx.fillStyle = cg2; ctx.beginPath(); ctx.arc(core.x, core.y, 18 * br, 0, 6.283); ctx.fill();
      ctx.fillStyle = 'rgba(243,241,238,.9)'; ctx.font = '600 13px "Segoe UI Variable Display","Segoe UI",sans-serif'; ctx.textAlign = 'center';
      ctx.fillText(opts.coreName || 'Margus', core.x, core.y + 42);
      ctx.restore();
      // tooltip (screen par)
      canvas.style.cursor = hover ? 'pointer' : 'default';
      if (hover && hover.label) {
        var sx = (hover.x - core.x - cam.x) * cam.s + core.x, sy = (hover.y - core.y - cam.y) * cam.s + core.y;
        ctx.setTransform(DPR, 0, 0, DPR, 0, 0); ctx.font = '13px "Segoe UI Variable Text","Segoe UI",sans-serif';
        var tw = ctx.measureText(hover.label).width, bw = tw + 22, bx = Math.min(W - bw - 8, sx + 12), by = sy - 36;
        ctx.fillStyle = 'rgba(24,23,32,.95)'; ctx.strokeStyle = hexA(hover.c.color, 0.6); ctx.lineWidth = 1;
        ctx.beginPath(); if (ctx.roundRect) ctx.roundRect(bx, by, bw, 28, 8); else ctx.rect(bx, by, bw, 28); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#F3F1EE'; ctx.textAlign = 'left'; ctx.fillText(hover.label, bx + 11, by + 18.5);
      }
      raf = requestAnimationFrame(draw);
    }

    function onMove(e) { var r = canvas.getBoundingClientRect(); mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top; }
    function onLeave() { mouse.x = mouse.y = -1e4; }
    function onClick(e) {
      onMove(e);                                  // click ka faisla isi lamhe ki jagah se
      var wm = toWorld(mouse.x, mouse.y), t = (performance.now() - t0) / 1000, hit = -1, best = 1e9;
      hubs.forEach(function (h, i) {
        var d = Math.hypot(h.x - wm.x, h.y - wm.y), rr = h.pts.length ? h.pts[h.pts.length - 1].r + 6 : 26;
        if (d < rr && d < best) { best = d; hit = i; }
      });
      if (hit >= 0) setFocus(focus === hit && best < 26 / cam.s ? -1 : hit);
      else if (focus >= 0) setFocus(-1);
    }
    function onKey(e) { if (e.key === 'Escape' && focus >= 0 && on) setFocus(-1); }
    canvas.addEventListener('mousemove', onMove); canvas.addEventListener('mouseleave', onLeave); canvas.addEventListener('click', onClick);
    document.addEventListener('keydown', onKey);
    var ro = window.ResizeObserver ? new ResizeObserver(function () { layout(); }) : null; if (ro) ro.observe(canvas); else window.addEventListener('resize', layout);
    layout(); panelHome();

    var api = {
      start: function () { if (dead) return; on = true; panel.style.display = hint.style.display = ''; layout(); if (!raf) raf = requestAnimationFrame(draw); },
      stop: function () { on = false; if (raf) cancelAnimationFrame(raf); raf = 0; },
      destroy: function () { dead = true; api.stop(); canvas.removeEventListener('mousemove', onMove); canvas.removeEventListener('mouseleave', onLeave); canvas.removeEventListener('click', onClick); document.removeEventListener('keydown', onKey); if (ro) ro.disconnect(); panel.remove(); hint.remove(); },
      pulse: function (toolName) {
        var tn = String(toolName || '').toLowerCase();
        for (var i = 0; i < hubs.length; i++) {
          var p = hubs[i].pts.filter(function (x) { return String(x.label).toLowerCase() === tn; })[0];
          if (p) { p.hit = performance.now() + 700; pulses.push({ i: i, t: 0 }); return; }
        }
        var ti = C.findIndex ? C.findIndex(function (c) { return c.key === 'tools'; }) : -1; if (ti >= 0) pulses.push({ i: ti, t: 0 });
      }
    };
    return api;
  };

  // tool chale to lehar (web abhi bana ho to)
  var prev = window.mgOnMsg;
  window.mgOnMsg = function (m) { if (m.type === 'tool_activity' && window.mgWeb && window.mgWeb.pulse) window.mgWeb.pulse(m.name); if (prev) prev(m); };
})();
</script>

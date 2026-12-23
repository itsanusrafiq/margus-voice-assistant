<script>
/* WINDOW CONTROLS 2026-12-09 (User: "apps ki tarah upar line, chhota-bara apne tareeqe se").
   Upar ki patti = ghaseeto (Windows ka apna move: screen ke kinare par snap), double-click = bara/chhota.
   Aam (windowed) halat me 8 kinare/kone = resize. Asal kaam ui_host.py (Win32) karta hai. */
(function () {
  function A() { try { return window.pywebview && window.pywebview.api; } catch (e) { return null; } }
  var st = document.createElement('style');
  st.textContent =
    '.rz{position:fixed;z-index:2147483000;display:none}body.windowed .rz{display:block}' +
    '.rz.n{top:0;left:10px;right:10px;height:5px;cursor:n-resize}.rz.s{bottom:0;left:10px;right:10px;height:6px;cursor:s-resize}' +
    '.rz.w{left:0;top:10px;bottom:10px;width:6px;cursor:w-resize}.rz.e{right:0;top:10px;bottom:10px;width:6px;cursor:e-resize}' +
    '.rz.nw{left:0;top:0;width:10px;height:10px;cursor:nw-resize}.rz.ne{right:0;top:0;width:10px;height:10px;cursor:ne-resize}' +
    '.rz.sw{left:0;bottom:0;width:10px;height:10px;cursor:sw-resize}.rz.se{right:0;bottom:0;width:14px;height:14px;cursor:se-resize}' +
    'body.windowed #app{border:1px solid rgba(255,255,255,.10);border-radius:10px;overflow:hidden}' +
    'header{cursor:default;user-select:none;grid-template-columns:auto minmax(0,1fr) auto}' +
    'header .brand,header .right{flex:none;min-width:0}header .right{flex-shrink:0}' +
    'nav.tabsTop{justify-self:center;min-width:0;max-width:100%;overflow-x:auto;scrollbar-width:none}' +
    'nav.tabsTop::-webkit-scrollbar{display:none}nav.tabsTop button{flex:none}' +
    '@media (max-width:1180px){#wx,.wxb span{display:none}.wxb{margin-right:2px}nav.tabsTop button{padding:7px 10px}}' +
    '@media (max-width:1040px){.persona{font-size:0;gap:0;padding:6px}.wxb{display:none}header{padding-left:16px;padding-right:10px;gap:8px}}' +
    '@media (max-width:900px){.word{display:none}nav.tabsTop button{padding:6px 8px;font-size:12px}}';
  document.head.appendChild(st);
  ['n', 's', 'w', 'e', 'nw', 'ne', 'sw', 'se'].forEach(function (k) {
    var d = document.createElement('div'); d.className = 'rz ' + k;
    d.addEventListener('mousedown', function (ev) {
      if (ev.button !== 0) return; ev.preventDefault();
      var a = A(); if (a && a.resize_start) a.resize_start(k);
    });
    document.body.appendChild(d);
  });
  var hdr = document.querySelector('header');
  function noDrag(t) { return t && t.closest && t.closest('button,input,select,textarea,a,nav,.nodrag,[contenteditable]'); }
  if (hdr) {
    // ghaseetna tab shuru jab mouse 4px hile - warna double-click kaam na karta
    var down = null;
    hdr.addEventListener('mousedown', function (ev) {
      if (ev.button !== 0 || noDrag(ev.target)) { down = null; return; }
      down = { x: ev.screenX, y: ev.screenY };
    });
    window.addEventListener('mousemove', function (ev) {
      if (!down) return;
      if (!(ev.buttons & 1)) { down = null; return; }
      if (Math.abs(ev.screenX - down.x) + Math.abs(ev.screenY - down.y) < 4) return;
      var k = window.devicePixelRatio || 1, sx = Math.round(down.x * k), sy = Math.round(down.y * k);
      down = null;
      var a = A(); if (a && a.drag_start) a.drag_start(sx, sy);
    });
    window.addEventListener('mouseup', function () { down = null; });
    hdr.addEventListener('dblclick', function (ev) {
      if (noDrag(ev.target)) return;
      var a = A(); if (a && a.winmax) a.winmax();
    });
  }
  function setMode(m) {
    document.body.classList.toggle('windowed', m === 'windowed');
    var b = document.getElementById('wMax');
    if (b) {
      var win = m === 'windowed';
      b.innerHTML = win ? '&#9633;' : '&#10064;';
      b.title = win ? 'Maximize' : 'Restore down';
      b.setAttribute('aria-label', b.title);
    }
  }
  window.mgWinMode = setMode;
  // 2026-12-09 CHAT SAATH SAATH: app har naye tukde par POORA jumla bhejta hai (type 'talk', who me/ai).
  // Wahi ek bubble barhta hai - aap bolte jao, Anadia bolti jaye, lafz saath saath aate jayen.
  // (talkUpd ab asal page code me badla jata hai - assemble.py; yahan sirf 'live' nuqte ka style)
  var st2 = document.createElement('style');
  st2.textContent = '.b.live::after{content:"";display:inline-block;width:6px;height:6px;margin-left:6px;border-radius:50%;' +
    'background:currentColor;opacity:.5;animation:mgDot 1s ease-in-out infinite}@keyframes mgDot{50%{opacity:.1}}' +
    '@media (prefers-reduced-motion:reduce){.b.live::after{animation:none}}';
  document.head.appendChild(st2);
  // Likhne ka dabba: IME (Urdu) likhte hue Enter se adhoora message na jaye; Up-arrow = pichhle bheje hue
  var inp = document.getElementById('inp');
  if (inp) {
    var hist = [], hi = 0;
    inp.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && (e.isComposing || e.keyCode === 229)) { e.stopImmediatePropagation(); return; }
      if (e.key === 'Enter' && inp.value.trim()) {
        if (hist[hist.length - 1] !== inp.value) hist.push(inp.value);
        if (hist.length > 30) hist.shift();
        hi = hist.length;
      } else if (e.key === 'ArrowUp' && hist.length && (!inp.value || inp.value === hist[hi])) {
        hi = Math.max(0, hi - 1); inp.value = hist[hi]; e.preventDefault();
      } else if (e.key === 'ArrowDown' && hist.length && inp.value === hist[hi]) {
        hi = Math.min(hist.length, hi + 1); inp.value = hist[hi] || ''; e.preventDefault();
      }
    }, true);
  }
  setInterval(function () {
    var a = A(); if (!a || !a.win_mode) return;
    try { a.win_mode().then(setMode).catch(function () {}); } catch (e) {}
  }, 1000);
})();
</script>

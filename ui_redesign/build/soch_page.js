<script>
/* MARGUS SOCH PAGE (2026-12-10) - "Today": Anadia ne din bhar kya dekha, kab chup rahi, kab khud boli.
   Upar nav me "Today" button. Sab kuch sirf is laptop par (14 din); din mitaya ja sakta hai, diary roki ja sakti hai. */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var S = function (o) { return window.mgSend && window.mgSend(o); };
  var esc = function (t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var css = document.createElement('style');
  css.textContent = [
    '#mgDay{position:fixed;inset:0;z-index:2147479000;display:none;align-items:center;justify-content:center;background:rgba(5,5,9,.62);backdrop-filter:blur(8px)}',
    '#mgDay.on{display:flex}',
    '#mgDayP{width:min(980px,94vw);height:min(680px,90vh);display:flex;flex-direction:column;border-radius:22px;overflow:hidden;background:rgba(17,16,24,.95);border:1px solid var(--edge2);box-shadow:0 40px 100px rgba(0,0,0,.6);color:var(--tx);font:14px/1.5 var(--ft)}',
    '#mgDayH{display:flex;align-items:center;gap:12px;padding:20px 26px 4px}',
    '#mgDayH h3{margin:0;font:600 22px/1.2 var(--f);flex:1}',
    '#mgDayH .nav{display:flex;gap:6px;align-items:center}',
    '#mgDayH button{height:34px;min-width:34px;padding:0 10px;border-radius:10px;border:1px solid var(--edge);background:none;color:var(--mu);cursor:pointer;font:13px var(--ft)}',
    '#mgDayH button:hover:not(:disabled){color:var(--tx);border-color:var(--edge2)}#mgDayH button:disabled{opacity:.35;cursor:default}',
    '#mgDaySum{padding:2px 26px 14px;color:var(--mu);max-width:78ch}',
    '#mgDaySum b{color:var(--tx);font-weight:600}',
    '#mgDayB{flex:1;display:grid;grid-template-columns:1.5fr 1fr;gap:22px;padding:0 26px 18px;min-height:0}',
    '#mgDayB h4{margin:0 0 8px;font:600 13.5px var(--ft);color:var(--mu)}',
    '.mgCol{overflow:auto;min-height:0;padding-right:6px}',
    '.mgSp{display:grid;grid-template-columns:124px 1fr;gap:12px;padding:8px 0;border-bottom:1px solid var(--edge)}',
    '.mgSp .tm{color:var(--mu);font-size:12.5px;font-variant-numeric:tabular-nums;padding-top:2px}',
    '.mgSp .ap{font-weight:600}.mgSp .ap small{font-weight:400;color:var(--mu);margin-left:6px}',
    '.mgSp .ti{color:var(--mu);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
    '.mgBar{height:6px;border-radius:4px;margin-top:5px;background:var(--ch);opacity:.85}',
    '.mgSp.k-video .mgBar{background:#93C5FD}.mgSp.k-call .mgBar{background:#FBBF24}',
    '.mgSp.k-away{opacity:.55}.mgSp.k-away .mgBar{background:none;border:1px dashed var(--edge2)}',
    '.mgEv{display:grid;grid-template-columns:72px 1fr;gap:10px;padding:8px 0;border-bottom:1px solid var(--edge);font-size:13px}',
    '.mgEv .tm{color:var(--mu);font-size:12px;font-variant-numeric:tabular-nums}',
    '.mgEv .w{font-weight:600}.mgEv.k-quiet .w{color:#93C5FD}.mgEv.k-spoke .w{color:var(--ch)}.mgEv.k-held .w{color:var(--amb)}',
    '.mgEmpty{color:var(--mu);padding:20px 0;max-width:46ch}',
    '#mgDayF{display:flex;align-items:center;gap:12px;padding:12px 26px;border-top:1px solid var(--edge);color:var(--fa);font-size:12.5px}',
    '#mgDayF span{flex:1}',
    '#mgDayF button{padding:7px 13px;border-radius:10px;border:1px solid var(--edge2);background:rgba(255,255,255,.05);color:var(--tx);cursor:pointer;font:500 12.5px var(--ft)}',
    '#mgDayF button.warn{color:var(--red);border-color:rgba(248,113,113,.4)}',
    '@media (max-width:760px){#mgDayB{grid-template-columns:1fr}}'
  ].join('');
  document.head.appendChild(css);

  var w = document.createElement('div'); w.id = 'mgDay'; w.setAttribute('role', 'dialog'); w.setAttribute('aria-modal', 'true'); w.setAttribute('aria-label', 'Today');
  w.innerHTML = '<div id="mgDayP"><div id="mgDayH"><h3 id="mgDayT">Today</h3><div class="nav"><button type="button" id="mgDPrev" aria-label="Previous day">&#8249;</button><button type="button" id="mgDNext" aria-label="Next day">&#8250;</button><button type="button" id="mgDX" aria-label="Close">&#10005;</button></div></div>' +
    '<div id="mgDaySum"></div><div id="mgDayB"><div class="mgCol"><h4>Where your time went</h4><div id="mgDSp"></div></div><div class="mgCol"><h4 id="mgDEvH">What I did</h4><div id="mgDEv"></div></div></div>' +
    '<div id="mgDayF"><span id="mgDFoot">Kept only on this laptop, for 14 days.</span><button type="button" id="mgDPause"></button><button type="button" class="warn" id="mgDClear">Clear this day</button></div></div>';
  document.body.appendChild(w);

  var D = null, ON = true;
  function hm(mins) { var h = Math.floor(mins / 60), m = mins % 60; return h ? h + 'h ' + (m ? m + 'm' : '') : m + 'm'; }
  function dayLabel(d) {
    var t = new Date(), y = new Date(Date.now() - 864e5), iso = function (x) { return x.getFullYear() + '-' + ('0' + (x.getMonth() + 1)).slice(-2) + '-' + ('0' + x.getDate()).slice(-2); };
    if (d === iso(t)) return 'Today'; if (d === iso(y)) return 'Yesterday';
    var p = d.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]).toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' });
  }
  var KIND = { quiet: 'Stayed quiet', spoke: 'Spoke up', held: 'Held back', note: 'Noted' };
  function render(m) {
    D = m; ON = m.on !== false;
    var nm = m.name || 'Anadia';
    $('mgDayT').textContent = dayLabel(m.day);
    $('mgDEvH').textContent = 'What ' + nm + ' did';
    var i = (m.days || []).indexOf(m.day);
    $('mgDPrev').disabled = i < 0 || i >= m.days.length - 1; $('mgDNext').disabled = i <= 0;
    var bits = [];
    if (m.top && m.top.length) bits.push('Most of the day went to <b>' + esc(m.top[0].app) + '</b> (' + hm(m.top[0].mins) + ')' + (m.top[1] ? ', then ' + esc(m.top[1].app) + ' (' + hm(m.top[1].mins) + ')' : '') + '.');
    bits.push(esc(nm) + ' spoke up on her own <b>' + m.spoke + (m.limit ? ' of ' + m.limit : '') + '</b> times' + (m.quiet ? ' and stayed quiet <b>' + m.quiet + '</b> times because the talk was not for her' : '') + '.');
    if (m.held) bits.push(m.held + ' alerts were kept silent in chat (quiet hours or the daily limit).');
    if (!ON) bits.push('The diary is paused, so nothing new is being added.');
    $('mgDaySum').innerHTML = bits.join(' ');
    var max = Math.max.apply(null, (m.spans || []).map(function (s) { return s.mins; }).concat([30]));
    $('mgDSp').innerHTML = (m.spans || []).length ? m.spans.slice().reverse().map(function (s) {
      var tag = s.kind === 'video' ? 'video' : s.kind === 'call' ? 'on a call' : s.kind === 'away' ? 'away from the laptop' : '';
      return '<div class="mgSp k-' + s.kind + '"><div class="tm">' + esc(s.from) + ' to ' + esc(s.to) + '</div><div><div class="ap">' + esc(s.kind === 'away' ? 'Away' : s.app) + '<small>' + hm(s.mins) + (tag && s.kind !== 'away' ? ', ' + tag : '') + '</small></div>' +
        (s.titles && s.titles.length ? '<div class="ti" title="' + esc(s.titles.join(' / ')) + '">' + esc(s.titles.join(' / ')) + '</div>' : '') +
        '<div class="mgBar" style="width:' + Math.max(4, Math.round(100 * s.mins / max)) + '%"></div></div></div>';
    }).join('') : '<div class="mgEmpty">' + (ON ? 'Nothing yet. ' + esc(nm) + ' notes what is in front of you every 20 seconds, so this fills up as you work.' : 'The diary is paused.') + '</div>';
    $('mgDEv').innerHTML = (m.events || []).length ? m.events.slice().reverse().map(function (e) {
      return '<div class="mgEv k-' + e.kind + '"><div class="tm">' + esc(e.at) + '</div><div><span class="w">' + (KIND[e.kind] || 'Noted') + '</span><div>' + esc(e.text) + '</div></div></div>';
    }).join('') : '<div class="mgEmpty">No moments yet. When ' + esc(nm) + ' stays quiet during a call or speaks up about something, it shows here.</div>';
    $('mgDPause').textContent = ON ? 'Pause diary' : 'Resume diary';
  }
  function load(d) { S({ type: 'soch_get', day: d || '' }); }
  function open() { w.classList.add('on'); load(''); $('mgDX').focus(); }
  function close() { w.classList.remove('on'); }
  window.mgToday = open;
  $('mgDX').onclick = close;
  w.addEventListener('mousedown', function (e) { if (e.target === w) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && w.classList.contains('on')) { e.stopPropagation(); close(); } }, true);
  $('mgDPrev').onclick = function () { var i = D.days.indexOf(D.day); if (i >= 0 && i < D.days.length - 1) load(D.days[i + 1]); };
  $('mgDNext').onclick = function () { var i = D.days.indexOf(D.day); if (i > 0) load(D.days[i - 1]); };
  $('mgDClear').onclick = function () { if (!D) return; if (confirm('Clear the diary for ' + dayLabel(D.day) + '?\n\nThis removes that day from this laptop and cannot be undone.')) S({ type: 'soch_clear', day: D.day }); };
  $('mgDPause').onclick = function () { S({ type: 'prefs_set', changes: { soch: !ON } }); setTimeout(function () { load(D && D.day); }, 400); };

  // nav me "Today"
  var addNav = setInterval(function () {
    var nav = document.querySelector('nav.tabsTop'); if (!nav || $('mgTodayBtn')) return;
    var b = document.createElement('button'); b.type = 'button'; b.id = 'mgTodayBtn'; b.textContent = 'Today'; b.title = 'What Anadia noticed today';
    b.addEventListener('click', function (e) { e.stopPropagation(); open(); });
    nav.appendChild(b); clearInterval(addNav);
  }, 800);

  var prevMsg = window.mgOnMsg;
  window.mgOnMsg = function (m) { if (m.type === 'soch') render(m); if (prevMsg) prevMsg(m); };
})();
</script>

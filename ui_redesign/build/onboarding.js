<script>
/* MARGUS PEHLI MULAQAT + TOUR (2026-12-10).
   Pehli dafa: Anadia khud milti hai - waada, naam/pukaar, shehar (mausam sahi ho), kaam, mic+speaker test.
   Phir spotlight tour: har hissa roshan, Anadia ke alfaz me. Settings se dobara chal sakta hai (window.mgTour). */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var S = function (o) { return window.mgSend && window.mgSend(o); };
  var css = document.createElement('style');
  css.textContent =
    '#mgOb{position:fixed;inset:0;z-index:2147482000;display:none;align-items:center;justify-content:center;background:rgba(4,6,14,.72);backdrop-filter:blur(10px)}' +
    '#mgOb.on{display:flex}#mgObC{width:min(560px,92vw);border-radius:22px;padding:30px 32px 24px;background:linear-gradient(160deg,rgba(40,34,80,.92),rgba(14,16,34,.95));' +
    'border:1px solid rgba(255,255,255,.12);box-shadow:0 30px 80px rgba(0,0,0,.55);color:#EEF0FF;font:15px/1.55 var(--f,system-ui)}' +
    '#mgObC h2{font:500 24px/1.25 var(--f,system-ui);margin:0 0 6px}#mgObC p{margin:0 0 16px;color:#B9BEDC}' +
    '#mgObC input{width:100%;box-sizing:border-box;padding:12px 14px;border-radius:12px;border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.06);color:#fff;font:inherit;outline:none}' +
    '#mgObC input:focus{border-color:#A99BFF;box-shadow:0 0 0 3px rgba(169,155,255,.25)}' +
    '.mgChips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 4px}.mgChips button{padding:7px 14px;border-radius:999px;border:1px solid rgba(255,255,255,.16);color:#DADDF5;background:transparent;cursor:pointer}' +
    '.mgChips button.on{background:#A99BFF;color:#160F33;border-color:#A99BFF}' +
    '.mgRow{display:flex;justify-content:space-between;align-items:center;margin-top:22px;gap:10px}.mgDots{display:flex;gap:6px}.mgDots i{width:7px;height:7px;border-radius:50%;background:rgba(255,255,255,.2)}.mgDots i.on{background:#A99BFF}' +
    '.mgBtn{padding:10px 20px;border-radius:12px;border:0;background:#A99BFF;color:#160F33;font-weight:600;cursor:pointer}.mgGhost{background:transparent;color:#B9BEDC;border:1px solid rgba(255,255,255,.14)}' +
    '.mgMeter{height:10px;border-radius:6px;background:rgba(255,255,255,.08);overflow:hidden;margin:8px 0 14px}.mgMeter b{display:block;height:100%;width:0;background:linear-gradient(90deg,#7FE3FF,#A99BFF);transition:width .08s}' +
    '#mgSpot{position:fixed;z-index:2147482500;border-radius:14px;box-shadow:0 0 0 9999px rgba(4,6,14,.72);pointer-events:none;transition:all .35s ease;border:2px solid #A99BFF}' +
    '#mgTip{position:fixed;z-index:2147482600;max-width:320px;padding:14px 16px;border-radius:14px;background:#1B1840;border:1px solid rgba(169,155,255,.5);color:#EEF0FF;font:14px/1.5 var(--f,system-ui);box-shadow:0 18px 40px rgba(0,0,0,.5)}' +
    '#mgTip b{display:block;color:#CFC7FF;margin-bottom:4px}#mgTip .mgRow{margin-top:12px}' +
    '@media (prefers-reduced-motion:reduce){#mgSpot{transition:none}}';
  document.head.appendChild(css);
  var box = document.createElement('div'); box.id = 'mgOb'; box.innerHTML = '<div id="mgObC" role="dialog" aria-modal="true"></div>'; document.body.appendChild(box);
  var C = $('mgObC'), prof = {}, step = 0, micStream = null, micRaf = 0;
  var STEPS = [
    function () {
      return '<img src="/brand/margus-logo-512.png" alt="Margus" width="132" height="132" style="display:block;margin:-10px auto 4px">' +
        '<h2>Hi! I am Anadia.</h2><p>I talk with you and help you, and Margus does the work on your laptop. Let us set things up in two minutes.</p>' +
        '<p style="color:#E7E2FF">One promise: I will never pretend. If I am not sure, I will say so, and if something did not work, I will tell you plainly.</p>';
    },
    function () {
      return '<h2>What should I call you?</h2><p>Type a name, or pick one below.</p><input id="mgName" placeholder="e.g. Ali" value="' + (prof.call_me || '') + '">' +
        '<div class="mgChips">' + ['Sir', 'Boss', 'Friend', 'Madam'].map(function (x) { return '<button type="button" data-v="' + x + '">' + x + '</button>'; }).join('') + '</div>';
    },
    function () {
      return '<h2>Which city do you live in?</h2><p>So the weather, time and nearby places are always for the right city.</p><input id="mgCity" placeholder="e.g. Lahore" value="' + (prof.city || '') + '">';
    },
    function () {
      return '<h2>What do you do?</h2><p>This helps me understand what matters to you. (You can skip it.)</p><input id="mgWork" placeholder="e.g. student, shop owner, video editing" value="' + (prof.work || '') + '">';
    },
    function () {
      return '<h2>Connect my voice</h2><p>I talk using Google Gemini. Create a free key on Google AI Studio, copy it, and paste it here. It stays only on this PC, locked with Windows encryption.</p>' +
        '<button type="button" class="mgBtn mgGhost" id="mgKeyPage">Open the key page</button>' +
        '<input id="mgKey" type="password" autocomplete="off" placeholder="Paste your Gemini API key" style="margin-top:12px">' +
        '<p style="font-size:13px;margin-top:10px">Already added one? Leave this empty. You can change it later in Settings.</p><span id="mgKeyMsg" style="color:#B9BEDC"></span>';
    },
    function () {
      return '<h2>Sound check</h2><p>Say something: the bar below should move. Then press "Speaker test".</p><div class="mgMeter"><b id="mgLvl"></b></div>' +
        '<button type="button" class="mgBtn mgGhost" id="mgSpk">Speaker test</button> <span id="mgMicMsg" style="color:#B9BEDC;margin-left:8px"></span>';
    },
    function () {
      return '<h2>All set!</h2><p>I will call you "' + (prof.call_me || 'friend') + '"' + (prof.city ? ' and tell you the weather in ' + prof.city : '') + '.' + (keyOk ? ' My voice is connected, so I will start listening when you close this.' : '') + ' Want a quick tour? It takes one minute.</p>';
    }];
  function dots() { var h = ''; for (var i = 0; i < STEPS.length; i++) h += '<i class="' + (i === step ? 'on' : '') + '"></i>'; return h; }
  function render() {
    stopMic();
    var last = step === STEPS.length - 1;
    C.innerHTML = STEPS[step]() + '<div class="mgRow"><div class="mgDots">' + dots() + '</div><div>' +
      (step > 0 && !last ? '<button type="button" class="mgBtn mgGhost" id="mgBack">Back</button> ' : '') +
      (last ? '<button type="button" class="mgBtn mgGhost" id="mgSkip">Later</button> <button type="button" class="mgBtn" id="mgTourGo">Take the tour</button>'
            : '<button type="button" class="mgBtn" id="mgNext">' + (step === 0 ? 'Get started' : 'Next') + '</button>') + '</div></div>';
    var f = C.querySelector('input'); if (f) setTimeout(function () { f.focus(); }, 50);
    C.querySelectorAll('.mgChips button').forEach(function (b) { b.onclick = function () { $('mgName').value = b.dataset.v; C.querySelectorAll('.mgChips button').forEach(function (x) { x.classList.toggle('on', x === b); }); }; });
    if ($('mgBack')) $('mgBack').onclick = function () { collect(); step--; render(); };
    if ($('mgNext')) $('mgNext').onclick = next;
    if ($('mgSkip')) $('mgSkip').onclick = function () { close(); };
    if ($('mgTourGo')) $('mgTourGo').onclick = function () { close(); setTimeout(tour, 300); };
    if (step === 5) startMic();
    if ($('mgKeyPage')) $('mgKeyPage').onclick = function () { S({ type: 'open_link', url: 'https://aistudio.google.com/apikey' }); };
    if ($('mgSpk')) $('mgSpk').onclick = chime;
    C.onkeydown = function (e) { if (e.key === 'Enter' && $('mgNext')) { e.preventDefault(); next(); } };
  }
  function collect() {
    if ($('mgName') && $('mgName').value.trim()) prof.call_me = $('mgName').value.trim();
    if ($('mgCity') && $('mgCity').value.trim()) prof.city = $('mgCity').value.trim();
    if ($('mgWork') && $('mgWork').value.trim()) prof.work = $('mgWork').value.trim();
  }
  var keyOk = false;
  function checkKey(k) {
    var me = $('mgKeyMsg'), btn = $('mgNext'), done = false;
    me.style.color = '#B9BEDC'; me.textContent = 'Checking your key with Google...'; if (btn) btn.disabled = true;
    var timer = setTimeout(function () { if (done) return; done = true; window.__mgKeyCb = null; if (btn) btn.disabled = false;
      me.textContent = 'The check is taking long. You can go on and test the key later in Settings > Brain & keys.'; }, 20000);
    window.__mgKeyCb = function (m) {
      if (!m.tested || done) return; done = true; clearTimeout(timer); window.__mgKeyCb = null; if (btn) btn.disabled = false;
      if (m.ok) { keyOk = true; $('mgKey').value = ''; step++; render(); }
      else { me.style.color = '#FF9C9C'; me.textContent = m.msg || 'Google did not accept this key.'; }
    };
    S({ type: 'key_set', key: k });
  }
  function next() {
    collect();
    // 2026-12-23: key ka qadam - pehle Google se jaancho, phir aage (ghalat key par wajah batao)
    if (step === 4 && $('mgKey') && $('mgKey').value.trim().length > 10) { checkKey($('mgKey').value.trim()); return; }
    if (step === 3 || step === STEPS.length - 2) S({ type: 'profile_save', profile: prof });
    step = Math.min(step + 1, STEPS.length - 1); render();
  }
  function open() { step = 0; box.classList.add('on'); render(); }
  function close() {
    stopMic(); box.classList.remove('on'); S({ type: 'profile_save', profile: prof });
    if (keyOk) S({ type: 'live_start' });          // 2026-12-23: key sahi thi - Anadia foran sunna shuru kare
  }
  function startMic() {
    if (!navigator.mediaDevices) { $('mgMicMsg').textContent = 'No microphone found.'; return; }
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (st) {
      micStream = st; var ac = new (window.AudioContext || window.webkitAudioContext)(), an = ac.createAnalyser(); an.fftSize = 512;
      ac.createMediaStreamSource(st).connect(an); var d = new Uint8Array(an.fftSize);
      (function tick() { an.getByteTimeDomainData(d); var m = 0; for (var i = 0; i < d.length; i++) m = Math.max(m, Math.abs(d[i] - 128));
        if ($('mgLvl')) $('mgLvl').style.width = Math.min(100, m * 1.6) + '%'; if (m > 18 && $('mgMicMsg')) $('mgMicMsg').textContent = 'The microphone hears you clearly.';
        micRaf = requestAnimationFrame(tick); })();
      micStream._ac = ac;
    }).catch(function () { if ($('mgMicMsg')) $('mgMicMsg').textContent = 'Microphone access is blocked. Open Windows Settings > Privacy > Microphone and allow it.'; });
  }
  function stopMic() { cancelAnimationFrame(micRaf); if (micStream) { micStream.getTracks().forEach(function (t) { t.stop(); }); try { micStream._ac.close(); } catch (e) {} micStream = null; } }
  function chime() {
    try { var ac = new (window.AudioContext || window.webkitAudioContext)(); [523, 659, 784].forEach(function (f, i) {
      var o = ac.createOscillator(), g = ac.createGain(); o.frequency.value = f; o.connect(g); g.connect(ac.destination);
      var t = ac.currentTime + i * .16; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(.18, t + .02); g.gain.exponentialRampToValueAtTime(.001, t + .35); o.start(t); o.stop(t + .4); });
      if ($('mgMicMsg')) $('mgMicMsg').textContent = 'Did you hear three short chimes? Then your speaker works.'; } catch (e) {}
  }
  /* ---------- tour ---------- */
  var TOUR = [
    ['#heroCv', 'This is me, Anadia', 'I live here. My face shows how I feel.'],
    ['#chat', 'Our conversation', 'What you say and what I say is written here as we talk.'],
    ['#inp', 'Type too', 'If speaking is hard, type here. Up arrow brings back your last message.'],
    ['#bMute', 'Microphone', 'When the mic is on I listen, but I only answer when you talk to me. Say "Anadia".'],
    ['#bDesk', 'Margus, the worker', 'For work on the laptop (files, WhatsApp, apps), Margus does it for you. Give him tasks from here.'],
    ['nav.tabsTop', 'Sections', 'Every part of the app is here.'],
    ['#bNotch', 'Small notch', 'Shrink the window into a small notch at the top; I am still there.'],
    ['#bSet', 'Settings', 'Voice, brain, language and this tour again are all here.']];
  var ti = 0, spot, tip;
  function tour() {
    ti = 0; if (!spot) { spot = document.createElement('div'); spot.id = 'mgSpot'; tip = document.createElement('div'); tip.id = 'mgTip'; document.body.appendChild(spot); document.body.appendChild(tip); }
    spot.style.display = tip.style.display = 'block'; show();
  }
  function show() {
    while (ti < TOUR.length && !document.querySelector(TOUR[ti][0])) ti++;
    if (ti >= TOUR.length) { endTour(); return; }
    var el = document.querySelector(TOUR[ti][0]), r = el.getBoundingClientRect(), pad = 8;
    spot.style.left = (r.left - pad) + 'px'; spot.style.top = (r.top - pad) + 'px'; spot.style.width = (r.width + pad * 2) + 'px'; spot.style.height = (r.height + pad * 2) + 'px';
    tip.innerHTML = '<b>' + TOUR[ti][1] + '</b>' + TOUR[ti][2] + '<div class="mgRow"><span style="color:#8E93B8">' + (ti + 1) + ' / ' + TOUR.length + '</span><div>' +
      '<button type="button" class="mgBtn mgGhost" id="mgTX">Close</button> <button type="button" class="mgBtn" id="mgTN">' + (ti === TOUR.length - 1 ? 'Done' : 'Next') + '</button></div></div>';
    var below = r.bottom + 16 + 150 < innerHeight;
    tip.style.left = Math.max(12, Math.min(innerWidth - 340, r.left)) + 'px';
    tip.style.top = (below ? r.bottom + 16 : Math.max(12, r.top - 16 - tip.offsetHeight)) + 'px';
    $('mgTN').onclick = function () { ti++; show(); }; $('mgTX').onclick = endTour; $('mgTN').focus();
  }
  function endTour() { if (spot) { spot.style.display = tip.style.display = 'none'; } S({ type: 'tour_done' }); }
  addEventListener('keydown', function (e) { if (spot && spot.style.display === 'block') { if (e.key === 'Escape') endTour(); else if (e.key === 'ArrowRight' || e.key === 'Enter') { e.preventDefault(); ti++; show(); } } });
  window.mgTour = tour;
  window.mgOnboard = function () { open(); };
  window.mgProfileNow = function () { return prof || {}; };
  /* ---------- MARGUS SHURUAT: Start button + startup ki pasand ---------- */
  var cssS = document.createElement('style');
  cssS.textContent =
    '#mgStart{position:fixed;left:50%;top:46%;transform:translate(-50%,-50%);z-index:900;display:none;flex-direction:column;align-items:center;gap:10px;text-align:center}' +
    '#mgStart.on{display:flex}#mgStart button{display:flex;align-items:center;gap:10px;padding:16px 34px;border-radius:999px;border:0;cursor:pointer;' +
    'font:600 18px/1 var(--f,system-ui);color:#160F33;background:linear-gradient(135deg,#C9BEFF,#8E7BFF);box-shadow:0 0 0 0 rgba(169,155,255,.55);animation:mgPulse 2.2s ease-out infinite}' +
    '#mgStart button:hover{filter:brightness(1.07)}#mgStart button:focus-visible{outline:3px solid #fff;outline-offset:3px}#mgStart span{color:var(--mu,#9aa);font-size:13px}' +
    '@keyframes mgPulse{0%{box-shadow:0 0 0 0 rgba(169,155,255,.55)}70%{box-shadow:0 0 0 18px rgba(169,155,255,0)}100%{box-shadow:0 0 0 0 rgba(169,155,255,0)}}' +
    'body.mini #mgStart{display:none!important}@media (prefers-reduced-motion:reduce){#mgStart button{animation:none}}' +
    '.mgOpt{display:flex;gap:10px;align-items:flex-start;padding:10px 12px;border-radius:12px;border:1px solid var(--edge,rgba(255,255,255,.1));margin:6px 0;cursor:pointer}' +
    '.mgOpt input{margin-top:3px;accent-color:#A99BFF}.mgOpt b{display:block;font-weight:600}.mgOpt small{color:var(--mu,#9aa)}';
  document.head.appendChild(cssS);
  var sb = document.createElement('div'); sb.id = 'mgStart';
  sb.innerHTML = '<button type="button" id="mgStartBtn" aria-label="Start Anadia"><svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>Start</button>' +
    '<span>Anadia is resting. Press Start and she will listen and talk.</span>';
  document.body.appendChild(sb);
  $('mgStartBtn').onclick = function () { S({ type: 'live_start' }); sb.classList.remove('on'); };
  var LIVE_ON = true, SU = { voice: 'auto', with_windows: false };
  window.mgLiveState = function (m) {
    LIVE_ON = !!m.active; sb.classList.toggle('on', !LIVE_ON);
    if ($('mgLiveBtn')) $('mgLiveBtn').textContent = LIVE_ON ? 'Turn off now' : 'Turn on now';
  };
  window.mgStartup = function (m) {
    if (m.error) { if ($('mgSuMsg')) $('mgSuMsg').textContent = 'Could not change it: ' + m.error; return; }
    SU = { voice: m.voice, with_windows: !!m.with_windows };
    if ($('mgVoiceBtn')) $('mgVoiceBtn').checked = SU.voice === 'button';
    if ($('mgVoiceAuto')) $('mgVoiceAuto').checked = SU.voice === 'auto';
    if ($('mgWin')) $('mgWin').checked = SU.with_windows;
  };
  /* ---------- MARGUS NOTCH: khamoshi me sitaron me ghulna ----------
     Notch (body.mini) par 6 s tak na mouse aaye aur Anadia chup ho: naam/likhayi halki ho kar Anadia ke rang ke
     chamakte zarre notch me tairne lagte hain. Mouse aaye, ya sunna/bolna shuru ho: foran saaf. Sirf notch me
     chalta hai (~20 fps), baqi waqt bilkul band - laptop par bojh nahi. */
  (function () {
    var n = $('notch'); if (!n) return;
    var cv = document.createElement('canvas'); cv.id = 'mgDust';
    cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none;opacity:0;transition:opacity .9s ease;border-radius:inherit';
    n.style.position = n.style.position || 'fixed'; n.appendChild(cv);
    var st2 = document.createElement('style');
    st2.textContent = 'body.mini #notch>*:not(#mgDust){transition:opacity .9s ease}body.mini.mgDusty #notch>*:not(#mgDust){opacity:.18}body.mini.mgDusty #mgDust{opacity:1}' +
      '@media (prefers-reduced-motion:reduce){#mgDust{display:none}}';
    document.head.appendChild(st2);
    var ctx = cv.getContext('2d'), P = [], last = Date.now(), raf = 0, on = false;
    function col() { var v = getComputedStyle(document.documentElement).getPropertyValue('--a2').trim() || '180,140,255'; return v; }
    function seed() { P = []; for (var i = 0; i < 46; i++) P.push({ x: Math.random(), y: Math.random(), vx: (Math.random() - .5) * .0016, vy: (Math.random() - .5) * .006, r: .6 + Math.random() * 1.6, a: Math.random() * 6.28 }); }
    function draw() {
      raf = 0; if (!on) return;
      var w = cv.width = n.clientWidth * (devicePixelRatio || 1), h = cv.height = n.clientHeight * (devicePixelRatio || 1), c = col(), t = Date.now() / 1000;
      ctx.clearRect(0, 0, w, h);
      for (var i = 0; i < P.length; i++) { var p = P[i]; p.x += p.vx; p.y += p.vy; if (p.x < 0 || p.x > 1) p.vx *= -1; if (p.y < 0 || p.y > 1) p.vy *= -1;
        var tw = .35 + .65 * Math.abs(Math.sin(t * 1.3 + p.a)); ctx.fillStyle = 'rgba(' + c + ',' + (tw * .9) + ')';
        ctx.beginPath(); ctx.arc(p.x * w, p.y * h, p.r * (devicePixelRatio || 1), 0, 6.283); ctx.fill(); }
      setTimeout(function () { if (on && !raf) raf = requestAnimationFrame(draw); }, 50);
    }
    function wake() { last = Date.now(); if (on) { on = false; document.body.classList.remove('mgDusty'); } }
    n.addEventListener('mousemove', wake); n.addEventListener('mouseenter', wake);
    setInterval(function () {
      var mini = document.body.classList.contains('mini'), s = document.body.dataset.s || 'idle';
      if (!mini || (s !== 'idle' && s !== 'offline') || (window.MG_PREFS && window.MG_PREFS.notch_fade === false)) { wake(); return; }
      if (!on && Date.now() - last > 6000) { on = true; seed(); document.body.classList.add('mgDusty'); if (!raf) raf = requestAnimationFrame(draw); }
    }, 700);
  })();
  var seen = false;
  window.mgProfile = function (m) {
    prof = m.profile || {}; window.MG_VERSION = m.version;
    if (seen) return; seen = true;
    if (!m.onboarded) setTimeout(open, 900);
    else if (!m.tour_done) setTimeout(tour, 1500);
  };
})();
</script>

<script>
/* 2026-12-14 CHHOTI NOTCH (User: "sirf naam, mic, aur Ready ya Screen live - faltu kuch nahi").
   Awaaz ki patti, LIVE tag, lambi halat, hover wali line aur hover par bara hona - sab band.
   Stop button sirf jab Margus computer chala raha ho (hifazat). */
(function () {
  var css = document.createElement('style');
  css.textContent =
    'body.mini #notch{gap:7px;padding:0 6px 0 12px;border-radius:0 0 16px 16px}' +
    'body.mini #notch #eq2,body.mini #notch #nLive,body.mini #notch #nState,body.mini #notch .nl,body.mini #notch .sp{display:none!important}' +
    'body.mini #notch .nm{font:600 12.5px var(--f)}' +
    '#nMini{flex:1;min-width:0;font-size:11.5px;color:var(--mu);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
    '#nMini.live{color:#F87171}#nMini.work{color:#FFD9A8}' +
    'body.mini #nMic{width:26px;height:26px;border-radius:13px}body.mini #nMic svg{width:14px;height:14px}' +
    'body.mini #nStop{padding:1px 6px;font-size:10.5px;flex:0 0 auto}' +
    'body.mini.big #notch{align-items:center;padding-top:0}';
  document.head.appendChild(css);
  var n = document.getElementById('notch'), nm = document.getElementById('nName');
  if (!n || !nm) return;
  var m = document.createElement('span'); m.id = 'nMini'; m.textContent = 'Ready';
  nm.insertAdjacentElement('afterend', m);
  var WORD = { idle: 'Ready', listen: 'Listening', think: 'Thinking', speak: 'Speaking', offline: 'Offline', happy: 'Ready' };
  function tick() {
    if (!document.body.classList.contains('mini')) return;
    var lt = document.getElementById('liveTag'), live = lt && lt.style.display !== 'none' ? (lt.textContent || '') : '';
    var t, k = '';
    if (/screen/i.test(live)) { t = 'Screen live'; k = 'live'; }
    else if (/camera/i.test(live)) { t = 'Camera live'; k = 'live'; }
    else if (document.body.classList.contains('ctl')) { t = 'Working'; k = 'work'; }
    else t = WORD[document.body.dataset.s || 'idle'] || 'Ready';
    if (document.getElementById('nMicX') && document.getElementById('nMicX').style.display !== 'none' && k === '') t = 'Mic off';
    if (m.textContent !== t) m.textContent = t;
    m.className = k;
  }
  setInterval(tick, 400);
})();
</script>

<script>
/* Public build (2026-12-23): hide sections whose helper programs are not installed, and say clearly when the voice key is missing. */
addEventListener('DOMContentLoaded', function () {
  /* 2026-12-23 halka: backend ko batao window nazar aa rahi hai ya nahi (chhupi/notch me hisaab band) */
  var lastVis = null;
  function sendVis() { var v = !document.hidden && !document.body.classList.contains('mini'); if (v !== lastVis && window.mgSend && window.mgSend({ type: 'vis', on: v })) lastVis = v; }
  document.addEventListener('visibilitychange', sendVis);
  new MutationObserver(sendVis).observe(document.body, { attributes: true, attributeFilter: ['class'] });
  setInterval(function () { if (lastVis === null) sendVis(); }, 3000);
  var prev = window.mgOnMsg;
  window.mgOnMsg = function (m) {
    try {
      if (m && m.type === 'features') {
        var h = document.querySelector('header [data-view="vHerm"]'); if (h) h.style.display = m.hermes ? '' : 'none';
        var b = document.querySelector('header [data-view="vBrow"]'); if (b) b.style.display = m.browser ? '' : 'none';
      } else if (m && m.type === 'key_result' && window.__mgKeyCb) {
        window.__mgKeyCb(m);
      } else if (m && m.type === 'need_key') {
        var ob = document.getElementById('mgOb');
        if (window.mgSettings && !(ob && ob.classList.contains('on'))) { try { window.mgSettings('brain'); } catch (e) {} }
      }
    } catch (e) {}
    if (prev) prev(m);
  };
});
</script>

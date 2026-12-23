<script>
/* MARGUS SETTINGS SHEET (2026-12-10)
   Poori Settings ek sheet me: baen taraf hisse, upar talash, daaen saaf qataarein.
   Har tabdeeli foran lagti hai, neeche "Saved · Undo" (8 s) - Save/Discard ka jhanjhat nahi.
   Har control asal backend se juda hai (koi dikhawa nahi). */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var S = function (o) { return window.mgSend && window.mgSend(o); };
  var nice = function (t) { return String(t || '').replace(/�/g, '®'); };
  var esc = function (t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };

  var css = document.createElement('style');
  css.textContent = [
    '#mgSet{position:fixed;inset:0;z-index:2147480000;display:none;align-items:center;justify-content:center;background:rgba(5,5,9,.62);backdrop-filter:blur(8px)}',
    '#mgSet.on{display:flex}',
    '#mgSetP{width:min(980px,94vw);height:min(680px,90vh);display:flex;border-radius:22px;overflow:hidden;background:rgba(17,16,24,.94);border:1px solid var(--edge2);box-shadow:0 40px 100px rgba(0,0,0,.6);color:var(--tx);font:14px/1.5 var(--ft)}',
    '#mgRail{flex:0 0 220px;padding:18px 12px;border-right:1px solid var(--edge);display:flex;flex-direction:column;gap:2px;background:rgba(255,255,255,.02)}',
    '#mgRail h2{font:600 19px/1.2 var(--f);margin:2px 8px 12px;display:flex;align-items:center;gap:9px}',
    '#mgRail h2 i{width:10px;height:10px;border-radius:50%;background:var(--ch);box-shadow:0 0 12px var(--ch)}',
    '#mgFind{margin:0 4px 10px;padding:9px 12px;border-radius:11px;border:1px solid var(--edge);background:rgba(255,255,255,.05);color:var(--tx);font:13px var(--ft);outline:0}',
    '#mgFind:focus{border-color:rgba(var(--a2),.55)}',
    '#mgRail button{display:flex;align-items:center;gap:10px;text-align:left;padding:8px 10px;border-radius:10px;border:0;background:none;color:var(--mu);font:13.5px var(--ft);cursor:pointer}',
    '#mgRail button svg{flex:0 0 16px;opacity:.8}',
    '#mgRail button:hover{color:var(--tx);background:rgba(255,255,255,.04)}',
    '#mgRail button.on{color:var(--tx);background:rgba(var(--a2),.14)}',
    '#mgRail .ver{margin-top:auto;padding:8px 10px;color:var(--fa);font-size:12px}',
    '#mgMain{flex:1;display:flex;flex-direction:column;min-width:0}',
    '#mgHead{display:flex;align-items:center;padding:20px 26px 6px}',
    '#mgHead h3{flex:1;margin:0;font:600 22px/1.2 var(--f)}',
    '#mgHead button{width:34px;height:34px;border-radius:10px;border:1px solid var(--edge);background:none;color:var(--mu);cursor:pointer;font-size:15px}',
    '#mgHead button:hover{color:var(--tx);border-color:var(--edge2)}',
    '#mgBody{flex:1;overflow:auto;padding:4px 26px 26px}',
    '.mgSec{display:none}.mgSec.on{display:block}',
    '.mgSec>p.lead{color:var(--mu);margin:0 0 10px;max-width:62ch}',
    '.mgR{display:flex;align-items:center;gap:18px;padding:15px 0;border-bottom:1px solid var(--edge)}',
    '.mgR:last-child{border-bottom:0}',
    '.mgR .t{flex:1;min-width:0}.mgR .t b{display:block;font-weight:600;font-size:14.5px}.mgR .t small{display:block;color:var(--mu);font-size:12.5px;max-width:60ch}',
    '.mgR .c{flex:0 0 auto;display:flex;align-items:center;gap:8px}',
    '.mgR.hit{background:rgba(var(--a2),.07);border-radius:10px;padding-left:10px;padding-right:10px}',
    '.mgSw{position:relative;width:44px;height:24px;border-radius:999px;border:0;background:rgba(255,255,255,.14);cursor:pointer;transition:background .2s}',
    '.mgSw::after{content:"";position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:#fff;transition:transform .2s}',
    '.mgSw[aria-checked=true]{background:rgb(var(--a2))}.mgSw[aria-checked=true]::after{transform:translateX(20px)}',
    '.mgSg{display:inline-flex;padding:3px;border-radius:11px;background:rgba(255,255,255,.06);border:1px solid var(--edge)}',
    '.mgSg button{padding:6px 13px;border-radius:8px;border:0;background:none;color:var(--mu);font:13px var(--ft);cursor:pointer}',
    '.mgSg button.on{background:rgba(255,255,255,.13);color:var(--tx)}.mgSg button:disabled{opacity:.4;cursor:not-allowed}',
    '.mgSel,.mgIn{padding:8px 11px;border-radius:10px;border:1px solid var(--edge);background:rgba(255,255,255,.05);color:var(--tx);font:13px var(--ft);outline:0;max-width:260px}',
    '.mgSel option{background:#16151d}.mgIn:focus,.mgSel:focus{border-color:rgba(var(--a2),.55)}',
    '.mgB{padding:8px 15px;border-radius:10px;border:1px solid var(--edge2);background:rgba(255,255,255,.06);color:var(--tx);font:500 13px var(--ft);cursor:pointer;white-space:nowrap}',
    '.mgB:hover{background:rgba(255,255,255,.11)}.mgB.pri{background:rgb(var(--a2));color:#160F33;border-color:transparent}.mgB.warn{color:var(--red);border-color:rgba(248,113,113,.4)}',
    '.mgB:disabled{opacity:.5;cursor:default}',
    '.mgLv{width:120px;height:8px;border-radius:5px;background:rgba(255,255,255,.08);overflow:hidden}.mgLv b{display:block;height:100%;width:0;background:linear-gradient(90deg,var(--ok),rgb(var(--a2)));transition:width .3s}',
    '.mgNote{font-size:12.5px;color:var(--mu)}.mgNote.ok{color:var(--ok)}.mgNote.bad{color:var(--red)}',
    '.mgKbd{font:12px var(--ft);padding:2px 7px;border-radius:6px;border:1px solid var(--edge2);background:rgba(255,255,255,.06)}',
    '.mgLog{margin:6px 0 0;padding-left:18px;color:var(--mu);font-size:12.5px}.mgLog li{margin:2px 0}',
    '#mgUndo{position:absolute;left:50%;bottom:18px;transform:translate(-50%,20px);opacity:0;pointer-events:none;transition:all .25s;display:flex;gap:12px;align-items:center;padding:9px 10px 9px 16px;border-radius:12px;background:#24222f;border:1px solid var(--edge2);font-size:13px;box-shadow:0 10px 30px rgba(0,0,0,.4)}',
    '#mgUndo.on{opacity:1;transform:translate(-50%,0);pointer-events:auto}#mgUndo button{padding:5px 11px;border-radius:8px;border:0;background:rgba(var(--a2),.2);color:var(--tx);cursor:pointer;font:500 12.5px var(--ft)}',
    '#mgSetP{position:relative}',
    '@media (max-width:760px){#mgRail{flex-basis:64px}#mgRail button span,#mgRail h2 span,#mgFind,#mgRail .ver{display:none}}',
    '@media (prefers-reduced-motion:reduce){.mgSw,.mgSw::after,#mgUndo{transition:none}}'
  ].join('');
  document.head.appendChild(css);

  var IC = {
    char: '<circle cx="12" cy="9" r="5"/><path d="M7 14l-2 7h14l-2-7M9 8h.01M15 8h.01"/>',
    upd: '<path d="M21 12a9 9 0 1 1-3-6.7L21 8M21 3v5h-5"/>',
    voice: '<path d="M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5 11a7 7 0 0 0 14 0M12 18v3"/>',
    listen: '<path d="M3 12h2M7 8v8M11 5v14M15 8v8M19 11v2"/>',
    audio: '<path d="M4 9v6h4l5 4V5L8 9H4zM17 9a4 4 0 0 1 0 6"/>',
    speak: '<path d="M4 5h16v11H9l-5 4V5z"/>',
    brain: '<circle cx="12" cy="12" r="8"/><path d="M12 4v16M4 12h16"/>',
    start: '<path d="M8 5v14l11-7z"/>',
    me: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    look: '<circle cx="12" cy="12" r="3"/><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.7M12 17h.01"/>'
  };
  var SECS = [
    ['voice', 'Voice & personality', 'Who talks to you, in which language, and how.'],
    ['char', 'Character', 'Make Anadia yours: her name, age, look and voice.'],
    ['listen', 'Listening', 'When Anadia answers, and when she keeps quiet.'],
    ['audio', 'Microphone & speaker', 'The exact devices Margus uses. Test them right here.'],
    ['speak', 'Speaking up', 'Reminders and alerts Anadia says on her own.'],
    ['brain', 'Brain & keys', 'The models behind Margus and the key that unlocks them.'],
    ['start', 'Startup', 'What happens when Margus or your laptop turns on.'],
    ['me', 'About you', 'What Anadia knows about you from the first meeting.'],
    ['lock', 'Privacy & safety', 'What Margus protects, and the copies it keeps.'],
    ['look', 'Look', 'Small touches on screen.'],
    ['upd', 'Updates', 'New versions of Margus, installed safely.'],
    ['help', 'Help', 'Tour, what is new, and checks.']
  ];

  var wrap = document.createElement('div'); wrap.id = 'mgSet'; wrap.setAttribute('role', 'dialog'); wrap.setAttribute('aria-modal', 'true'); wrap.setAttribute('aria-label', 'Settings');
  var rail = '<nav id="mgRail" aria-label="Settings sections"><h2><img src="/brand/mark-96.png" alt="" width="26" height="26" style="flex:none"><span>Settings</span></h2><input id="mgFind" type="search" placeholder="Search settings" aria-label="Search settings">';
  SECS.forEach(function (s) { rail += '<button type="button" data-s="' + s[0] + '"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + IC[s[0]] + '</svg><span>' + s[1] + '</span></button>'; });
  rail += '<div class="ver" id="mgVerT">Margus</div></nav>';
  wrap.innerHTML = '<div id="mgSetP">' + rail + '<div id="mgMain"><div id="mgHead"><h3 id="mgTitle">Settings</h3><button type="button" id="mgX" aria-label="Close settings">&#10005;</button></div><div id="mgBody"></div></div>' +
    '<div id="mgUndo" role="status"><span id="mgUndoT">Saved</span><button type="button" id="mgUndoB">Undo</button></div></div>';
  document.body.appendChild(wrap);

  // ---------- qataar banane wale ----------
  function row(title, desc, ctrl, keys) { return '<div class="mgR" data-k="' + esc((title + ' ' + desc + ' ' + (keys || '')).toLowerCase()) + '"><div class="t"><b>' + title + '</b><small>' + desc + '</small></div><div class="c">' + ctrl + '</div></div>'; }
  function sw(id) { return '<button type="button" class="mgSw" role="switch" aria-checked="false" id="' + id + '"></button>'; }
  function sg(id, opts) { return '<div class="mgSg" id="' + id + '" role="radiogroup">' + opts.map(function (o) { return '<button type="button" role="radio" data-v="' + o[0] + '">' + o[1] + '</button>'; }).join('') + '</div>'; }

  var H = {};
  H.voice = row('Character', 'Anadia is your assistant. Margus is the worker voice. Switching restarts the voice for a moment.', sg('sChar', [['Anadia', 'Anadia'], ['Margus', 'Margus']])) +
    row('Personality', 'How she talks to you. Friend is warm and playful, Assistant is short and to the point, Mentor explains the why.', sg('sStyle', [['friend', 'Friend'], ['assistant', 'Assistant'], ['mentor', 'Mentor']]), 'style tone') +
    row('Reply language', 'She always answers in this language and keeps it after a restart. She understands Urdu, Hindi, Punjabi and English either way.', sg('sLang', [['ur', 'Urdu'], ['en', 'English'], ['hi', 'Hindi']])) +
    row('Talk like a person', 'She hears how you sound, not just what you say. Tired, rushed or happy, she matches you. Natural pauses, a real laugh, and she stops the moment you cut in.', sw('sNat'), 'natural human mood emotion pause laugh maya');
  var LOOKS = { rose: ['#F9A8D4', '244,143,190', 'Rose'], lavender: ['#C4B5FD', '180,140,255', 'Lavender'], mint: ['#86EFAC', '110,231,183', 'Mint'], amber: ['#FCD34D', '251,191,36', 'Amber'], sky: ['#93C5FD', '125,180,255', 'Sky'] };
  css.textContent += '.mgSwt{display:flex;gap:8px}.mgSwt button{width:30px;height:30px;border-radius:50%;border:2px solid transparent;cursor:pointer;box-shadow:inset 0 0 0 2px rgba(0,0,0,.25)}.mgSwt button.on{border-color:#fff}' +
    '#mgCharPrev{display:flex;align-items:center;gap:14px;padding:14px 16px;margin:4px 0 6px;border-radius:14px;background:rgba(255,255,255,.04);border:1px solid var(--edge)}#mgCharPrev i{width:42px;height:42px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#fff8,transparent 45%),var(--pc,#F9A8D4);box-shadow:0 0 22px var(--pc,#F9A8D4)}#mgCharPrev b{font:600 17px var(--f)}#mgCharPrev small{display:block;color:var(--mu)}';
  H.char = '<div id="mgCharPrev"><i></i><div><b id="cPrevN">Anadia</b><small id="cPrevS">Your assistant</small></div></div>' +
    row('Name', 'Call her anything you like. She will introduce herself with it and answer to it. Saying "Anadia" still works.', '<input class="mgIn" id="cName" maxlength="20" placeholder="Anadia" aria-label="Her name"><button type="button" class="mgB" id="cNameS">Save</button>', 'rename call her') +
    row('Age feel', 'Young is fresh and playful, Grown-up is calm and warm, Wise speaks slowly with experience.', sg('cAge', [['young', 'Young'], ['adult', 'Grown-up'], ['wise', 'Wise']]), 'age old') +
    row('Look', 'Her color, on her face, the notch and the glow.', '<div class="mgSwt" id="cLook" role="radiogroup" aria-label="Look">' + Object.keys(LOOKS).map(function (k) { return '<button type="button" role="radio" data-v="' + k + '" title="' + LOOKS[k][2] + '" aria-label="' + LOOKS[k][2] + '" style="background:' + LOOKS[k][0] + '"></button>'; }).join('') + '</div>', 'color colour theme') +
    row('Voice', 'Four voices for her. Choosing one restarts the voice for a moment.', sg('cVoice', [['Aoede', 'Soft'], ['Leda', 'Youthful'], ['Zephyr', 'Bright'], ['Despina', 'Smooth']]), 'voice sound aoede leda zephyr despina');
  H.listen = row('Answer when', 'Everything: she answers whatever you say. Only her name: she waits until you say "Anadia". Typed messages always get an answer.', sg('sListen', [['all', 'Everything'], ['name', 'Only her name']]), 'wake word name') +
    row('Stay quiet during calls and videos', 'When you are on a call or a video is playing, she answers only if you say her name. She tells you in chat when she stayed quiet.', sw('sQuiet'), 'call video meeting') +
    row('Mic shortcut', 'Press <span class="mgKbd">Ctrl</span> <span class="mgKbd">Alt</span> <span class="mgKbd">M</span> anywhere to turn the mic and voice off or on.', sw('sHot'), 'hotkey keyboard mute') +
    row('Camera', 'Off by default. When on, Anadia can look through the webcam when you ask.', sw('sCam'), 'webcam');
  H.audio = row('Microphone', 'Default follows Windows. A new choice restarts the voice once.', '<select class="mgSel" id="sMic" aria-label="Microphone"></select>', 'input mic') +
    row('Test microphone', 'Speak for 2 seconds after you press Test. The bar shows what Margus actually hears.', '<div class="mgLv" aria-hidden="true"><b id="sMicLv"></b></div><button type="button" class="mgB" id="sMicT">Test</button>', 'level') +
    '<div class="mgNote" id="sMicN" style="margin:-6px 0 6px"></div>' +
    row('Speaker', 'Where her voice plays. Default follows Windows.', '<select class="mgSel" id="sSpk" aria-label="Speaker"></select>', 'output headphones') +
    row('Test speaker', 'Plays a short chime on the chosen speaker.', '<span class="mgNote" id="sSpkN"></span><button type="button" class="mgB" id="sSpkT">Play chime</button>', 'sound');
  H.speak = row('Daily limit', 'The most times she speaks up on her own in one day. After that, alerts stay silent in chat until tomorrow. 0 means no limit.', '<input class="mgIn" type="number" min="0" max="60" id="sLim" style="width:76px" aria-label="Daily limit">', 'limit times per day') +
    row('Let Anadia speak first', 'Low battery, reminders and updates. When off, they still appear in chat, silently.', sw('sFirst'), 'proactive alerts reminders') +
    row('Quiet hours', 'Between these times she never speaks on her own. Urgent alerts still show in chat.', '<input class="mgIn" type="time" id="sQf" aria-label="Quiet from"> <span class="mgNote">to</span> <input class="mgIn" type="time" id="sQt" aria-label="Quiet until">', 'night sleep');
  H.brain = row('Gemini key', '<span id="sKeySt">Checking…</span>', '<input class="mgIn" id="sKey" type="password" placeholder="Paste a new key" autocomplete="off" aria-label="New Gemini key"><button type="button" class="mgB" id="sKeyS">Save</button><button type="button" class="mgB" id="sKeyT">Test</button>', 'api key') +
    '<div class="mgNote" id="sKeyN" style="margin:-6px 0 6px"></div>' +
    row('Voice model', 'Gemini 3.8 Live is faster and knows when to stay quiet. If it ever fails, Margus falls back to 2.5 by itself.', sg('sModel', [['auto', '3.8 Live'], ['2.5', '2.5 (older)']]), 'live model gemini') +
    row('Worker brain', 'The model Margus thinks with when it works on your screen. The voice stays on Gemini.', sg('sBrain', [['gemini', 'Gemini'], ['claude', 'Claude'], ['openai', 'OpenAI']]), 'claude openai') +
    '<div class="mgNote" id="sBrainN"></div>';
  H.start = row('When Margus opens', 'Start button: Margus opens quietly and waits for you to press Start. Right away: she starts listening as soon as it opens.', sg('sVoice', [['button', 'Start button'], ['auto', 'Right away']]), 'start button auto') +
    row('Start with my laptop', 'Margus opens and starts by itself every time you sign in to Windows.', sw('sWin'), 'windows login boot') +
    row('Voice right now', '<span id="sLiveSt">…</span>', '<button type="button" class="mgB" id="sLiveB">…</button>', 'stop start');
  H.me = row('Your name', 'How Anadia addresses you.', '<input class="mgIn" id="sPName" maxlength="40" aria-label="Your name">', 'call me') +
    row('City', 'Used for weather and local time. Getting this right matters.', '<input class="mgIn" id="sPCity" maxlength="40" aria-label="City">', 'weather location') +
    row('Your work', 'One line, so she understands what you do all day.', '<input class="mgIn" id="sPWork" maxlength="80" aria-label="Your work">', 'job') +
    row('', '', '<span class="mgNote" id="sPN"></span><button type="button" class="mgB pri" id="sPSave">Save</button>') +
    row('First meeting', 'See the welcome again from the beginning.', '<button type="button" class="mgB" id="sObAgain">Start again</button>', 'onboarding');
  H.lock = row('Day diary', 'Every 20 seconds she notes which app is in front of you, so the Today page can show your day. Private windows are never named. Kept only on this laptop for 14 days.', '<button type="button" class="mgB" id="sDayOpen">Open Today</button>' + sw('sSoch'), 'soch diary today thoughts') +
    row('Secret guard', 'OTPs, PINs, passwords, card numbers, CNIC and IBAN are hidden before anything is written to memory, logs or the diary. Always on.', '<span class="mgNote ok">On</span>', 'otp pin password card') +
    row('Key lock', '<span id="sLockSt">Checking…</span>', '<button type="button" class="mgB warn" id="sUnplain" hidden>Remove plain copy</button>', 'dpapi key') +
    row('Memory backups', '<span id="sBkSt">Checking…</span>', '<button type="button" class="mgB" id="sBk">Back up now</button>', 'backup restore');
  H.look = row('Light mode', 'For slower PCs: turns off the 3D character, blur and sparkle so Margus uses less memory and power. Auto turns it on by itself on PCs with 8 GB of memory or less, or 4 cores or fewer.', sg('sLite', [['auto', 'Auto'], ['on', 'On'], ['off', 'Off']]), 'lite light slow fast performance memory ram cpu battery weak') + '<div class="mgNote" id="sLiteN"></div>' +
    row('Notch fades when idle', 'In notch mode, after 6 quiet seconds, the notch dissolves into Anadia-colored stars. Moving the mouse brings it back.', sw('sFade'), 'stars dust animation');
  H.upd = row('Margus version', '<span id="uSt">Checking…</span>', '<button type="button" class="mgB" id="uCheck">Check now</button>', 'version update') +
    '<div id="uNew" class="mgNote" style="margin:-4px 0 8px"></div>' +
    row('Install the update', 'Margus closes for a few seconds, swaps only the changed files, checks every one of them, and opens again. If anything goes wrong it puts the old files back.', '<button type="button" class="mgB pri" id="uGo" disabled>Restart and update</button>', 'install restart') +
    row('Check for updates by itself', 'She only tells you when a new version is ready. Nothing is installed without your click.', sw('uAuto'), 'auto') +
    row('Go back to the previous version', '<span id="uRbSt">No earlier version saved yet.</span>', '<button type="button" class="mgB" id="uRb" disabled>Roll back</button>', 'rollback undo update');
  H.help = row('Take the tour', 'Anadia walks you around the screen.', '<button type="button" class="mgB" id="sTour">Start tour</button>', 'guide') +
    row('Self-test', 'Checks every tool and reports in chat.', '<button type="button" class="mgB" id="sSelf">Run</button>', 'check diagnose') +
    row('Report a problem', 'Tell us what went wrong. You see the whole report first. It never includes your keys, chats or contacts.', '<button type="button" class="mgB" id="sReport">Report</button>', 'bug issue feedback help support problem') +
    row('Log folder', 'Opens the folder with logs and the diary, useful for support.', '<button type="button" class="mgB" id="sLogs">Open</button>', 'support files') +
    '<div class="mgR" data-k="what is new changelog update"><div class="t"><b>What is new</b><small id="sVer"></small><ul class="mgLog" id="sNew"></ul></div></div>';

  var body = $('mgBody');
  body.innerHTML = SECS.map(function (s) { return '<section class="mgSec" id="mgS_' + s[0] + '" aria-label="' + s[1] + '"><p class="lead">' + s[2] + '</p>' + H[s[0]] + '</section>'; }).join('');

  // ---------- halat ----------
  var VOICE = 'Aoede', UPD = {};
  var P = {}, SU = {}, CH = 'Anadia', LIVE_ON = true, AB = {}, cur = 'voice', undoFn = null, undoT = 0;
  function setSw(id, v) { var e = $(id); if (e) e.setAttribute('aria-checked', v ? 'true' : 'false'); }
  function setSg(id, v) { var e = $(id); if (!e) return; e.querySelectorAll('button').forEach(function (b) { var on = b.dataset.v === String(v); b.classList.toggle('on', on); b.setAttribute('aria-checked', on ? 'true' : 'false'); }); }
  function saved(text, undo) {
    $('mgUndoT').textContent = text; undoFn = undo || null; $('mgUndoB').style.display = undo ? '' : 'none';
    $('mgUndo').classList.add('on'); clearTimeout(undoT); undoT = setTimeout(function () { $('mgUndo').classList.remove('on'); undoFn = null; }, 8000);
  }
  $('mgUndoB').onclick = function () { var f = undoFn; undoFn = null; $('mgUndo').classList.remove('on'); if (f) f(); };

  function pref(key, val, label) {
    var old = P[key]; if (old === val) return;
    var ch = {}; ch[key] = val; S({ type: 'prefs_set', changes: ch }); P[key] = val; window.MG_PREFS = P; paint();
    saved(label, function () { var c2 = {}; c2[key] = old; S({ type: 'prefs_set', changes: c2 }); P[key] = old; paint(); saved('Change undone'); });
  }
  function applyLite(on) {
    document.documentElement.classList.toggle('lite', !!on); window.MG_LITE = !!on;
    try { dispatchEvent(new CustomEvent('mglite', { detail: !!on })); } catch (e) {}
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('#sLite button'); if (!b) return;
    var v = b.dataset.v, eff = v === 'on' ? true : v === 'off' ? false : !!P.weak_pc;
    var old = P.lite_mode || 'auto'; S({ type: 'prefs_set', changes: { lite_mode: v } }); P.lite_mode = v; P.lite_effective = eff; applyLite(eff); paint();
    saved('Light mode: ' + v, function () { S({ type: 'prefs_set', changes: { lite_mode: old } }); P.lite_mode = old; P.lite_effective = old === 'on' ? true : old === 'off' ? false : !!P.weak_pc; applyLite(P.lite_effective); paint(); saved('Change undone'); });
  });
  function paint() {
    setSg('sChar', CH); setSg('sStyle', P.style); setSg('sListen', P.listen); setSw('sQuiet', P.quiet_gate); setSw('sHot', P.mic_hotkey);
    setSg('sLite', P.lite_mode || 'auto'); if ($('sLiteN')) $('sLiteN').textContent = P.lite_effective ? 'Light mode is on for this PC.' : 'Light mode is off for this PC.';
    setSw('sFirst', P.speak_first); setSw('sNat', P.natural_talk !== false); setSw('sFade', P.notch_fade !== false); setSg('sModel', P.live_model === '2.5' ? '2.5' : 'auto');
    if (P.quiet_from && document.activeElement !== $('sQf')) $('sQf').value = P.quiet_from;
    if (P.quiet_to && document.activeElement !== $('sQt')) $('sQt').value = P.quiet_to;
    setSg('sVoice', SU.voice); setSw('sWin', SU.with_windows);
    setSg('cAge', P.char_age); setSg('cLook', P.char_look); setSg('cVoice', VOICE); setSw('sSoch', P.soch !== false); setSw('uAuto', P.update_auto !== false);
    if (document.activeElement !== $('sLim') && P.daily_limit != null) $('sLim').value = P.daily_limit;
    if (document.activeElement !== $('cName')) $('cName').value = P.char_name || '';
    var L = LOOKS[P.char_look] || LOOKS.rose; $('mgCharPrev').style.setProperty('--pc', L[0]); $('cPrevN').textContent = P.char_name || 'Anadia';
    $('cPrevS').textContent = { young: 'Young', adult: 'Grown-up', wise: 'Wise' }[P.char_age || 'young'] + ', ' + ({ friend: 'friendly', assistant: 'to the point', mentor: 'a mentor' }[P.style] || 'friendly') + ', ' + L[2].toLowerCase();
    if (window.mgCharFix) window.mgCharFix();
    $('sLiveSt').textContent = LIVE_ON ? 'Anadia is listening.' : 'Anadia is resting. Nothing is being heard.';
    $('sLiveB').textContent = LIVE_ON ? 'Stop now' : 'Start now';
    ['sMic', 'sSpk'].forEach(function (id) { var e = $(id), v = P[id === 'sMic' ? 'mic_device' : 'speaker_device'] || ''; if (e && e.value !== v) e.value = v; });
  }

  function show(s) {
    cur = s; $('mgFind').value = ''; body.querySelectorAll('.mgR').forEach(function (r) { r.classList.remove('hit'); r.style.display = ''; });
    body.querySelectorAll('.mgSec').forEach(function (x) { x.classList.toggle('on', x.id === 'mgS_' + s); x.querySelector('.lead').style.display = ''; });
    document.querySelectorAll('#mgRail button[data-s]').forEach(function (b) { b.classList.toggle('on', b.dataset.s === s); });
    var meta = SECS.filter(function (x) { return x[0] === s; })[0]; $('mgTitle').textContent = meta ? meta[1] : 'Settings';
    body.scrollTop = 0;
    if (s === 'audio') S({ type: 'audio_list' });
    if (s === 'lock' || s === 'help') S({ type: 'about_get' });
    if (s === 'brain') { S({ type: 'settings_get' }); S({ type: 'brain_get' }); }
    if (s === 'upd') S({ type: 'update_status' });
    if (s === 'char') S({ type: 'voice_get' });
  }
  document.querySelectorAll('#mgRail button[data-s]').forEach(function (b) { b.onclick = function () { show(b.dataset.s); }; });
  $('mgFind').oninput = function () {
    var q = this.value.trim().toLowerCase();
    if (!q) { show(cur); return; }
    $('mgTitle').textContent = 'Results for "' + this.value.trim() + '"';
    document.querySelectorAll('#mgRail button[data-s]').forEach(function (b) { b.classList.remove('on'); });
    body.querySelectorAll('.mgSec').forEach(function (sec) {
      var any = false;
      sec.querySelectorAll('.mgR').forEach(function (r) { var hit = (r.dataset.k || '').indexOf(q) >= 0; r.style.display = hit ? '' : 'none'; r.classList.toggle('hit', hit); any = any || hit; });
      sec.classList.toggle('on', any); sec.querySelector('.lead').style.display = 'none';
    });
  };

  function open(s) {
    wrap.classList.add('on'); show(s || cur);
    S({ type: 'prefs_get' }); S({ type: 'startup_get' }); S({ type: 'about_get' }); S({ type: 'profile_get' });
    var pr = window.mgProfileNow ? window.mgProfileNow() : {}; fillProfile(pr);
    setTimeout(function () { var b = document.querySelector('#mgRail button.on'); if (b) b.focus(); }, 50);
  }
  function close() { wrap.classList.remove('on'); var b = $('bSet'); if (b) b.focus(); }
  window.mgSettings = open;
  window.mgCharFix = function () {
    var isA = !document.body.classList.contains('m'), L = LOOKS[P.char_look] || LOOKS.rose, nm = P.char_name || 'Anadia';
    if (!isA) return;
    document.documentElement.style.setProperty('--ch', L[0]);
    ['heroName', 'nName'].forEach(function (id) { var e = $(id); if (e && e.textContent !== nm) e.textContent = nm; });
    var inp = $('inp'); if (inp) inp.placeholder = 'Ask ' + nm + ' anything…';
  };
  S({ type: 'prefs_get' });
  $('mgX').onclick = close;
  wrap.addEventListener('mousedown', function (e) { if (e.target === wrap) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && wrap.classList.contains('on')) { e.stopPropagation(); close(); } }, true);
  // purana drawer wala "Settings" tab bhi yahin laye
  document.addEventListener('click', function (e) { var t = e.target.closest && e.target.closest('#drawer .dtabs button[data-pane="pSet"]'); if (t) { e.preventDefault(); e.stopPropagation(); open(); } }, true);

  // ---------- controls ----------
  function sgClick(id, fn) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (b && !b.disabled) fn(b.dataset.v, b.textContent); }); }
  sgClick('sChar', function (v) { if (v === CH) return; if (window.mgPickChar) window.mgPickChar(v); CH = v; paint(); saved(v + ' is taking over the voice'); });
  sgClick('cAge', function (v, t) { pref('char_age', v, 'Age feel: ' + t); });
  sgClick('cLook', function (v) { pref('char_look', v, 'Look: ' + LOOKS[v][2]); });
  sgClick('cVoice', function (v, t) { if (v === VOICE) return; var old = VOICE; S({ type: 'voice', name: v }); VOICE = v; paint(); saved('Voice: ' + t + '. Restarting her voice…', function () { S({ type: 'voice', name: old }); VOICE = old; paint(); }); });
  $('cNameS').onclick = function () { var v = $('cName').value.trim(); pref('char_name', v, v ? 'Her name is now ' + v : 'Back to Anadia'); };
  $('cName').addEventListener('keydown', function (e) { e.stopPropagation(); if (e.key === 'Enter') $('cNameS').click(); });
  $('sLim').addEventListener('keydown', function (e) { e.stopPropagation(); });
  $('sLim').onchange = function () { var n = Math.max(0, Math.min(60, parseInt(this.value, 10) || 0)); this.value = n; pref('daily_limit', n, n ? 'Speaks up at most ' + n + ' times a day' : 'No daily limit'); };
  swClick('sNat', function (v) { pref('natural_talk', v, v ? 'She talks like a person' : 'She keeps replies plain'); });
  swClick('sSoch', function (v) { pref('soch', v, v ? 'Day diary on' : 'Day diary paused'); });
  $('sDayOpen').onclick = function () { close(); if (window.mgToday) window.mgToday(); };
  swClick('uAuto', function (v) { pref('update_auto', v, v ? 'Checks for updates by itself' : 'Checks for updates only when you ask'); });
  $('uCheck').onclick = function () { this.disabled = true; $('uSt').textContent = 'Checking…'; S({ type: 'update_check' }); };
  $('uGo').onclick = function () { if (!confirm('Install Margus ' + (UPD.new_version || '') + ' now?\n\nMargus will close for a few seconds and open again by itself.')) return; this.disabled = true; $('uNew').textContent = 'Getting ready… Margus will close and reopen.'; S({ type: 'update_apply' }); };
  $('uRb').onclick = function () { if (!confirm('Go back to Margus ' + (UPD.rollback_version || 'the previous version') + '?\n\nMargus will close for a few seconds and open again.')) return; this.disabled = true; S({ type: 'update_rollback' }); };
  sgClick('sStyle', function (v, t) { pref('style', v, 'Personality: ' + t); });
  sgClick('sLang', function (v, t) { S({ type: 'lang', lang: v }); setSg('sLang', v); saved('Reply language: ' + t); });
  sgClick('sListen', function (v, t) { pref('listen', v, 'Answers: ' + t); });
  sgClick('sModel', function (v, t) { pref('live_model', v, 'Voice model: ' + t + '. The voice restarts once.'); });
  sgClick('sBrain', function (v) { S({ type: 'brain_set', provider: v }); });
  sgClick('sVoice', function (v, t) { var old = SU.voice; S({ type: 'startup_set', voice: v }); SU.voice = v; paint(); saved('When Margus opens: ' + t, function () { S({ type: 'startup_set', voice: old }); SU.voice = old; paint(); }); });
  function swClick(id, fn) { $(id).onclick = function () { fn(this.getAttribute('aria-checked') !== 'true'); }; }
  swClick('sQuiet', function (v) { pref('quiet_gate', v, v ? 'Stays quiet during calls and videos' : 'Answers during calls and videos too'); });
  swClick('sHot', function (v) { pref('mic_hotkey', v, v ? 'Ctrl+Alt+M turns the mic off and on' : 'Mic shortcut off'); });
  swClick('sFirst', function (v) { pref('speak_first', v, v ? 'Anadia may speak first' : 'Alerts stay silent in chat'); });
  swClick('sFade', function (v) { pref('notch_fade', v, v ? 'Notch fades when idle' : 'Notch stays visible'); });
  swClick('sCam', function (v) { S({ type: 'camera', on: v }); setSw('sCam', v); saved(v ? 'Camera allowed' : 'Camera off'); });
  swClick('sWin', function (v) { S({ type: 'startup_set', with_windows: v }); SU.with_windows = v; paint(); saved(v ? 'Margus will start with your laptop' : 'Margus will not start with your laptop'); });
  $('sLiveB').onclick = function () { S({ type: LIVE_ON ? 'live_stop' : 'live_start' }); };
  function qh(id, key) { $(id).onchange = function () { if (/^\d\d:\d\d$/.test(this.value)) pref(key, this.value, 'Quiet hours: ' + $('sQf').value + ' to ' + $('sQt').value); }; }
  qh('sQf', 'quiet_from'); qh('sQt', 'quiet_to');
  $('sMic').onchange = function () { pref('mic_device', this.value, 'Microphone: ' + (this.value || 'Windows default')); };
  $('sSpk').onchange = function () { pref('speaker_device', this.value, 'Speaker: ' + (this.value || 'Windows default')); };
  $('sMicT').onclick = function () { this.disabled = true; $('sMicN').className = 'mgNote'; $('sMicN').textContent = 'Listening… say something.'; $('sMicLv').style.width = '0'; S({ type: 'audio_test', kind: 'mic', device: $('sMic').value }); };
  $('sSpkT').onclick = function () { this.disabled = true; $('sSpkN').className = 'mgNote'; $('sSpkN').textContent = 'Playing…'; S({ type: 'audio_test', kind: 'speaker', device: $('sSpk').value }); };
  $('sKeyS').onclick = function () { var v = $('sKey').value.trim(); if (v.length < 11) { note('sKeyN', 'Paste the whole key first.', 'bad'); return; } S({ type: 'key_set', key: v }); note('sKeyN', 'Saving…'); };
  $('sKeyT').onclick = function () { S({ type: 'key_test' }); note('sKeyN', 'Testing…'); };
  $('sKey').addEventListener('keydown', function (e) { e.stopPropagation(); if (e.key === 'Enter') $('sKeyS').click(); });
  ['sPName', 'sPCity', 'sPWork', 'mgFind'].forEach(function (id) { $(id).addEventListener('keydown', function (e) { e.stopPropagation(); }); });
  function fillProfile(p) { if (!p) return; if (document.activeElement !== $('sPName')) $('sPName').value = p.call_me || p.name || ''; if (document.activeElement !== $('sPCity')) $('sPCity').value = p.city || ''; if (document.activeElement !== $('sPWork')) $('sPWork').value = p.work || ''; }
  $('sPSave').onclick = function () {
    var base = window.mgProfileNow ? window.mgProfileNow() : {}, p = {};
    for (var k in base) p[k] = base[k];
    p.call_me = $('sPName').value.trim(); p.city = $('sPCity').value.trim(); p.work = $('sPWork').value.trim();
    S({ type: 'profile_save', profile: p }); note('sPN', 'Saved. Anadia will use this from the next reply.', 'ok');
  };
  $('sObAgain').onclick = function () { close(); if (window.mgOnboard) window.mgOnboard(); };
  $('sTour').onclick = function () { close(); if (window.mgTour) setTimeout(window.mgTour, 250); };
  $('sSelf').onclick = function () { S({ type: 'self_test' }); saved('Self-test started. Results appear in chat.'); };
  $('sLogs').onclick = function () { S({ type: 'open_logs' }); saved('Opened the log folder'); };
  /* ---------- Report a problem (2026-12-23) ---------- */
  (function () {
    var st = document.createElement('style');
    st.textContent = '#mgRp{position:fixed;inset:0;z-index:2147482100;display:none;align-items:center;justify-content:center;background:rgba(4,6,14,.72)}#mgRp.on{display:flex}' +
      '#mgRpC{width:min(640px,94vw);max-height:90vh;overflow:auto;border-radius:18px;padding:24px 26px;background:#16142A;border:1px solid rgba(255,255,255,.12);color:#EEF0FF;font:14px/1.5 var(--ft,system-ui)}' +
      '#mgRpC h2{font:500 20px/1.3 var(--ft,system-ui);margin:0 0 6px}#mgRpC p{margin:0 0 12px;color:#B9BEDC}' +
      '#mgRpC textarea{width:100%;box-sizing:border-box;border-radius:10px;border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.05);color:#fff;font:13px/1.45 var(--ft,system-ui);padding:10px 12px;resize:vertical}' +
      '#mgRpOut{height:180px;font-family:Consolas,monospace!important;font-size:12px!important;color:#C9C6D0!important}' +
      '#mgRpC .row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:12px}#mgRpC label{display:flex;gap:8px;align-items:center;color:#B9BEDC;font-size:13px}#mgRpMsg{color:#9FE3B4;font-size:13px;margin-top:8px;min-height:18px}';
    document.head.appendChild(st);
    var box = document.createElement('div'); box.id = 'mgRp';
    box.innerHTML = '<div id="mgRpC" role="dialog" aria-modal="true" aria-labelledby="mgRpH"><h2 id="mgRpH">Report a problem</h2>' +
      '<p>Write what went wrong. Margus adds technical details (version, Windows, recent errors). Your keys, chats, contacts, phone numbers and email are removed.</p>' +
      '<label for="mgRpWhat" style="margin-bottom:6px">What happened?</label><textarea id="mgRpWhat" rows="3" placeholder="e.g. Anadia stopped answering after I opened WhatsApp"></textarea>' +
      '<div class="row"><label><input type="checkbox" id="mgRpDet" checked> Add technical details</label></div>' +
      '<label for="mgRpOut" style="margin-top:12px;margin-bottom:6px">This is exactly what will be shared:</label><textarea id="mgRpOut" readonly></textarea>' +
      '<div class="row"><button type="button" class="mgB" id="mgRpGh">Open on GitHub</button><button type="button" class="mgB" id="mgRpCp">Copy report</button>' +
      '<button type="button" class="mgB" id="mgRpSv">Save to Desktop</button><span style="flex:1"></span><button type="button" class="mgB" id="mgRpX">Close</button></div>' +
      '<div id="mgRpMsg" role="status"></div><p style="font-size:12px;margin-top:6px">GitHub needs a free account. No account? Copy the report and send it on WhatsApp or email instead.</p></div>';
    document.body.appendChild(box);
    var t = null;
    function rebuild() { S({ type: 'report_build', what: $('mgRpWhat').value, details: $('mgRpDet').checked }); }
    function msg(x) { $('mgRpMsg').textContent = x; }
    function openRp() { box.classList.add('on'); $('mgRpOut').value = 'Preparing the report...'; msg(''); rebuild(); setTimeout(function () { $('mgRpWhat').focus(); }, 50); }
    $('sReport').onclick = openRp; window.mgReport = openRp;
    $('mgRpX').onclick = function () { box.classList.remove('on'); };
    box.addEventListener('keydown', function (e) { e.stopPropagation(); if (e.key === 'Escape') box.classList.remove('on'); });
    $('mgRpWhat').addEventListener('input', function () { clearTimeout(t); t = setTimeout(rebuild, 500); });
    $('mgRpDet').onchange = rebuild;
    function ready() { var v = $('mgRpOut').value; if (!$('mgRpWhat').value.trim()) { msg('Please write what went wrong first.'); $('mgRpWhat').focus(); return null; } return v; }
    $('mgRpGh').onclick = function () { var v = ready(); if (v) { S({ type: 'report_github', text: v }); msg('Opening GitHub...'); } };
    $('mgRpSv').onclick = function () { var v = ready(); if (v) S({ type: 'report_save', text: v }); };
    $('mgRpCp').onclick = function () {
      var v = ready(); if (!v) return;
      var done = function () { msg('Copied. Paste it in WhatsApp, email or GitHub.'); };
      try { navigator.clipboard.writeText(v).then(done, function () { $('mgRpOut').select(); document.execCommand('copy'); done(); }); }
      catch (e) { $('mgRpOut').select(); document.execCommand('copy'); done(); }
    };
    // settings ka asal handler is ke BAAD banta hai aur pichhla mita deta hai - is liye page poora load hone par jorna
    addEventListener('DOMContentLoaded', function () {
      var prev = window.mgOnMsg;
      window.mgOnMsg = function (m) {
        if (m && m.type === 'report') $('mgRpOut').value = m.text || '';
        else if (m && m.type === 'report_done') msg(m.msg || '');
        if (prev) prev(m);
      };
    });
  })();
  $('sBk').onclick = function () { this.disabled = true; S({ type: 'backup_now' }); };
  $('sUnplain').onclick = function () {
    if (!confirm('Remove the plain-text copy of your Gemini key?\n\nThe key stays safe in the Windows lock and Margus keeps working. This copy cannot be brought back, but you can paste the key again any time.')) return;
    S({ type: 'key_unplain' });
  };
  function note(id, t, cls) { var e = $(id); if (!e) return; e.textContent = t; e.className = 'mgNote' + (cls ? ' ' + cls : ''); }

  // ---------- backend ke jawab ----------
  window.mgOnMsg = function (m) {
    switch (m.type) {
      case 'prefs': P = m; delete P.type; window.MG_PREFS = P; if (typeof P.lite_effective === 'boolean' && P.lite_effective !== !!window.MG_LITE) applyLite(P.lite_effective); paint(); break;
      case 'startup': if (!m.error) { SU = { voice: m.voice, with_windows: !!m.with_windows }; paint(); } else saved('Could not change: ' + m.error); break;
      case 'live_state': LIVE_ON = !!m.active; paint(); break;
      case 'character': CH = m.name === 'Margus' ? 'Margus' : 'Anadia'; paint(); break;
      case 'lang_state': setSg('sLang', m.lang); break;
      case 'camera_state': setSw('sCam', !!m.on); break;
      case 'profile': fillProfile(m.profile || {}); break;
      case 'settings': $('sKeySt').textContent = m.key_set ? 'Saved and working key ending in …' + (m.key_tail || '') + '. Paste a new one only to replace it.' : 'No key yet. Paste your Gemini key to give Anadia her voice.'; break;
      case 'key_result': note('sKeyN', m.msg || '', m.ok ? 'ok' : 'bad'); if (m.ok) { $('sKey').value = ''; S({ type: 'settings_get' }); S({ type: 'about_get' }); } break;
      case 'brain':
        var ps = m.providers || [];
        $('sBrain').querySelectorAll('button').forEach(function (b) { var p = ps.filter(function (x) { return x.id === b.dataset.v; })[0] || {}; b.disabled = !p.ready; b.title = p.ready ? '' : 'Needs a working key first'; });
        setSg('sBrain', m.provider); note('sBrainN', m.label || m.model ? 'Using ' + (m.label || m.model) + '.' : ''); break;
      case 'audio_list':
        [['sMic', m.mics || [], m.default_mic, 'mic_device'], ['sSpk', m.speakers || [], m.default_speaker, 'speaker_device']].forEach(function (a) {
          var sel = $(a[0]), want = P[a[3]] || '';
          sel.innerHTML = '<option value="">Windows default' + (a[2] ? ' (' + esc(nice(a[2])) + ')' : '') + '</option>' + a[1].map(function (n) { return '<option value="' + esc(n) + '">' + esc(nice(n)) + '</option>'; }).join('') +
            (want && a[1].indexOf(want) < 0 ? '<option value="' + esc(want) + '">' + esc(want) + ' (not connected)</option>' : '');
          sel.value = want;
        });
        break;
      case 'audio_test':
        if (m.kind === 'mic') {
          $('sMicT').disabled = false;
          if (!m.ok) note('sMicN', 'Could not open this microphone: ' + (m.error || ''), 'bad');
          else { $('sMicLv').style.width = m.level + '%'; note('sMicN', m.level > 25 ? 'Margus hears you clearly.' : m.level > 5 ? 'Heard you, but faintly. Move closer or raise the mic volume in Windows.' : 'Nothing heard. Check that this mic is not muted.', m.level > 25 ? 'ok' : 'bad'); }
        } else { $('sSpkT').disabled = false; note('sSpkN', m.ok ? 'Did you hear it?' : 'Could not play: ' + (m.error || ''), m.ok ? '' : 'bad'); }
        break;
      case 'about':
        AB = m; $('mgVerT').textContent = 'Margus ' + (m.version || ''); $('sVer').textContent = 'You are on Margus ' + (m.version || '') + '.';
        $('sNew').innerHTML = (m.changes || []).slice(0, 1).map(function (c) { return (c.items || []).map(function (i) { return '<li>' + esc(i) + '</li>'; }).join(''); }).join('');
        var g = (m.keys || {}).gemini || {};
        $('sLockSt').textContent = g.taala ? ('Your Gemini key is sealed with Windows encryption, so it only opens on this laptop with your account.' + (g.saada_file ? ' A plain-text copy still exists for older parts.' : ' No plain copy is left.')) : 'Not sealed yet. It will be sealed the next time Margus starts.';
        $('sUnplain').hidden = !(g.taala && g.saada_file);
        $('sBk').disabled = false;
        $('sBkSt').textContent = m.backups ? m.backups + (m.backups === 1 ? ' copy' : ' copies') + ' of memory kept (daily, weekly, monthly). Latest: ' + m.backup_last + '.' : 'No backup yet. One is made every day automatically.';
        break;
      case 'voice_state': if (m.anadia || m.name) { VOICE = m.anadia || m.name; paint(); } break;
      case 'update':
        UPD = m; $('uCheck').disabled = false;
        var gh = m.source === 'github', st = $('uSt');
        st.textContent = 'You are on Margus ' + (m.version || '?') + '. ' + (m.error ? 'Could not check: ' + m.error
          : m.available ? (gh ? 'Margus ' + m.new_version + ' is out' + (m.size ? ' (' + m.size + ' download)' : '') + '. Press the button to download and install it.'
                              : 'Margus ' + m.new_version + ' is ready (' + m.files + ' files change, ' + m.size + ').')
          : 'This is the newest version.');
        if (gh && m.notice && /^Downloading/.test(m.notice)) st.textContent = m.notice + '. Margus will close, install and open again by itself.';
        if (m.url && (m.error || (gh && !m.available))) {
          var gb = document.createElement('button'); gb.type = 'button'; gb.className = 'mgB'; gb.style.marginLeft = '8px'; gb.textContent = 'Open the download page';
          gb.onclick = function () { S({ type: 'open_link', url: m.url }); }; st.appendChild(gb);
        }
        $('uNew').innerHTML = m.available && m.items && m.items.length ? 'What changes: <ul class="mgLog">' + m.items.slice(0, 6).map(function (i) { return '<li>' + esc(i) + '</li>'; }).join('') + '</ul>' : '';
        var busy = gh && m.notice && /^Downloading/.test(m.notice);
        $('uGo').disabled = !m.available || busy; $('uGo').textContent = m.available ? (gh ? 'Download and update to ' : 'Restart and update to ') + m.new_version : 'Restart and update';
        $('uRb').disabled = !m.rollback_version; $('uRbSt').textContent = m.rollback_version ? 'Margus ' + m.rollback_version + ' is kept, in case the new one gives trouble.' : 'No earlier version saved yet.';
        if (m.notice && !/^Downloading/.test(m.notice)) saved(m.notice);
        break;
      case 'settings_error': saved('Could not save: ' + (m.error || 'unknown error')); $('sBk').disabled = false; $('sMicT').disabled = false; $('sSpkT').disabled = false; break;
    }
  };
})();
</script>

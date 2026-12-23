# Naya Glass UI banao: naya head/markup + purane UI ke scripts (patch karke) + characters.
import re, sys
from pathlib import Path

B = Path(__file__).parent
old = Path(r"C:\Margus\margus_ui_deck.html").read_text(encoding="utf-8")
head = (B / "head.html").read_text(encoding="utf-8")
chars = (B / "chars_app.js").read_text(encoding="utf-8")

def block(start_marker):
    a = old.index(start_marker)
    a = old.rindex("<script>", 0, a)
    b = old.index("</script>", a) + len("</script>")
    return old[a:b]

roman = block("/* ROMAN 2026-12-01")
web = block("// NeuralWeb")
app = block("var MARGUS_TOKEN")

R = [
 # face -> characters
 ("try { face = createParticleFace($('face'), { character: 'female' }); } catch (e) { console.log('face', e); }", ""),
 ("$('cName').textContent = n.toUpperCase(); $('cVoice').textContent = c.vlabel; $('nName').textContent = n;",
  "$('nName').textContent = n; $('heroName').textContent = n; $('heroRole').textContent = n === 'Anadia' ? 'Your assistant' : 'Does the work and talks'; $('persona').lastChild.nodeValue = n + ' voice'; $('inp').placeholder = 'Ask ' + n + ' anything…'; window.CH = n;"),
 ("bubble('sys', n + ' aa rahi/raha hai — Live restart ho raha hai…'); }",
  "bubble('sys', n + ' is taking over the voice. Restarting…'); }\n$('persona').onclick = function () { pickChar(CH === 'Anadia' ? 'Margus' : 'Anadia'); };"),
 ("var STL = { idle: ['sun raha hoon', 'sun rahi hoon'], listening: ['sun raha hoon…', 'sun rahi hoon…'], thinking: ['soch raha hoon…', 'soch rahi hoon…'], speaking: ['bol raha hoon', 'bol rahi hoon'], offline: ['offline', 'offline'] };",
  "var STL = { idle: ['Ready', 'Ready'], listening: ['Listening', 'Listening'], thinking: ['Thinking', 'Thinking'], speaking: ['Speaking', 'Speaking'], offline: ['Offline', 'Offline'] };"),
 ("$('cState').textContent = t.charAt(0).toUpperCase() + t.slice(1) + (muted ? ' · mic band' : '');",
  "$('stl').textContent = t + (muted ? ' (mic off)' : ''); if (window.setVis) window.setVis(state);"),
 ("$('live').textContent = state === 'offline' ? '● offline' : '● live'; $('live').style.color = state === 'offline' ? 'var(--dim)' : 'var(--ok)';", ""),
 # chat
 ("var d = document.createElement('div'); d.className = 'b ' + (who === 'me' ? 'me' : 'ai');\n  if (who === 'sys') { d.className = 'b'; d.style.cssText = 'align-self:center;font-size:12px;color:var(--mu);padding:2px 8px'; }",
  "var d = document.createElement('div'); d.className = 'b ' + (who === 'me' ? 'me' : 'ai');\n  if (who === 'ai') d.dataset.who = CH;\n  if (who === 'sys') { d.className = 'b sys'; }"),
 ("if (!el) { el = document.createElement('div'); el.className = 'b ai'; chat.appendChild(el); talkEls[m.id] = el; }",
  "if (!el) { el = document.createElement('div'); el.className = 'b ai'; el.dataset.who = CH; chat.appendChild(el); talkEls[m.id] = el; }"),
 ("bubble('sys', 'Margus abhi connected nahi — app chal rahi ho to page khud jur jayega.');",
  "bubble('sys', 'Not connected to Margus yet. This page reconnects on its own once the app is running.');"),
 ("bubble('sys', ok ? 'Haan — theek hai.' : 'Nahi — cancel.');", "bubble('sys', ok ? 'Approved.' : 'Cancelled.');"),
 ("$('bNew').onclick = function () { chat.innerHTML = ''; $('cards').innerHTML = ''; bubble('sys', 'Nayi baat-cheet'); };",
  "$('bNew').onclick = function () { chat.innerHTML = ''; bubble('sys', 'New conversation'); };"),
 ("document.querySelectorAll('aside.r .tabs button').forEach(function (b) { b.onclick = function () {\n  document.querySelectorAll('aside.r .tabs button')",
  "document.querySelectorAll('#ctabs button').forEach(function (b) { b.onclick = function () {\n  document.querySelectorAll('#ctabs button')"),
 # cards -> into the chat
 ("var box = $('cards'); if (box.children.length === 1 && box.firstChild.style.color) box.innerHTML = '';\n  var d = document.createElement('div'); d.className = 'card';",
  "var box = chat;\n  var d = document.createElement('div'); d.className = 'b cardm';"),
 ("d.onclick = function () { d.remove(); }; box.insertBefore(d, box.firstChild);\n  while (box.children.length > 6) box.lastChild.remove();",
  "d.title = 'Click to remove'; d.onclick = function () { d.remove(); }; box.appendChild(d); box.scrollTop = box.scrollHeight;"),
 # empty lists
 ("'Abhi khabrein nahi.'", "'No headlines right now.'"),
 ("'Koi reminder nahi'", "'Nothing scheduled for today.'"),
 ("'Aaj abhi koi kaam nahi.'", "'Nothing yet today.'"),
 ("'Aaj abhi kuch nahi.'", "'Nothing yet today.'"),
 ("'Abhi kuch yaad nahi.'", "'Nothing saved yet.'"),
 ("'Abhi koi note nahi.'", "'No notes yet.'"),
 # margus card
 ("var recent = DIARY.slice(-5).reverse();",
  "var recent = DIARY.slice(-8).reverse();\n  if (!window.MW && recent[0]) $('mtask').textContent = recent[0].text || '';"),
 ("function task(m) { TSTEPS = m.steps || []; $('task').style.display = 'block';",
  "function task(m) { TSTEPS = m.steps || []; $('task').style.display = 'block'; window.MW = 1; $('mtask').textContent = m.title || 'Working on a task';"),
 ("$('tStep').textContent = tot && dn >= tot ? 'Saare qadam ho gaye ✓' :",
  "if (tot && dn >= tot) { window.MW = 0; window.MHAPPY = Date.now() + 3500; }\n  $('tStep').textContent = tot && dn >= tot ? 'All steps done' :"),
 ("case 'diary_add': DIARY.push", "case 'diary_add': window.MWT = Date.now(); DIARY.push"),
 # stats / weather
 ("$('fDisk').textContent = d.free_gb != null ? d.free_gb + ' GB khali' : '--';", "$('fDisk').textContent = d.free_gb != null ? d.free_gb + ' GB' : '--';"),
 ("$('fTop').textContent = tp.name ? 'TOP ' + tp.name + ' ' + tp.cpu + '%' : '';", "$('fTop').textContent = tp.name ? 'Busiest app: ' + tp.name + ' (' + tp.cpu + '%)' : '';"),
 ("$('fCounts').textContent = 'TOOLS ' + n.tools + ' · SKILLS ' + (n.skills == null ? '--' : n.skills) + ' · FILES ' + (n.files == null ? '--' : n.files);",
  "$('fCounts').textContent = n.tools + ' tools, ' + (n.skills == null ? '--' : n.skills) + ' skills, ' + (n.files == null ? '--' : n.files) + ' files';"),
 ("function wx(m) { $('wx').textContent = (m.temp != null ? m.temp + '°' : '--°') + (m.place ? ' · ' + m.place : ''); $('wx').title = (m.desc || '') + (m.wind ? ' · wind ' + m.wind + ' km/h' : ''); }",
  "function wx(m) { $('wx').textContent = (m.place ? m.place + ', ' : '') + (m.temp != null ? m.temp + '°C' : '--°') + (m.desc ? ' ' + m.desc : ''); $('wx').title = m.wind ? 'Wind ' + m.wind + ' km/h' : ''; }"),
 # memory / settings
 ("del.className = 'btn'; del.textContent = 'Hatao'; del.style.height = '24px';", "del.className = 'btn'; del.textContent = 'Forget'; del.style.height = '26px';"),
 ("if (confirm('\"' + it.key + '\" bhool jaun?'))", "if (confirm('Forget \"' + it.key + '\"?'))"),
 ("keyResult({ ok: false, msg: 'Pehle key paste karo.' });", "keyResult({ ok: false, msg: 'Paste a key first.' });"),
 # header toggles -> icon buttons
 ("$('liveTag').textContent = '● LIVE · ' + (scrOn ? 'SCREEN' : 'CAMERA');", "$('liveTag').textContent = 'LIVE ' + (scrOn ? 'screen' : 'camera');"),
 ("function updCam() { $('bEyes').textContent = 'Eyes: ' + (camOn ? 'on' : 'off'); $('bEyes').classList.toggle('on', camOn); updLive(); }",
  "function updCam() { $('bEyes').classList.toggle('on', camOn); $('bEyes').querySelector('.tip').textContent = camOn ? 'Camera is on' : 'Camera'; updLive(); }"),
 ("function updScr() { $('bScreen').textContent = 'Screen: ' + (scrOn ? 'live' : 'off'); $('bScreen').classList.toggle('on', scrOn); updLive(); }",
  "function updScr() { $('bScreen').classList.toggle('on', scrOn); $('bScreen').querySelector('.tip').textContent = scrOn ? 'Sharing your screen' : 'Share screen'; updLive(); }"),
 ("function updMute() { $('bMute').textContent = 'Mic: ' + (muted ? 'band' : 'on'); $('bMute').classList.toggle('on', muted);",
  "function updMute() { $('bMute').classList.toggle('off', muted); $('bMute').querySelector('.tip').textContent = muted ? 'Mic is off' : 'Mic on';"),
 ("$('nMic').title = muted ? 'Mic band hai — kholne ke liye dabao' : 'Mic on — band karne ke liye dabao';", "$('nMic').title = muted ? 'Mic is off. Click to turn it on' : 'Mic is on. Click to turn it off';"),
 # drawer / views
 ("$('bMem').onclick = function () {", "$('bDiary').onclick = function () { drawer('pWork'); };\ndocument.querySelectorAll('[data-go]').forEach(function (a) { a.onclick = function () { showView(a.dataset.go); }; });\n$('bMem').onclick = function () {"),
 ("document.querySelectorAll('#drawer .tabs button[data-pane]').forEach(function (b) { b.classList.toggle",
  "document.querySelectorAll('#drawer .dtabs button[data-pane]').forEach(function (b) { b.classList.toggle"),
 ("document.querySelectorAll('#drawer .tabs button[data-pane]').forEach(function (b) { b.onclick",
  "document.querySelectorAll('#drawer .dtabs button[data-pane]').forEach(function (b) { b.onclick"),
 ("$('gTotal').textContent = tot + ' cheezen';", "$('gTotal').textContent = tot + ' items';"),
 ("$('gKind').textContent = node.hub ? 'Hissa' : 'Node'; $('gInfo').textContent = node.hub ? 'Margus ka ek bara hissa.' : 'Mouse se dekh rahe ho — is ki tafseel Margus se poochh sakte ho.';",
  "$('gKind').textContent = node.hub ? 'Section' : 'Item'; $('gInfo').textContent = node.hub ? 'One of the main parts of Margus.' : 'Ask Anadia or Margus for details about this.';"),
 # clock 12h
 ("function tick() { var d = new Date(); $('clock').textContent = ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2); }",
  "function tick() { $('clock').textContent = new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' }); }"),
 # browsers / muse / hermes
 ("w.onopen = function () { me.status('live'); };", "w.onopen = function () { me.status('Live'); };"),
 ("me.ws = null; me.status('band');", "me.ws = null; me.status('Closed');"),
 ("if (id === 'vHerm' && !hermLoaded) { $('hermSt').textContent = 'chalu ho raha hai...';", "if (id === 'vHerm' && !hermLoaded) { $('hermSt').textContent = 'Starting…';"),
 ("$('hermReload').onclick = function () { hermLoaded = false; $('hermSt').textContent = 'chalu ho raha hai...';", "$('hermReload').onclick = function () { hermLoaded = false; $('hermSt').textContent = 'Starting…';"),
 ("$('museLogin').textContent = !m.sessions.muse.alive ? 'band' : (m.sessions.muse.logged_in ? 'login hai' : 'LOGIN karo');",
  "$('museLogin').textContent = !m.sessions.muse.alive ? 'Closed' : (m.sessions.muse.logged_in ? 'Signed in' : 'Sign in needed');"),
 ("if (m.kind === 'login') $('museLogin').textContent = 'LOGIN karo';", "if (m.kind === 'login') $('museLogin').textContent = 'Sign in needed';"),
 ("$('hermSt').textContent = 'chal raha hai'; } else $('hermSt').textContent = 'nahi chala';", "$('hermSt').textContent = 'Running'; } else $('hermSt').textContent = 'Could not start';"),
 # link status
 ("$('fLink').textContent = '● OFFLINE'; $('fLink').style.color = 'var(--dim)';", "$('fLink').textContent = 'Offline'; $('fLink').style.color = 'var(--fa)';"),
 ("$('fLink').textContent = '● ALL SYSTEMS'; $('fLink').style.color = 'var(--ok)';", "$('fLink').textContent = 'All systems normal'; $('fLink').style.color = 'var(--ok)';"),
 # real voice level -> characters
 ("if (face) face.setLevel(v); if (state === 'speaking') eqSet(v); }", "if (face) face.setLevel(v); window.LV = v; window.LVAT = performance.now(); if (state === 'speaking') eqSet(v); }"),
]
missing = []
for a, b in R:
    if a not in app:
        missing.append(a[:90])
    app = app.replace(a, b)
if missing:
    print("MISSING:\n" + "\n".join(missing)); sys.exit(1)

# ---- 2026-12-08: Desktop control (Doer) + worker brain ----
R2 = [
 ("if (!x) return;\n  if (pend) {", "if (!x) return;\n  if (DESK) { deskGo(x); return; }\n  if (pend) {"),
 ("var inp = $('inp');", """var inp = $('inp');
var DESK = false, DOER = false, PH0 = '';
var TOOLN = { screen_elements: 'Looking at the screen', use_element: 'Clicking', click_at: 'Clicking', type_text: 'Typing',
  press_key: 'Pressing a key', press_hotkey: 'Using a shortcut', scroll_screen: 'Scrolling', open_url: 'Opening a page',
  open_app: 'Opening an app', window_control: 'Arranging windows', web_agent: 'Reading the web', find_files: 'Searching files',
  read_text_file: 'Reading a file', write_text_file: 'Writing a file', recall_memory: 'Remembering', app_know: 'Remembering how',
  muse_ask: 'Asking Muse', wait: 'Waiting for the page', double_click_at: 'Double-clicking', right_click_at: 'Right-clicking',
  drag_to: 'Dragging', mouse: 'Moving the mouse', look_zoom: 'Looking closer', list_windows: 'Checking windows', focus_window: 'Switching window',
  close_app: 'Closing an app', list_folder: 'Opening a folder', find_file: 'Finding a file', open_file: 'Opening a file', create_folder: 'Making a folder',
  copy_file: 'Copying a file', move_file: 'Moving a file', rename_file: 'Renaming', zip_folder: 'Zipping', unzip_file: 'Unzipping',
  get_clipboard: 'Reading the clipboard', set_clipboard: 'Copying text', download_file: 'Downloading', read_webpage: 'Reading a page',
  google_answer: 'Searching Google', whatsapp_message: 'Writing on WhatsApp', volume_control: 'Changing volume', media_control: 'Controlling media',
  run_powershell: 'Checking the system', whatsapp_file: 'Sending a file on WhatsApp', copy_to_usb: 'Copying to USB', send_to_app: 'Writing in an app' };
function deskMode(on) {
  DESK = !!on; $('bDesk').classList.toggle('on', DESK); document.body.classList.toggle('desk', DESK); send({ type: 'desk_mode', on: DESK });
  if (DESK) { PH0 = inp.placeholder; inp.placeholder = 'Tell Margus what to do on your laptop…'; inp.focus(); }
  else if (PH0) inp.placeholder = PH0;
}
function deskGo(g) {
  deskMode(false); bubble('me', g);
  if (!send({ type: 'doer_start', goal: g })) bubble('sys', 'Not connected to Margus yet. This page reconnects on its own once the app is running.');
}
function doerStop() { send({ type: 'doer_stop' }); }
$('bDesk').onclick = function () { if (DOER) { doerStop(); return; } deskMode(!DESK); };
$('nStop').onclick = function (e) { e.stopPropagation(); doerStop(); };
function doer(m) {
  var run = m.status === 'running'; DOER = run;
  $('bDesk').classList.toggle('busy', run); $('bDesk').querySelector('.tip').textContent = run ? 'Stop Margus' : 'Desktop control';
  $('nStop').style.display = run ? '' : 'none';
  $('task').style.display = 'block';
  document.body.classList.toggle('ctl', run);
  if (run) {
    $('nName').textContent = 'Margus';
    $('nState').textContent = 'Controlling your computer' + (m.n ? ' · Step ' + m.n + ' – ' + (TOOLN[m.tool] || m.tool || '') : '');
  } else { $('nName').textContent = CH; setState(state); }
  if (run) {
    window.MW = 1; $('tTitle').textContent = m.goal || 'Task'; $('mtask').textContent = m.goal || 'Working on your screen';
    if (m.n) { $('tNum').textContent = 'Step ' + m.n; $('tStep').textContent = TOOLN[m.tool] || m.tool || ''; $('tFill').style.width = Math.min(92, 6 + m.n * 6) + '%'; }
    else { $('tNum').textContent = ''; $('tStep').textContent = 'Starting' + (m.brain ? ' with ' + m.brain : ''); $('tFill').style.width = '4%'; }
  } else {
    window.MW = 0; if (m.status === 'done') { window.MHAPPY = Date.now() + 3500; $('tFill').style.width = '100%'; }
    $('tNum').textContent = { done: 'Done', needs_user: 'Needs your answer', stopped: 'Stopped', timeout: 'Ran out of time', error: 'Could not finish' }[m.status] || m.status;
    $('tStep').textContent = m.summary || '';
  }
}
function brain(m) {
  var ps = m.providers || [];
  document.querySelectorAll('#brainSeg button').forEach(function (b) {
    var p = ps.filter(function (x) { return x.id === b.dataset.b; })[0] || {};
    b.classList.toggle('on', b.dataset.b === m.provider); b.disabled = !p.ready;
    b.title = p.ready ? (p.label || '') : (p.label || '') + ': available after testing';
  });
  $('brainSt').textContent = 'Using ' + (m.model || m.provider) + '. Claude and OpenAI unlock after testing.';
}
document.querySelectorAll('#brainSeg button').forEach(function (b) { b.onclick = function () { if (!b.disabled) send({ type: 'brain_set', provider: b.dataset.b }); }; });"""),
 ("  $('nState').textContent = t;\n", "  if (!DOER) $('nState').textContent = t;\n"),
 ("applyChar('Anadia');", "applyChar((function(){try{return localStorage.getItem('mgCh')}catch(e){return null}})()||'Anadia');"),
 ("  CH = n; var c = CHARS[n];", "  CH = n; var c = CHARS[n]; try{localStorage.setItem('mgCh', n)}catch(e){}"),
 ("if (pane === 'pSet') send({ type: 'settings_get' });", "if (pane === 'pSet') { send({ type: 'settings_get' }); send({ type: 'brain_get' }); }"),
 ("      case 'task': task(m); break;", "      case 'doer': doer(m); break;\n      case 'brain': brain(m); break;\n      case 'task': task(m); break;"),
]
for a, b in R2:
    if app.count(a) != 1:
        print("R2 MISSING/DUP:", a[:80]); sys.exit(1)
    app = app.replace(a, b)


# 2026-12-09 talkUpd: who=me daaen taraf (pehle har live bubble baen jati thi)
_OLD_TALK = "function talkUpd(m) {\n  if (typeof m.text !== 'string') return;\n  var el = talkEls[m.id];\n  if (!el) { el = document.createElement('div'); el.className = 'b ai'; el.dataset.who = CH; chat.appendChild(el); talkEls[m.id] = el; }\n  el.textContent = m.text; chat.scrollTop = chat.scrollHeight; $('nLine').textContent = m.text;\n  if (m.done) delete talkEls[m.id];\n}"
_NEW_TALK = 'function talkUpd(m) {\n  // 2026-12-09: chat saath saath - app har tukde par POORA jumla bhejta hai; who \'me\' = User (daaen),\n  // warna Anadia/Margus (baen). drop = shor tha, bubble hatao. (User: "meri voice left par aa rahi")\n  if (typeof m.text !== \'string\') return;\n  var el = talkEls[m.id], me = m.who === \'me\';\n  if (m.drop) { if (el) el.remove(); delete talkEls[m.id]; return; }\n  if (!m.text.trim()) return;\n  if (!el) { el = document.createElement(\'div\'); el.className = \'b \' + (me ? \'me\' : \'ai\'); if (!me) el.dataset.who = CH;\n    chat.appendChild(el); talkEls[m.id] = el; while (chat.children.length > 80) chat.firstChild.remove(); }\n  var near = chat.scrollHeight - chat.scrollTop - chat.clientHeight < 140;\n  el.textContent = m.text; if (near) chat.scrollTop = chat.scrollHeight;\n  if (!me) $(\'nLine\').textContent = m.text;\n  el.classList.toggle(\'live\', !m.done);\n  if (m.done) delete talkEls[m.id];\n}'
if app.count(_OLD_TALK) != 1:
    print('TALKUPD MISSING'); sys.exit(1)
app = app.replace(_OLD_TALK, _NEW_TALK)


# 2026-12-10 MARGUS PEHLI MULAQAT: send bahar khulo, profile mango, 'profile' paigham onboarding tak
for _a, _b in (
    ("function connect() {", "window.mgSend = function (o) { return send(o); };\nfunction connect() {"),
    ("send({ type: 'deadlines_get' }); setState('idle'); };", "send({ type: 'profile_get' }); send({ type: 'startup_get' }); setState('idle'); };"),
    ("      case 'settings': settings(m); break;", "      case 'profile': if (window.mgProfile) window.mgProfile(m); break;\n      case 'live_state': if (window.mgLiveState) window.mgLiveState(m); break;\n      case 'startup': if (window.mgStartup) window.mgStartup(m); break;\n      case 'settings': settings(m); break;"),
):
    if app.count(_a) != 1:
        print("ONBOARD MISSING:", _a[:60]); sys.exit(1)
    app = app.replace(_a, _b)

# 2026-12-10 MARGUS SETTINGS SHEET: har paigham sheet tak, character switch bahar, Settings button = nayi sheet
for _a, _b in (
    ("    var m = parse(e.data); if (!m) return;\n    switch (m.type) {", "    var m = parse(e.data); if (!m) return;\n    if (window.mgOnMsg) { try { window.mgOnMsg(m); } catch (_e) {} }\n    switch (m.type) {"),
    ("function pickChar(n) {", "window.mgPickChar = function (n) { pickChar(n); };\nfunction pickChar(n) {"),
    ("send({ type: 'voice', name: CHARS[n].voice })", "send({ type: 'voice', name: n })"),
    ("  if (face) face.setCharacter(c.key);", "  if (face) face.setCharacter(c.key);\n  if (window.mgCharFix) window.mgCharFix();"),
    ("send({ type: 'profile_get' }); send({ type: 'startup_get' });", "send({ type: 'profile_get' }); send({ type: 'startup_get' }); send({ type: 'prefs_get' });"),
    ("FACTS_N = items ? items.length : 0;", "FACTS_N = items ? items.length : 0; window.MG_FACT_KEYS = (items || []).map(function (x) { return String(x.key || '').replace(/[:_]/g, ' '); });"),
    ("    web = createNeuralWeb($('webcv'), { clusters: CL, onPick:", "    web = window.mgWeb = (window.createMindMap || createNeuralWeb)($('webcv'), { clusters: CL, coreName: (document.body.classList.contains('m') ? 'Margus' : ((window.MG_PREFS || {}).char_name || 'Anadia')), onPick:"),
    ("function buildWebLater() { if (web && webWanted) return; if (web) { web.destroy(); web = null; } if (webWanted) { buildWeb(); web.start(); } }",
     "function buildWebLater() { if (web) { web.destroy(); web = window.mgWeb = null; } if (webWanted) { buildWeb(); if (web) web.start(); } }"),
    ("FACTS_N = items ? items.length : 0; window.MG_FACT_KEYS", "FACTS_N = items ? items.length : 0; setTimeout(function () { if (webWanted) buildWebLater(); }, 0); window.MG_FACT_KEYS"),
    ("$('bSet').onclick = function () { drawer(", "$('bSet').onclick = function () { if (window.mgSettings) { drawer(null); window.mgSettings(); return; } drawer("),
):
    if app.count(_a) != 1:
        print("SETTINGS MISSING:", _a[:60], app.count(_a)); sys.exit(1)
    app = app.replace(_a, _b)

# 2026-12-10 NEURAL WEB -> "Margus's mind": saaf hisse (FILES hataya, Muse ke tools nahi, asal naam)
import re as _re
_cl_old = _re.search(r"  var CL = \[\n.*?\n  \];", app, _re.S)
if not _cl_old:
    print("CL MISSING"); sys.exit(1)
app = app[:_cl_old.start()] + (B / "cl_new.txt").read_text(encoding="utf-8") + app[_cl_old.end():]

out = head + roman + "\n" + web + "\n" + chars + app + "\n" + (B / "window_ctl.js").read_text(encoding="utf-8") + "\n" + (B / "onboarding.js").read_text(encoding="utf-8") + "\n" + (B / "settings_sheet.js").read_text(encoding="utf-8") + "\n" + (B / "soch_page.js").read_text(encoding="utf-8") + "\n" + (B / "mind_map.js").read_text(encoding="utf-8") + "\n" + (B / "jobs_page.js").read_text(encoding="utf-8") + "\n" + (B / "stage3d.js").read_text(encoding="utf-8") + "\n</body>\n</html>\n"
# chars must run before the app (setVis, toast) - it does, it comes first.
# 2026-12-14 SAFAI: Muse ka chhupa page head.html se hat gaya - us ke JS hisse bhi band (null par na tootein)
for _a, _b in [
    ("function museLog(kind, text, ts) {", "function museLog(kind, text, ts) { if (!document.getElementById('museLog')) return;"),
    ("$('museAskB').onclick = function () {", "if (false) $('museAskB').onclick = function () {"),
    ("$('museAsk').onkeydown = function (e) {", "if (false) $('museAsk').onkeydown = function (e) {"),
    ("case 'browser_info': if (m.sessions && m.sessions.muse) {", "case 'browser_info': if (false && m.sessions && m.sessions.muse) {"),
    ("case 'muse_ev':", "case 'muse_ev': break; case '__muse_ev_old':"),
]:
    assert out.count(_a) == 1, _a
    out = out.replace(_a, _b)
Path(B / "margus_ui_glass.html").write_text(out, encoding="utf-8")
print("OK", len(out))

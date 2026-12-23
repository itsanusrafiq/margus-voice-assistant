<script>
/* MARGUS JOBS (2026-12-13, Margus 3.0) - Margus dimaag (Claude Opus 5.5) ke bade kaam.
   Nav me "Jobs". Naya kaam dena, har kaam ki halat/kharch/aakhri qadam, sawal par Haan/Nahi/jawab,
   rokna/dobara/folder kholna, schedule, aur Anthropic key. Sawal Home ki chat me bhi card ban kar aata hai. */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var S = function (o) { return window.mgSend && window.mgSend(o); };
  var esc = function (t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var css = document.createElement('style');
  css.textContent = [
    '#mgJobs{position:fixed;inset:0;z-index:2147479100;display:none;align-items:center;justify-content:center;background:rgba(5,5,9,.62);backdrop-filter:blur(8px)}',
    '#mgJobs.on{display:flex}',
    '#mgJobsP{width:min(1040px,95vw);height:min(720px,92vh);display:flex;flex-direction:column;border-radius:22px;overflow:hidden;background:rgba(17,16,24,.96);border:1px solid var(--edge2);box-shadow:0 40px 100px rgba(0,0,0,.55)}',
    '#mgJobsH{display:flex;align-items:center;gap:14px;padding:20px 26px 10px}',
    '#mgJobsH h3{margin:0;font:600 22px/1.2 var(--f)}',
    '#mgJobsH .st{flex:1;color:var(--mu);font-size:13px}#mgJobsH .st b{color:var(--tx);font-weight:600}',
    '#mgJobsH .st i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:7px;background:var(--amb);vertical-align:1px}#mgJobsH .st.ok i{background:var(--ok)}',
    '#mgJobsH button,.mgJb{height:34px;padding:0 13px;border-radius:10px;border:1px solid var(--edge2);background:rgba(255,255,255,.05);color:var(--tx);cursor:pointer;font:500 13px var(--ft)}',
    '.mgJb:hover,#mgJobsH button:hover{border-color:rgba(255,255,255,.3)}.mgJb.pri{background:var(--ch);border-color:transparent;color:#16121e;font-weight:600}.mgJb.warn{color:var(--red);border-color:rgba(248,113,113,.35)}',
    '.mgJb:disabled{opacity:.4;cursor:default}',
    '#mgJobsKey{display:none;margin:0 26px 10px;padding:14px 16px;border-radius:14px;border:1px solid rgba(251,191,36,.35);background:rgba(251,191,36,.06)}',
    '#mgJobsKey.on{display:block}#mgJobsKey p{margin:0 0 10px;color:var(--mu);max-width:80ch}#mgJobsKey p b{color:var(--tx)}',
    '#mgJobsKey .row{display:flex;gap:8px}#mgJobsKey input{flex:1}',
    '.mgJin{height:38px;padding:0 12px;border-radius:10px;border:1px solid var(--edge2);background:rgba(0,0,0,.25);color:var(--tx);font:14px var(--ft);outline:none}.mgJin:focus{border-color:var(--ch)}',
    '#mgJobsNew{display:flex;gap:10px;padding:0 26px 14px}#mgJobsNew textarea{flex:1;height:58px;padding:10px 12px;resize:none;border-radius:12px;border:1px solid var(--edge2);background:rgba(0,0,0,.25);color:var(--tx);font:14px/1.45 var(--ft);outline:none}',
    '#mgJobsNew textarea:focus{border-color:var(--ch)}#mgJobsNew .side{display:flex;flex-direction:column;gap:6px;width:150px}',
    '#mgJobsB{flex:1;display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:22px;padding:0 26px 18px;min-height:0}',
    '#mgJobsB h4{margin:0 0 8px;font:600 13.5px var(--ft);color:var(--mu)}',
    '.mgJcol{overflow:auto;min-height:0;padding-right:6px}',
    '.mgJob{padding:13px 14px;border-radius:14px;border:1px solid var(--edge);margin-bottom:9px;cursor:pointer;background:rgba(255,255,255,.02)}',
    '.mgJob:hover{border-color:var(--edge2)}.mgJob.sel{border-color:var(--ch);background:rgba(255,255,255,.04)}',
    '.mgJob .t{display:flex;gap:10px;align-items:center}.mgJob .t b{flex:1;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
    '.mgChip{font-size:11.5px;padding:3px 9px;border-radius:999px;border:1px solid var(--edge2);color:var(--mu);white-space:nowrap}',
    '.mgChip.working,.mgChip.starting{color:#93C5FD;border-color:rgba(147,197,253,.4)}.mgChip.waiting{color:var(--amb);border-color:rgba(251,191,36,.45)}',
    '.mgChip.done{color:var(--ok);border-color:rgba(70,211,154,.4)}.mgChip.failed,.mgChip.budget{color:var(--red);border-color:rgba(248,113,113,.4)}',
    '.mgJob .l{color:var(--mu);font-size:12.5px;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
    '.mgCost{height:4px;border-radius:3px;background:rgba(255,255,255,.07);margin-top:9px;overflow:hidden}.mgCost i{display:block;height:100%;background:var(--ch)}',
    '.mgJob .c{display:flex;justify-content:space-between;color:var(--fa);font-size:11.5px;margin-top:5px;font-variant-numeric:tabular-nums}',
    '#mgJD .q{padding:14px;border-radius:14px;border:1px solid rgba(251,191,36,.45);background:rgba(251,191,36,.07);margin-bottom:12px}',
    '#mgJD .q p{margin:0 0 10px;font-size:14.5px;line-height:1.5}#mgJD .q .row{display:flex;gap:8px;flex-wrap:wrap}#mgJD .q input{flex:1;min-width:160px}',
    '#mgJD .acts{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}',
    '#mgJD .sum{white-space:pre-wrap;font-size:13.5px;line-height:1.55;padding:12px 14px;border-radius:12px;background:rgba(255,255,255,.03);border:1px solid var(--edge);margin-bottom:12px;max-height:200px;overflow:auto}',
    '.mgJE{display:grid;grid-template-columns:64px 1fr;gap:10px;padding:6px 0;border-bottom:1px solid var(--edge);font-size:12.5px}',
    '.mgJE .tm{color:var(--fa);font-variant-numeric:tabular-nums}.mgJE.k-ask .x,.mgJE.k-blocked .x{color:var(--amb)}.mgJE.k-done .x{color:var(--ok)}.mgJE.k-failed .x{color:var(--red)}.mgJE.k-progress .x{color:var(--tx);font-weight:600}',
    '.mgJE .x{color:var(--mu);word-break:break-word}',
    '.mgJEmpty{color:var(--mu);padding:18px 0;max-width:50ch;line-height:1.55}',
    '#mgJobsF{display:flex;align-items:center;gap:12px;padding:12px 26px;border-top:1px solid var(--edge);color:var(--fa);font-size:12.5px}#mgJobsF span{flex:1}',
    '.mgSch{display:flex;gap:10px;align-items:center;padding:7px 0;border-bottom:1px solid var(--edge);font-size:12.5px}.mgSch b{font-weight:600}.mgSch span{flex:1;color:var(--mu)}',
    '.mgSch button{background:none;border:0;color:var(--fa);cursor:pointer;font-size:14px}.mgSch button:hover{color:var(--red)}',
    /* chat card */
    '.mgJAsk{margin:4px 0;padding:12px 14px;border-radius:14px;border:1px solid rgba(251,191,36,.45);background:rgba(251,191,36,.07);max-width:560px}',
    '.mgJAsk small{display:block;color:var(--amb);font-weight:600;margin-bottom:4px}.mgJAsk p{margin:0 0 10px}.mgJAsk .row{display:flex;gap:8px}',
    '.mgCh{display:flex;gap:10px;align-items:center;padding:8px 0;border-bottom:1px solid var(--edge);font-size:13px}.mgCh b{font-weight:600}.mgCh .pf{font-size:11px;padding:2px 8px;border-radius:999px;border:1px solid var(--edge2);color:var(--mu);text-transform:capitalize}.mgCh .nm{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
    '.mgCh label{display:flex;gap:6px;align-items:center;color:var(--mu);font-size:12px;cursor:pointer}.mgCh button{background:none;border:0;color:var(--fa);cursor:pointer;font-size:13px}.mgCh button:hover{color:var(--tx)}',
    '#mgChF{display:none;padding:10px 0;gap:8px;flex-direction:column}#mgChF.on{display:flex}#mgChF .row{display:flex;gap:8px}#mgChF select,#mgChF input,#mgChF textarea{flex:1;min-width:0}#mgChF textarea{height:56px;padding:8px 10px;resize:none;border-radius:10px;border:1px solid var(--edge2);background:rgba(0,0,0,.25);color:var(--tx);font:13px var(--ft)}',
    '@media (max-width:820px){#mgJobsB{grid-template-columns:1fr}#mgJobsNew{flex-direction:column}#mgJobsNew .side{width:auto;flex-direction:row}}'
  ].join('');
  document.head.appendChild(css);

  var w = document.createElement('div'); w.id = 'mgJobs'; w.setAttribute('role', 'dialog'); w.setAttribute('aria-modal', 'true'); w.setAttribute('aria-label', 'Jobs');
  w.innerHTML = '<div id="mgJobsP">' +
    '<div id="mgJobsH"><h3>Jobs</h3><div class="st" id="mgJSt"><i></i>Checking…</div><button type="button" id="mgJX" aria-label="Close jobs">&#10005;</button></div>' +
    '<div id="mgJobsKey"><p>Margus needs an <b>Anthropic API key</b> to work on big jobs with Claude Opus 5.5. Create one at console.anthropic.com, paste it here. It is locked with Windows encryption on this laptop and never shown again.</p>' +
    '<div class="row"><input class="mgJin" id="mgJKey" type="password" placeholder="sk-ant-..." autocomplete="off" aria-label="Anthropic API key"><button type="button" class="mgJb pri" id="mgJKeyS">Save key</button></div></div>' +
    '<div id="mgJobsNew"><textarea id="mgJGoal" placeholder="Give Margus a job. For example: Build a one-page website for my shop, research the 10 best Urdu YouTube niches, or write 5 short scripts for my channel." aria-label="New job"></textarea>' +
    '<div class="side"><button type="button" class="mgJb pri" id="mgJGo">Start job</button><span style="color:var(--fa);font-size:11.5px" id="mgJBud"></span></div></div>' +
    '<div id="mgJobsB"><div class="mgJcol"><h4>All jobs</h4><div id="mgJL"></div><h4 style="margin-top:16px">Repeating jobs</h4><div id="mgJS"></div>' +
    '<h4 style="margin-top:16px;display:flex;align-items:center">Channels<span style="flex:1"></span><button type="button" class="mgJb" id="mgChAdd" style="height:28px;font-size:12px">Add channel</button></h4>' +
    '<div id="mgChF"><div class="row"><select class="mgJin" id="mgChP" aria-label="Platform"><option value="youtube">YouTube</option><option value="facebook">Facebook</option><option value="instagram">Instagram</option><option value="tiktok">TikTok</option><option value="reddit">Reddit</option><option value="x">X</option></select><input class="mgJin" id="mgChN" placeholder="Channel or page name" aria-label="Channel name"></div>' +
    '<div class="row"><input class="mgJin" id="mgChL" placeholder="Language (e.g. Hindi dub)" aria-label="Language"><input class="mgJin" id="mgChS" placeholder="Schedule (e.g. daily 6pm)" aria-label="Schedule"></div>' +
    '<textarea id="mgChA" placeholder="What this channel is about, its audience and style" aria-label="About"></textarea>' +
    '<div class="row" style="align-items:center"><label style="flex:1;display:flex;gap:8px;align-items:center;color:var(--mu);font-size:12.5px"><input type="checkbox" id="mgChAuto"> Margus may post here without asking each time</label><button type="button" class="mgJb" id="mgChX">Cancel</button><button type="button" class="mgJb pri" id="mgChSave">Save</button></div></div>' +
    '<div id="mgChL2"></div></div>' +
    '<div class="mgJcol" id="mgJD"></div></div>' +
    '<div id="mgJobsF"><span>Margus asks before it sends, posts, buys, logs in, or deletes anything outside its own folder. Each job has a spending limit.</span>' +
    '<label style="display:flex;align-items:center;gap:8px">Limit per job $<input class="mgJin" id="mgJLim" type="number" min="0.2" max="100" step="0.5" style="width:76px;height:32px"></label></div></div>';
  document.body.appendChild(w);

  var ST = { jobs: [], ready: false }, SEL = null;
  var NAMES = { working: 'Working', starting: 'Starting', waiting: 'Needs you', done: 'Done', failed: 'Problem', stopped: 'Stopped', paused: 'Paused', budget: 'Limit reached' };
  function ago(t) { if (!t) return ''; var s = Math.max(0, Date.now() / 1000 - t); return s < 60 ? 'just now' : s < 3600 ? Math.round(s / 60) + ' min ago' : s < 86400 ? Math.round(s / 3600) + ' h ago' : new Date(t * 1000).toLocaleDateString(); }
  function tm(t) { var d = new Date(t * 1000); return ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2); }

  function render() {
    var st = $('mgJSt');
    st.className = 'st' + (ST.ready ? ' ok' : '');
    st.innerHTML = '<i></i>' + (ST.ready ? '<b>Margus brain ready</b>, ' + esc(ST.model || 'Claude Opus 5.5') : esc(ST.why || 'Not ready'));
    $('mgJobsKey').classList.toggle('on', !ST.has_key);
    $('mgJGo').disabled = !ST.ready;
    if (document.activeElement !== $('mgJLim')) $('mgJLim').value = ST.budget || 3;
    $('mgJBud').textContent = 'Limit $' + (+(ST.budget || 3)).toFixed(2) + ' per job';
    var js = ST.jobs || [];
    if (SEL && !js.some(function (j) { return j.id === SEL; })) SEL = null;
    if (!SEL && js.length) SEL = (js.filter(function (j) { return j.status === 'waiting'; })[0] || js[0]).id;
    $('mgJL').innerHTML = js.length ? js.map(function (j) {
      var pct = Math.min(100, Math.round(100 * (j.cost || 0) / (j.budget || 1)));
      return '<div class="mgJob' + (j.id === SEL ? ' sel' : '') + '" data-id="' + esc(j.id) + '" tabindex="0" role="button"><div class="t"><b>' + esc(j.title) + '</b><span class="mgChip ' + esc(j.status) + '">' + (NAMES[j.status] || esc(j.status)) + '</span></div>' +
        '<div class="l">' + esc(j.status === 'waiting' && j.question ? j.question : (j.last || '')) + '</div>' +
        '<div class="mgCost"><i style="width:' + pct + '%"></i></div><div class="c"><span>$' + (+(j.cost || 0)).toFixed(2) + ' of $' + (+(j.budget || 0)).toFixed(2) + '</span><span>' + ago(j.updated) + '</span></div></div>';
    }).join('') : '<div class="mgJEmpty">No jobs yet. Write a job above, or just tell Anadia: "Margus, build me a website for my shop". Big jobs run in the background and Margus tells you when they are done.</div>';
    var sch = ST.schedules || [];
    $('mgJS').innerHTML = sch.length ? sch.map(function (s) { return '<div class="mgSch"><b>' + esc(s.title) + '</b><span>' + esc(s.when) + '</span><button type="button" data-del="' + esc(s.id) + '" aria-label="Remove ' + esc(s.title) + '">&#10005;</button></div>'; }).join('')
      : '<div class="mgJEmpty" style="padding:6px 0">None. Say "har roz subah 9 baje mere channel ke liye 2 short scripts banao" and it repeats by itself.</div>';
    var ch = ST.channels || [];
    $('mgChL2').innerHTML = ch.length ? ch.map(function (c, i) { return '<div class="mgCh"><span class="pf">' + esc(c.platform) + '</span><span class="nm"><b>' + esc(c.name) + '</b>' + (c.language ? ' <span style="color:var(--fa)">' + esc(c.language) + '</span>' : '') + '</span><label><input type="checkbox" data-auto="' + i + '"' + (c.autopost ? ' checked' : '') + '> Auto-post</label><button type="button" data-edit="' + i + '" aria-label="Edit ' + esc(c.name) + '">Edit</button><button type="button" data-delc="' + i + '" aria-label="Remove ' + esc(c.name) + '">&#10005;</button></div>'; }).join('')
      : '<div class="mgJEmpty" style="padding:6px 0">No channels yet. Add your YouTube channels and pages so Margus knows their style. Posting always asks you first unless you turn on Auto-post for that channel.</div>';
    detail();
  }
  function detail() {
    var j = (ST.jobs || []).filter(function (x) { return x.id === SEL; })[0], d = $('mgJD');
    if (!j) { d.innerHTML = '<h4>Details</h4><div class="mgJEmpty">Pick a job to see every step Margus took.</div>'; return; }
    var h = '<h4>' + esc(j.title) + '</h4>';
    if (j.status === 'waiting' && j.question) h += '<div class="q"><p>' + esc(j.question) + '</p><div class="row"><button type="button" class="mgJb pri" data-ans="haan">Yes</button><button type="button" class="mgJb" data-ans="nahi">No</button><input class="mgJin" id="mgJAns" placeholder="Or type an answer"><button type="button" class="mgJb" data-ans="__text">Send</button></div></div>';
    h += '<div class="acts">';
    if (j.status === 'working' || j.status === 'starting' || j.status === 'waiting') h += '<button type="button" class="mgJb warn" data-act="stop">Stop</button>';
    if (j.status === 'paused' || j.status === 'stopped' || j.status === 'failed' || j.status === 'budget') h += '<button type="button" class="mgJb" data-act="resume">Continue</button>';
    h += '<button type="button" class="mgJb" data-act="open">Open folder</button></div>';
    if (j.summary && (j.status === 'done' || j.status === 'failed' || j.status === 'budget')) h += '<div class="sum">' + esc(j.summary) + '</div>';
    h += '<div id="mgJEv"><div class="mgJEmpty">Loading steps…</div></div>';
    d.innerHTML = h;
    S({ type: 'job_events', id: j.id });
  }
  function events(m) {
    if (m.id !== SEL || !$('mgJEv')) return;
    var ev = (m.events || []).slice().reverse();
    $('mgJEv').innerHTML = ev.length ? ev.map(function (e) { return '<div class="mgJE k-' + esc(e.kind) + '"><div class="tm">' + tm(e.t) + '</div><div class="x">' + esc(e.text) + '</div></div>'; }).join('') : '<div class="mgJEmpty">No steps yet.</div>';
  }

  $('mgJL').addEventListener('click', function (e) { var c = e.target.closest('.mgJob'); if (c) { SEL = c.dataset.id; render(); } });
  $('mgJL').addEventListener('keydown', function (e) { var c = e.target.closest('.mgJob'); if (c && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); SEL = c.dataset.id; render(); } });
  $('mgJS').addEventListener('click', function (e) { var b = e.target.closest('[data-del]'); if (b && confirm('Stop repeating this job?')) S({ type: 'schedule_del', id: b.dataset.del }); });
  $('mgJD').addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    if (b.dataset.ans) { var a = b.dataset.ans === '__text' ? ($('mgJAns').value || '').trim() : b.dataset.ans; if (!a) return; S({ type: 'job_answer', id: SEL, answer: a }); b.disabled = true; }
    else if (b.dataset.act === 'stop') { if (confirm('Stop this job? You can continue it later.')) S({ type: 'job_stop', id: SEL }); }
    else if (b.dataset.act === 'resume') S({ type: 'job_resume', id: SEL });
    else if (b.dataset.act === 'open') S({ type: 'job_open', id: SEL });
  });
  $('mgJD').addEventListener('keydown', function (e) { if (e.target.id === 'mgJAns') { e.stopPropagation(); if (e.key === 'Enter') { var x = $('mgJD').querySelector('[data-ans="__text"]'); if (x) x.click(); } } });
  $('mgJGo').onclick = function () { var g = $('mgJGoal').value.trim(); if (g.length < 6) { $('mgJGoal').focus(); return; } S({ type: 'job_start', goal: g }); $('mgJGoal').value = ''; this.disabled = true; var me = this; setTimeout(function () { me.disabled = !ST.ready; }, 1500); };
  $('mgJGoal').addEventListener('keydown', function (e) { e.stopPropagation(); if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) $('mgJGo').click(); });
  $('mgJKey').addEventListener('keydown', function (e) { e.stopPropagation(); if (e.key === 'Enter') $('mgJKeyS').click(); });
  $('mgJKeyS').onclick = function () { var k = $('mgJKey').value.trim(); if (!/^sk-ant-/.test(k)) { alert('That does not look like an Anthropic key. It starts with sk-ant-'); return; } S({ type: 'brain3_key', key: k }); $('mgJKey').value = ''; };
  $('mgJLim').addEventListener('keydown', function (e) { e.stopPropagation(); });
  $('mgJLim').onchange = function () { var v = Math.max(0.2, Math.min(100, parseFloat(this.value) || 3)); this.value = v; S({ type: 'brain3_set', budget: v }); };

  var CH_EDIT = -1;
  function chForm(i) {
    CH_EDIT = i; var c = i >= 0 ? (ST.channels || [])[i] : {};
    $('mgChP').value = c.platform || 'youtube'; $('mgChN').value = c.name || ''; $('mgChL').value = c.language || ''; $('mgChS').value = c.schedule || ''; $('mgChA').value = c.about || ''; $('mgChAuto').checked = !!c.autopost;
    $('mgChF').classList.add('on'); $('mgChN').focus();
  }
  function chSave(list) { ST.channels = list; S({ type: 'channels_set', channels: list }); render(); }
  $('mgChAdd').onclick = function () { chForm(-1); };
  $('mgChX').onclick = function () { $('mgChF').classList.remove('on'); };
  $('mgChSave').onclick = function () {
    var n = $('mgChN').value.trim(); if (!n) { $('mgChN').focus(); return; }
    var c = { platform: $('mgChP').value, name: n, language: $('mgChL').value.trim(), schedule: $('mgChS').value.trim(), about: $('mgChA').value.trim(), autopost: $('mgChAuto').checked };
    if (c.autopost && !confirm('Let Margus post on ' + n + ' without asking each time?\n\nIt will still ask before logging in, following, commenting, messaging, deleting or buying.')) return;
    var list = (ST.channels || []).slice(); if (CH_EDIT >= 0) { c.id = list[CH_EDIT].id; list[CH_EDIT] = c; } else list.push(c);
    $('mgChF').classList.remove('on'); chSave(list);
  };
  ['mgChN', 'mgChL', 'mgChS', 'mgChA'].forEach(function (id) { $(id).addEventListener('keydown', function (e) { e.stopPropagation(); }); });
  $('mgChL2').addEventListener('click', function (e) {
    var t = e.target, list = (ST.channels || []).slice();
    if (t.dataset.edit != null) chForm(+t.dataset.edit);
    else if (t.dataset.delc != null) { if (confirm('Remove ' + list[+t.dataset.delc].name + ' from Margus? (Nothing changes on the platform.)')) { list.splice(+t.dataset.delc, 1); chSave(list); } }
  });
  $('mgChL2').addEventListener('change', function (e) {
    var t = e.target; if (t.dataset.auto == null) return; var list = (ST.channels || []).slice(), c = list[+t.dataset.auto];
    if (t.checked && !confirm('Let Margus post on ' + c.name + ' without asking each time?\n\nIt will still ask before logging in, following, commenting, messaging, deleting or buying.')) { t.checked = false; return; }
    c.autopost = t.checked; chSave(list);
  });
  function open(id) { w.classList.add('on'); if (id) SEL = id; render(); S({ type: 'jobs_get' }); setTimeout(function () { $('mgJGoal').focus(); }, 60); }
  function close() { w.classList.remove('on'); }
  window.mgJobs = open;
  $('mgJX').onclick = close;
  w.addEventListener('mousedown', function (e) { if (e.target === w) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && w.classList.contains('on')) { e.stopPropagation(); close(); } }, true);

  // chat me sawal ka card (Home)
  function askCard(m) {
    var chat = $('chat'); if (!chat) return;
    var old = chat.querySelector('.mgJAsk[data-id="' + m.id + '"]'); if (old) old.remove();
    var c = document.createElement('div'); c.className = 'mgJAsk'; c.dataset.id = m.id;
    c.innerHTML = '<small>Margus needs you: ' + esc(m.title || 'job') + '</small><p>' + esc(m.question) + '</p><div class="row"><button type="button" class="mgJb pri" data-a="haan">Yes</button><button type="button" class="mgJb" data-a="nahi">No</button><button type="button" class="mgJb" data-a="__open">Open job</button></div>';
    c.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b) return;
      if (b.dataset.a === '__open') { open(m.id); return; }
      S({ type: 'job_answer', id: m.id, answer: b.dataset.a }); c.querySelectorAll('button').forEach(function (x) { x.disabled = true; });
    });
    chat.appendChild(c); chat.scrollTop = chat.scrollHeight;
  }

  // nav me "Jobs"
  var addNav = setInterval(function () {
    var nav = document.querySelector('nav.tabsTop'); if (!nav || $('mgJobsBtn')) return;
    var b = document.createElement('button'); b.type = 'button'; b.id = 'mgJobsBtn'; b.textContent = 'Jobs'; b.title = 'Big jobs Margus is working on';
    b.addEventListener('click', function (e) { e.stopPropagation(); open(); });
    var today = $('mgTodayBtn'); if (today) nav.insertBefore(b, today); else nav.appendChild(b);
    clearInterval(addNav); S({ type: 'jobs_get' });
  }, 800);
  function badge() {
    var b = $('mgJobsBtn'); if (!b) return;
    var n = (ST.jobs || []).filter(function (j) { return j.status === 'waiting'; }).length, run = (ST.jobs || []).some(function (j) { return j.status === 'working' || j.status === 'starting'; });
    b.textContent = 'Jobs' + (n ? ' (' + n + ')' : ''); b.classList.toggle('mgBusy', run);
  }
  css.textContent += '#mgJobsBtn.mgBusy::after{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:#93C5FD;margin-left:6px;vertical-align:2px;animation:mgPulse 1.6s infinite}@keyframes mgPulse{50%{opacity:.25}}';

  var prevMsg = window.mgOnMsg;
  window.mgOnMsg = function (m) {
    if (m && typeof m === 'object') {
      if (m.type === 'jobs') { for (var k in m) if (k !== 'type') ST[k] = m[k]; if (w.classList.contains('on')) render(); badge(); }
      else if (m.type === 'job_event' && m.job) {
        var js = ST.jobs || [], i = js.findIndex(function (x) { return x.id === m.job.id; });
        if (i >= 0) js[i] = m.job; else js.unshift(m.job); ST.jobs = js;
        if (w.classList.contains('on')) { if (m.job.id === SEL) S({ type: 'job_events', id: SEL }); render(); }
        badge();
      }
      else if (m.type === 'job_events') events(m);
      else if (m.type === 'job_ask') { askCard(m); S({ type: 'jobs_get' }); }
      else if (m.type === 'job_error') { if (window.toast) window.toast(m.error); }
    }
    if (prevMsg) return prevMsg.apply(this, arguments);
  };
})();
</script>

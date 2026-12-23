<script type="importmap">{"imports":{"three":"/v3d/three.module.js","three/addons/":"/v3d/addons/","@pixiv/three-vrm":"/v3d/three-vrm.module.min.js"}}</script>
<script type="module">
/* 3D character (2026-12-11, v2). User: "Margus ko saath khara nahi karna - jab Anadia ho to Anadia,
   jab Margus ho to Margus, naya character aaye to us hisaab se. Khare khare buddhu lagte hain,
   hilte-julte rahein, sawal aur kaam ke hisaab se harkat karein."
   - Ek waqt me ek character: jo awaaz chal rahi hai (window.CH). Naya character = chars3d me
     "<naam>.vrm" rakh do, khud chalega. Anadia ke 3 libaas: anadia_rose/lavender/sky.vrm.
   - Harkat ki teen tahein: (1) hamesha: saans, jhoolna, wazan ek paon se doosre par, ungliyan
     dheeli, sar ki halki harkat; (2) khali waqt ke kaam: idhar-udhar dekhna, kamar par haath,
     angrai, baal theek karna, haath peeche, haath jode, khushi me jhoomna, chat ki taraf dekhna;
     (3) halat aur baat: sunte waqt jhuk kar sar hilana, sochte waqt thodi par haath, bolte waqt
     haathon se samjhana, kaam (tool) par type karna, aur alfaz par: salam = haath hilana, shukriya =
     dil par haath aur jhukna, ho gaya = jashn, pata nahi = kandhe uchkana, nahi = sar hilana,
     dekho = ishara, sorry = sar jhukana.
   - Home band, notch, ya window chhupi = ruk jata hai. 3D na chale to purana 2D waisa hi. */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';

const $ = id => document.getElementById(id);
const KEY = 'mg3d';
const LOOKS = { rose: 'Rose', lavender: 'Lavender', sky: 'Sky' };
const DEF = { on: true, look: 'auto', place: 'stage', size: 'm' };
let C = Object.assign({}, DEF);
try { Object.assign(C, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) {}
// 2026-12-23 Light mode: 3D band rehta hai jab tak user khud on na kare (C.userOn)
// Light mode jo band kare (liteOff), wahi Light mode hatne par wapas khole; user ki apni pasand (userOn) sab se upar.
if (!C.userOn) {
  if (window.MG_LITE && C.on) { C.on = false; C.liteOff = true; }
  else if (!window.MG_LITE && C.liteOff) { C.on = true; C.liteOff = false; }
}
addEventListener('mglite', e => {
  if (C.userOn) return;
  if (e.detail && C.on) { C.on = false; C.liteOff = true; }
  else if (!e.detail && C.liteOff) { C.on = true; C.liteOff = false; }
  else return;
  saveC(); if (window.mg3dPaint) window.mg3dPaint(); sync();
});
if (!['stage', 'corner', 'center'].includes(C.place)) C.place = 'stage';
delete C.margus;
const saveC = () => { try { localStorage.setItem(KEY, JSON.stringify(C)); } catch (e) {} };
const who = () => window.CH || 'Anadia';
function anadiaLook() {
  if (LOOKS[C.look]) return C.look;
  const p = (window.MG_PREFS || {}).char_look;
  return p === 'lavender' ? 'lavender' : (p === 'sky' || p === 'mint') ? 'sky' : 'rose';
}
const fileFor = n => n === 'Anadia' ? 'anadia_' + anadiaLook() + '.vrm' : String(n).toLowerCase().replace(/[^a-z]+/g, '_').replace(/^_|_$/g, '') + '.vrm';

// ---------- canvas ----------
const css = document.createElement('style');
css.textContent = '#mg3d{position:fixed;pointer-events:none;z-index:15;opacity:0;transition:opacity .7s ease}#mg3d.on{opacity:1}' +
  'body.mg3dstage #vHome .stage{backdrop-filter:none;-webkit-backdrop-filter:none;background:rgba(18,17,26,.86)}body.mg3d .grain{display:none}' +
  'body.mg3d #heroCv{display:none}body.mg3dstage.mg3d .hero .who{visibility:hidden}body.mg3d #chat{padding-right:calc(var(--m3pr,0px) + 22px)}' +
  '#mg3dLoad{position:fixed;z-index:16;pointer-events:none;font:12.5px var(--f,system-ui);color:var(--mu,#aaa);opacity:0;transition:opacity .4s;width:140px;text-align:center}#mg3dLoad.on{opacity:.85}';
document.head.appendChild(css);
const cv = document.createElement('canvas'); cv.id = 'mg3d'; cv.setAttribute('aria-hidden', 'true');
const ld = document.createElement('div'); ld.id = 'mg3dLoad';
document.body.appendChild(cv); document.body.appendChild(ld);

let renderer;
try { renderer = new THREE.WebGLRenderer({ canvas: cv, alpha: true, antialias: true, powerPreference: 'low-power' }); }
catch (e) { console.warn('3D off: WebGL nahi chala', e); }
const scene = new THREE.Scene();
const cam = new THREE.PerspectiveCamera(22, 1, 0.1, 30);
scene.add(new THREE.AmbientLight(0xffffff, 0.6));
const sun = new THREE.DirectionalLight(0xffffff, 1.2); sun.position.set(0.7, 1.8, 2.2); scene.add(sun);
const rim = new THREE.DirectionalLight(0xc8b8ff, 0.7); rim.position.set(-1.4, 1.7, -1.6); scene.add(rim);

let char = null; // { vrm, file, name, st, h }
const stageOn = () => C.on && C.place === 'stage';
function layout() {
  if (!renderer) return;
  document.body.classList.toggle('mg3dstage', stageOn());
  const k = { s: 0.8, m: 1, l: 1.15 }[C.size] || 1;
  const st = $('stage3d'), th = document.querySelector('#vHome .thread');
  let x, y, w, h;
  // 2026-12-14 (jhilmil patti, dobara): canvas ab stage ke ANDAR (absolute) - poori window ke upar tairta
  // alag overlay WebView2 me khadi patti jhilmilata tha. Corner/Center me pehle jaisa body par (fixed).
  const inStage = stageOn() && st && st.offsetWidth;
  const host = inStage ? st : document.body;
  if (cv.parentNode !== host) host.appendChild(cv);
  cv.style.position = inStage ? 'absolute' : 'fixed';
  cv.style.zIndex = inStage ? '1' : '15';
  if (inStage) {
    const R = st.getBoundingClientRect();
    // 2026-12-14 (User: "character aur chat ke beech safed patti blink karti hai"): canvas stage ke poore kinare tak
    // jata tha aur 449x1.25 jaisi aadhi pixel chaurai se kinare par lakeer jhilmilati thi. Ab 10 px andar, 4 ke multiple.
    const IN = 10;
    h = (R.height - 40) * k; w = Math.min(R.width - IN * 2, h * 0.7); x = R.left + (R.width - w) / 2; y = R.bottom - 52 - h;
    if (y < R.top + IN) { h -= R.top + IN - y; y = R.top + IN; }
  } else {
    const R = th && th.offsetWidth ? th.getBoundingClientRect() : { left: 0, top: 0, width: innerWidth, height: innerHeight, bottom: innerHeight };
    if (C.place === 'center') { h = R.height * 0.98 * k; w = Math.min(R.width * 0.5, h * 0.55); x = R.left + (R.width - w) / 2; y = R.bottom - h; }
    else { h = Math.min(430, R.height * 0.66) * k; w = h * 0.5; x = R.left + R.width - w - 6; y = R.bottom - h; }
  }
  w = Math.max(60, Math.floor(w / 4) * 4); h = Math.max(90, Math.floor(h / 4) * 4);   // 1.25 ratio par poore pixel
  if (inStage) {          // stage ke andar: stage ke kone se naap
    const R0 = st.getBoundingClientRect();
    Object.assign(cv.style, { left: Math.round(x - R0.left) + 'px', top: Math.round(y - R0.top) + 'px', width: w + 'px', height: h + 'px' });
  } else Object.assign(cv.style, { left: Math.round(x) + 'px', top: Math.round(y) + 'px', width: w + 'px', height: h + 'px' });
  Object.assign(ld.style, { left: Math.round(x + w / 2 - 70) + 'px', top: Math.round(y + h * 0.5) + 'px' });
  document.documentElement.style.setProperty('--m3pr', (C.on && C.place === 'corner' ? w + 8 : 0) + 'px');
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.25));
  renderer.setSize(w, h, false);
  cam.aspect = w / h; frame();
}
function frame() {
  const tall = (char && char.h) || 1.6, wide = tall * 0.46;
  const tn = Math.tan(THREE.MathUtils.degToRad(cam.fov / 2));
  const dist = Math.max((tall + 0.2) / 2, wide / 2 / cam.aspect) / tn, vh = 2 * dist * tn, cy = vh / 2 - 0.04;
  cam.position.set(0, cy, dist); cam.lookAt(0, cy, 0); cam.updateProjectionMatrix();
}
addEventListener('resize', layout);
setTimeout(() => { if (!window.ResizeObserver) return; const ro = new ResizeObserver(() => layout());
  if ($('stage3d')) ro.observe($('stage3d')); const th = document.querySelector('#vHome .thread'); if (th) ro.observe(th); }, 0);

// ---------- load ----------
const loader = new GLTFLoader(); loader.register(p => new VRMLoaderPlugin(p));
const lookTarget = new THREE.Object3D(); scene.add(lookTarget);
async function load(name, file) {
  ld.textContent = (name === 'Anadia' ? ((window.MG_PREFS || {}).char_name || 'Anadia') : name) + ' is coming…'; ld.classList.add('on');
  const gltf = await loader.loadAsync('/c3d/' + file);
  const vrm = gltf.userData.vrm;
  VRMUtils.removeUnnecessaryVertices(gltf.scene);
  if (VRMUtils.combineSkeletons) VRMUtils.combineSkeletons(gltf.scene);
  VRMUtils.rotateVRM0(vrm);
  vrm.scene.traverse(o => { o.frustumCulled = false; });
  if (vrm.lookAt) vrm.lookAt.target = lookTarget;
  if (char) { scene.remove(char.vrm.scene); VRMUtils.deepDispose(char.vrm.scene); }
  scene.add(vrm.scene);
  const head = vrm.humanoid.getNormalizedBoneNode('head'); vrm.scene.updateMatrixWorld(true);
  const hp = new THREE.Vector3(); if (head) head.getWorldPosition(hp);
  char = { vrm, file, name, st: mkState(), h: Math.max(1.3, (hp.y || 1.45) + 0.24) };
  ld.classList.remove('on'); frame();
  return char;
}
let syncing = false, again = false;
async function sync() {
  if (!renderer) return;
  if (syncing) { again = true; return; }
  syncing = true;
  try {
    layout();
    document.body.classList.toggle('mg3d', !!C.on && !!char);
    if (C.on) {
      const n = who(); let f = fileFor(n);
      if (!char || char.file !== f) {
        try { await load(n, f); } catch (e) { if (f !== fileFor('Anadia')) { f = fileFor('Anadia'); await load('Anadia', f); } else throw e; }
        if (!quietLoad) act(char, 'wave', 2.6); quietLoad = false;
      }
      document.body.classList.add('mg3d');
    }
  } catch (e) { console.warn('3D character load nahi hua', e); ld.classList.remove('on'); document.body.classList.remove('mg3d'); }
  finally { syncing = false; layout(); if (again) { again = false; sync(); } }
}

// ---------- pose ----------
const B = ['hips', 'spine', 'chest', 'neck', 'head', 'leftShoulder', 'rightShoulder', 'leftUpperArm', 'rightUpperArm', 'leftLowerArm', 'rightLowerArm',
  'leftHand', 'rightHand', 'leftUpperLeg', 'rightUpperLeg', 'leftLowerLeg', 'rightLowerLeg', 'leftFoot', 'rightFoot'];
const DOWN = { leftUpperArm: [0.08, 0, -1.22], rightUpperArm: [0.08, 0, 1.22], leftLowerArm: [0, -0.18, -0.08], rightLowerArm: [0, 0.18, 0.08], leftHand: [0, 0, -0.1], rightHand: [0, 0, 0.1] };
function base() { const p = {}; for (const b of B) p[b] = DOWN[b] ? DOWN[b].slice() : [0, 0, 0]; return p; }
function mix(p, b, v, w) { const a = p[b]; for (let i = 0; i < 3; i++) a[i] += (v[i] - a[i]) * w; }
function add(p, b, v, w) { const a = p[b]; for (let i = 0; i < 3; i++) a[i] += v[i] * (w == null ? 1 : w); }
// haathon ke pose (L = baayan, R = dayan, character ke apne hisaab se)
const ARM = {
  waveR: { rightUpperArm: [0, 0.25, 0.12], rightLowerArm: [0, 0, -1.75], rightHand: [0, 0, -0.1] },
  hipL: { leftUpperArm: [0, 0.35, -0.85], leftLowerArm: [0, 0.2, -1.55], leftHand: [0, 0, 0.3] },
  hipR: { rightUpperArm: [0, -0.35, 0.85], rightLowerArm: [0, -0.2, 1.55], rightHand: [0, 0, -0.3] },
  chinR: { rightUpperArm: [0, 0.85, 1.05], rightLowerArm: [0, 2.35, 0], rightHand: [0, 0, -0.35] },
  hairR: { rightUpperArm: [0, 0.5, -0.45], rightLowerArm: [0, 0.4, -2.0], rightHand: [0, 0, -0.2] },
  stretch: { leftUpperArm: [0, 0, 0.72], rightUpperArm: [0, 0, -0.72], leftLowerArm: [0, 0, 0.3], rightLowerArm: [0, 0, -0.3] },
  behind: { leftUpperArm: [0, 0.55, -1.25], rightUpperArm: [0, -0.55, 1.25], leftLowerArm: [0, 0.9, 0], rightLowerArm: [0, -0.9, 0] },
  clasp: { leftUpperArm: [0, -0.45, -1.28], rightUpperArm: [0, 0.45, 1.28], leftLowerArm: [0, -1.05, 0], rightLowerArm: [0, 1.05, 0] },
  type: { leftUpperArm: [0, -0.75, -1.2], rightUpperArm: [0, 0.75, 1.2], leftLowerArm: [0, -1.25, 0], rightLowerArm: [0, 1.25, 0] },
  explainR: { rightUpperArm: [0, 0.55, 1.0], rightLowerArm: [0, 1.25, 0.15], rightHand: [-0.9, 0, 0.1] },
  explainL: { leftUpperArm: [0, -0.55, -1.0], leftLowerArm: [0, -1.25, -0.15], leftHand: [-0.9, 0, -0.1] },
  palms: { leftUpperArm: [0, -0.4, -0.95], rightUpperArm: [0, 0.4, 0.95], leftLowerArm: [0, -1.0, -0.3], rightLowerArm: [0, 1.0, 0.3], leftHand: [-1.0, 0, 0], rightHand: [-1.0, 0, 0] },
  shrug: { leftUpperArm: [0, -0.25, -1.05], rightUpperArm: [0, 0.25, 1.05], leftLowerArm: [0, -1.1, -0.45], rightLowerArm: [0, 1.1, 0.45], leftHand: [-1.1, 0, 0], rightHand: [-1.1, 0, 0], leftShoulder: [0, 0, 0.18], rightShoulder: [0, 0, -0.18] },
  heartR: { rightUpperArm: [0, 0.9, 1.15], rightLowerArm: [0, 1.95, 0], rightHand: [0, 0, -0.2] },
  cheer: { leftUpperArm: [0, -0.3, 0.2], rightUpperArm: [0, 0.3, -0.2], leftLowerArm: [0, 0, 1.45], rightLowerArm: [0, 0, -1.45] },
  pointL: { leftUpperArm: [0, -1.05, -0.35], leftLowerArm: [0, -0.15, 0], leftHand: [0, 0, 0] }
};
function arms(p, name, w) { const a = ARM[name]; if (a) for (const b in a) mix(p, b, a[b], w); }

// ---------- harkatein ----------
const ACT = {
  wave: { len: 2.6, f(p, g, w) { arms(p, 'waveR', w); add(p, 'rightLowerArm', [0, 0, Math.sin(g * 10) * 0.35], w); add(p, 'head', [0, 0, 0.1], w); } },
  nod: { len: 1.3, f(p, g, w) { add(p, 'head', [Math.sin(g * 9) * 0.13, 0, 0], w); } },
  shake: { len: 1.4, f(p, g, w) { add(p, 'head', [0, Math.sin(g * 12) * 0.2, 0], w); } },
  hop: { len: 1.6, f(p, g, w, c) { c.hipY += Math.abs(Math.sin(g * 8)) * 0.045 * w; arms(p, 'cheer', w * 0.6); } },
  shy: { len: 2.4, f(p, g, w) { arms(p, 'clasp', w); add(p, 'head', [0.18, 0.18, 0.12], w); add(p, 'spine', [0.05, 0, 0], w); } },
  droop: { len: 2.6, f(p, g, w) { add(p, 'head', [0.25, 0, 0], w); add(p, 'spine', [0.1, 0, 0], w); arms(p, 'clasp', w * 0.6); } },
  lean: { len: 1.8, f(p, g, w) { add(p, 'spine', [-0.12, 0, 0], w); add(p, 'head', [-0.08, 0, 0], w); arms(p, 'palms', w * 0.7); } },
  tilt: { len: 2.2, f(p, g, w) { add(p, 'head', [0, 0, 0.24], w); arms(p, 'chinR', w * 0.8); } },
  chest: { len: 2.2, f(p, g, w) { add(p, 'spine', [-0.08, 0, 0], w); add(p, 'head', [-0.1, 0, 0], w); arms(p, 'hipL', w); arms(p, 'hipR', w); } },
  bow: { len: 2.4, f(p, g, w) { arms(p, 'heartR', w); add(p, 'spine', [0.22, 0, 0], w); add(p, 'head', [0.15, 0, 0], w); } },
  cheer: { len: 2.2, f(p, g, w, c) { arms(p, 'cheer', w); add(p, 'rightLowerArm', [0, 0, Math.sin(g * 9) * 0.25], w); c.hipY += Math.abs(Math.sin(g * 7)) * 0.035 * w; } },
  shrug: { len: 2.0, f(p, g, w) { arms(p, 'shrug', w); add(p, 'head', [0, 0, 0.16], w); } },
  point: { len: 2.2, f(p, g, w, c) { arms(p, 'pointL', w); add(p, 'head', [0.05, 0.35, 0], w); c.look = [0.9, 1.2]; } },
  sorry: { len: 2.4, f(p, g, w) { arms(p, 'clasp', w); add(p, 'head', [0.22, 0, 0.08], w); add(p, 'spine', [0.12, 0, 0], w); } },
  lookAround: { len: 4.2, f(p, g, w, c) { const s = Math.sin(g / 4.2 * Math.PI * 2); add(p, 'head', [0, s * 0.45, 0], w); add(p, 'neck', [0, s * 0.15, 0], w); c.look = [s * 2.2, 1.3]; } },
  handHip: { len: 5.0, f(p, g, w) { arms(p, 'hipL', w); add(p, 'hips', [0, 0, -0.04], w); add(p, 'head', [0, 0, 0.06], w); } },
  stretch: { len: 3.4, f(p, g, w, c) { arms(p, 'stretch', w); add(p, 'spine', [-0.1, 0, 0], w); add(p, 'head', [-0.15, 0, 0], w); c.ex.relaxed = Math.max(c.ex.relaxed || 0, 0.8 * w); } },
  hair: { len: 3.0, f(p, g, w) { arms(p, 'hairR', w); add(p, 'head', [0.05, -0.1, -0.12], w); } },
  behind: { len: 5.0, f(p, g, w, c) { arms(p, 'behind', w); c.hipY += Math.abs(Math.sin(g * 2.2)) * 0.012 * w; add(p, 'head', [0, 0, Math.sin(g * 1.1) * 0.08], w); } },
  clasp: { len: 4.0, f(p, g, w) { arms(p, 'clasp', w); add(p, 'head', [0.04, 0, 0.1], w); } },
  hum: { len: 4.5, f(p, g, w, c) { add(p, 'hips', [0, 0, Math.sin(g * 3) * 0.05], w); add(p, 'head', [0, 0, Math.sin(g * 3 + 0.6) * 0.12], w); arms(p, 'behind', w * 0.8); c.ex.happy = Math.max(c.ex.happy || 0, 0.45 * w); } },
  peekChat: { len: 3.0, f(p, g, w, c) { add(p, 'head', [0.12, 0.35, 0], w); c.look = [1.6, 0.9]; } },
  think: { len: 3.5, f(p, g, w, c) { arms(p, 'chinR', w); add(p, 'head', [-0.1, 0, -0.12], w); c.look = [-0.6, 2.0]; } },
  explainR: { len: 1.8, f(p, g, w) { arms(p, 'explainR', w); add(p, 'rightLowerArm', [0, Math.sin(g * 4) * 0.15, 0], w); } },
  explainL: { len: 1.8, f(p, g, w) { arms(p, 'explainL', w); add(p, 'leftLowerArm', [0, Math.sin(g * 4) * 0.15, 0], w); } },
  palms: { len: 1.9, f(p, g, w) { arms(p, 'palms', w); } }
};
const IDLE = ['lookAround', 'handHip', 'stretch', 'hair', 'behind', 'clasp', 'hum', 'peekChat', 'lookAround', 'behind'];
const TALK = ['explainR', 'explainL', 'palms', 'explainR', 'nod'];
let clockT = 0;
function act(c, name, len) { if (!c || !ACT[name]) return; c.st.a = name; c.st.aT = clockT; c.st.aLen = len || ACT[name].len; }
const env = (g, len) => { const v = Math.max(0, Math.min(1, g / 0.45, (len - g) / 0.5)); return v * v * (3 - 2 * v); };

// jazbaat (chars_app ke mgEmote se) - chehra + munasib harkat
const EMO = {
  joy: [{ happy: .75 }, 'nod'], laugh: [{ happy: 1 }, 'hop'], love: [{ happy: .6, relaxed: .35 }, 'shy'],
  sad: [{ sad: .85 }, 'droop'], surprised: [{ surprised: .9 }, 'lean'], worried: [{ sad: .45, surprised: .2 }, 'tilt'],
  confused: [{ surprised: .3 }, 'tilt'], annoyed: [{ angry: .7 }, 'shake'], proud: [{ happy: .6 }, 'chest'],
  excited: [{ happy: .9 }, 'cheer'], sleepy: [{ relaxed: .85 }, 'stretch'], wink: [{ happy: .45, blinkLeft: 1 }, 'nod']
};
function emote(name, ms) {
  const e = EMO[name], c = char; if (!c || !e) return;
  c.st.emo = e[0]; c.st.emoUntil = performance.now() + (ms || 2400);
  if (performance.now() > c.st.ctxUntil) act(c, e[1]);
}
const _em = window.mgEmote; window.mgEmote = function (n, ms) { if (_em) _em(n, ms); emote(n, ms); };
const _jem = window.mgJobEmote; window.mgJobEmote = function (n, ms) { if (_jem) _jem(n, ms); if (who() === 'Margus') emote(n, ms); };

// alfaz ke hisaab se harkat
const SAY = [
  ['wave', /\b(salam|salaam|assalam|aoa|hello|helo|hi|hey|hye|khuda ?hafiz|allah ?hafiz|bye|alvida|good ?(morning|evening|night)|subha bakhair|shab bakhair)\b/],
  ['bow', /(shukriya|shukria|thank|jazak|meherbani|meharbani)/],
  ['cheer', /(mubarak|congrat|ho gaya|ho gya|kar diya|kar dia|mukammal|kamyab|zabardast|kamaal|yay|hurray|done!)/],
  ['sorry', /(sorry|maaf|maafi|afsos|ghalti|galti)/],
  ['shrug', /(pata nahi|pata nahin|maloom nahi|maloom nahin|don'?t know|idk|shayad|ya phir)/],
  ['point', /(yeh dekh|ye dekh|dekhiye|dekhein|screen par|neeche dekh|yahan dekh|look here)/],
  ['shake', /^\s*(nahi|nahin|na|no|bilkul nahi)\b/],
  ['nod', /^\s*(haan|han|ji|jee|ji haan|yes|ok|okay|theek|thik|zaroor|bilkul|achha|acha)\b/],
  ['think', /(soch|sochti|sochta|let me think|dekhti hoon|dekhta hoon|check kar|dhoond)/]
];
const USER_SAY = [['wave', SAY[0][1]], ['shy', /(shukriya|thank|good job|shabash|well done|achi ho|achhi ho|pyari|cute|love|pyar)/], ['tilt', /\?\s*$/]];
function sayGesture(txt, mine) {
  const s = String(txt || '').toLowerCase().trim(); if (!s || !char) return null;
  for (const [g, re] of (mine ? USER_SAY : SAY)) if (re.test(s)) { act(char, g); char.st.ctxUntil = performance.now() + ACT[g].len * 1000; return g; }
  return null;
}
let sayT = 0, lastBub = null;
function watchChat() {
  const ch = $('chat'); if (!ch) return setTimeout(watchChat, 1000);
  new MutationObserver(() => { clearTimeout(sayT); sayT = setTimeout(() => {
    const bs = ch.querySelectorAll('.b'); const b = bs[bs.length - 1];
    if (!b || b === lastBub || b.classList.contains('sys')) return; lastBub = b;
    sayGesture((b.textContent || '').slice(0, 160), !b.classList.contains('ai'));
  }, 450); }).observe(ch, { childList: true });
}
watchChat();
let toolAt = 0;
const _om = window.mgOnMsg; window.mgOnMsg = function (m) { if (!m || typeof m !== 'object') return; try { if (m && m.type === 'tool_activity') toolAt = performance.now(); } catch (e) {} if (_om) return _om.apply(this, arguments); };

const EUL = new THREE.Euler(), Q = new THREE.Quaternion();
function mkState() { return { blinkAt: 0, blinkT: -9, emo: null, emoUntil: 0, a: null, aT: 0, aLen: 0, next: 3, talkNext: 0, ctxUntil: 0, ex: {}, mouth: 0, shift: 0, shiftT: 0, shiftTo: 1, look: [0, 1.4] }; }
let mx = 0, my = 0; addEventListener('mousemove', e => { mx = e.clientX / innerWidth - 0.5; my = e.clientY / innerHeight - 0.5; });
let voice = 0, vt = 0, amp = 0;

function animate(c, t, dt, now) {
  const st = c.st, vrm = c.vrm, em = vrm.expressionManager, k = 1 - Math.pow(0.0006, dt);
  const s = document.body.dataset.s || 'idle';
  const working = (window.MW || (window.MWT && Date.now() - window.MWT < 6000) || now - toolAt < 5000) && s !== 'speak';
  const p = base(), ctx = { hipY: 0, look: null, ex: {} };
  // 1) hamesha: saans, jhoolna, wazan badalna
  const br = Math.sin(t * 1.55), sway = Math.sin(t * 0.5);
  if (t > st.shiftT) { st.shiftT = t + 5 + Math.random() * 6; st.shiftTo = -st.shiftTo; }
  st.shift += (st.shiftTo - st.shift) * Math.min(1, dt * 0.9);
  add(p, 'spine', [br * 0.014, 0, sway * 0.012]); add(p, 'chest', [br * 0.012, 0, 0]);
  add(p, 'hips', [0, sway * 0.03, st.shift * 0.035]); add(p, 'spine', [0, 0, -st.shift * 0.03]);
  add(p, 'leftUpperLeg', [0, 0, -st.shift * 0.035]); add(p, 'rightUpperLeg', [0, 0, -st.shift * 0.035]);
  const bent = st.shift > 0 ? 'right' : 'left', amt = Math.abs(st.shift);
  add(p, bent + 'LowerLeg', [amt * 0.12, 0, 0]); add(p, bent + 'UpperLeg', [-amt * 0.06, 0, 0]);
  add(p, 'head', [Math.sin(t * 0.7) * 0.03, Math.sin(t * 0.43) * 0.06, sway * 0.03]);
  add(p, 'leftUpperArm', [0, 0, -br * 0.015]); add(p, 'rightUpperArm', [0, 0, br * 0.015]);
  // 2-3) halat
  if (s === 'listen') { add(p, 'spine', [0.07, 0, 0]); add(p, 'head', [0.04, 0, 0.1]); arms(p, 'clasp', 0.6); if (!st.a && t > st.next) { act(c, 'nod'); st.next = t + 3 + Math.random() * 3; } }
  else if (s === 'think') { if (st.a !== 'think') act(c, 'think', 3.5); }
  else if (s === 'speak') { add(p, 'head', [amp * 0.06 * Math.sin(t * 8), Math.sin(t * 2.1) * 0.05, 0]); if (!st.a && t > st.talkNext) { act(c, TALK[(Math.random() * TALK.length) | 0]); st.talkNext = t + 0.4 + Math.random() * 1.4; } }
  else if (working) {
    if (c.name === 'Margus' || ((t / 6) | 0) % 2) { arms(p, 'type', 0.95); add(p, 'head', [0.22, 0, 0]); add(p, 'spine', [0.08, 0, 0]);
      const tap = Math.sin(t * 14) * 0.05; add(p, 'leftLowerArm', [0, 0, tap]); add(p, 'rightLowerArm', [0, 0, -tap]); ctx.look = [0, 0.6]; }
    else if (!st.a) act(c, 'think', 3);
  }
  else if (!st.a && t > st.next && s !== 'offline') { act(c, IDLE[(Math.random() * IDLE.length) | 0]); st.next = t + 2.5 + Math.random() * 4.5; }
  if (st.a) { const g = t - st.aT; if (g < st.aLen) ACT[st.a].f(p, g, env(g, st.aLen), ctx); else { st.a = null; if (s === 'idle') st.next = Math.max(st.next, t + 1.5 + Math.random() * 2.5); } }
  // haddiyan
  for (const b of B) { const n = vrm.humanoid.getNormalizedBoneNode(b); if (!n) continue; EUL.set(p[b][0], p[b][1], p[b][2]); Q.setFromEuler(EUL); n.quaternion.slerp(Q, k); }
  const hips = vrm.humanoid.getNormalizedBoneNode('hips');
  if (hips) { if (hips.userData.y0 == null) hips.userData.y0 = hips.position.y; hips.position.y += (hips.userData.y0 + ctx.hipY + br * 0.003 - hips.position.y) * k; }
  // ungliyan dheeli
  if (!c.fingers) { c.fingers = []; for (const sd of ['left', 'right']) for (const f of ['Index', 'Middle', 'Ring', 'Little']) for (const j of ['Proximal', 'Intermediate', 'Distal']) {
    const n = vrm.humanoid.getNormalizedBoneNode(sd + f + j); if (n) c.fingers.push([n, sd, f]); } }
  for (const [n, sd, f] of c.fingers) { const cu = { Index: 0.22, Middle: 0.3, Ring: 0.36, Little: 0.42 }[f]; n.rotation.set(0, 0, sd === 'left' ? -cu : cu); }
  // nazar
  const lk = ctx.look || [mx * 1.6, 1.35 - my * 0.8];
  st.look[0] += (lk[0] - st.look[0]) * k * 0.6; st.look[1] += (lk[1] - st.look[1]) * k * 0.6;
  lookTarget.position.set(st.look[0], st.look[1], 2.5);
  if (!em) return;
  // chehra
  const want = { happy: 0, sad: 0, angry: 0, surprised: 0, relaxed: 0, blinkLeft: 0 };
  if (st.emo && now < st.emoUntil) Object.assign(want, st.emo); else st.emo = null;
  for (const n in ctx.ex) want[n] = Math.max(want[n] || 0, ctx.ex[n]);
  if (c.name === 'Margus' && (window.MHAPPY || 0) > Date.now()) want.happy = Math.max(want.happy, 0.7);
  if (s === 'idle' && !st.emo) want.happy = Math.max(want.happy, 0.12);
  for (const n in want) { st.ex[n] = THREE.MathUtils.lerp(st.ex[n] || 0, want[n], k * 0.7); em.setValue(n, st.ex[n]); }
  if (now > st.blinkAt) { st.blinkT = now; st.blinkAt = now + (Math.random() < 0.2 ? 260 : 2200 + Math.random() * 3600); }
  const bd = now - st.blinkT, bl = bd < 150 ? 1 - Math.abs(bd / 75 - 1) : 0;
  em.setValue('blink', Math.min(1, bl * (1 - (st.ex.happy || 0) * 0.6)));
  const m = s === 'speak' || (window.LVAT && now - window.LVAT < 250) ? amp : 0;
  st.mouth += (m - st.mouth) * 0.5;
  em.setValue('aa', Math.min(1, st.mouth * 1.1)); em.setValue('oh', Math.min(0.6, st.mouth * 0.5 * (0.5 + 0.5 * Math.sin(t * 7))));
}

// ---------- chalaana ----------
const clock = new THREE.Clock(); let last = 0, lowBatt = false, seenAt = performance.now(), asleep = false, quietLoad = false;
// Chhupi/minimize window me animation loop ruk jata hai - is liye sone/jaagne ka check alag timer par.
setInterval(() => {
  const now = performance.now();
  if (visible()) { seenAt = now; if (asleep && !syncing) { asleep = false; quietLoad = true; sync(); } }
  else if (char && !asleep && now - seenAt > 60000) sleep3d();
}, 2000);
function sleep3d() {
  try { scene.remove(char.vrm.scene); VRMUtils.deepDispose(char.vrm.scene); } catch (e) {}
  char = null; asleep = true;
  try { renderer.renderLists.dispose(); renderer.info.reset(); } catch (e) {}
}
try { navigator.getBattery && navigator.getBattery().then(b => { const f = () => { lowBatt = !b.charging && b.level < 0.3; };
  f(); b.addEventListener('levelchange', f); b.addEventListener('chargingchange', f); }); } catch (e) {}
function visible() { const home = $('vHome'); return C.on && !document.hidden && !document.body.classList.contains('mini') && (!home || home.classList.contains('on')); }
const STATE_TXT = { idle: 'Ready', listen: 'Listening', think: 'Thinking', speak: 'Speaking', offline: 'Offline', happy: 'Happy' };
function loop(now) {
  requestAnimationFrame(loop);
  if (!renderer) return;
  const vis = visible(); cv.classList.toggle('on', vis && !!char);
  // 2026-12-14 RAM: 1 minute tak nazar na aaye (minimize/notch/doosra page) to character GPU se utaar do;
  // wapas Home par aate hi dobara (1-2 s). Khali Margus ab GPU par character nahi rakhta.
  if (!vis || !char) { clock.getDelta(); return; }
  const s = document.body.dataset.s || 'idle';
  // 2026-12-13 halka: khali = 20 fps, bolna/harkat = 30, Margus peeche (focus nahi) = 8, kam battery = 10
  const busy = s !== 'idle' || !!char.st.a, gap = !document.hasFocus() && s === 'idle' ? 125 : lowBatt ? 100 : busy ? 33 : 66;
  if (now - last < gap) return; last = now;
  const dt = Math.min(clock.getDelta(), 0.1); clockT += dt;
  if (now > vt) { vt = now + 80 + Math.random() * 150; voice = Math.random(); }
  const fresh = window.LVAT && now - window.LVAT < 250;
  amp += ((fresh ? window.LV : (s === 'speak' ? voice * 0.8 : 0)) - amp) * 0.35;
  animate(char, clockT, dt, now); char.vrm.update(dt);
  renderer.render(scene, cam);
  if ($('stN')) {
    const nm = char.name === 'Anadia' ? ((window.MG_PREFS || {}).char_name || 'Anadia') : char.name;
    if ($('stN').textContent !== nm) $('stN').textContent = nm;
    const r = char.name === 'Anadia' ? 'Your assistant' : char.name === 'Margus' ? 'Does the work and talks' : 'Your companion';
    if ($('stR').textContent !== r) $('stR').textContent = r;
    const wk = window.MW || now - toolAt < 5000, tx = wk && s !== 'speak' ? 'Working' : (STATE_TXT[s] || 'Ready');
    if ($('stS').textContent !== tx) $('stS').textContent = tx;
  }
}

// click = jawab
const ray = new THREE.Raycaster(), v2 = new THREE.Vector2();
const POKE = [['joy', 'wave'], ['wink', 'nod'], ['love', 'shy'], ['laugh', 'hop'], ['excited', 'cheer'], ['surprised', 'lean']]; let pi = 0;
addEventListener('pointerdown', e => {
  if (!char || !cv.classList.contains('on')) return;
  const r = cv.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) return;
  if (e.target.closest && e.target.closest('button,a,input,textarea,select,[role=button],#chat .b')) return;
  v2.set((e.clientX - r.left) / r.width * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(v2, cam);
  if (ray.intersectObject(char.vrm.scene, true).length) { const [em, g] = POKE[pi++ % POKE.length]; emote(em, 2000); act(char, g); char.st.ctxUntil = performance.now() + 2000; }
});

// ---------- Settings ----------
function settingsRows() {
  const sec = $('mgS_char'); if (!sec) return false; if ($('m3On')) return true;
  const sg = (id, o) => '<div class="mgSg" id="' + id + '" role="radiogroup">' + o.map(x => '<button type="button" role="radio" data-v="' + x[0] + '">' + x[1] + '</button>').join('') + '</div>';
  const row = (t, d, c, k) => '<div class="mgR" data-k="' + (t + ' ' + d + ' ' + (k || '')).toLowerCase().replace(/"/g, '') + '"><div class="t"><b>' + t + '</b><small>' + d + '</small></div><div class="c">' + c + '</div></div>';
  const onRow = id => row('3D character', 'Show her as a full-body 3D character that moves, reacts and talks. Off shows the small 2D face instead.', '<button type="button" class="mgSw" role="switch" aria-checked="false" id="' + id + '"></button>', '3d vrm body anime on off');
  const lead = sec.querySelector('.lead'); (lead || sec).insertAdjacentHTML(lead ? 'afterend' : 'afterbegin', onRow('m3On'));
  sec.insertAdjacentHTML('beforeend',
    row('Her outfit', 'Auto follows her Look color. Or pick one of her three styles.', sg('m3Look', [['auto', 'Auto'], ['rose', 'Rose'], ['lavender', 'Lavender'], ['sky', 'Sky']]), 'dress clothes wardrobe 3d') +
    row('Where she stands', 'Stage gives her a panel of her own beside the chat. Corner and Center keep the chat wide.', sg('m3Place', [['stage', 'Stage'], ['corner', 'Corner'], ['center', 'Center']]), 'position place side 3d') +
    row('Size', 'How big she looks.', sg('m3Size', [['s', 'Small'], ['m', 'Medium'], ['l', 'Large']]), 'big small 3d') +
    row('Say hello', 'Watch her wave.', '<button type="button" class="mgB" id="m3Wave">Wave</button>', 'test 3d'));
  const look = $('mgS_look'); if (look && !$('m3On2')) { const l2 = look.querySelector('.lead'); (l2 || look).insertAdjacentHTML(l2 ? 'afterend' : 'afterbegin', onRow('m3On2')); }
  const paint = () => {
    const sw = (id, v) => $(id) && $(id).setAttribute('aria-checked', v ? 'true' : 'false');
    const so = (id, v) => $(id).querySelectorAll('button').forEach(b => { const on = b.dataset.v === v; b.classList.toggle('on', on); b.setAttribute('aria-checked', on ? 'true' : 'false'); });
    sw('m3On', C.on); sw('m3On2', C.on); so('m3Look', LOOKS[C.look] ? C.look : 'auto'); so('m3Place', C.place); so('m3Size', C.size);
    ['m3Look', 'm3Place', 'm3Size', 'm3Wave'].forEach(id => { const r = $(id) && $(id).closest('.mgR'); if (r) r.style.opacity = C.on ? '' : '.45'; });
  };
  window.mg3dPaint = paint;
  const ch = (k, v) => { C[k] = v; if (k === 'on') { C.userOn = true; C.liteOff = false; } saveC(); paint(); sync(); };
  $('m3On').onclick = () => ch('on', !C.on); if ($('m3On2')) $('m3On2').onclick = () => ch('on', !C.on);
  [['m3Look', 'look'], ['m3Place', 'place'], ['m3Size', 'size']].forEach(([id, k]) => $(id).addEventListener('click', e => { const b = e.target.closest('button'); if (b) ch(k, b.dataset.v); }));
  $('m3Wave').onclick = () => { if (!C.on) ch('on', true); setTimeout(() => act(char, 'wave'), 300); };
  paint(); return true;
}
if (!settingsRows()) { const iv = setInterval(() => { if (settingsRows()) clearInterval(iv); }, 800); setTimeout(() => clearInterval(iv), 30000); }

// awaaz (Anadia/Margus) ya Look badle to character bhi badle
let lastKey = null; setInterval(() => { const k = C.on + ':' + who() + ':' + anadiaLook(); if (k !== lastKey) { lastKey = k; sync(); } }, 700);
window.mg3d = { get: () => Object.assign({}, C), set: o => { Object.assign(C, o); saveC(); sync(); }, act: n => act(char, n), emote, say: (t, mine) => sayGesture(t, mine), get char() { return char; } };
layout(); requestAnimationFrame(loop);
</script>

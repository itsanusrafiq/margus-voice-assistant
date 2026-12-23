<script>
/* Characters (2026-12-08): Anadia (assistant) and Margus (worker). Drawn live on canvas, ~30 fps,
   paused when the window is hidden, in notch mode, or Home is not open. */
(function(){
'use strict';
const $=id=>document.getElementById(id);
let cur='offline';
function isWorking(){return !!window.MW||(window.MWT&&Date.now()-window.MWT<6000)}
const VIS={idle:[[79,107,255],[180,140,255]],listen:[[47,213,200],[120,240,225]],think:[[110,124,255],[150,200,255]],
 speak:[[255,120,90],[255,170,120]],happy:[[70,211,154],[140,240,190]],offline:[[90,90,104],[150,146,160]]};
window.setVis=function(st){const m={idle:'idle',listening:'listen',thinking:'think',speaking:'speak',offline:'offline'};
 cur=m[st]||'idle';document.body.dataset.s=cur;const v=VIS[cur];
 document.documentElement.style.setProperty('--a1',v[0].join(','));document.documentElement.style.setProperty('--a2',v[1].join(','));};
function toast(t){const e=$('toast');e.textContent=t;e.classList.add('on');clearTimeout(toast._t);toast._t=setTimeout(()=>e.classList.remove('on'),2600)}
window.toast=toast;
/* ---------- Characters: Anadia (assistant, talks) and Margus (worker, does the jobs) ---------- */
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
function mkCanvas(id,w,h){const c=$(id),d=Math.min(devicePixelRatio||1,2);
 c.width=w*d;c.height=h*d;const x=c.getContext('2d');x.scale(d,d);return {c,x,w,h}}
const A=mkCanvas('heroCv',132,132),M=mkCanvas('margusCv',100,100);
let mx=0,my=0;addEventListener('mousemove',e=>{mx=e.clientX/innerWidth-.5;my=e.clientY/innerHeight-.5});
let voice=0,vt=0,amp=0;
const lerp=(a,b,k)=>a+(b-a)*k;
const hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const rgba=(c,a)=>`rgba(${c[0]|0},${c[1]|0},${c[2]|0},${a})`;
function mkEyes(){return {blinkAt:performance.now()+1800,blinkT:-1e4,lx:0,ly:0}}
const ae=mkEyes(),me=mkEyes();
function blinkAmt(e,now){if(now>e.blinkAt){e.blinkT=now;e.blinkAt=now+(Math.random()<.2?240:2400+Math.random()*3600)}
 const d=now-e.blinkT;return d<140?Math.max(.06,Math.abs(d/70-1)):1}
let hopT=-9;function hop(){hopT=performance.now()/1000}
function star(x,cx,cy,r,col){x.fillStyle=col;x.beginPath();for(let i=0;i<8;i++){const a=i*Math.PI/4,rr=i%2?r*.32:r;x.lineTo(cx+Math.cos(a)*rr,cy+Math.sin(a)*rr)}x.closePath();x.fill()}

/* Anadia: a little spirit of light - round head, wispy tail, two petal sprouts.
   2026-12-09 (User: "Anadia me full emotions daal"): kaam ki halat (idle/listen/think/speak) ke OOPAR
   jazbaat ki teh: joy, laugh, love (sharmana), sad, surprised, worried, confused, annoyed, proud,
   excited, sleepy, wink. Har jazbe ki apni aankhein, bhaunwein, munh, rang, haath, jism ki harkat aur
   nishaniyan (aansu, dil, pasina, !, ?, Zzz, rag, sitare). Bolte waqt honth awaaz se hi hilte hain. */
const AP={idle:['#FFE9F6','#BDA2FF','#6E55F0'],listen:['#E8FFFB','#86E6DA','#2E9FB8'],think:['#EEF2FF','#AEBBFF','#5A63E8'],
 speak:['#FFF1E8','#FFB7CB','#E0609A'],happy:['#F3FFEA','#A9ECC2','#3FB585'],desk:['#FFF4E2','#FFCB8E','#E58A2E'],offline:['#E6E4EA','#9C98A8','#55525E']};
const EP={joy:AP.happy,laugh:AP.happy,love:['#FFEFF6','#FFB3D1','#E35D9A'],sad:['#EEF4FF','#9DB6E8','#4A63A8'],
 annoyed:['#FFF0EC','#FFA898','#D9534A'],excited:['#FFF8E1','#FFD36E','#F08A24'],sleepy:['#EEEAF6','#B7AECF','#6E6690'],
 proud:['#FFF7E6','#FFD98A','#D9962A'],worried:['#F3F6FF','#B9C3F0','#6A73C8']};
let ac=AP.idle.map(hex);
/* ---- jazbaat ki halat ---- */
let emo=null,emoUntil=0,emoAt=0,lastAct=performance.now(),wakeUntil=0;
const EMOS=['joy','laugh','love','sad','surprised','worried','confused','annoyed','proud','excited','sleepy','wink'];
window.mgEmote=function(name,ms){if(EMOS.indexOf(name)<0)return;const now=performance.now();
 if(emo!==name){emoAt=now;if(name==='surprised'||name==='excited'||name==='joy')hop()}
 emo=name;emoUntil=now+(ms||4000);lastAct=now};
function activeEmo(now){if(emo&&now<emoUntil)return emo;emo=null;
 if(cur==='offline')return 'sleepy';
 if(now<wakeUntil)return 'surprised';
 if(cur==='idle'&&now-lastAct>150000)return 'sleepy';
 return null}
function arm(x,ax,ay,ang,side){x.save();x.translate(ax,ay);x.rotate(ang);x.fillStyle=rgba(ac[1],1);
 x.beginPath();x.ellipse(side*6,0,8.5,5.2,0,0,6.283);x.fill();x.restore()}
function heart(x,cx,cy,s,col){x.fillStyle=col;x.beginPath();x.moveTo(cx,cy+s*.35);
 x.bezierCurveTo(cx-s*1.1,cy-s*.35,cx-s*.45,cy-s*1.05,cx,cy-s*.45);x.bezierCurveTo(cx+s*.45,cy-s*1.05,cx+s*1.1,cy-s*.35,cx,cy+s*.35);x.fill()}
function drop(x,cx,cy,s,col){x.fillStyle=col;x.beginPath();x.moveTo(cx,cy-s);x.quadraticCurveTo(cx+s*.9,cy+s*.2,cx,cy+s*.75);
 x.quadraticCurveTo(cx-s*.9,cy+s*.2,cx,cy-s);x.fill()}
function glyph(x,ch,cx,cy,sz,col,a){x.save();x.globalAlpha=a==null?1:a;x.fillStyle=col;x.font=`800 ${sz}px system-ui,sans-serif`;
 x.textAlign='center';x.textBaseline='middle';x.lineWidth=Math.max(2,sz*.18);x.strokeStyle='rgba(20,12,40,.85)';x.lineJoin='round';x.strokeText(ch,cx,cy);x.fillText(ch,cx,cy);x.restore()}
function drawAnadia(now){
 const {x,w,h}=A,t=now/1000,s=cur,E=activeEmo(now),sp=s==='speak';x.clearRect(0,0,w,h);
 const pal=(E&&EP[E])||AP[s]||AP.idle,tg=pal.map(hex);for(let i=0;i<3;i++)for(let k=0;k<3;k++)ac[i][k]=lerp(ac[i][k],tg[i][k],.06);
 const ht=t-hopT,hp=ht<.6?Math.sin(ht/.6*Math.PI):0,since=(now-emoAt)/1000;
 // jism ki harkat
 let fy=(reduce?0:Math.sin(t*(E==='sad'||E==='sleepy'?.9:1.5))*4)-hp*14,fx=0;
 if(E==='joy'||s==='happy')fy-=Math.abs(Math.sin(t*5))*5;
 if(E==='excited')fy-=Math.abs(Math.sin(t*8))*6;
 if(E==='laugh'){fy-=Math.abs(Math.sin(t*12))*3;fx=Math.sin(t*22)*1.6}
 if(E==='sad')fy+=5;
 if(E==='annoyed'&&since<.5)fx=Math.sin(t*40)*2.2;
 if(E==='surprised'&&since<.35)fy-=(1-since/.35)*8;
 let lean=s==='listen'?-7:s==='think'?6:mx*7;
 if(E==='confused')lean=11;else if(E==='proud')lean=-5;else if(E==='love')lean=Math.sin(t*2)*7;
 else if(E==='sleepy')lean=7+Math.sin(t*.8)*3;else if(E==='sad')lean=-3;
 const cx=w/2+fx,cy=h*.42+fy,R=Math.min(w,h)*.27;
 // aura
 const gl=x.createRadialGradient(cx,cy,R*.5,cx,cy,Math.min(w,h)*.48);gl.addColorStop(0,rgba(ac[1],E==='sleepy'?.18:.34));gl.addColorStop(1,rgba(ac[1],0));
 x.fillStyle=gl;x.fillRect(0,0,w,h);
 x.save();x.translate(cx,cy);x.rotate(lean*Math.PI/180);x.translate(-cx,-cy);
 // wispy tail
 const swk=E==='excited'?2:E==='sad'||E==='sleepy'?.5:1;
 const sw=(Math.sin(t*1.8*swk)*9+Math.sin(t*3.3*swk)*3),tipY=cy+R*2.05;
 const tgd=x.createLinearGradient(0,cy,0,tipY);tgd.addColorStop(0,rgba(ac[1],.95));tgd.addColorStop(1,rgba(ac[2],0));
 x.fillStyle=tgd;x.beginPath();x.moveTo(cx-R*.86,cy+R*.25);
 x.bezierCurveTo(cx-R*.75,cy+R*1.1,cx+sw*.4-R*.25,tipY-R*.45,cx+sw,tipY);
 x.bezierCurveTo(cx+sw*.4+R*.25,tipY-R*.45,cx+R*.75,cy+R*1.1,cx+R*.86,cy+R*.25);x.closePath();x.fill();
 // petal sprouts (udaas = jhuke, hairan = khade, josh = thirakte)
 [[-1,0],[1,1.3]].forEach(([d,ph])=>{let a=d*.42+Math.sin(t*(E==='excited'?7:2.2)+ph)*.14+(s==='listen'?d*.25:0);
  if(E==='sad'||E==='sleepy')a=d*1.15+Math.sin(t*1.2+ph)*.06;else if(E==='surprised')a=d*.12;else if(E==='annoyed')a=d*.7;
  x.save();x.translate(cx+d*R*.22,cy-R*.9);x.rotate(a);
  const pg=x.createLinearGradient(0,0,0,-R*.5);pg.addColorStop(0,rgba(ac[1],1));pg.addColorStop(1,rgba(ac[0],1));
  x.fillStyle=pg;x.beginPath();x.moveTo(0,0);x.quadraticCurveTo(R*.22,-R*.24,0,-R*.5);x.quadraticCurveTo(-R*.22,-R*.24,0,0);x.fill();x.restore()});
 // soft head
 x.beginPath();for(let i=0;i<=72;i++){const a=i/72*6.283,r=R*(1+.025*Math.sin(3*a+t*2)+.015*Math.sin(5*a-t*3));
  const px=cx+Math.cos(a)*r,py=cy+Math.sin(a)*r*(1+(sp?amp*.035:0));i?x.lineTo(px,py):x.moveTo(px,py)}
 const bg=x.createRadialGradient(cx-R*.35,cy-R*.4,R*.1,cx,cy,R*1.05);
 bg.addColorStop(0,rgba(ac[0],1));bg.addColorStop(.55,rgba(ac[1],1));bg.addColorStop(1,rgba(ac[2],1));
 x.fillStyle=bg;x.fill();x.strokeStyle='rgba(255,255,255,.28)';x.lineWidth=1.2;x.stroke();
 // haath
 let la,ra;
 if(E==='joy'||E==='excited'||s==='happy'){la=-2.3+Math.sin(t*10)*.2;ra=2.3-Math.sin(t*10)*.2}
 else if(E==='laugh'){la=-.5+Math.sin(t*18)*.15;ra=.5-Math.sin(t*18)*.15}
 else if(E==='love'){la=-1.75;ra=1.75}
 else if(E==='sad'||E==='sleepy'){la=.35;ra=-.35}
 else if(E==='surprised'){la=-2.0;ra=2.0}
 else if(E==='worried'){la=-.95+Math.sin(t*6)*.12;ra=.95-Math.sin(t*6)*.12}
 else if(E==='annoyed'){la=-.55;ra=.55}
 else if(E==='proud'){la=.75;ra=-.75}
 else if(E==='confused'){la=-.15;ra=2.5}
 else if(E==='wink'){la=-.15;ra=2.2+Math.sin(t*8)*.25}
 else{la=sp?-.7+Math.sin(t*6)*.55:s==='listen'?-1.3:-.15+Math.sin(t*1.5)*.1;
  ra=sp?.7-Math.sin(t*6+1)*.55:s==='think'?2.6:.15-Math.sin(t*1.5)*.1}
 arm(x,cx-R*.92,cy+R*.38,la,-1);arm(x,cx+R*.92,cy+R*.38,ra,1);
 // aankhein
 let ex=s==='think'?3:Math.max(-3,Math.min(3,mx*10)),ey=s==='think'?-3:Math.max(-2,Math.min(2,my*8));
 if(E==='sad')ey=3;else if(E==='worried')ex=Math.sin(t*2.4)*3;else if(E==='love')ey=1;else if(E==='confused')ex=-2;
 ae.lx=lerp(ae.lx,ex,.12);ae.ly=lerp(ae.ly,ey,.12);
 const bk=blinkAmt(ae,now),k=R/38;
 let eh=(s==='listen'?11.5:s==='think'?8:s==='desk'?6:9.5)*bk*k,ew=(s==='listen'?7.6:7)*k;
 if(E==='surprised'){eh=12.5*Math.max(bk,.5)*k;ew=8.6*k}
 const ink='#22163A',brow='#3A2A5A';
 const eyes=[[cx-13*k,cy+2*k,-1],[cx+13*k,cy+2*k,1]];
 eyes.forEach(([px,py,d])=>{
  const closedArc=(up)=>{x.strokeStyle='#2A1840';x.lineWidth=2.6;x.lineCap='round';x.beginPath();
   if(up)x.arc(px,py+3*k,6*k,Math.PI*1.15,Math.PI*1.85);else x.arc(px,py-3*k,6*k,Math.PI*.15,Math.PI*.85);x.stroke()};
  if(E==='joy'||E==='proud'||(s==='happy'&&!E)){closedArc(true);return}
  if(E==='laugh'){x.strokeStyle='#2A1840';x.lineWidth=2.6;x.lineCap='round';x.lineJoin='round';x.beginPath();
   x.moveTo(px-d*5*k,py-4*k);x.lineTo(px+d*3*k,py);x.lineTo(px-d*5*k,py+4*k);x.stroke();return}
  if(E==='love'){heart(x,px,py+1*k,7.5*k*(1+.08*Math.sin(t*7)),'#E0407A');return}
  if(E==='excited'){star(x,px,py,9*k*(1+.1*Math.sin(t*9)),'#FFB020');x.fillStyle='#fff';x.beginPath();x.arc(px-1.5*k,py-1.5*k,1.6*k,0,6.283);x.fill();return}
  if(E==='wink'&&d>0){closedArc(true);return}
  if(E==='sleepy'){const op=(Math.sin(t*1.3)>.85?2.2:1)*k;x.fillStyle=ink;x.beginPath();x.ellipse(px,py+3*k,ew*.95,op,0,0,6.283);x.fill();
   x.strokeStyle=ink;x.lineWidth=1.6;x.beginPath();x.moveTo(px-ew,py+2.4*k);x.lineTo(px+ew,py+2.4*k);x.stroke();return}
  // aam aankh, kuch jazbon me palak kati hui (clip)
  x.save();
  let cut=null;
  if(E==='annoyed')cut=[py-eh*.15,0];else if(E==='sad')cut=[py-eh*.35,.55];else if(E==='worried')cut=[py-eh*.6,.35];
  if(E==='confused'&&d<0)cut=[py-eh*.1,0];
  if(cut){x.beginPath();const y0=cut[0],sl=cut[1];x.moveTo(px-ew*2,y0+sl*(-ew*2)*d);x.lineTo(px+ew*2,y0+sl*(ew*2)*d);
   x.lineTo(px+ew*2,py+eh*3);x.lineTo(px-ew*2,py+eh*3);x.closePath();x.clip()}
  x.fillStyle=ink;x.beginPath();x.ellipse(px+ae.lx*.4,py+ae.ly*.4,ew,eh,0,0,6.283);x.fill();
  if(eh>3){x.fillStyle='#fff';const hs=E==='sad'||E==='surprised'?1.35:1;
   x.beginPath();x.arc(px+ae.lx-2.4*k,py+ae.ly-3.2*k,2.6*k*hs,0,6.283);x.fill();
   x.globalAlpha=.8;x.beginPath();x.arc(px+ae.lx+2.2*k,py+ae.ly+2.8*k,1.2*k*hs,0,6.283);x.fill();x.globalAlpha=1}
  x.restore()});
 // bhaunwein
 const browL=(px,d,inDy,outDy,lift)=>{x.strokeStyle=brow;x.lineWidth=1.8;x.lineCap='round';const by=cy-11*k-(lift||0)*k;
  x.beginPath();x.moveTo(px-d*6*k,by+inDy*k);x.lineTo(px+d*6*k,by+outDy*k);x.stroke()};
 if(s==='think'&&!E){x.strokeStyle=brow;x.lineWidth=1.6;x.lineCap='round';
  x.beginPath();x.moveTo(cx-19*k,cy-11*k);x.quadraticCurveTo(cx-13*k,cy-14*k,cx-7*k,cy-11*k);x.stroke();
  x.beginPath();x.moveTo(cx+7*k,cy-13*k);x.quadraticCurveTo(cx+13*k,cy-16*k,cx+19*k,cy-12*k);x.stroke()}
 eyes.forEach(([px,,d])=>{
  if(E==='sad'||E==='worried')browL(px,d,-4,1.5);
  else if(E==='annoyed')browL(px,d,3.5,-1.5);
  else if(E==='surprised')browL(px,d,-1,-1,6);
  else if(E==='confused')browL(px,d,d>0?-2:1,d>0?-3:1,d>0?3:0);
  else if(E==='proud')browL(px,d,-1,-1.5,1)});
 // gaal (blush) - sharm me zyada, naraz me laal phoola gaal
 const bA=E==='love'?.85:E==='laugh'?.65:(E==='joy'||s==='happy')?.6:E==='annoyed'?.5:E==='sad'?.18:.36,bS=E==='annoyed'?1.35:E==='love'?1.2:1;
 x.fillStyle=`rgba(255,${E==='annoyed'?90:120},${E==='annoyed'?110:170},${bA})`;
 [[cx-24*k,cy+11*k],[cx+24*k,cy+11*k]].forEach(([px,py])=>{x.beginPath();x.ellipse(px,py,5.5*k*bS,3*k*bS,0,0,6.283);x.fill()});
 // munh
 const mY=cy+14*k;x.fillStyle='#2A1840';x.strokeStyle='#2A1840';x.lineWidth=1.8;x.lineCap='round';
 if(E==='laugh'){const o=(4.5+Math.abs(Math.sin(t*12))*2.5+amp*2)*k;x.beginPath();x.moveTo(cx-6.5*k,mY-1);x.lineTo(cx+6.5*k,mY-1);
  x.quadraticCurveTo(cx+6*k,mY+o,cx,mY+o);x.quadraticCurveTo(cx-6*k,mY+o,cx-6.5*k,mY-1);x.fill();
  x.fillStyle='#FF8FB1';x.beginPath();x.ellipse(cx,mY+o*.7,3.4*k,o*.28,0,0,6.283);x.fill()}
 else if(sp){const o=(1.4+amp*5)*k,wm=E==='sad'?3.6:E==='surprised'?4:4.6;x.beginPath();x.ellipse(cx,mY+1,wm*k,o,0,0,6.283);x.fill();
  x.fillStyle='#FF8FB1';x.beginPath();x.ellipse(cx,mY+1+o*.45,3*k,o*.42,0,0,Math.PI);x.fill();
  if(E==='joy'||E==='excited'||E==='love'||E==='proud'||E==='wink'){x.lineWidth=1.4;x.beginPath();x.arc(cx-wm*k,mY-1*k,2*k,Math.PI*.1,Math.PI*.7);x.stroke();
   x.beginPath();x.arc(cx+wm*k,mY-1*k,2*k,Math.PI*.3,Math.PI*.9);x.stroke()}}
 else if(E==='joy'||E==='excited'||(s==='happy'&&!E)){x.beginPath();x.moveTo(cx-6*k,mY-1);x.quadraticCurveTo(cx,mY+9*k,cx+6*k,mY-1);x.closePath();x.fill()}
 else if(E==='proud'){x.beginPath();x.arc(cx+1*k,mY-4*k,6.5*k,Math.PI*.15,Math.PI*.85);x.stroke()}
 else if(E==='wink'){x.beginPath();x.moveTo(cx-5*k,mY);x.quadraticCurveTo(cx+1*k,mY+5*k,cx+6*k,mY-2.5*k);x.stroke()}
 else if(E==='love'){x.lineWidth=1.6;x.beginPath();x.arc(cx-2.2*k,mY-.5*k,2.2*k,Math.PI*.1,Math.PI*.95);x.stroke();
  x.beginPath();x.arc(cx+2.2*k,mY-.5*k,2.2*k,Math.PI*.05,Math.PI*.9);x.stroke()}
 else if(E==='sad'){x.beginPath();x.arc(cx,mY+5*k,5*k,Math.PI*1.2,Math.PI*1.8);x.stroke()}
 else if(E==='surprised'){x.beginPath();x.ellipse(cx,mY+1.5*k,3.3*k,4.4*k,0,0,6.283);x.fill()}
 else if(E==='worried'){x.lineWidth=1.6;x.beginPath();for(let i=0;i<=12;i++){const xx=cx-6*k+i*k,yy=mY+1.5*k+Math.sin(i*1.3+t*4)*1.2*k;i?x.lineTo(xx,yy):x.moveTo(xx,yy)}x.stroke()}
 else if(E==='confused'){x.beginPath();x.moveTo(cx-4*k,mY+1.5*k);x.quadraticCurveTo(cx,mY-1*k,cx+3*k,mY+1*k);x.quadraticCurveTo(cx+5*k,mY+2.5*k,cx+6*k,mY);x.stroke()}
 else if(E==='annoyed'){x.lineWidth=2;x.beginPath();x.moveTo(cx-3.5*k,mY+1.5*k);x.quadraticCurveTo(cx,mY-.5*k,cx+3.5*k,mY+1.5*k);x.stroke()}
 else if(E==='sleepy'){const y=(Math.sin(t*.7)>.8)?(Math.sin(t*.7)-.8)*5:0;x.beginPath();x.ellipse(cx,mY+1.5*k,(1.8+y*.6)*k,(1.6+y*1.6)*k,0,0,6.283);x.fill()}
 else if(s==='think'){x.beginPath();x.arc(cx+4*k,mY+1,2*k,0,6.283);x.stroke()}
 else if(s==='listen'){x.beginPath();x.ellipse(cx,mY+1,2.2*k,2.8*k,0,0,6.283);x.fill()}
 else {x.beginPath();x.arc(cx,mY-3*k,5*k,Math.PI*.2,Math.PI*.8);x.stroke()}
 // aansu (udaasi) / khushi ke aansu (hansi)
 if(E==='sad'||E==='laugh'){[[cx-13*k,-1],[cx+13*k,1]].forEach(([px,d],i)=>{const p=((t*(E==='sad'?.55:.9))+i*.5)%1;
  drop(x,px+d*7*k+(E==='laugh'?d*2*k:0),cy+6*k+p*14*k,2.6*k,`rgba(120,190,255,${(1-p)*.9})`)})}
 // pasina (pareshani)
 if(E==='worried'){const p=(t*.6)%1;drop(x,cx+R*.78,cy-R*.35+p*8*k,3.2*k,`rgba(150,210,255,${.95-p*.6})`)}
 // ghusse ki rag
 if(E==='annoyed'){const vx=cx+R*.55,vy=cy-R*.62,vs=(4+Math.sin(t*9)*.8)*k;x.strokeStyle='#E5484D';x.lineWidth=2;x.lineCap='round';
  [[-1,-1],[1,-1],[-1,1],[1,1]].forEach(([a,b])=>{x.beginPath();x.moveTo(vx+a*vs*.35,vy+b*vs*.35);x.quadraticCurveTo(vx+a*vs*.4,vy+b*vs*1.05,vx+a*vs*1.05,vy+b*vs*1.05);x.stroke()})}
 x.restore();
 // nishaniyan (sir ke upar)
 if(E==='surprised')glyph(x,'!',cx+R*.95,cy-R*1.05-Math.max(0,.35-since)*20,15*k,'#FFD25A');
 if(E==='confused'){glyph(x,'?',cx+R*.95,cy-R*1.0+Math.sin(t*3)*2,15*k,'#9FB2FF');glyph(x,'?',cx+R*1.3,cy-R*.7+Math.sin(t*3+1)*2,10*k,'#9FB2FF',.7)}
 if(E==='sleepy')for(let i=0;i<3;i++){const p=(t*.35+i/3)%1;glyph(x,'z',cx+R*.7+p*16,cy-R*.8-p*22,(8+p*7)*k/1.2,'#D9CCFF',1-p*.7)}
 if(E==='love')for(let i=0;i<3;i++){const p=(t*.5+i/3)%1;heart(x,cx+Math.sin(t*2+i*2)*R*.9,cy-R*.6-p*R*1.1,(3+2*(1-p))*k,`rgba(255,110,160,${1-p})`)}
 if(E==='joy'||E==='excited'||E==='proud'||s==='think'||(s==='happy'&&!E))for(let i=0;i<3;i++){const a=t*1.2+i*2.1,p=(t*.7+i/3)%1;
  star(x,cx+Math.cos(a)*(R+16),cy-R*.25+Math.sin(a)*R*.6-p*10,3+2*Math.sin(t*5+i),
   (s==='think'&&!E)?`rgba(205,215,255,${1-p})`:E==='excited'?`rgba(255,200,90,${1-p})`:`rgba(255,240,200,${1-p})`)}
}

/* ---- jazbaat kahan se aate hain: Anadia ke apne alfaz, User ki baat, aur kaam ke natije ---- */
const AI_RULES=[
 ['laugh',/(ha ?ha|he ?he|hihi|lol|😂|🤣|hansi aa|mazay?dar|mazaak)/],
 ['love',/(shukriya|shukria|thank|jazak|pyar|pyaar|meri jaan|aap ki meharbani|❤|🥰|sharm)/],
 ['sad',/(afsos|maaf|maafi|sorry|dukh|udaas|nahi ho sak|nahi gaya|nakaam|fail ho|ghalti ho|bura laga)/],
 ['worried',/(masla|khatra|warning|battery kam|dhyan rakh|ehtiyat|careful|problem|error|pareshan|fikar|fikr|thake hue|thake lag|thaka hua|tension|stress|aaram kar)/],
 ['surprised',/(arre|arey|wow|waah? kya|sach me|sach mein|waqai|really|omg|kya baat|haain|haye)/],
 ['excited',/(chalo|shuru karte|zabardast|kamaal|awesome|amazing|maza aa|josh|let'?s go|yay)/],
 ['proud',/(ho gaya|kar diya|tayyar hai|verified|tasdeeq|mukammal|bhej diya|kamyab)/],
 ['joy',/(mubarak|khush|behtareen|bohat acha|bahut acha|great|nice|salaam|assalam|walaikum|khushi)/],
 ['confused',/(samajh nahi|kya matlab|dobara bata|pata nahi|kaun sa|kaunsa|kis ki baat)/],
 ['sleepy',/(shab bakhair|good night|so ja|neend|thak gay|thak gai)/],
 ['wink',/(😉|shararat|mazaak kar raha|mazaak kar rahi)/]];
const ME_RULES=[
 ['love',/(shukriya|shukria|thank|jazak|good job|shabash|well done|achi ho|achhi ho|pyari|cute)/],
 ['laugh',/(ha ?ha|he ?he|lol|😂|🤣)/],
 ['annoyed',/(bakwas|bewaqoof|bewakoof|pagal|chup|ghatiya|bekaar|nikammi|faltu)/],
 ['sad',/(naraz|gussa|disappoint|bura kiya|kharab kiya)/],
 ['surprised',/(arre|wow|sach me|really)/],
 ['sleepy',/(shab bakhair|good night|so ja)/]];
function detect(rules,txt){const s=' '+String(txt||'').toLowerCase()+' ';for(const [e,re] of rules)if(re.test(s))return e;return null}
let dbT=0;
function scan(el){const b=el&&el.closest?el.closest('.b'):null;if(!b||b.classList.contains('sys'))return;
 const ai=b.classList.contains('ai'),txt=(b.textContent||'').slice(-180);
 if(ai&&b.dataset.who&&window.CH&&b.dataset.who!==window.CH)return;
 const e=detect(ai?AI_RULES:ME_RULES,txt);if(e)window.mgEmote(e,ai?4200:3200);else lastAct=performance.now()}
try{new MutationObserver(ms=>{const m=ms[ms.length-1];const n=m.target.nodeType===3?m.target.parentNode:(m.addedNodes[0]||m.target);
 clearTimeout(dbT);dbT=setTimeout(()=>scan(n.nodeType===1?n:n.parentNode),220)}).observe($('chat'),{childList:true,subtree:true,characterData:true})}catch(e){}
try{new MutationObserver(()=>{const v=($('tNum').textContent||'').trim();
 const J=v==='Done'?'proud':(v==='Could not finish'||v==='Ran out of time')?'worried':v==='Needs your answer'?'confused':v==='Stopped'?'sad':null;if(J&&window.mgJobEmote)window.mgJobEmote(J,5000);
 if(v==='Done')window.mgEmote('proud',4500);else if(v==='Could not finish'||v==='Ran out of time')window.mgEmote('worried',4500);
 else if(v==='Needs your answer')window.mgEmote('confused',3500);else if(v==='Stopped')window.mgEmote('sad',2200)})
 .observe($('tNum'),{childList:true,characterData:true,subtree:true})}catch(e){}
// so rahi thi aur koi aaya = chaunk kar jaagna
let prevSleepy=false;setInterval(()=>{const now=performance.now(),sl=!emo&&cur==='idle'&&now-lastAct>150000;
 if(prevSleepy&&!sl&&cur!=='offline')wakeUntil=now+900;prevSleepy=sl},400);
addEventListener('keydown',()=>{lastAct=performance.now()});
const _sv=window.setVis;window.setVis=function(st){if(st&&st!=='idle')lastAct=performance.now();return _sv(st)};

/* Margus: a sturdy little worker with a hard hat and a laptop.
   2026-12-09 (User: "Anadia aur Margus dono me emotions"): wahi 12 jazbaat. Bara chehra (talk=true,
   jab Margus bol raha ho) baat-cheet ke jazbaat dikhata hai; chhota kaam wala Margus kaam ke natije. */
let jobEmo=null,jobUntil=0;
window.mgJobEmote=function(n,ms){jobEmo=n;jobUntil=performance.now()+(ms||4000)};
function drawMargus(now,C,talk){
 const {x,w,h}=C,t=now/1000,s=cur,bits=C.bits||(C.bits=[]);x.clearRect(0,0,w,h);
 const E=talk?activeEmo(now):(jobEmo&&now<jobUntil?jobEmo:null),since=(now-emoAt)/1000;
 const working=talk?s==='think':(s==='think'||s==='desk'||isWorking()),
  happy=(!E&&(s==='happy'||(!talk&&(window.MHAPPY||0)>Date.now())))||E==='joy'||E==='proud'||E==='excited';
 const cx0=w/2,base=h*.8,W2=w*.27,H2=w*.25;
 let bob=working?-Math.abs(Math.sin(t*9))*1.4:Math.sin(t*(E==='sad'||E==='sleepy'?.8:1.3))*1.5;
 let hy=happy?-Math.abs(Math.sin(t*(E==='excited'?8:5)))*(E==='excited'?9:7):0,fx=0;
 if(E==='laugh'){hy=-Math.abs(Math.sin(t*12))*3;fx=Math.sin(t*22)*1.4}
 if(E==='sad')hy=3;
 if(E==='annoyed'&&since<.5)fx=Math.sin(t*40)*2;
 if(E==='surprised'&&since<.35)hy=-(1-since/.35)*8;
 const cx=cx0+fx,cy=h*.5+bob+hy;
 x.fillStyle='rgba(0,0,0,.45)';x.beginPath();x.ellipse(cx0,base+h*.1,W2*.85+hy*.4,3.5,0,0,6.283);x.fill();
 const tilt=E==='confused'?.16:E==='sleepy'?.1+Math.sin(t*.8)*.04:E==='proud'?-.06:E==='love'?Math.sin(t*2)*.08:0;
 x.save();x.translate(cx,cy);x.rotate(tilt);x.translate(-cx,-cy);
 // body (squircle bean)
 const body=new Path2D();for(let i=0;i<=56;i++){const a=i/56*6.283,c=Math.cos(a),sn=Math.sin(a),p=.62,wob=1+.018*Math.sin(3*a+t*3);
  const px=cx+W2*Math.sign(c)*Math.pow(Math.abs(c),p)*wob,py=cy+H2*Math.sign(sn)*Math.pow(Math.abs(sn),p)*wob;i?body.lineTo(px,py):body.moveTo(px,py)}
 const g=x.createRadialGradient(cx-W2*.35,cy-H2*.45,2,cx,cy,W2*1.35);
 g.addColorStop(0,'#BFFFF3');g.addColorStop(.55,'#4CC3C0');g.addColorStop(1,'#1D6A82');
 x.fillStyle=g;x.fill(body);
 const tint={sad:'rgba(80,110,220,.28)',annoyed:'rgba(240,80,70,.22)',love:'rgba(255,110,170,.18)',sleepy:'rgba(120,110,170,.25)'}[E];
 if(tint){x.fillStyle=tint;x.fill(body)}
 x.strokeStyle='rgba(255,255,255,.22)';x.lineWidth=1;x.stroke(body);
 // hard hat (hairat me uchhalta, neend me aankhon par)
 const hatLift=E==='surprised'?-Math.max(0,4-since*6)-2:E==='sleepy'?3.5:E==='sad'?1.5:0;
 const hatY=cy-H2*.62+hatLift,hatRot=E==='sleepy'?.08:E==='proud'?-.08:0;
 x.save();x.translate(cx,hatY);x.rotate(hatRot);x.translate(-cx,-hatY);
 x.fillStyle='#FFC23D';x.beginPath();x.ellipse(cx,hatY,W2*.8,H2*.55,0,Math.PI,0);x.fill();
 x.fillStyle='#E8970F';x.beginPath();x.roundRect(cx-W2*1.02,hatY-1,W2*2.04,5,2.5);x.fill();
 x.fillRect(cx-1.6,hatY-H2*.55,3.2,H2*.55);
 x.fillStyle='rgba(255,255,255,.45)';x.beginPath();x.ellipse(cx-W2*.35,hatY-H2*.3,4,2.4,-.5,0,6.283);x.fill();
 x.restore();
 // eyes
 let tx=working?(s==='desk'?Math.sin(t*1.7)*3:Math.sin(t*.9)*1.2):Math.max(-2.5,Math.min(2.5,mx*8)),ty=working?2.4:Math.max(-2,Math.min(2,my*6));
 if(E==='sad')ty=2.5;else if(E==='worried')tx=Math.sin(t*2.4)*2.5;else if(E==='confused')tx=-2;
 me.lx=lerp(me.lx,tx,.15);me.ly=lerp(me.ly,ty,.15);
 const bk=blinkAmt(me,now),eY=cy+H2*.12,ink='#0E2A33';
 let ew=4.4,eh=6.2*bk*(working&&!E?.8:1);if(E==='surprised'){ew=5.4;eh=7.6*Math.max(bk,.5)}
 [[cx-W2*.33,-1],[cx+W2*.33,1]].forEach(([px,d])=>{
  const arcUp=()=>{x.strokeStyle=ink;x.lineWidth=2.2;x.lineCap='round';x.beginPath();x.arc(px,eY+2,4,Math.PI*1.15,Math.PI*1.85);x.stroke()};
  if(happy&&E!=='excited'){arcUp();return}
  if(E==='laugh'){x.strokeStyle=ink;x.lineWidth=2.2;x.lineCap='round';x.lineJoin='round';x.beginPath();
   x.moveTo(px-d*3.5,eY-3);x.lineTo(px+d*2,eY);x.lineTo(px-d*3.5,eY+3);x.stroke();return}
  if(E==='love'){heart(x,px,eY+.5,5*(1+.08*Math.sin(t*7)),'#E0407A');return}
  if(E==='excited'){star(x,px,eY,6*(1+.1*Math.sin(t*9)),'#FFB020');return}
  if(E==='wink'&&d>0){arcUp();return}
  if(E==='sleepy'){x.strokeStyle=ink;x.lineWidth=1.8;x.lineCap='round';x.beginPath();x.moveTo(px-4,eY+1.5);x.quadraticCurveTo(px,eY+3,px+4,eY+1.5);x.stroke();return}
  x.save();let cut=null;
  if(E==='annoyed')cut=[eY-eh*.15,0];else if(E==='sad')cut=[eY-eh*.35,.55];else if(E==='worried')cut=[eY-eh*.6,.35];
  if(E==='confused'&&d<0)cut=[eY-eh*.1,0];
  if(cut){x.beginPath();x.moveTo(px-ew*2,cut[0]-cut[1]*ew*2*d);x.lineTo(px+ew*2,cut[0]+cut[1]*ew*2*d);x.lineTo(px+ew*2,eY+eh*3);x.lineTo(px-ew*2,eY+eh*3);x.closePath();x.clip()}
  x.fillStyle=ink;x.beginPath();x.ellipse(px+me.lx*.4,eY+me.ly*.4,ew,eh,0,0,6.283);x.fill();
  if(bk>.5){x.fillStyle='#fff';x.beginPath();x.arc(px+me.lx-1.3,eY+me.ly-2,E==='sad'||E==='surprised'?2:1.5,0,6.283);x.fill()}
  x.restore();
  // bhaunwein
  x.strokeStyle=ink;x.lineWidth=1.8;x.lineCap='round';const by=eY-9;
  const bw=(inDy,outDy,lift)=>{x.beginPath();x.moveTo(px-d*1.5,by+inDy-(lift||0));x.lineTo(px+d*5.5,by+outDy-(lift||0));x.stroke()};
  if(E==='sad'||E==='worried')bw(-2.5,1.5);else if(E==='annoyed')bw(2.5,-2);else if(E==='surprised')bw(-1,-1,3);
  else if(E==='confused')(d>0?bw(-2,-3,2):bw(.5,.5));else if(!E&&working)bw(2.5,0)});
 // blush
 const bl={love:.75,laugh:.6,joy:.45,annoyed:.55,proud:.35,excited:.4}[E];
 if(bl){x.fillStyle=E==='annoyed'?`rgba(255,80,90,${bl})`:`rgba(255,130,170,${bl})`;
  [[cx-W2*.62,eY+5],[cx+W2*.62,eY+5]].forEach(([px,py])=>{x.beginPath();x.ellipse(px,py,3.6,2.1,0,0,6.283);x.fill()})}
 // mouth
 x.strokeStyle=ink;x.fillStyle=ink;x.lineWidth=1.7;x.lineCap='round';const mY=eY+9;
 if(E==='laugh'){const o=3.5+Math.abs(Math.sin(t*12))*2+amp*2;x.beginPath();x.moveTo(cx-5,mY-1);x.lineTo(cx+5,mY-1);
  x.quadraticCurveTo(cx+4.5,mY+o,cx,mY+o);x.quadraticCurveTo(cx-4.5,mY+o,cx-5,mY-1);x.fill()}
 else if(talk&&s==='speak'){const o=1.2+amp*4.5;x.beginPath();x.ellipse(cx,mY,E==='sad'?3.2:4,o,0,0,6.283);x.fill()}
 else if(happy||E==='excited'){x.beginPath();x.moveTo(cx-5,mY-1);x.quadraticCurveTo(cx,mY+7,cx+5,mY-1);x.closePath();x.fill()}
 else if(E==='wink'){x.beginPath();x.moveTo(cx-4,mY);x.quadraticCurveTo(cx+1,mY+4,cx+5,mY-2);x.stroke()}
 else if(E==='love'){x.lineWidth=1.5;x.beginPath();x.arc(cx-1.8,mY-.5,1.8,Math.PI*.1,Math.PI*.95);x.stroke();x.beginPath();x.arc(cx+1.8,mY-.5,1.8,Math.PI*.05,Math.PI*.9);x.stroke()}
 else if(E==='sad'){x.beginPath();x.arc(cx,mY+4,4,Math.PI*1.2,Math.PI*1.8);x.stroke()}
 else if(E==='surprised'){x.beginPath();x.ellipse(cx,mY+1,2.6,3.5,0,0,6.283);x.fill()}
 else if(E==='worried'){x.lineWidth=1.5;x.beginPath();for(let i=0;i<=10;i++){const xx=cx-5+i,yy=mY+1+Math.sin(i*1.3+t*4)*1;i?x.lineTo(xx,yy):x.moveTo(xx,yy)}x.stroke()}
 else if(E==='confused'){x.beginPath();x.moveTo(cx-3.5,mY+1);x.quadraticCurveTo(cx,mY-1,cx+2.5,mY+1);x.quadraticCurveTo(cx+4,mY+2,cx+5,mY);x.stroke()}
 else if(E==='annoyed'){x.lineWidth=2;x.beginPath();x.moveTo(cx-3,mY+1.5);x.quadraticCurveTo(cx,mY-.5,cx+3,mY+1.5);x.stroke()}
 else if(E==='sleepy'){const y=(Math.sin(t*.7)>.8)?(Math.sin(t*.7)-.8)*5:0;x.beginPath();x.ellipse(cx,mY+1,1.5+y*.5,1.3+y*1.4,0,0,6.283);x.fill()}
 else if(working){x.beginPath();x.moveTo(cx-3,mY);x.lineTo(cx+3,mY-.6);x.stroke()}
 else{x.beginPath();x.arc(cx,mY-3,4,Math.PI*.2,Math.PI*.8);x.stroke()}
 // aansu / pasina / rag
 if(E==='sad'||E==='laugh')[[cx-W2*.33,-1],[cx+W2*.33,1]].forEach(([px,d],i)=>{const p=((t*(E==='sad'?.55:.9))+i*.5)%1;
  drop(x,px+d*4.5,eY+4+p*11,2,`rgba(120,190,255,${(1-p)*.9})`)});
 if(E==='worried'){const p=(t*.6)%1;drop(x,cx+W2*.95,cy-H2*.2+p*6,2.6,`rgba(150,210,255,${.95-p*.6})`)}
 if(E==='annoyed'){const vx=cx+W2*.62,vy=cy-H2*.15,vs=3.2+Math.sin(t*9)*.6;x.strokeStyle='#E5484D';x.lineWidth=1.8;
  [[-1,-1],[1,-1],[-1,1],[1,1]].forEach(([a,b])=>{x.beginPath();x.moveTo(vx+a*vs*.35,vy+b*vs*.35);x.quadraticCurveTo(vx+a*vs*.4,vy+b*vs*1.05,vx+a*vs*1.05,vy+b*vs*1.05);x.stroke()})}
 if(working&&!E){
  // laptop (back of the screen faces us)
  const lw=W2*1.5,ly=base-2;
  x.fillStyle='#2B2F3A';x.beginPath();x.moveTo(cx-lw*.5,ly);x.lineTo(cx+lw*.5,ly);x.lineTo(cx+lw*.44,ly-H2*.85);x.lineTo(cx-lw*.44,ly-H2*.85);x.closePath();x.fill();
  x.strokeStyle='rgba(255,255,255,.18)';x.stroke();
  x.fillStyle=s==='desk'?'#FFB020':'#7FE3FF';x.globalAlpha=.6+.4*Math.sin(t*3);x.beginPath();x.arc(cx,ly-H2*.42,2.6,0,6.283);x.fill();x.globalAlpha=1;
  x.fillStyle='#3A3F4C';x.beginPath();x.roundRect(cx-lw*.62,ly,lw*1.24,4,2);x.fill();
  [[-1,0],[1,Math.PI]].forEach(([d,ph])=>{x.fillStyle='#4CC3C0';x.beginPath();x.ellipse(cx+d*lw*.42,ly-1-Math.max(0,Math.sin(t*16+ph))*3,5,3.6,0,0,6.283);x.fill()});
  if(Math.random()<.18)bits.push({x:cx+(Math.random()-.5)*lw*.7,y:ly-H2*.9,v:.4+Math.random()*.5,l:1});
 } else {
  // haath - jazbe ke mutabiq
  const pose={joy:[-.9,.9],excited:[-1.2,1.2],proud:[.2,-1.3],surprised:[-1.1,1.1],sad:[.15,.15],sleepy:[.15,.15],
   love:[-.6,.6],worried:[-.45,.45],annoyed:[.55,-.55],confused:[0,-1.2],laugh:[.35,-.35],wink:[0,-1.2]}[E];
  [[-1,0],[1,1]].forEach(([d,i])=>{let up=happy&&d>0&&!E?-H2*.7:0,ang=d*(happy&&d>0&&!E?-.4:.3);
   if(pose){up=pose[i]<0?pose[i]*H2*.6:pose[i]*H2*.2;ang=d*(pose[i]<0?-.5:.3)}
   if(E==='excited'||E==='joy')up+=Math.sin(t*10+i)*1.5;
   x.fillStyle='#3FAEB0';x.beginPath();x.ellipse(cx+d*W2*1.02,cy+H2*.4+up,4.5,6.5,ang,0,6.283);x.fill()});
 }
 x.restore();
 for(let i=bits.length-1;i>=0;i--){const b=bits[i];b.y-=b.v;b.l-=.018;if(b.l<=0){bits.splice(i,1);continue}
  x.fillStyle=s==='desk'?`rgba(255,190,80,${b.l})`:`rgba(127,227,255,${b.l})`;x.fillRect(b.x,b.y,2.2,2.2)}
 if(s==='desk'&&!E){
  const px=cx+W2*1.25+Math.sin(t*1.7)*6,py=cy-H2*.2+Math.cos(t*2.3)*5;
  x.fillStyle='#fff';x.strokeStyle='#1A1005';x.lineWidth=1;x.beginPath();x.moveTo(px,py);x.lineTo(px,py+12);x.lineTo(px+3.4,py+9);x.lineTo(px+6.4,py+14);x.lineTo(px+8,py+13);x.lineTo(px+5.2,py+8.2);x.lineTo(px+9,py+8);x.closePath();x.fill();x.stroke()}
 // sir ke upar nishaniyan
 const topY=cy-H2*1.15;
 if(happy&&(E==='proud'||!E)){const bx=cx+W2*1.05,by=topY;x.fillStyle='#46D39A';x.beginPath();x.arc(bx,by,7,0,6.283);x.fill();
  x.strokeStyle='#06281A';x.lineWidth=2;x.beginPath();x.moveTo(bx-3,by);x.lineTo(bx-.8,by+2.4);x.lineTo(bx+3.4,by-2.4);x.stroke()}
 if(E==='surprised')glyph(x,'!',cx+W2*1.1,topY-Math.max(0,.35-since)*16,13,'#FFD25A');
 if(E==='confused')glyph(x,'?',cx+W2*1.1,topY+Math.sin(t*3)*2,13,'#9FB2FF');
 if(E==='sleepy')for(let i=0;i<3;i++){const p=(t*.35+i/3)%1;glyph(x,'z',cx+W2*.9+p*12,topY-p*16,6+p*6,'#D9CCFF',1-p*.7)}
 if(E==='love')for(let i=0;i<3;i++){const p=(t*.5+i/3)%1;heart(x,cx+Math.sin(t*2+i*2)*W2,topY-p*14+8,2.5+2*(1-p),`rgba(255,110,160,${1-p})`)}
 if(E==='excited'||E==='joy')for(let i=0;i<3;i++){const a=t*1.2+i*2.1,p=(t*.7+i/3)%1;
  star(x,cx+Math.cos(a)*(W2+12),cy-H2*.2+Math.sin(a)*H2*.6-p*8,2.5+1.5*Math.sin(t*5+i),`rgba(255,220,120,${1-p})`)}
}


let clicks=[];const CLICK_EMO=['joy','wink','love','laugh','excited','surprised'];let ci=0;
$('heroCv').onclick=()=>{hop();const now=performance.now();clicks=clicks.filter(c=>now-c<3500);clicks.push(now);
 if(clicks.length>=5){window.mgEmote('annoyed',2400);setTimeout(()=>window.mgEmote('wink',1600),2400);clicks=[];return}
 window.mgEmote(CLICK_EMO[ci++%CLICK_EMO.length],1900)};

let last=0;
function loop(now){
 requestAnimationFrame(loop);
 if(document.hidden||document.body.classList.contains('mini')||!$('vHome').classList.contains('on'))return;
 // 2026-12-13 halka: 3D chal raha ho to bara 2D chhupa hai - sirf Margus card ka chhota icon, 10 fps
 const d3=document.body.classList.contains('mg3d');
 // 2026-12-23 halka: khamoshi me kam frames; Light mode me aur kam
 const lite=document.documentElement.classList.contains('lite'),idle=cur==='idle';
 if(now-last<(d3?100:lite?(idle?150:66):(idle?50:33)))return;last=now;
 if(now>vt){vt=now+80+Math.random()*150;voice=Math.random()}
 const fresh=window.LVAT&&now-window.LVAT<250;
 const target=fresh?window.LV:((cur==='speak'||cur==='listen')?voice*.8:0);
 amp=lerp(amp,target,.3);
 if(!d3){if(window.CH==='Margus'){A.x.clearRect(0,0,A.w,A.h);drawMargus(now,A,true)}else drawAnadia(now);}
 drawMargus(now,M,false);
 const w=isWorking(),hp=(window.MHAPPY||0)>Date.now();
 $('mstate').textContent=hp?'Finished':w?'Working':'Waiting for a job';
}
requestAnimationFrame(loop);
})();
</script>

/* ---------- Characters: Anadia (assistant, talks) and Margus (worker, does the jobs) ---------- */
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
function mkCanvas(id,w,h){const c=$(id),d=Math.min(devicePixelRatio||1,2);
 c.width=w*d;c.height=h*d;const x=c.getContext('2d');x.scale(d,d);return {c,x,w,h}}
const A=mkCanvas('anadia',150,150),M=mkCanvas('margus',104,104);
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

/* Anadia: a little spirit of light - round head, wispy tail, two petal sprouts */
const AP={idle:['#FFE9F6','#BDA2FF','#6E55F0'],listen:['#E8FFFB','#86E6DA','#2E9FB8'],think:['#EEF2FF','#AEBBFF','#5A63E8'],
 speak:['#FFF1E8','#FFB7CB','#E0609A'],happy:['#F3FFEA','#A9ECC2','#3FB585'],desk:['#FFF4E2','#FFCB8E','#E58A2E']};
let ac=AP.idle.map(hex);
function arm(x,ax,ay,ang,side){x.save();x.translate(ax,ay);x.rotate(ang);x.fillStyle=rgba(ac[1],1);
 x.beginPath();x.ellipse(side*6,0,8.5,5.2,0,0,6.283);x.fill();x.restore()}
function drawAnadia(now){
 const {x,w,h}=A,t=now/1000,s=cur;x.clearRect(0,0,w,h);
 const tg=(AP[s]||AP.idle).map(hex);for(let i=0;i<3;i++)for(let k=0;k<3;k++)ac[i][k]=lerp(ac[i][k],tg[i][k],.06);
 const ht=t-hopT,hp=ht<.6?Math.sin(ht/.6*Math.PI):0;
 const fy=(reduce?0:Math.sin(t*1.5)*4)-hp*14-(s==='happy'?Math.abs(Math.sin(t*5))*5:0);
 const lean=s==='listen'?-7:s==='think'?6:mx*7;
 const cx=w/2,cy=h*.42+fy,R=Math.min(w,h)*.27;
 // aura
 const gl=x.createRadialGradient(cx,cy,R*.5,cx,cy,Math.min(w,h)*.48);gl.addColorStop(0,rgba(ac[1],.34));gl.addColorStop(1,rgba(ac[1],0));
 x.fillStyle=gl;x.fillRect(0,0,w,h);
 x.save();x.translate(cx,cy);x.rotate(lean*Math.PI/180);x.translate(-cx,-cy);
 // wispy tail
 const sw=Math.sin(t*1.8)*9+Math.sin(t*3.3)*3,tipY=cy+R*2.05;
 const tgd=x.createLinearGradient(0,cy,0,tipY);tgd.addColorStop(0,rgba(ac[1],.95));tgd.addColorStop(1,rgba(ac[2],0));
 x.fillStyle=tgd;x.beginPath();x.moveTo(cx-R*.86,cy+R*.25);
 x.bezierCurveTo(cx-R*.75,cy+R*1.1,cx+sw*.4-R*.25,tipY-R*.45,cx+sw,tipY);
 x.bezierCurveTo(cx+sw*.4+R*.25,tipY-R*.45,cx+R*.75,cy+R*1.1,cx+R*.86,cy+R*.25);x.closePath();x.fill();
 // petal sprouts
 [[-1,0],[1,1.3]].forEach(([d,ph])=>{const a=d*.42+Math.sin(t*2.2+ph)*.14+(s==='listen'?d*.25:0);
  x.save();x.translate(cx+d*R*.22,cy-R*.9);x.rotate(a);
  const pg=x.createLinearGradient(0,0,0,-R*.5);pg.addColorStop(0,rgba(ac[1],1));pg.addColorStop(1,rgba(ac[0],1));
  x.fillStyle=pg;x.beginPath();x.moveTo(0,0);x.quadraticCurveTo(R*.22,-R*.24,0,-R*.5);x.quadraticCurveTo(-R*.22,-R*.24,0,0);x.fill();x.restore()});
 // soft head
 x.beginPath();for(let i=0;i<=72;i++){const a=i/72*6.283,r=R*(1+.025*Math.sin(3*a+t*2)+.015*Math.sin(5*a-t*3));
  const px=cx+Math.cos(a)*r,py=cy+Math.sin(a)*r*(1+(s==='speak'?amp*.035:0));i?x.lineTo(px,py):x.moveTo(px,py)}
 const bg=x.createRadialGradient(cx-R*.35,cy-R*.4,R*.1,cx,cy,R*1.05);
 bg.addColorStop(0,rgba(ac[0],1));bg.addColorStop(.55,rgba(ac[1],1));bg.addColorStop(1,rgba(ac[2],1));
 x.fillStyle=bg;x.fill();x.strokeStyle='rgba(255,255,255,.28)';x.lineWidth=1.2;x.stroke();
 // little arms
 const sp=s==='speak';
 arm(x,cx-R*.92,cy+R*.38,sp?-.7+Math.sin(t*6)*.55:s==='happy'?-2.3+Math.sin(t*10)*.2:s==='listen'?-1.3:-.15+Math.sin(t*1.5)*.1,-1);
 arm(x,cx+R*.92,cy+R*.38,sp?.7-Math.sin(t*6+1)*.55:s==='happy'?2.3-Math.sin(t*10)*.2:s==='think'?2.6:.15-Math.sin(t*1.5)*.1,1);
 // eyes
 const ex=s==='think'?3:Math.max(-3,Math.min(3,mx*10)),ey=s==='think'?-3:Math.max(-2,Math.min(2,my*8));
 ae.lx=lerp(ae.lx,ex,.12);ae.ly=lerp(ae.ly,ey,.12);
 const bk=blinkAmt(ae,now),k=R/38;
 const eh=(s==='listen'?11.5:s==='think'?8:s==='desk'?6:9.5)*bk*k,ew=(s==='listen'?7.6:7)*k;
 [[cx-13*k,cy+2*k],[cx+13*k,cy+2*k]].forEach(([px,py])=>{
  if(s==='happy'){x.strokeStyle='#2A1840';x.lineWidth=2.6;x.lineCap='round';x.beginPath();x.arc(px,py+3*k,6*k,Math.PI*1.15,Math.PI*1.85);x.stroke();return}
  x.fillStyle='#22163A';x.beginPath();x.ellipse(px+ae.lx*.4,py+ae.ly*.4,ew,eh,0,0,6.283);x.fill();
  if(eh>3){x.fillStyle='#fff';x.beginPath();x.arc(px+ae.lx-2.4*k,py+ae.ly-3.2*k,2.6*k,0,6.283);x.fill();
   x.globalAlpha=.8;x.beginPath();x.arc(px+ae.lx+2.2*k,py+ae.ly+2.8*k,1.2*k,0,6.283);x.fill();x.globalAlpha=1}});
 if(s==='think'){x.strokeStyle='#3A2A5A';x.lineWidth=1.6;x.lineCap='round';
  x.beginPath();x.moveTo(cx-19*k,cy-11*k);x.quadraticCurveTo(cx-13*k,cy-14*k,cx-7*k,cy-11*k);x.stroke();
  x.beginPath();x.moveTo(cx+7*k,cy-13*k);x.quadraticCurveTo(cx+13*k,cy-16*k,cx+19*k,cy-12*k);x.stroke()}
 // blush
 x.fillStyle=`rgba(255,120,170,${s==='happy'?.6:.36})`;[[cx-24*k,cy+11*k],[cx+24*k,cy+11*k]].forEach(([px,py])=>{x.beginPath();x.ellipse(px,py,5.5*k,3*k,0,0,6.283);x.fill()});
 // mouth
 const mY=cy+14*k;x.fillStyle='#2A1840';x.strokeStyle='#2A1840';x.lineWidth=1.8;x.lineCap='round';
 if(sp){const o=(1.4+amp*5)*k;x.beginPath();x.ellipse(cx,mY+1,4.6*k,o,0,0,6.283);x.fill();
  x.fillStyle='#FF8FB1';x.beginPath();x.ellipse(cx,mY+1+o*.45,3*k,o*.42,0,0,Math.PI);x.fill()}
 else if(s==='happy'){x.beginPath();x.moveTo(cx-6*k,mY-1);x.quadraticCurveTo(cx,mY+9*k,cx+6*k,mY-1);x.closePath();x.fill()}
 else if(s==='think'){x.beginPath();x.arc(cx+4*k,mY+1,2*k,0,6.283);x.stroke()}
 else if(s==='listen'){x.beginPath();x.ellipse(cx,mY+1,2.2*k,2.8*k,0,0,6.283);x.fill()}
 else {x.beginPath();x.arc(cx,mY-3*k,5*k,Math.PI*.2,Math.PI*.8);x.stroke()}
 x.restore();
 // sparkles
 if(s==='happy'||s==='think')for(let i=0;i<3;i++){const a=t*1.2+i*2.1,p=(t*.7+i/3)%1;
  star(x,cx+Math.cos(a)*(R+16),cy-R*.25+Math.sin(a)*R*.6-p*10,3+2*Math.sin(t*5+i),
   s==='happy'?`rgba(255,240,200,${1-p})`:`rgba(205,215,255,${1-p})`)}
}

/* Margus: a sturdy little worker with a hard hat and a laptop */
const bits=[];
function drawMargus(now){
 const {x,w,h}=M,t=now/1000,s=cur;x.clearRect(0,0,w,h);
 const working=s==='think'||s==='desk'||document.body.dataset.mw==='1',happy=s==='happy';
 const cx=w/2,base=h*.8,W2=w*.27,H2=w*.25;
 const bob=working?-Math.abs(Math.sin(t*9))*1.4:Math.sin(t*1.3)*1.5,hy=happy?-Math.abs(Math.sin(t*5))*7:0;
 const cy=h*.5+bob+hy;
 x.fillStyle='rgba(0,0,0,.45)';x.beginPath();x.ellipse(cx,base+h*.1,W2*.85+hy*.4,3.5,0,0,6.283);x.fill();
 // body (squircle bean)
 x.beginPath();for(let i=0;i<=56;i++){const a=i/56*6.283,c=Math.cos(a),sn=Math.sin(a),p=.62,wob=1+.018*Math.sin(3*a+t*3);
  const px=cx+W2*Math.sign(c)*Math.pow(Math.abs(c),p)*wob,py=cy+H2*Math.sign(sn)*Math.pow(Math.abs(sn),p)*wob;i?x.lineTo(px,py):x.moveTo(px,py)}
 const g=x.createRadialGradient(cx-W2*.35,cy-H2*.45,2,cx,cy,W2*1.35);
 g.addColorStop(0,'#BFFFF3');g.addColorStop(.55,'#4CC3C0');g.addColorStop(1,'#1D6A82');
 x.fillStyle=g;x.fill();x.strokeStyle='rgba(255,255,255,.22)';x.lineWidth=1;x.stroke();
 // hard hat
 const hatY=cy-H2*.62;
 x.fillStyle='#FFC23D';x.beginPath();x.ellipse(cx,hatY,W2*.8,H2*.55,0,Math.PI,0);x.fill();
 x.fillStyle='#E8970F';x.beginPath();x.roundRect(cx-W2*1.02,hatY-1,W2*2.04,5,2.5);x.fill();
 x.fillRect(cx-1.6,hatY-H2*.55,3.2,H2*.55);
 x.fillStyle='rgba(255,255,255,.45)';x.beginPath();x.ellipse(cx-W2*.35,hatY-H2*.3,4,2.4,-.5,0,6.283);x.fill();
 // eyes
 const tx=working?(s==='desk'?Math.sin(t*1.7)*3:Math.sin(t*.9)*1.2):Math.max(-2.5,Math.min(2.5,mx*8)),ty=working?2.4:Math.max(-2,Math.min(2,my*6));
 me.lx=lerp(me.lx,tx,.15);me.ly=lerp(me.ly,ty,.15);
 const bk=blinkAmt(me,now),eY=cy+H2*.12;
 [[cx-W2*.33,-1],[cx+W2*.33,1]].forEach(([px,d])=>{
  if(happy){x.strokeStyle='#0E2A33';x.lineWidth=2.2;x.lineCap='round';x.beginPath();x.arc(px,eY+2,4,Math.PI*1.15,Math.PI*1.85);x.stroke();return}
  x.fillStyle='#0E2A33';x.beginPath();x.ellipse(px+me.lx*.4,eY+me.ly*.4,4.4,6.2*bk*(working?.8:1),0,0,6.283);x.fill();
  if(bk>.5){x.fillStyle='#fff';x.beginPath();x.arc(px+me.lx-1.3,eY+me.ly-2,1.5,0,6.283);x.fill()}
  if(working){x.strokeStyle='#0E2A33';x.lineWidth=1.8;x.lineCap='round';x.beginPath();x.moveTo(px+d*5.5,eY-9);x.lineTo(px-d*3.5,eY-6.5);x.stroke()}});
 // mouth
 x.strokeStyle='#0E2A33';x.fillStyle='#0E2A33';x.lineWidth=1.7;x.lineCap='round';const mY=eY+9;
 if(happy){x.beginPath();x.moveTo(cx-5,mY-1);x.quadraticCurveTo(cx,mY+7,cx+5,mY-1);x.closePath();x.fill()}
 else if(working){x.beginPath();x.moveTo(cx-3,mY);x.lineTo(cx+3,mY-.6);x.stroke()}
 else{x.beginPath();x.arc(cx,mY-3,4,Math.PI*.2,Math.PI*.8);x.stroke()}
 if(working){
  // laptop (back of the screen faces us)
  const lw=W2*1.5,ly=base-2;
  x.fillStyle='#2B2F3A';x.beginPath();x.moveTo(cx-lw*.5,ly);x.lineTo(cx+lw*.5,ly);x.lineTo(cx+lw*.44,ly-H2*.85);x.lineTo(cx-lw*.44,ly-H2*.85);x.closePath();x.fill();
  x.strokeStyle='rgba(255,255,255,.18)';x.stroke();
  x.fillStyle=s==='desk'?'#FFB020':'#7FE3FF';x.globalAlpha=.6+.4*Math.sin(t*3);x.beginPath();x.arc(cx,ly-H2*.42,2.6,0,6.283);x.fill();x.globalAlpha=1;
  x.fillStyle='#3A3F4C';x.beginPath();x.roundRect(cx-lw*.62,ly,lw*1.24,4,2);x.fill();
  // typing hands
  [[-1,0],[1,Math.PI]].forEach(([d,ph])=>{x.fillStyle='#4CC3C0';x.beginPath();x.ellipse(cx+d*lw*.42,ly-1-Math.max(0,Math.sin(t*16+ph))*3,5,3.6,0,0,6.283);x.fill()});
  // bits of work flying up
  if(Math.random()<.18)bits.push({x:cx+(Math.random()-.5)*lw*.7,y:ly-H2*.9,v:.4+Math.random()*.5,l:1});
 } else {
  // resting arms
  [[-1],[1]].forEach(([d])=>{x.fillStyle='#3FAEB0';x.beginPath();x.ellipse(cx+d*W2*1.02,cy+H2*.4+(happy&&d>0?-H2*.7:0),4.5,6.5,d*(happy&&d>0?-.4:.3),0,6.283);x.fill()});
 }
 for(let i=bits.length-1;i>=0;i--){const b=bits[i];b.y-=b.v;b.l-=.018;if(b.l<=0){bits.splice(i,1);continue}
  x.fillStyle=s==='desk'?`rgba(255,190,80,${b.l})`:`rgba(127,227,255,${b.l})`;x.fillRect(b.x,b.y,2.2,2.2)}
 if(s==='desk'){ // a cursor he is steering
  const px=cx+W2*1.25+Math.sin(t*1.7)*6,py=cy-H2*.2+Math.cos(t*2.3)*5;
  x.fillStyle='#fff';x.strokeStyle='#1A1005';x.lineWidth=1;x.beginPath();x.moveTo(px,py);x.lineTo(px,py+12);x.lineTo(px+3.4,py+9);x.lineTo(px+6.4,py+14);x.lineTo(px+8,py+13);x.lineTo(px+5.2,py+8.2);x.lineTo(px+9,py+8);x.closePath();x.fill();x.stroke()}
 if(happy){const bx=cx+W2*1.05,by=cy-H2*1.15;x.fillStyle='#46D39A';x.beginPath();x.arc(bx,by,7,0,6.283);x.fill();
  x.strokeStyle='#06281A';x.lineWidth=2;x.beginPath();x.moveTo(bx-3,by);x.lineTo(bx-.8,by+2.4);x.lineTo(bx+3.4,by-2.4);x.stroke()}
}


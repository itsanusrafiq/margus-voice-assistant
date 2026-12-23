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

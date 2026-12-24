/* Lockkeeper lock house: the "mix" look (Ink characters and outlines with Lamplight glow and night mood). Classic script, shares globals with the other files in js/ (loaded after characters.js, crew.js, ramone.js, cast.js and room.js, before scene.js by index.html).
   It redefines charSVG (the art seam), lampGlow, windowSky and plaque, and wraps shell, furniture and defs. Movement is never added here: poses are static snapshots of the crew module, so the crew only moves when scene.js moves them from real signals. */
"use strict";
LOOKS.mix={ow:2.3,out:"#0d0d16",sky:["#070b1f","#1c2c66"],wall:["#2f4372","#1f2d52"],wallL:"#1a2444",ceil:"#0a0f1e",floor:["#a8723f","#5e3d22"],lip:"#2a1a10",frame:"#0a0f1c",roof:["#5a3358","#2a1c2c"],water:["#124a8c","#071a38"],glow:.62,bench:["#b07a45","#6a4526"],metal:["#b4bfd2","#6a7488"],stars:1,wob:0,grain:0};
LOOK="mix";S=LOOKS.mix;

/* ============ characters: static snapshots of the crew module ============ */
const MIXKIND={coder:{k:"claude"},coder2:{k:"claude",pal:{main:"#e67fb3",trim:"#8a2f5c",skin:"#c68a62",hair:"#2a3b4f",under:"#f6dde9"}},bumper:{k:"bumper"},sparks:{k:"sparks"},tick:{k:"tick"},quill:{k:"quill"},ramone:{k:"ramone"}};
const MIXSNAP={};
/* a still picture of one pose, kept for reuse. Tick wears a real clock, so his pictures are only good for the minute they were drawn in */
function mixSnap(k,pose,closed){const key=k+"|"+pose+"|"+(closed?1:0),m=MIXKIND[k],min=k==="tick"?Math.floor(Date.now()/60000):0,old=MIXSNAP[key];
 if(old&&old.min===min)return old.sn;
 const sn=Crew.snapshot(m.k,pose,{style:"mix",palette:m.pal,scale:.9,closed});MIXSNAP[key]={min,sn};return sn;}
/* Ramone at home. The House alarm lamp decides what he does: he sits in his chair while it is quiet or unreadable, and stands up and touches it while it is lit.
   x is how far he stands from his usual spot, so he meets the chair, the lamp or the wall. His room is drawn facing left. */
function alarmLamp(){return alarm==="fog"?"unknown":alarm==="all quiet"?"ok":"alert";}
function ramoneAtHome(st){
 if(st==="off")return{pose:"off",x:-8};
 if(st==="work")return{pose:"work",x:-10};
 if(st!=="fog"&&alarmLamp()==="alert")return{pose:"break",x:-22};
 return{pose:"sit",x:-8};}
/* what a drawing depends on besides the worker's own state. scene.js adds this to the key that decides when to redraw someone */
function artKey(c){return c.kind==="ramone"?alarmLamp():c.kind==="tick"&&!liveOn()?String(Math.floor(Date.now()/60000)):"";}
/* the bubbles above the head, shared by the static snapshot and the live rig. The crew hold their own tools */
function mixProps(k,st,sn){let s="";
 const bx=0,by=-(sn.top+14);
 if(st==="ask")s+=`<g class="pulse">${ci(bx,by,10,"#f5a623",1)}${tx(bx,by+4.5,"!",14,"#0a0a0f","middle",700,'stroke="none"')}</g>`;
 if(st==="fog")s+=`<g>${ci(bx,by,9,"#aaa9a0",1)}${tx(bx,by+4.5,"?",13,"#0a0a0f","middle",700,'stroke="none"')}</g>`;
 return s;}
function charSVG(k,st,sit,mode){
 if(k==="cloud")return cloudChar(st);
 if(k==="ramone"&&mode==="home"){const h=ramoneAtHome(st),sn=mixSnap(k,h.pose,false);
  return `<g transform="translate(${h.x} 0)"><g transform="scale(-1 1)">${sn.svg}</g>${mixProps(k,st,{top:sn.top})}</g>`;}
 let pose="idle",closed=false;
 if(mode==="walk")pose="walk";
 else if(sit)pose=(st==="off"||st==="idle")?"sleep":"sit";
 else if(st==="work")pose="work";
 else if(st==="ask")pose="hand";
 else if(st==="off"||st==="idle")closed=true;
 const sn=mixSnap(k,pose,closed);
 return `<g${st==="work"?' class="bob"':""}>${sn.svg}</g>`+mixProps(k,st,{top:sn.top});}

/* ============ live motion: one crew rig per worker, driven only by what scene.js already shows ============
   scene.js calls liveMount when a worker's drawn state changes and liveHandover when a change really moves to the next stage.
   Nothing here decides who does what. Reduced motion, still mode and the older looks keep the static snapshots above.
   One shared loop, capped at 30 fps for people who walk or work and about 10 fps for everyone else, stopped while the tab is hidden. */
const LIVE={set:new Set(),raf:0,last:0};
const SVGNS="http://www.w3.org/2000/svg";
function liveOn(){return !reduce&&!STILL&&LOOK==="mix"&&typeof Crew!=="undefined";}
function liveDrop(w){if(w.live){LIVE.set.delete(w);w.live=null;w.burst=null;clearTimeout(w.bt);}}
function liveMount(w,c,p,st){
 const m=MIXKIND[c.kind];
 if(!liveOn()||!m||c.kind==="cloud"){liveDrop(w);return false;}
 if(!w.live){const L=Crew.create(m.k,{style:"mix",palette:m.pal,scale:.9});L.setPos(0,0);
  const fg=document.createElementNS(SVGNS,"g"),pg=document.createElementNS(SVGNS,"g"),cg=document.createElementNS(SVGNS,"g");
  fg.appendChild(L.el);fg.appendChild(pg);fg.appendChild(cg);w.inner.replaceChildren(fg);
  w.live=L;w.lfg=fg;w.lpg=pg;w.lcg=cg;w.acc=0;w.pk="";LIVE.set.add(w);}
 if(p.fog){w.lfg.setAttribute("filter","url(#gray)");w.lfg.setAttribute("opacity",".7");}else{w.lfg.removeAttribute("filter");w.lfg.removeAttribute("opacity");}
 w.lp={k:c.kind,home:p.room===c.home,st:p.st==="fog"?"fog":st==="off"?"off":st,sit:p.sit,tx:rorg(p.room).x+p.pos[0]};
 liveState(w);liveStart();return true;}
function liveState(w){const a=w.lp,L=w.live;if(!a||!L)return;
 const b=w.burst&&w.burst.until>performance.now()?w.burst:null;
 const rh=a.k==="ramone"&&a.home&&!b&&!w.walk?ramoneAtHome(a.st):null;
 let pose="idle",closed=false,moving=0;
 if(rh)pose=rh.pose;
 else if(b)pose=b.pose;
 else if(w.walk){pose="walk";moving=1;}
 else if(a.sit)pose=(a.st==="off"||a.st==="idle")?"sleep":"sit";
 else if(a.st==="work")pose="work";
 else if(a.st==="ask")pose="hand";
 else closed=a.st==="off"||a.st==="idle";
 L.once=true;L.setState(pose);L.moving=moving;L.forceShut=closed;L.setPos(rh?rh.x:0,0);
 if(w.walk&&!b){const dx=a.tx-(w.x==null?a.tx:w.x);if(Math.abs(dx)>1)L.setFacing(dx<0?-1:1);}else L.setFacing(rh?-1:1);
 const shown=b||w.walk||a.sit?"":a.st,top=rh?mixSnap(a.k,rh.pose,false).top:shown?mixSnap(a.k,"idle",false).top:0,key=a.k+"|"+shown+"|"+top;
 if(w.pk!==key){w.pk=key;w.lpg.innerHTML=shown?mixProps(a.k,shown,{top}):"";}
 w.lpg.setAttribute("transform",`translate(${rh?rh.x:0} 0)`);
 if(b&&b.crate){if(!w.lcr||w.lcr.col!==b.crate){w.lcg.replaceChildren();const g=Crew.makeCrate("mix",b.crate,.8);w.lcg.appendChild(g);w.lcr={col:b.crate};}w.lcg.setAttribute("display","inline");}
 else w.lcg.setAttribute("display","none");}
function liveStart(){if(LIVE.raf||document.hidden||!LIVE.set.size)return;LIVE.last=performance.now();LIVE.raf=requestAnimationFrame(liveFrame);}
function liveFrame(ts){LIVE.raf=0;if(document.hidden||!LIVE.set.size)return;
 const dt=Math.min(.1,(ts-LIVE.last)/1000);
 if(dt>=.032){LIVE.last=ts;
  LIVE.set.forEach(w=>{if(!w.g.isConnected||!w.live){LIVE.set.delete(w);return;}
   const L=w.live;w.acc+=dt;const busy=L.moving||L.state==="work"||L.state==="carry"||L.state==="hand"||L.state==="break";
   if(!busy&&w.acc<.09)return;
   L.tick(w.acc);w.acc=0;
   if(w.lcg.getAttribute("display")==="inline"){const hp=L.holdPoint();w.lcg.setAttribute("transform",`translate(${hp.x.toFixed(1)},${(hp.y-4).toFixed(1)})`);}});}
 LIVE.raf=requestAnimationFrame(liveFrame);}
document.addEventListener("visibilitychange",()=>{if(document.hidden){cancelAnimationFrame(LIVE.raf);LIVE.raf=0;}else liveStart();});
/* a change really moved from one stage to the next: the worker in the room it leaves holds the crate out, it then crosses, and the worker in the room it reaches reaches for it */
function liveHandover(o,from,to,c){if(!liveOn()||!LIVE.set.size)return;
 const ok=r=>WK.find(w=>w.live&&w.room===STAGE_ROOM[r]&&!w.walk&&!w.burst&&["work","ask","idle"].includes(w.state)&&!(w.lp&&w.lp.sit));
 const giver=ok(from),recv=ok(to),CARRY=900,FLY=1700;
 const burst=(w,pose,ms,crate)=>{w.burst={pose,until:performance.now()+ms,crate};liveState(w);clearTimeout(w.bt);w.bt=setTimeout(()=>{w.burst=null;liveState(w);},ms+30);};
 if(giver){burst(giver,"carry",CARRY,AREAC[c.area]||"#9aa3b5");o.dl=CARRY+"ms";o.g.style.opacity="0";setTimeout(()=>{o.g.style.opacity="";},CARRY);}
 if(recv&&recv!==giver)setTimeout(()=>{if(recv.live&&!recv.walk)burst(recv,"hand",1600);},(giver?CARRY:0)+FLY-200);}

/* ============ light: wider pools that add to the wall behind them, weaker in daylight ============ */
lampGlow=function(x,y,rx,ry,id="glA",op=1){const k=phaseNow()==="day"?.3:phaseNow()==="dawn"||phaseNow()==="dusk"?.7:1;
 return `<ellipse cx="${x}" cy="${y}" rx="${(rx*1.3).toFixed(0)}" ry="${(ry*1.3).toFixed(0)}" fill="url(#${id})" opacity="${(op*k).toFixed(2)}" class="flick" style="mix-blend-mode:screen"/>`;};

/* ============ windows: day, dawn, dusk and night ============ */
windowSky=function(x,y,w,h,moon=true){const p=phaseNow(),c={day:["#6fb8f0","#bfe3ff"],dawn:["#5a5f9a","#f4b48a"],dusk:["#4a4a8a","#f09a66"],night:["#0d1830","#0d1830"]}[p];
 const g=`<linearGradient id="ws${x|0}_${y|0}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c[0]}"/><stop offset="1" stop-color="${c[1]}"/></linearGradient>`;
 let s=g+rc(x,y,w,h,`url(#ws${x|0}_${y|0})`,3);
 if(p==="night"){s+=(S.stars?`${ci(x+w*.25,y+h*.3,1.2,"#cfe0ff",0)}${ci(x+w*.7,y+h*.2,1,"#cfe0ff",0)}${ci(x+w*.5,y+h*.6,1,"#cfe0ff",0)}`:"");if(moon)s+=ci(x+w*.72,y+h*.3,6,"#fff0c8",0)+ci(x+w*.72+2.5,y+h*.3-1.5,5,"#0d1830",0);}
 else{s+=ci(x+w*.72,y+h*(p==="day"?.3:.62),p==="day"?7:6,p==="day"?"#fff2b0":"#ffd8a0",0)+`<g opacity=".85">${el(x+w*.3,y+h*.32,10,4,"#fff",0)}${el(x+w*.38,y+h*.28,7,4,"#fff",0)}</g>`;}
 return s+ln(x+w/2,y,x+w/2,y+h,S.out,S.ow||1.5)+ln(x,y+h/2,x+w,y+h/2,S.out,S.ow||1.5)+rc(x-3,y+h,w+6,5,"#3b2a1c",2);};

/* ============ room signs: always bright enough to read ============ */
plaque=function(r){const a=r.acc,fs=vert?15:11.5,pw=Math.min(RW-D-50,r.name.length*(fs*.66)+24);return `<g>${rc(D+8,11,pw,vert?25:21,"#05070d",6,0,'opacity=".93"')}${rc(D+8,11,pw,vert?25:21,"none",6,0,`stroke="${a}" stroke-opacity=".55" stroke-width="1.2"`)}${tx(D+20,vert?29:26.5,r.name,fs,a,"start",700)}</g>`;};

/* ============ shell and furniture extras: halftone shadows, Christmas lights, tree ============ */
const _mixDefs=defs;
defs=function(){return _mixDefs().replace("</defs>",`<pattern id="ht" width="6" height="6" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r="1" fill="#000" opacity=".4"/></pattern></defs>`);};
const _mixShell=shell;
shell=function(r,i){const fs=vert?15:11.5,x0=D+8+Math.min(RW-D-50,r.name.length*(fs*.66)+24)+14;let x=`<g clip-path="url(#cp${i})" style="pointer-events:none">${rc(D,120,RW-D,FL-120,"url(#ht)",0,0,'opacity=".5"')}`;
 if(xmasOn()){const n=7,cols=["#ff5a5a","#ffd37a","#5fcf86","#7fb8ff"];x+=`<path d="M${x0},12 Q${(x0+RW)/2},26 ${RW},12" fill="none" stroke="#10201a" stroke-width="1.6"/>`;
  for(let k=0;k<=n;k++){const t=k/n,px=x0+(RW-x0)*t,py=12+14*4*t*(1-t)*.5+2;x+=`<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="3" fill="${cols[k%4]}" class="tw" style="animation-delay:${(k%5)*.37}s"/>${ci(px,py,7,cols[k%4],0,'opacity=".25" style="mix-blend-mode:screen"')}`;}}
 return _mixShell(r,i)+x+"</g>";};
/* Ramone's corner comes from room.js. The house is drawn once, before the first data arrives, so the corner is redrawn whenever the lamp changes */
let cornerLamp="";
function ramoneCorner(){cornerLamp=alarmLamp();return RamoneRoom.room({lit:cornerLamp,right:RW})+RamoneRoom.chair(174);}
function paintCorner(){const q=document.getElementById("rmroom");if(q&&cornerLamp!==alarmLamp())q.innerHTML=ramoneCorner();}
const _mixFurn=furniture;
furniture=function(id){if(id==="ramone")return `<g id="rmroom">${ramoneCorner()}</g>`;
 let s=_mixFurn(id);
 if(xmasOn()&&id==="break")s+=`<g>${pa("M222,140 L204,176 L240,176Z","#1f6a3a",1)}${pa("M222,158 L198,196 L246,196Z","#2a8a4a",1)}${pa("M222,178 L192,214 L252,214Z","#37a85a",1)}${rc(218,212,8,8,"#5a3a1a",1)}${ci(222,138,5,"#ffd23a",1)}${[[214,168,"#ff5a5a"],[228,184,"#7fb8ff"],[208,200,"#ffd37a"],[236,200,"#ff5a5a"],[222,196,"#7fb8ff"]].map(([x,y,c],k)=>ci(x,y,3,c,1,`class="tw" style="animation-delay:${k*.3}s"`)).join("")}${lampGlow(222,176,60,60,"glA",.6)}</g>`;
 if(id==="dock"&&phaseNow()!=="night"){const dd=phaseNow()==="day";s=s.replace(/#13204a/g,dd?"#6fb8f0":"#4a4a8a").replace(/#fff0c8/g,dd?"#fff2b0":"#ffd8a0").replace(/#0b1428/g,dd?"#2a6a9a":"#2a2f5a");}
 return s;};

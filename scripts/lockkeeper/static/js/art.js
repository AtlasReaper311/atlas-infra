/* Lockkeeper lock house: the crew on the page. Poses, walking between rooms, carrying crates and the lift. Classic script, shares globals with the other files in js/ (loaded after crew.js, ramone.js, cast.js and house.js, before scene.js by index.html).
   Movement is never invented here: someone walks only when scene.js says their real state put them in another room, and a crate moves only when a real change moved to its next stage. */
"use strict";
/* ============ characters: still pictures of the crew ============ */
const MIXKIND={coder:{k:"claude"},coder2:{k:"claude",pal:{main:"#e67fb3",trim:"#8a2f5c",skin:"#c68a62",hair:"#2a3b4f",under:"#f6dde9"}},bumper:{k:"bumper"},sparks:{k:"sparks"},tick:{k:"tick"},quill:{k:"quill"},ramone:{k:"ramone"},atlas:{k:"atlas"}};
const MIXSNAP={};
/* a still picture of one pose, kept for reuse. Tick wears a real clock, so his pictures are only good for the minute they were drawn in */
function mixSnap(k,pose,closed){const key=k+"|"+pose+"|"+(closed?1:0),m=MIXKIND[k],min=k==="tick"?Math.floor(Date.now()/60000):0,old=MIXSNAP[key];
 if(old&&old.min===min)return old.sn;
 const sn=Crew.snapshot(m.k,pose,{style:"mix",palette:m.pal,scale:.9,closed});MIXSNAP[key]={min,sn};return sn;}
/* Ramone's corner. The House alarm on his windowsill decides what he does: he rests in his chair while it is quiet or unreadable, and gets up and touches it while it is lit. */
function alarmLamp(){return alarm==="fog"?"unknown":alarm==="all quiet"?"ok":"alert";}
const RAMONE_CHAIR=1586,RAMONE_SILL=1723;
function ramoneAtHome(st){
 if(st==="off")return{pose:"off",x:RAMONE_SILL};
 if(st!=="fog"&&alarmLamp()==="alert")return{pose:"break",x:RAMONE_SILL};
 const a=typeof ramoneActivity==="function"?ramoneActivity():null; // from /api/home. null means unknown
 if(a)return a==="using_tool"?{pose:"work",x:RAMONE_SILL}:a==="resting"?{pose:"rest",x:RAMONE_CHAIR}:{pose:"sit",x:RAMONE_CHAIR-12};
 if(st==="work")return{pose:"work",x:RAMONE_SILL};
 return{pose:"rest",x:RAMONE_CHAIR};}
/* what a drawing depends on besides the worker's own state. scene.js adds this to the key that decides when to redraw someone */
function artKey(c){const party=typeof birthday==="function"&&birthday()?"cake":"";return party+(c.kind==="ramone"?alarmLamp()+(typeof ramoneActivity==="function"?ramoneActivity()||"":""):c.kind==="tick"&&!liveOn()?String(Math.floor(Date.now()/60000)):"");}
/* the bubble above the head, shared by the still pictures and the live rig */
function mixProps(st,top){const y=-(top+14);
 if(st==="ask")return `<g class="pulse">${ci(0,y,10,"#f5a623",1)}${tx(0,y+4.5,"!",14,"#0a0a0f","middle",700,'stroke="none"')}</g>`;
 if(st==="fog")return `<g>${ci(0,y,9,"#aaa9a0",1)}${tx(0,y+4.5,"?",13,"#0a0a0f","middle",700,'stroke="none"')}</g>`;
 return"";}
function poseOf(kind,st,sit,home){
 if(kind==="atlas")return{pose:st,closed:false}; // home.js says what Atlas is doing
 if(kind==="ramone"&&home)return{pose:ramoneAtHome(st).pose,closed:false};
 const resting=st==="off"||st==="idle";
 if(resting&&typeof birthday==="function"&&birthday())return{pose:sit?"sit":"idle",closed:false}; // nobody sleeps through the cake
 if(sit)return{pose:resting?"sleep":"sit",closed:false};
 if(st==="work")return{pose:"work",closed:false};
 if(st==="ask")return{pose:"hand",closed:false};
 return{pose:"idle",closed:resting};}
function charSVG(kind,st,sit,home){
 if(kind==="cloud")return cloudChar(st);
 const q=poseOf(kind,st,sit,home),sn=mixSnap(kind,q.pose,q.closed);
 return `<g>${sn.svg}</g>`+mixProps(st,sn.top);}

/* ============ live motion: one crew rig per worker, driven only by what scene.js already shows ============
   scene.js calls liveMount when a worker's drawn state changes, liveWalk when they belong in another place, and liveHandover when a change really moves to the next stage.
   Nothing here decides who does what. Reduced motion and still mode keep the still pictures above.
   One shared loop, capped at 30 fps for people who walk or work and about 10 fps for everyone else, stopped while the tab is hidden. */
const LIVE={set:new Set(),crates:new Set(),raf:0,last:0};
const LIFT={y:889,to:889,user:null};
const SVGNS="http://www.w3.org/2000/svg";
function liveOn(){return !reduce&&!STILL&&typeof Crew!=="undefined";}
function put(o,x,y){o.px=x;o.py=y;o.g.setAttribute("transform",`translate(${x.toFixed(1)} ${y.toFixed(1)})`);}
function liveMount(w,c,p,st){
 const m=MIXKIND[c.kind];
 if(!liveOn()||!m)return false;
 if(!w.live){const L=Crew.create(m.k,{style:"mix",palette:m.pal,scale:.9});L.setPos(0,0);
  const fg=document.createElementNS(SVGNS,"g"),pg=document.createElementNS(SVGNS,"g"),cg=document.createElementNS(SVGNS,"g");
  fg.append(L.el,pg,cg);w.inner.replaceChildren(fg);w.live=L;w.lfg=fg;w.lpg=pg;w.lcg=cg;w.acc=0;w.pk="";LIVE.set.add(w);}
 if(p.fog){w.lfg.setAttribute("filter","url(#gray)");w.lfg.setAttribute("opacity",".7");}else{w.lfg.removeAttribute("filter");w.lfg.removeAttribute("opacity");}
 w.lp={k:c.kind,home:p.room===c.home,st,sit:p.sit,face:p.face||1};
 liveState(w);liveStart();return true;}
function liveState(w){const a=w.lp,L=w.live;if(!a||!L)return;
 const go=w.path,q=go?{pose:go.crate?"carry":"walk",closed:false}:poseOf(a.k,a.st,a.sit,a.home);
 L.once=true;L.setState(q.pose);L.moving=go?1:0;L.forceShut=q.closed;L.setFacing(go?go.dir:a.face);
 const shown=go||a.sit?"":a.st,key=shown+"|"+q.pose;
 if(w.pk!==key){w.pk=key;w.lpg.innerHTML=shown?mixProps(shown,mixSnap(a.k,q.pose,q.closed).top):"";}
 if(go&&go.crate){w.lcg.innerHTML=House.crate(0,11,go.crate);w.lcg.setAttribute("display","inline");}else w.lcg.setAttribute("display","none");}
/* someone belongs somewhere else now, so they walk there, by the stairs if it is on another floor */
function liveWalk(w,x,y){if(!liveOn()||!w.live||document.hidden)return false;if(w.path)return true;
 const pts=wayTo(w.px,w.py,x,y);w.path={pts,i:0,dir:1,v:Math.max(95,wayLength(w.px,w.py,pts)/11)};liveState(w);liveStart();return true;}
function wayLength(x,y,pts){let d=0;pts.forEach(p=>{d+=Math.hypot(p[0]-x,p[1]-y);[x,y]=p;});return d;}
/* a change really moved from one stage to the next. Bumper carries it up or down the stairs if he is free, otherwise it takes the lift. Several at once: the rest simply arrive */
function liveHandover(o,x,y,c){if(!liveOn()||document.hidden||o.px==null||LIVE.crates.size>5)return false;
 const b=WK.find(w=>w.c.id==="bumper"&&w.live&&!w.path&&w.state!=="fog");
 if(b){const a=wayTo(b.px,b.py,o.px,floorLine(o.py)),m=wayTo(o.px,floorLine(o.py),Math.min(x,1250),floorLine(y)),end=m[m.length-1],back=wayTo(end[0],end[1],b.px,b.py),pts=[...a,...m,...back];
  b.path={pts,i:0,dir:1,v:150,pick:a.length-1,drop:a.length+m.length-1,o,col:AREAC[c.area]||"#9aa3b5"};o.carried=true;o.x=x;o.y=y;liveState(b);liveStart();return true;}
 const f0=floorOf(o.py),f1=floorOf(y),A=FLOORS[f0]-6,B=FLOORS[f1]-6;
 o.path={pts:f0===f1?[[o.px,A],[x,A],[x,y]]:[[o.px,A],[LIFT_X,A,"wait",FLOORS[f0]],[LIFT_X,B,"ride",FLOORS[f1]],[x,B],[x,y]],i:0};o.x=x;o.y=y;LIVE.crates.add(o);liveStart();return true;}
const floorLine=y=>FLOORS[floorOf(y)];
/* move o up to d units towards a point. True when it is there */
function step(o,p,d){const dx=p[0]-o.px,dy=p[1]-o.py,l=Math.hypot(dx,dy);if(l<=d){put(o,p[0],p[1]);return true;}put(o,o.px+dx/l*d,o.py+dy/l*d);return false;}
function walkFrame(w,dt){const g=w.path,p=g.pts[g.i],dx=p[0]-w.px;if(Math.abs(dx)>1&&(dx<0?-1:1)!==g.dir){g.dir=dx<0?-1:1;w.live.setFacing(g.dir);}
 if(!step(w,p,g.v*dt))return;
 if(g.o&&g.i===g.pick){g.crate=g.col;g.o.g.style.display="none";liveState(w);}
 if(g.o&&g.i===g.drop){g.crate=null;g.o.carried=false;g.o.g.style.display=g.o.vis===false?"none":"";put(g.o,g.o.x,g.o.y);liveState(w);}
 if(++g.i>=g.pts.length){w.path=null;w.key=null;apply();}}
function crateFrame(o,dt){const g=o.path,p=g.pts[g.i];
 if(p[2]==="ride"){LIFT.to=p[3];put(o,LIFT_X,LIFT.y-6);if(LIFT.y!==p[3])return;LIFT.user=null;}
 else if(!step(o,p,150*dt))return;
 else if(p[2]==="wait"){if(LIFT.user&&LIFT.user!==o)return;LIFT.user=o;LIFT.to=p[3];if(LIFT.y!==p[3])return;}
 if(++g.i>=g.pts.length){o.path=null;LIVE.crates.delete(o);put(o,o.x,o.y);o.g.style.display=o.vis===false?"none":"";}}
function liftFrame(dt){const d=LIFT.to-LIFT.y;if(!d)return;LIFT.y+=Math.sign(d)*Math.min(Math.abs(d),dt*75);paintLift();}
function paintLift(){const l=$("#lift"),r=$("#rope");if(l)l.setAttribute("transform",`translate(0 ${LIFT.y.toFixed(1)})`);if(r)r.setAttribute("d",`M957,418 V${(LIFT.y-66).toFixed(1)}`);}
function liveStart(){if(LIVE.raf||document.hidden||!LIVE.set.size)return;LIVE.last=performance.now();LIVE.raf=requestAnimationFrame(liveFrame);}
function liveFrame(ts){LIVE.raf=0;if(document.hidden||!LIVE.set.size)return;
 const dt=Math.min(.1,(ts-LIVE.last)/1000);
 if(dt>=.032){LIVE.last=ts;
  LIVE.crates.forEach(o=>{if(!o.g.isConnected){LIVE.crates.delete(o);if(LIFT.user===o)LIFT.user=null;}else crateFrame(o,dt);});liftFrame(dt);
  LIVE.set.forEach(w=>{if(!w.g.isConnected||!w.live){LIVE.set.delete(w);return;}
   if(w.path)walkFrame(w,dt);
   const L=w.live;w.acc+=dt;const busy=L.moving||L.state==="work"||L.state==="hand"||L.state==="break";
   if(!busy&&w.acc<.09)return;
   L.tick(w.acc);w.acc=0;
   if(w.path&&w.path.crate){const hp=L.holdPoint();w.lcg.setAttribute("transform",`translate(${hp.x.toFixed(1)},${hp.y.toFixed(1)})`);}});}
 LIVE.raf=requestAnimationFrame(liveFrame);}
document.addEventListener("visibilitychange",()=>{if(document.hidden){cancelAnimationFrame(LIVE.raf);LIVE.raf=0;}else liveStart();});

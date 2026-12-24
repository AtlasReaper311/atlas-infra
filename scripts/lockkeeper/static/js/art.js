/* Lockkeeper lock house: the "mix" look (Ink characters and outlines with Lamplight glow and night mood). Classic script, shares globals with the other files in js/ (loaded after characters.js and crew.js, before scene.js by index.html).
   It redefines charSVG (the art seam), lampGlow, windowSky and plaque, and wraps shell, furniture and defs. Movement is never added here: poses are static snapshots of the crew module, so the crew only moves when scene.js moves them from real signals. */
"use strict";
LOOKS.mix={ow:2.3,out:"#0d0d16",sky:["#070b1f","#1c2c66"],wall:["#2f4372","#1f2d52"],wallL:"#1a2444",ceil:"#0a0f1e",floor:["#a8723f","#5e3d22"],lip:"#2a1a10",frame:"#0a0f1c",roof:["#5a3358","#2a1c2c"],water:["#124a8c","#071a38"],glow:.62,bench:["#b07a45","#6a4526"],metal:["#b4bfd2","#6a7488"],stars:1,wob:0,grain:0};
LOOK="mix";S=LOOKS.mix;

/* ============ characters: static snapshots of the crew module ============ */
const MIXKIND={coder:{k:"claude"},coder2:{k:"claude",pal:{main:"#e67fb3",trim:"#8a2f5c",skin:"#c68a62",hair:"#2a3b4f",under:"#f6dde9"}},bumper:{k:"bumper"},sparks:{k:"sparks"},tick:{k:"tick"},quill:{k:"quill"},ramone:{k:"ramone"}};
const MIXSNAP={};
function mixSnap(k,pose,closed){const key=k+"|"+pose+"|"+(closed?1:0),m=MIXKIND[k];
 return MIXSNAP[key]||(MIXSNAP[key]=Crew.snapshot(m.k,pose,{style:"mix",palette:m.pal,scale:.9,closed}));}
function charSVG(k,st,sit,mode){
 if(k==="cloud")return cloudChar(st);
 let pose="idle",closed=false;
 if(mode==="walk")pose="walk";
 else if(sit)pose=(st==="off"||st==="idle")?"sleep":"sit";
 else if(st==="work")pose="work";
 else if(st==="ask")pose="hand";
 else if(st==="off"||st==="idle")closed=true;
 const sn=mixSnap(k,pose,closed),h=sn.hold;let s=`<g${st==="work"?' class="bob"':""}>${sn.svg}</g>`;
 if(st==="work"){
  if(k==="bumper")s+=rc(h.x-9,h.y-9,20,16,"#b88a4a",2)+rc(h.x-9,h.y-3,20,3,"#8a6330",0,0);
  if(k==="sparks")s+=`<g class="bob">${ln(h.x+1,h.y+1,h.x+11,h.y-14,"#8a8f9c",3.4)}${rc(h.x+6,h.y-20,10,6,"#cfd8e8",2)}</g>`+`${ci(h.x+19,h.y-17,1.6,"#fff7b0",0,'class="flick"')}${ci(h.x+16,h.y-25,1.3,"#fff7b0",0,'class="flick"')}`;
  if(k==="quill")s+=rc(h.x-6,h.y-1,17,11,"#f0e8d0",2)+ln(h.x+8,h.y-2,h.x+14,h.y-14,"#fff",2.4);}
 const bx=0,by=-(sn.top+14);
 if(st==="ask")s+=`<g class="pulse">${ci(bx,by,10,"#f5a623",1)}${tx(bx,by+4.5,"!",14,"#0a0a0f","middle",700,'stroke="none"')}</g>`;
 if(st==="fog")s+=`<g>${ci(bx,by,9,"#aaa9a0",1)}${tx(bx,by+4.5,"?",13,"#0a0a0f","middle",700,'stroke="none"')}</g>`;
 return s;}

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
const _mixFurn=furniture;
furniture=function(id){let s=_mixFurn(id);
 if(xmasOn()&&id==="break")s+=`<g>${pa("M222,140 L204,176 L240,176Z","#1f6a3a",1)}${pa("M222,158 L198,196 L246,196Z","#2a8a4a",1)}${pa("M222,178 L192,214 L252,214Z","#37a85a",1)}${rc(218,212,8,8,"#5a3a1a",1)}${ci(222,138,5,"#ffd23a",1)}${[[214,168,"#ff5a5a"],[228,184,"#7fb8ff"],[208,200,"#ffd37a"],[236,200,"#ff5a5a"],[222,196,"#7fb8ff"]].map(([x,y,c],k)=>ci(x,y,3,c,1,`class="tw" style="animation-delay:${k*.3}s"`)).join("")}${lampGlow(222,176,60,60,"glA",.6)}</g>`;
 if(id==="dock"&&phaseNow()!=="night"){const dd=phaseNow()==="day";s=s.replace(/#13204a/g,dd?"#6fb8f0":"#4a4a8a").replace(/#fff0c8/g,dd?"#fff2b0":"#ffd8a0").replace(/#0b1428/g,dd?"#2a6a9a":"#2a2f5a");}
 return s;};

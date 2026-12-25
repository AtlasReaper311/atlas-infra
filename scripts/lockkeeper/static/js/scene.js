/* Lockkeeper lock house: putting the house together and keeping it true. The still layers, the moon, the crew, the crates, the signs. Classic script, shares globals with the other files in js/ (loaded in order by index.html).
   Layers, back to front: #sky (stars), #moon, #clouds, #back (the still house), #fx (weather.js), #c (crew, crates, lift, boat, signs: everything that can be tapped). A still layer is only drawn again when something it shows has changed. */
"use strict";
let VIEW={x:-30,y:130,w:1930,h:950},UNIT=1,ENV=null,skyKey="",backKey="",cornerLamp="",dynG=null,EST=null;
let WK=[],CRT={};
/* ============ size and layers ============ */
function build(){const st=$("#stage"),w=$("#world");vert=innerWidth<=760||innerWidth<innerHeight*1.02;document.body.classList.toggle("phone",vert);
 if(vert){const h=Math.max(520,Math.min(innerHeight-(innerWidth>600?150:118),innerWidth>600?1000:760));UNIT=h/(WORLD.y+WORLD.h-PHONE_TOP-52);VIEW={x:WORLD.x,y:PHONE_TOP,w:WORLD.w,h:h/UNIT};}
 else{const W=st.clientWidth||1280,H=st.clientHeight||600,vw=Math.max(WORLD.w,WORLD.h*W/H);UNIT=W/vw;VIEW={x:WORLD.x+(WORLD.w-vw)/2,y:WORLD.bottom-H/UNIT,w:vw,h:H/UNIT};}
 w.style.width=(VIEW.w*UNIT).toFixed(1)+"px";w.style.height=(VIEW.h*UNIT).toFixed(1)+"px";w.style.transform="";
 ["#sky","#back","#c"].forEach(q=>$(q).setAttribute("viewBox",`${VIEW.x} ${VIEW.y} ${VIEW.w} ${VIEW.h}`));
 $("#snaps").innerHTML=PARTS.map(p=>`<i style="left:${((p[1]-VIEW.x)*UNIT).toFixed(0)}px"></i>`).join("");
 skyKey=backKey="";
 svg.innerHTML=`<defs><filter id="gray"><feColorMatrix type="saturate" values="0"/></filter></defs><g id="hits">${ROOMS.map(r=>{const [x,y,a,b]=BOX[r.id];return `<rect data-room="${r.id}" x="${x}" y="${y}" width="${a}" height="${b}" rx="3" fill="#fff" fill-opacity="0"/>`;}).join("")}</g>
  <path id="rope" stroke="#aeb9cc" stroke-width="2"/><g id="lift" pointer-events="none"><rect x="933" y="-66" width="48" height="66" rx="3" fill="#6d4326" stroke="#0c0b14" stroke-width="2.4"/><rect x="938" y="-60" width="38" height="54" rx="2" fill="#f1c27a"/><path d="M938,-6 V-60 M976,-6 V-60 M938,-33 H976" stroke="#0c0b14" stroke-width="1.6" opacity=".5"/><path d="M933,-3 H981" stroke="#c98d50" stroke-width="5"/></g>
  <g id="home" pointer-events="none"></g><g id="hands" pointer-events="none"></g><g id="near" pointer-events="none"></g><g id="secrets"></g><g id="dyn"></g><g id="boats" pointer-events="none"><g id="boat"></g><g id="rowboat"></g></g><g id="homefront" pointer-events="none"></g><g id="overlay" pointer-events="none"></g>`;
 dynG=$("#dyn");svg.querySelectorAll("[data-room]").forEach(e=>e.addEventListener("click",()=>pickRoom(e.dataset.room)));paintLift();
 LIVE.crates.clear();LIFT.user=null;
 WK=CREW.map(c=>{const g=document.createElementNS(SVGNS,"g"),inner=document.createElementNS(SVGNS,"g");g.setAttribute("class","wk");g.dataset.id=c.id;g.appendChild(inner);dynG.appendChild(g);g.addEventListener("click",e=>{e.stopPropagation();pickWorker(c.id);});return{c,g,inner,px:null,py:null,state:"off",room:c.home};});CRT={};
 apply(true);}
/* the sky, the moon and the clouds. Then the still house. Each only when what it shows has changed */
function paintSky(){ENV=skyEnv();const key=JSON.stringify(ENV)+VIEW.w+VIEW.y+UNIT;if(key===skyKey)return;skyKey=key;
 $("#stage").dataset.phase=ENV.ph;$("#sky").innerHTML=House.sky(ENV);
 const r=60,m=$("#moon"),R=r*4.2;m.setAttribute("viewBox",`${-R} ${-R} ${R*2} ${R*2}`);m.style.width=m.style.height=(R*2*UNIT).toFixed(0)+"px";m.innerHTML=House.moon(ENV,r);
 $("#boat").innerHTML=House.boat(ENV);$("#rowboat").innerHTML=House.rowboat(ENV);
 paintClouds();fxSetup(ENV,VIEW,UNIT,VIEW.w*UNIT,VIEW.h*UNIT);placeMoon();backKey="";}
/* on a phone the moon comes along as you swipe, so it is always somewhere in the picture. Each part has its own patch of open sky */
const MOON_WAY=[[335,476,254],[628,782,250],[985,846,250],[1352,1424,300],[1648,1684,352]];
function placeMoon(){const st=$("#stage"),R=60*4.2;let x=1492,y=292;
 if(vert){const c=VIEW.x+(st.scrollLeft+st.clientWidth/2)/UNIT,w=MOON_WAY;let i=0;while(i<w.length-2&&c>w[i+1][0])i++;const t=Math.max(0,Math.min(1,(c-w[i][0])/(w[i+1][0]-w[i][0])));x=w[i][1]+(w[i+1][1]-w[i][1])*t;y=w[i][2]+(w[i+1][2]-w[i][2])*t-Math.sin(t*Math.PI)*(i===2?70:0);}
 $("#moon").style.transform=`translate(${((x-R-VIEW.x)*UNIT).toFixed(1)}px,${((y-R-VIEW.y)*UNIT).toFixed(1)}px)`;FX.moon={x};if(reduce||STILL)fxDraw(0);}
function paintClouds(){const q=ENV,day=q.ph==="day",n={clear:3,cloud:11,rain:13,storm:14,snow:12,fog:6}[q.wx],col={night:["#8ea0d6","#5b6488","#3c4564"],dawn:["#f7cdb8","#b9a3b8","#8d83a4"],day:["#ffffff","#dfe6ee","#9aa8ba"],dusk:["#e9a294","#93789e","#5f5680"]}[q.ph],c=q.wx==="clear"?col[0]:q.wx==="cloud"||q.wx==="snow"||q.wx==="fog"?col[1]:col[2],op=q.wx==="clear"?(day?.9:.34):q.wx==="cloud"?.72:.86;
 const spots=[[90,330],[1270,430],[1690,300],[420,210],[1600,420],[1010,190],[1800,210],[700,200],[1150,176],[60,190],[1790,440],[250,170],[1130,330],[1880,380]];
 $("#clouds").innerHTML=spots.slice(0,n).map(([x,y],i)=>{const k=(1+((i*37)%50)/60)*(q.wx==="clear"?1:1.5),w=140*k,wide=VIEW.w/WORLD.w,cx=WORLD.x+WORLD.w/2+(x-WORLD.x-WORLD.w/2)*wide;return `<svg class="cl" viewBox="-72 -26 144 40" style="width:${(w*UNIT).toFixed(0)}px;left:${((cx-w/2-VIEW.x)*UNIT).toFixed(0)}px;top:${((y-VIEW.y)*UNIT).toFixed(0)}px;opacity:${(vert?op*.6:op)};animation-duration:${(150-q.wind*95+i*7).toFixed(0)}s;animation-delay:-${i*23}s"><path d="M-70,10 q0,-18 22,-16 q8,-22 34,-14 q26,-14 38,10 q30,-2 28,20z" fill="${c}"/></svg>`;}).join("");}
function houseData(){const n=NOTES&&NOTES.available===true?(NOTES.notes||[]).length:0;return{letters:letterOnDesk(n),alarm:alarmLamp(),estate:estateLamps(),health:houseLight().state,dusty:allFog||ghFog?0:dustyList().length};}
/* the envelope on the workshop bench: only when notes for the Claudes were really read and are waiting */
function letterOnDesk(n){return n>0;}
function paintBack(){const d=houseData(),key=JSON.stringify(d);if(key===backKey)return;backKey=key;cornerLamp=d.alarm;$("#back").innerHTML=House.back(ENV,d);
 $("#near").innerHTML=d.alarm==="alert"?`<g class="pulse"><circle cx="1762" cy="836" r="17" fill="#ff6b5a" opacity=".4"/><circle cx="1762" cy="836" r="6" fill="#ffb0a4"/></g>`:"";}
function paintHands(){const m=londonMinutes();$("#hands").innerHTML=`<g transform="translate(1096 318) rotate(${(m%720)/2})"><path d="M0,3 V-16" stroke="#0c0b14" stroke-width="4.4" stroke-linecap="round"/></g><g transform="translate(1096 318) rotate(${m%60*6})"><path d="M0,4 V-25" stroke="#0c0b14" stroke-width="2.8" stroke-linecap="round"/></g><circle cx="1096" cy="318" r="3.6" fill="#d6593b" stroke="#0c0b14" stroke-width="1.4"/>`;}
/* the boats ride the water. weather.js calls this from its own slow loop */
function sceneFloat(t){const w=1+(ENV?ENV.wind*2:0),b=$("#boat"),r=$("#rowboat");if(b)b.setAttribute("transform",`translate(0 ${(Math.sin(t*1.36)*1.5*w).toFixed(2)})`);if(r)r.setAttribute("transform",`translate(0 ${(Math.sin(t*1.08+1)*1.7*w).toFixed(2)}) rotate(${(Math.sin(t*.8)*.5*w).toFixed(2)} 1738 974)`);}
/* ============ who is where ============ */
function workerPlan(){const mt=meeting,plan={};
 CREW.forEach(c=>{const d=duty[c.id],fog=fogIds.includes(c.id)||allFog;let st=fog?"fog":d?d[1]:"off";const stays=c.id==="cloudb"||c.id==="ramone";if(c.id==="cloudb"&&!fog)st="off";
  // Ramone keeps to his corner, also for the meeting: he asked for his own place, not a room full of people
  const room=fog||stays?c.home:mt?"break":st==="ask"?"office":st==="off"||st==="idle"?"break":c.home,in_=mt&&!fog&&!stays;
  plan[c.id]={st:in_?"meet":st,room,line:in_?"is at the meeting":d?d[0]:fog?"cannot be seen right now":"is resting",fog};});
 CREW.filter(c=>plan[c.id].room==="break").forEach((c,i)=>{const r=REST[i]||REST[REST.length-1];plan[c.id].pos=[r[0],r[1]];plan[c.id].sit=!!r[2];plan[c.id].face=i>1?-1:1;});
 CREW.filter(c=>plan[c.id].room==="office").forEach((c,i)=>{plan[c.id].pos=[690-i*44,719];});
 CREW.forEach(c=>{const p=plan[c.id];if(!p.pos)p.pos=c.id==="ramone"?[ramoneAtHome(p.st).x,889]:[c.hx,c.hy];});
 return plan;}
function a11y(){const nm=(e)=>{const d=e.dataset;if(d.room){const r=ROOMS.find(x=>x.id===d.room);return r?r.name:"";}
  if(e.classList.contains("wk")){const w=WK.find(x=>x.c.id===d.id);return w?w.c.name+", "+w.c.job:"";}
  if(e.classList.contains("cr")){const c=crates.find(x=>x.id===d.id);return c?"Change: "+c.t+" ("+c.repo+" #"+c.n+")":"";}return"";};
 svg.querySelectorAll("[data-room],.wk,.cr").forEach(e=>{const l=nm(e);if(!l)return;e.setAttribute("tabindex","0");e.setAttribute("role","button");e.setAttribute("aria-label",l);});}
function ensureCrate(c){if(CRT[c.id])return CRT[c.id];const g=document.createElementNS(SVGNS,"g");g.setAttribute("class","cr");g.dataset.id=c.id;dynG.appendChild(g);g.addEventListener("click",e=>{e.stopPropagation();pickCrate(c.id);});return CRT[c.id]={g,px:null,py:null,stage:null,room:null};}
/* ============ drawing the current state ============ */
function apply(snap){if(!dynG)return;paintSky();paintBack();paintHands();const plan=workerPlan();
 WK.forEach(w=>{const p=plan[w.c.id],c=w.c,st=p.st,[x,y]=p.pos,far=w.px===null||Math.hypot(x-w.px,y-w.py)>2;
  if(!(w.path&&w.path.o)&&far&&!(!snap&&w.px!==null&&liveWalk(w,x,y))){w.path=null;put(w,x,y);}
  w.state=p.st;w.room=p.room;w.line=p.line;
  const key=st+(p.sit?1:0)+p.room+(p.face||1)+artKey(c)+(w.path?"w":"");
  if(w.key!==key){w.key=key;if(!liveMount(w,c,p,st)){const s=charSVG(c.kind,st,p.sit,p.room===c.home);w.inner.innerHTML=`<g ${p.fog?'filter="url(#gray)" opacity=".7"':""}${c.kind==="cloud"?' transform="scale(1.7)"':p.face===-1?' transform="scale(-1 1)"':""}>${s}</g>`;}}});
 const seen={},counts={},lost=allFog||ghFog;
 crates.forEach(c=>{const room=crateRoom(c),k=counts[room]=counts[room]||0;counts[room]++;const o=ensureCrate(c),pos=(SLOTS[room]||[])[k];seen[c.id]=1;o.vis=!!pos;
  const look=c.stage+c.area;if(o.look!==look){o.look=look;o.g.innerHTML=crateSVG(c);}
  const moved=o.room!==null&&o.room!==room;o.stage=c.stage;o.room=room;
  if(!pos){if(!o.carried&&!o.path)o.g.style.display="none";o.x=o.x??0;o.y=o.y??0;return;}
  const [x,y]=pos;if(o.carried||o.path){o.x=x;o.y=y;if(o.path)o.path.pts[o.path.pts.length-1]=[x,y];return;}
  if(moved&&!snap&&o.g.style.display!=="none"&&liveHandover(o,x,y,c))return;
  o.g.style.display="";o.x=x;o.y=y;put(o,x,y);});
 Object.keys(CRT).forEach(id=>{if(!seen[id]){CRT[id].g.remove();delete CRT[id];}});
 // people in front of crates, higher crates in front of the ones below them
 [...WK.map(w=>[w.g,2000]),...Object.values(CRT).map(o=>[o.g,-(o.y||0)])].sort((a,b)=>a[1]-b[1]).forEach(e=>{if(e[0]!==document.activeElement)dynG.appendChild(e[0]);});
 overlays(counts,plan,lost);words();paintNext();paintHealth();paintLamp();a11y();const wx=$("#wx");if(wx)wx.textContent=skyWords()+(typeof homeWords==="function"?" "+homeWords():"");
 if(typeof paintHome==="function")paintHome(!!snap);if(typeof paintSecrets==="function")paintSecrets();}
/* the short line on each room's sign: colour, words, and whether it should pulse */
function signFor(id,plan,counts,lost){const n=counts[id]||0,grey="#8f98ab",amber="#ffb43a",green="#48d183",red="#ff5f4f",here=CREW.filter(c=>plan[c.id].room===id),busy=here.filter(c=>plan[c.id].st==="work").length,cant=[grey,"can\u2019t see"];
 if(lost&&["workshop","testing","parcels","office","dock"].includes(id))return cant;
 if(id==="workshop"){const f=crates.filter(c=>c.stage==="failed").length,d=n-f,t=[f?f+" stuck":"",d?d+(d===1?" draft":" drafts"):"",busy?busy+" at work":""].filter(Boolean);return[f?red:t.length?amber:grey,t.join(", ")||"quiet",!!f];}
 if(id==="testing")return[n?amber:grey,n?n+" being checked":"nothing testing"];
 if(id==="parcels")return[n?amber:grey,n?n+(n===1?" update":" updates")+(busy?"":" waiting"):"quiet"];
 if(id==="office")return[n?green:grey,n?n+" for you":"nothing waiting",!!n];
 if(id==="dock"){const t=mergedCount();return[t?"#4ad8c0":grey,t?t+" merged today":"none today"];}
 if(id==="break"){const r=here.filter(c=>!plan[c.id].fog).length;return meeting?[amber,"morning meeting"]:[grey,r?r+" resting":fogIds.length||lost?"nobody I can see":"empty"];}
 if(id==="lookout"){const e=estateLamps(),seen=e.filter(x=>x!=="unknown").length;if(!seen)return[grey,"can\u2019t see the estate"];const bad=e.filter(x=>x==="bad").length,warn=e.filter(x=>x==="warn").length;return[bad?red:warn?amber:green,bad?bad+" broken":warn?warn+(warn===1?" warning":" warnings"):(()=>{const ok=e.filter(x=>x==="ok").length,names=["sites","services","PC","Forge","backups"].filter((n,i)=>e[i]==="unknown");return ok+" fine"+(names.length?", "+(names.length===1?names[0]+" unseen":names.length+" unseen"):"");})(),!!bad];}
 const c=CREW.find(x=>x.home===id),p=plan[c.id];
 if(id==="ramone"&&alarmLamp()==="alert")return[red,"House alarm is on",true];
 if(p.fog)return cant;
 if(id==="ramone"&&p.st!=="off"){const a=typeof ramoneActivity==="function"?ramoneActivity():null;if(a)return[a==="resting"||a==="listening"?grey:amber,{resting:"resting",listening:"listening",thinking:"thinking",speaking:"talking",using_tool:"busy"}[a]];}
 if(id==="report")return[p.st==="work"?amber:grey,p.st==="work"?"writing":"off duty"];
 if(id==="night")return[p.st==="work"?amber:grey,p.st==="work"?cut(p.line.replace(/^is running (the )?/,""),16):"no job"];
 return[p.st==="work"?amber:grey,p.st==="off"?"not running":p.st==="work"?"busy":/Gaming/.test(p.line)?"keeping quiet":"listening"];}
/* signs stay readable: at least 12 px on a normal screen, 17 px across the room in TV mode */
function signScale(){return Math.min(1.75,Math.max(1,(TV.on?17:12)/(13.5*UNIT)));}
function overlays(counts,plan,lost){const k=signScale();let o="";
 ROOMS.forEach(r=>{const [x,y,max]=SIGN[r.id],[dot,t,pulse]=signFor(r.id,plan,counts,lost);o+=House.sign(x,y,r.name,dot,esc(t),{pulse,k,max});});
 const q=lost?()=>"?":f=>f();
 o+=House.boardText({title:ENV.ph==="night"?"Tonight":"Today",working:CREW.filter(c=>plan[c.id].st==="work").length,stuck:q(()=>crates.filter(c=>c.stage==="failed").length),waiting:q(()=>crates.filter(c=>c.stage==="yours").length)});
 // a note stuck to the front of the desk for the first two things that need a yes
 if(!lost)crates.filter(c=>c.stage==="yours").slice(0,2).forEach((c,i)=>{o+=`<g transform="translate(${606+i*74} 696) rotate(${i?3:-4})"><rect x="-27" y="-10" width="56" height="19" rx="1" fill="#ffe58f" stroke="#0c0b14" stroke-width="1.4"/><text x="1" y="3" font-size="9.5" fill="#2a2418" text-anchor="middle" font-weight="600">${esc(cut(c.t,11))}</text></g>`;});
 $("#overlay").innerHTML=o;}
/* ============ look at one room: lookAt(id), and lookAt(null) for the whole house ============
   id is a room id from ROOMS (data.js). A phone swipes to that part, a wide screen moves the camera slowly. Returns false for a room that does not exist. Other files should use this and nothing else to move the view */
function lookAt(id){if(id&&!BOX[id])return false;if(vert){if(id){let b=0;PARTS.forEach((p,i)=>{if(Math.abs(p[1]-mid(id))<Math.abs(PARTS[b][1]-mid(id)))b=i;});goPart(b);}return true;}
 $("#world").classList.add("look");tvLook(id||null);return true;}
/* ============ a phone: swipe between the parts ============ */
let partAt=-1;
function goPart(i){i=Math.max(0,Math.min(PARTS.length-1,i));const st=$("#stage");st.scrollTo({left:(PARTS[i][1]-VIEW.x)*UNIT-st.clientWidth/2,behavior:reduce?"auto":"smooth"});}
function markPart(){if(!vert)return;const st=$("#stage"),nav=$("#parts"),c=VIEW.x+(st.scrollLeft+st.clientWidth/2)/UNIT;let b=0;PARTS.forEach((p,i)=>{if(Math.abs(p[1]-c)<Math.abs(PARTS[b][1]-c))b=i;});placeMoon();
 if(b===partAt)return;partAt=b;[...nav.children].forEach((e,i)=>e.setAttribute("aria-current",String(i===b)));const e=nav.children[b];nav.scrollTo({left:e.offsetLeft-nav.clientWidth/2+e.offsetWidth/2,behavior:reduce?"auto":"smooth"});}
function partsInit(){const nav=$("#parts"),st=$("#stage");PARTS.forEach((p,i)=>{const b=document.createElement("button");b.textContent=p[0];b.onclick=()=>goPart(i);nav.append(b);});
 st.addEventListener("scroll",markPart,{passive:true});if(vert){st.scrollLeft=(PARTS[1][1]-VIEW.x)*UNIT-st.clientWidth/2;markPart();}}

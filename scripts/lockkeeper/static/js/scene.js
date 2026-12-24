/* Lockkeeper lock house: building the scene, moving the crew, room state, overlays. Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
/* ============ static scene ============ */
let dynG,trailG;
function build(){layout();S=LOOKS[LOOK];const bw=VW-2*M+28,bx=M-14;
 const bottom=B0+rows*RH+(rows+1)*GAP;let h=`<svg xmlns="http://www.w3.org/2000/svg"></svg>`;
 let o=defs()+rc(0,0,VW,VH,"url(#gSky)",0,0);
 // stars + moon
 let seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;

 const PH=phaseNow();
 for(let i=0;i<(PH==="night"?70:PH==="dusk"?24:0);i++)o+=ci(rnd()*VW,rnd()*(B0-10),rnd()*1.3+.4,"#cfd6e6",0,`opacity="${.3+rnd()*.5}"${i%3===0?' class="flick"':""}`);
 if(PH==="day"||PH==="dawn"||PH==="dusk")o+=ci(VW-110,PH==="day"?60:96,52,"#ffe9a8",0,'opacity=".35"')+ci(VW-110,PH==="day"?60:96,22,"#ffd24a",1);
 else o+=ci(VW-110,64,60,"url(#gMoon)",0)+ci(VW-110,64,22,"#fff3d0",1)+ci(VW-101,58,19,S.sky[1],0);
 // roof
 const rt=B0-100;
 o+=pa(`M${bx-10},${B0+2} L${bx+70},${rt} L${bx+bw-70},${rt} L${bx+bw+10},${B0+2} Z`,"url(#gRoof)",1);
 for(let k=0;k<5;k++)o+=ln(bx+30-k*-6,rt+16+k*14,bx+bw-30+k*-6,rt+16+k*14,"#00000033",1.4);
 o+=rc(bx+34,rt-34,26,44,"#2a1c20",2)+rc(bx+30,rt-40,34,10,"#3a2a30",2);
 for(let k=0;k<3;k++)o+=`<circle cx="${bx+47+k*4}" cy="${rt-48}" r="${7+k*2}" fill="#aab" opacity=".25" class="steam" style="animation-delay:${k*.9}s"/>`;

 if(xmasOn()){const pts=[[bx-10,B0+2],[bx+70,rt],[bx+bw-70,rt],[bx+bw+10,B0+2]],segs=[];let tot=0;for(let k=0;k<3;k++){const l=Math.hypot(pts[k+1][0]-pts[k][0],pts[k+1][1]-pts[k][1]);segs.push(l);tot+=l;}
  let g=`<path d="M${pts.map(q=>q.join(",")).join(" L")}" fill="none" stroke="#1d2a22" stroke-width="2" opacity=".8"/>`;const n=Math.floor(tot/24);
  for(let k=0;k<=n;k++){let d=k/n*tot,si=0;while(si<2&&d>segs[si]){d-=segs[si];si++;}const t=d/segs[si],x=pts[si][0]+(pts[si+1][0]-pts[si][0])*t,y=pts[si][1]+(pts[si+1][1]-pts[si][1])*t,c=["#ff5a5a","#ffd37a","#5fcf86","#7fb8ff"][k%4];
   g+=`<circle cx="${x.toFixed(1)}" cy="${(y+3).toFixed(1)}" r="3.6" fill="${c}" class="tw" style="animation-delay:${(k%5)*.37}s"/>`;}
  o+=g;}
 // lantern on roof corner
 o+=ln(bx+bw-30,rt+4,bx+bw-30,rt-16,"#3b2a1c",3)+rc(bx+bw-38,rt-34,16,20,"#f5a623",4)+rc(bx+bw-35,rt-30,10,12,"#ffe0a0",2,0)+lampGlow(bx+bw-30,rt-24,50,50,"glA",.9);
 // frame
 o+=rc(bx,B0,bw,bottom-B0+0,S.frame,4,1);
 // board dormer placed later (dynamic text)
 // rooms
 ROOMS.forEach((r,i)=>{const c=cell(i);o+=`<g transform="translate(${c.x} ${c.y})" ${S.wob?'filter="url(#wob)"':""}>${shell(r,i)}<g clip-path="url(#cp${i})">${furniture(r.id)}</g>${plaque(r)}</g>`;});
 // foundation & water
 const wy=bottom+16;
 o+=rc(bx-6,bottom,bw+12,18,"#1b2130",3)+[...Array(Math.floor(bw/60))].map((_,k)=>ln(bx+10+k*60,bottom+3,bx+10+k*60,bottom+15,"#00000044",1.4)).join("");
 o+=rc(0,wy,VW,VH-wy,"url(#gWater)",0,0);
 for(let k=0;k<26;k++)o+=ln(rnd()*VW,wy+14+rnd()*(VH-wy-24),0,0,"#8fb3e8",0)+"";
 ROOMS.forEach((r,i)=>{if(i>=ROOMS.length-cols){const c=cell(i);for(let k=0;k<4;k++)o+=`<rect x="${c.x+30+k*52}" y="${wy+4}" width="26" height="${34+k*8}" fill="${r.acc}" opacity=".10" class="flick" style="animation-delay:${k*.6}s"/>`;}});
 for(let k=0;k<12;k++)o+=ln(40+rnd()*(VW-80),wy+10+rnd()*(VH-wy-18),40+rnd()*(VW-80)+40,wy+10+rnd()*0,"#8fb3e8",0)+"";
 for(let k=0;k<14;k++){const x=rnd()*VW,y=wy+14+rnd()*(VH-wy-26);o+=ln(x,y,x+26+rnd()*30,y,"#9fc0ee",1.4,`opacity=".22" class="flick" style="animation-delay:${rnd()*3}s"`);}
 // lock gate at far right
 const gx=VW-(vert?34:56);
 o+=rc(gx,wy-6,10,VH-wy+6,"#2a2f3b",2)+rc(gx-5,wy-12,20,8,"#3b4152",2)+rc(gx-6,wy+22,VW-gx+6,7,"#4a3322",2)+ln(gx,wy+8,gx-40,wy+8,"#4a3322",6)+ci(gx+5,wy-20,6,"#f5a623",1)+lampGlow(gx+5,wy-20,36,36,"glA",.8);
 // boat
 const dc=cell(ROOMS.length-1),bxx=dc.x+10,byy=wy+16;
 o+=`<g id="boat" class="sail" style="transform:translate(0px,0px)">${pa(`M${bxx},${byy} L${bxx+190},${byy} Q${bxx+176},${byy+32} ${bxx+150},${byy+34} L${bxx+34},${byy+34} Q${bxx+8},${byy+30} ${bxx},${byy}Z`,"#6a4a2a",1)}${rc(bxx+4,byy-3,182,6,"#8a5f36",2)}${rc(bxx+100,byy-40,4,38,"#3b2a1c",1)}${pa(`M${bxx+104},${byy-40} L${bxx+150},${byy-6} L${bxx+104},${byy-6}Z`,"#e8e0c8",1)}${ci(bxx+16,byy-8,5,"#f5a623",1)}${lampGlow(bxx+16,byy-8,30,30,"glA",.8)}</g>`;
 o+=`<g id="hitlayer">${ROOMS.map((r,i)=>{const c=cell(i);return `<rect data-room="${r.id}" x="${c.x}" y="${c.y}" width="${RW}" height="${RH}" fill="#fff" fill-opacity="0" style="cursor:pointer"/>`;}).join("")}</g>`;
 o+=`<g id="trails"></g><g id="dyn"></g><g id="overlay"></g>`;
 if(S.grain)o+=`<rect x="0" y="0" width="${VW}" height="${VH}" filter="url(#grain)" opacity=".22" style="mix-blend-mode:multiply;pointer-events:none"/>`;
 svg.innerHTML=o;
 svg.setAttribute("viewBox",`0 0 ${VW} ${VH}`);svg.setAttribute("preserveAspectRatio","xMidYMin meet");
 if(vert){svg.style.height=(innerWidth*VH/VW)+"px";$("#stage").style.height="auto";}else{svg.style.height="100%";$("#stage").style.height="";}
 trailG=$("#trails");dynG=$("#dyn");
 svg.querySelectorAll("[data-room]").forEach(e=>e.addEventListener("click",()=>pickRoom(e.dataset.room)));
 if(typeof TV!=="undefined"&&TV.on&&TV.cam&&!reduce)tvSetView(TV.cam);if(STILL){const c=rorg("workshop");svg.setAttribute("viewBox",`${c.x-18} ${c.y-14} ${RW+36} ${RH+28}`);svg.setAttribute("preserveAspectRatio","xMidYMid meet");svg.style.height="100vh";}
 makeDyn();}
/* ============ dynamic ============ */
let WK=[],CRT={};
function crateAbs(room,idx){const o=rorg(room);if(room==="dock"){const dc=o,wy=B0+rows*RH+(rows+1)*GAP+16,bx=dc.x+10;const P=[[50,-8],[80,-8],[110,-8],[65,-30],[95,-30]];const p=P[Math.min(idx,P.length-1)];return[bx+p[0],wy+16+p[1]+6];}
 const sl=SLOTS[room]||[];const p=sl[Math.min(idx,sl.length-1)]||[100,150];return[o.x+p[0],o.y+p[1]];}
function makeDyn(){dynG.innerHTML="";WK=CREW.map(c=>{const g=document.createElementNS("http://www.w3.org/2000/svg","g");g.setAttribute("class","wk");g.dataset.id=c.id;dynG.appendChild(g);const inner=document.createElementNS("http://www.w3.org/2000/svg","g");g.appendChild(inner);g.addEventListener("click",e=>{e.stopPropagation();pickWorker(c.id);});return{c,g,inner,x:null,y:null,state:"off",room:"break"};});CRT={};
 const ov=$("#overlay");ov.innerHTML="";apply(true);}
function ensureCrate(c){if(CRT[c.id])return CRT[c.id];const g=document.createElementNS("http://www.w3.org/2000/svg","g");g.setAttribute("class","cr");g.dataset.id=c.id;dynG.appendChild(g);g.addEventListener("click",e=>{e.stopPropagation();pickCrate(c.id);});const inner=document.createElementNS("http://www.w3.org/2000/svg","g");g.appendChild(inner);CRT[c.id]={g,inner,x:null,y:null,stage:null};return CRT[c.id];}
function moveTo(o,x,y,snap){o.g.style.transition=snap||reduce?"none":"";if(o.dl){if(!snap&&!reduce)o.g.style.transitionDelay=o.dl;o.dl="";}o.g.style.transform=`translate(${x}px,${y}px)`;if(snap){void o.g.getBoundingClientRect();o.g.style.transition="";}}
function workerPlan(){const asks=[];let restIdx=0,mt=meeting;const plan={};
 CREW.forEach(c=>{const d=duty[c.id],fog=fogIds.includes(c.id)||allFog;let st=fog?"fog":d?d[1]:"off";if(c.id==="cloudb"&&!fog)st="off";
  let room=c.home;if(fog||c.id==="cloudb")room=c.home;else if(mt)room="break";else if(st==="ask")room="office";else if(st==="off"||st==="idle")room="break";
  if(mt&&!fog&&c.id!=="cloudb")st="meet";plan[c.id]={st,room,line:mt&&!fog&&c.id!=="cloudb"?"is at the meeting":d?d[0]:(fog?"cannot be seen right now":"is resting"),fog};});
 // positions
 const rest=CREW.filter(c=>plan[c.id].room==="break"&&c.id!=="cloudb");rest.forEach((c,i)=>{const r=REST[i]||REST[REST.length-1];plan[c.id].pos=[r[0],r[1]];plan[c.id].sit=!!r[2];});
 const offc=CREW.filter(c=>plan[c.id].room==="office");offc.forEach((c,i)=>{plan[c.id].pos=[96+i*34,210];});
 CREW.forEach(c=>{if(!plan[c.id].pos){plan[c.id].pos=c.id==="cloudb"?[218,122]:[c.hx,c.home==="workshop"?208:208];}});
 return plan;}
function a11y(){const nm=(e)=>{const d=e.dataset;if(d.room){const r=ROOMS.find(x=>x.id===d.room);return r?r.name.charAt(0)+r.name.slice(1).toLowerCase()+" room":"";}
  if(e.classList.contains("wk")){const w=WK.find(x=>x.c.id===d.id);return w?w.c.name+", "+w.c.job:"";}
  if(e.classList.contains("cr")){const c=crates.find(x=>x.id===d.id);return c?"Change: "+c.t+" ("+c.repo+" #"+c.n+")":"";}return"";};
 svg.querySelectorAll("[data-room],.wk,.cr").forEach(e=>{const l=nm(e);if(!l)return;e.setAttribute("tabindex","0");e.setAttribute("role","button");e.setAttribute("aria-label",l);});}
function apply(snap){const plan=workerPlan();if(typeof paintCorner==="function")paintCorner();
 WK.forEach(w=>{const p=plan[w.c.id],o=rorg(p.room),c=w.c;const st=p.st==="idle"?"idle":p.st;
  if(w.room&&w.room!==p.room&&!snap&&!reduce){w.walk=true;clearTimeout(w.wt);w.wt=setTimeout(()=>{w.walk=false;w.key=null;apply();},1800);}
  const key=c.id+st+(p.sit?1:0)+LOOK+(w.walk?"w":"")+(typeof artKey==="function"?artKey(c):"");
  if(w.key!==key){w.key=key;if(!(typeof liveMount==="function"&&liveMount(w,c,p,st))){w.inner.innerHTML=`<g ${p.fog?'filter="url(#gray)" opacity=".7"':""} ${c.kind==="cloud"?'stroke-dasharray=""':""} ${S.wob?'filter="url(#wob)"':""}>${charSVG(c.kind,p.st==="fog"?"fog":st==="off"?"off":st,p.sit,w.walk?"walk":p.room===c.home?"home":undefined)}</g>`;if(!p.sit&&c.kind!=="cloud"&&st!=="work")w.inner.firstChild.classList.add("breathe");}}
  w.state=p.st;w.room=p.room;w.line=p.line;w.pos=p.pos;
  const x=o.x+p.pos[0],y=o.y+p.pos[1];moveTo(w,x,y,snap);w.x=x;w.y=y;});
 // crates
 const seen={},counts={};
 crates.forEach(c=>{const room=STAGE_ROOM[c.stage],k=counts[room]=(counts[room]||0);counts[room]++;const o=ensureCrate(c);seen[c.id]=1;const vis=room==="dock"?k<5:k<(SLOTS[room]||[]).length;
  const [x,y]=crateAbs(room,k);if(o.stage!==c.stage||false){o.inner.innerHTML=crateSVG(c,false);o.hl=false;
   if(o.stage&&o.x!==null&&!snap&&!reduce&&typeof liveHandover==="function")liveHandover(o,o.stage,c.stage,c);
   if(o.stage&&o.x!==null&&!snap&&!reduce){const t=document.createElementNS("http://www.w3.org/2000/svg","line");t.setAttribute("x1",o.x);t.setAttribute("y1",o.y-8);t.setAttribute("x2",x);t.setAttribute("y2",y-8);t.setAttribute("stroke",AREAC[c.area]);t.setAttribute("stroke-width","3");t.setAttribute("stroke-dasharray","6 5");t.setAttribute("stroke-linecap","round");t.setAttribute("class","trail");trailG.appendChild(t);setTimeout(()=>t.remove(),2700);}}
  o.stage=c.stage;o.g.style.display=vis?"":"none";if(vis){moveTo(o,x,y,snap||o.x===null);o.x=x;o.y=y;}else{o.x=null;}});
 Object.keys(CRT).forEach(id=>{if(!seen[id]){CRT[id].g.remove();delete CRT[id];}});
 // sort so lower things draw on top
 [...dynG.children].sort((a,b)=>(parseFloat((a.style.transform.match(/,\s*([\d.\-]+)px/)||[0,0])[1]))-(parseFloat((b.style.transform.match(/,\s*([\d.\-]+)px/)||[0,0])[1]))).forEach(e=>dynG.appendChild(e));
 overlays(counts,plan);words();paintNext();paintHealth();paintLamp();paintCue();a11y();}
function wrap2(t,n){const w=String(t).split(/\s+/);let a="",b="";for(const x of w){if(!b&&(a+" "+x).trim().length<=n)a=(a+" "+x).trim();else b=(b+" "+x).trim();}if(a===""){a=String(t).slice(0,n);b=String(t).slice(n);}return[a,b.length>n?b.slice(0,n-1)+"…":b];}
function roomState(id,plan,counts){const inRoom=CREW.filter(c=>plan[c.id].room===id),blind=allFog||ghFog;
 if(blind&&["workshop","testing","office","dock"].includes(id))return["#aaa9a0","cannot see",id==="office"?"I cannot see your list right now.":"I cannot see GitHub right now."];
 const work=inRoom.filter(c=>plan[c.id].st==="work"),nm=c=>c.name+": "+plan[c.id].line.replace(/^is /,"");
 if(id==="office"){const n=counts.office||0;return[n?"#4ade80":"#6b7487",n?"needs you":"quiet",n?`${n} waiting for your yes`:"Nothing waiting for you."];}
 if(id==="dock"){const n=counts.dock||0;return["#4ad8c0",n?"merged":"quiet",n?`${n} merged today`:"Nothing merged today."];}
 if(id==="break"){const n=inRoom.filter(c=>!plan[c.id].fog).length;return[meeting?"#f5a623":"#6b7487",meeting?"meeting":"resting",meeting?"Morning meeting":n?`${n} resting`:(fogIds.length||blind?"Nobody resting that I can see.":"Empty. Everyone is working.")];}
 if(id==="workshop"){const f=crates.filter(c=>c.stage==="failed").length,n=counts.workshop||0,d=n-f;
  const l=work[0]?nm(work[0]):crewOn?"Nobody working here.":"Can't see the Claudes yet.";
  return[f?"#e24b4a":work.length?"#f5a623":"#6b7487",f?"stuck":work.length?"working":"quiet",l,(f||d)?`${f?f+" stuck":""}${f&&d?", ":""}${d?d+(d===1?" draft":" drafts"):""}`:""];}
 if(id==="testing"){const n=counts.testing||0;const sp=plan.sparks;return[work.length?"#f5a623":"#6b7487",work.length?"working":"quiet",sp.fog?"I cannot see GitHub right now.":work[0]?"Sparks: "+sp.line.replace(/^is /,""):"Nobody testing now.",n?`${n} on the bench`:""];}
 const c=CREW.find(x=>x.home===id),p=plan[c.id];
 if(p.fog)return["#aaa9a0","cannot see",crewShort()];
 if(meeting)return["#6b7487","quiet",`${c.name} is at the meeting.`];
 if(id==="report")return["#6b7487","quiet",p.st==="work"?"Quill: writing the canal report":"Quill is off duty. No report is scheduled."];
 if(id==="night")return[p.st==="work"?"#f5a623":"#6b7487",p.st==="work"?"working":"quiet",p.st==="work"?"Tick: "+p.line.replace(/^is /,""):"No scheduled job is running."];
 return[p.st==="work"?"#f5a623":"#6b7487",p.st==="work"?"working":"quiet",`${c.name}: ${p.line.replace(/^is /,"")}`];}
function overlays(counts,plan){const ov=$("#overlay");let o="";const blind=allFog||ghFog;
 ROOMS.forEach((r,i)=>{const c=cell(i),[col,word,l1,l2]=roomState(r.id,plan,counts);
  o+=`<g transform="translate(${c.x} ${c.y})" style="pointer-events:none">`;
  o+=ci(RW-16,22,5.5,col,0,`${word==="needs you"||word==="stuck"?'class="pulse"':""}`);
  if(!vert){o+=tx(D+10,50,cut(l1.replace("Second Claude on your PC","2nd Claude on PC").replace("Claude on your PC","Claude on PC"),36),10.5,"#d7d8d0")+(l2?tx(D+10,RH-3,cut(l2,40),10,"#cfd1c8"):"");}
  if(r.id==="office"&&!blind){const ys=crates.filter(x=>x.stage==="yours");ys.slice(0,3).forEach((n,k)=>{const x=20,y=64+k*34,[a,b]=wrap2(n.t,15);o+=`<g transform="rotate(${k%2?1.6:-1.8} ${x+50} ${y+15})">${rc(x,y,100,30,"#ffe9a8",1.5,0)}${rc(x,y,100,4,AREAC[n.area]||"#9aa3b5",0,0)}${tx(x+5,y+15,a,9.5,"#2a2418","start",600,'stroke="none"')}${b?tx(x+5,y+26,b,9.5,"#2a2418","start",600,'stroke="none"'):""}</g>`;});
   if(ys.length>3)o+=tx(70,176,"+"+(ys.length-3)+" more",10.5,"#e8e8e0","middle");}
  if(r.id==="workshop"&&!blind&&(counts.workshop||0)>4)o+=tx(RW-12,RH-9,"+"+((counts.workshop)-4)+" more crates",10.5,"#e8e8e0","end");
  if(r.id==="testing"&&!blind&&(counts.testing||0)>3)o+=tx(RW-12,RH-9,"+"+((counts.testing)-3)+" more on the bench",10.5,"#e8e8e0","end");
  o+="</g>";});
 if(!blind&&(counts.dock||0)>5){const dc=cell(ROOMS.length-1),wy=B0+rows*RH+(rows+1)*GAP+16;o+=tx(dc.x+98,wy+62,"+"+(counts.dock-5)+" more merged today",11,"#e8e8e0","middle");}
 const bw=vert?300:700,bx=VW/2-bw/2,by=B0-96;
 const w=CREW.filter(c=>plan[c.id].st==="work"),stk=crates.filter(c=>c.stage==="failed"),yrs=crates.filter(c=>c.stage==="yours");
 const col=(x,title,color,items)=>`${tx(x,by+26,title,11.5,color,"start",600,'stroke="none"')}${items.length?"":tx(x,by+50,blind?"cannot see":"nothing",12,"#9a8e70","start",500,'stroke="none"')}${items.slice(0,items.length>2?1:2).map((t,k)=>tx(x,by+50+k*19,cut(t,30),12,"#2a2418","start",500,'stroke="none"')).join("")}${items.length>2?tx(x,by+69,"+"+(items.length-1)+" more",11.5,"#7a6a48","start",600,'stroke="none"'):""}`;
 let bd=`<g style="pointer-events:none">${rc(bx,by,bw,84,"#e9e0c4",5)}${rc(bx+3,by+3,bw-6,78,"#f4eed8",3,0)}${ci(bx+10,by-1,3,"#e24b4a",1)}${ci(bx+bw-10,by-1,3,"#e24b4a",1)}`;
 if(vert){bd+=tx(VW/2,by+34,blind?"cannot see GitHub":`${w.length} working · ${stk.length} stuck · ${yrs.length} for you`,14,"#2a2418","middle",600,'stroke="none"')+tx(VW/2,by+56,"team board",9.5,"#8a7a5a","middle",500,'stroke="none"');}
 else{const cw=bw/3;bd+=ln(bx+cw,by+12,bx+cw,by+72,"#c9bf9f",1)+ln(bx+cw*2,by+12,bx+cw*2,by+72,"#c9bf9f",1);
  bd+=col(bx+12,"WORKING","#b87a10",w.map(c=>`${c.name.replace("Second Claude on your PC","PC Claude 2").replace("Claude on your PC","PC Claude")}: ${plan[c.id].line.replace(/^is /,"")}`))+col(bx+cw+12,"STUCK","#c0392b",blind?[]:stk.map(c=>c.t))+col(bx+cw*2+12,"WAITING FOR YOU","#2a8a4a",blind?[]:yrs.map(c=>c.t));}
 bd+="</g>";
 ov.innerHTML=o+(meeting?"":bd);}

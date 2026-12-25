/* Lockkeeper lock house: sound, pills, demo mode, live refresh, init. Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
/* ============ boot ============ */
const SND={ctx:null,on:false,gain:null,need:null,fail:null};
function sndStart(){const C=window.AudioContext||window.webkitAudioContext;if(!C)return false;SND.ctx=SND.ctx||new C();const c=SND.ctx;if(!SND.gain){const n=c.sampleRate*2,b=c.createBuffer(1,n,c.sampleRate),d=b.getChannelData(0);let l=0;for(let i=0;i<n;i++){l=(l+.02*(Math.random()*2-1))/1.02;d[i]=l*3.5;}const src=c.createBufferSource();src.buffer=b;src.loop=true;const f=c.createBiquadFilter();f.type="lowpass";f.frequency.value=420;SND.gain=c.createGain();SND.gain.gain.value=0;src.connect(f);f.connect(SND.gain);SND.gain.connect(c.destination);src.start();}
 c.resume();SND.gain.gain.setTargetAtTime(.05,c.currentTime,.4);return true;}
function sndTone(freqs,peak,step,len){if(!SND.on||!SND.ctx||document.hidden)return;const c=SND.ctx,t=c.currentTime;freqs.forEach((fq,i)=>{const o=c.createOscillator(),g=c.createGain();o.type="sine";o.frequency.value=fq;g.gain.setValueAtTime(0,t+i*step);g.gain.linearRampToValueAtTime(peak,t+i*step+.03);g.gain.exponentialRampToValueAtTime(.0001,t+i*step+len);o.connect(g);g.connect(c.destination);o.start(t+i*step);o.stop(t+i*step+len+.1);});}
function sndChime(){sndTone([660,880],.08,.18,1.2);}   /* something now waits for you */
function sndDone(){sndTone([523,659,784],.06,.14,1.0);}   /* a change really merged */
function sndSoft(){sndTone([294],.07,0,1.4);}   /* a check newly failed: one low, gentle note, never an alarm */
function sndToggle(){const b=$("#snd");if(!SND.on){if(!sndStart())return;SND.on=true;}else{SND.on=false;if(SND.gain)SND.gain.gain.setTargetAtTime(0,SND.ctx.currentTime,.2);}b.classList.toggle("on",SND.on);b.setAttribute("aria-pressed",String(SND.on));b.textContent="Sound: "+(SND.on?"on":"off");}

function sndWatch(m){const f=(m.boats||[]).filter(b=>b.stage!=="shipped"&&b.checks==="red"&&!b.routine).length;if(SND.fail!==undefined&&SND.fail!==null&&f>SND.fail&&!(location.hash||"").startsWith("#demo"))sndSoft();SND.fail=f;const n=(m.boats||[]).filter(b=>b.stage!=="shipped"&&isNeed(b)).length;if(SND.need!==null&&n>SND.need)sndChime();SND.need=n;}
function setModel(m,snap){setFrom(m);apply(!!snap);sndWatch(m);daysWatch(m);morningWatch(m);}
function mkPill(t,fn,id){const b=document.createElement("button");b.className="pill";b.textContent=t;if(id)b.id=id;b.onclick=fn;return b;}
const CREWDEMO={available:true,written_at:new Date().toISOString(),sessions:[{state:"busy",repo:"atlas-infra"},{state:"idle",repo:"ramone-voice"}],jobs:{known:true,total:28,running:["the 12:00 digest"],failed:["a private job"]},reporter:{state:"not_scheduled"},ramone:{running:true,state:"idle",gaming:false}};
function demoWith(k){const m=demoModel(k);if((location.hash||"").includes("crew"))m.crew=CREWDEMO;return m;}
function startDemo(kind){demoMode=true;$("#tag").style.display="block";const d=$("#demo");d.replaceChildren(...[["normal","normal"],["quiet","quiet"],["busy","busy day"],["empty","empty"],["fog","fog"],["storm","storm"]].map(([k,n])=>{const b=mkPill(n,()=>{d.querySelectorAll("button").forEach(x=>x.classList.toggle("on",x===b));allFog=false;setModel(demoWith(k),false);});if(k===kind)b.classList.add("on");return b;}));allFog=false;setModel(demoWith(kind),true);}
let SIZE="";let ESTAT=0; // when the estate map was last read
async function live(){await readWeather();if(typeof readHome==="function")await readHome();try{const r=await fetch("api/canal");if(!r.ok)throw 0;$("#stale").textContent="";allFog=false;try{const nr=await fetch("api/notes");NOTES=nr.ok?await nr.json():null;}catch(e2){NOTES=null;}if(Date.now()-ESTAT>290000){ESTAT=Date.now();readEstate().then(()=>apply(false));}setModel(await r.json(),!MD);}catch(e){if(!MD){allFog=true;setModel(FOGMODEL(),true);}else{$("#stale").textContent="I could not refresh just now, so this may be a minute old.";}}}
function paintHealth(){const b=$("#hl");if(!b)return;const h=healthWords();b.className="pill hl "+h.cls;b.querySelector("span").textContent=h.text;}
function init(){const p=$("#pills");
 /* A few pills stay in view. Everything else sits behind one Menu button, so the top of the page stays quiet. */
 const hb=document.createElement("button");hb.id="hl";hb.className="pill hl";hb.innerHTML="<i></i><span></span>";hb.onclick=sheetSees;
 const menu=document.createElement("div");menu.id="menu";menu.hidden=true;menu.setAttribute("role","group");menu.setAttribute("aria-label","More buttons");
 const mm=mkPill("Morning meeting",()=>{meeting=!meeting;mm.classList.toggle("on",meeting);apply(false);});mm.classList.add("mm");
 const extra=[mkPill("Who's who",whosWho),mm,mkPill("Dusty shelf",sheetDusty),mkPill("Replay last night",startReplay),mkPill("More detail",sheetMore),mkPill("Estate room",sheetEstate),mkPill("Sound: off",sndToggle,"snd"),mkPill("TV mode",tvToggle,"tvbtn")];
 menu.append(...extra);
 const mo=mkPill("Menu",()=>{menu.hidden=!menu.hidden;mo.setAttribute("aria-expanded",String(!menu.hidden));mo.classList.toggle("on",!menu.hidden);});mo.classList.add("more");mo.setAttribute("aria-expanded","false");mo.setAttribute("aria-controls","menu");
 p.append(hb,mkPill("Today",sheetToday),mkPill("What happened",sheetEvents),mkPill("Failed jobs",sheetDrawer),mo);
 p.parentNode.insertBefore(menu,p.nextSibling);
 document.addEventListener("click",e=>{if(!menu.hidden&&!menu.contains(e.target)&&e.target!==mo&&!mo.contains(e.target)){menu.hidden=true;mo.setAttribute("aria-expanded","false");mo.classList.remove("on");}});
 document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!menu.hidden){menu.hidden=true;mo.setAttribute("aria-expanded","false");mo.classList.remove("on");mo.focus();}});
 svg.addEventListener("keydown",e=>{if((e.key==="Enter"||e.key===" ")&&e.target.matches&&e.target.matches("[data-room],.wk,.cr,[data-secret]")){e.preventDefault();e.target.dispatchEvent(new MouseEvent("click",{bubbles:true}));}});
 build();partsInit();tvInit();
 const h=(location.hash||"").slice(1);
 if(h.startsWith("demo")){startDemo((/^demo-?(quiet|normal|busy|empty|fog|storm)/.exec(h)||[])[1]||"normal");}
 else{live();setInterval(live,60000);focusInit();}
setPhase();setInterval(setPhase,60000);
 let rt;new ResizeObserver(()=>{const s=$("#stage"),z=s.clientWidth+"x"+(vert?innerHeight:s.clientHeight);if(z===SIZE)return;SIZE=z;clearTimeout(rt);rt=setTimeout(()=>{const at=partAt;build();if(vert&&at>=0){partAt=-1;const st=$("#stage");st.scrollLeft=(PARTS[at][1]-VIEW.x)*UNIT-st.clientWidth/2;markPart();}},150);}).observe($("#stage"));}
init();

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
function setModel(m,snap){setFrom(m);apply(!!snap);sndWatch(m);daysWatch(m);}
function mkPill(t,fn,id){const b=document.createElement("button");b.className="pill";b.textContent=t;if(id)b.id=id;b.onclick=fn;return b;}
const CREWDEMO={available:true,written_at:new Date().toISOString(),sessions:[{state:"busy",repo:"atlas-infra"},{state:"idle",repo:"ramone-voice"}],jobs:{known:true,total:28,running:["the 12:00 digest"],failed:["a private job"]},reporter:{state:"not_scheduled"},ramone:{running:true,state:"idle",gaming:false}};
function demoWith(k){const m=demoModel(k);if((location.hash||"").includes("crew"))m.crew=CREWDEMO;return m;}
function startDemo(kind){demoMode=true;$("#tag").style.display="block";const d=$("#demo");d.replaceChildren(...[["normal","normal"],["quiet","quiet"],["busy","busy day"],["empty","empty"],["fog","fog"],["storm","storm"]].map(([k,n])=>{const b=mkPill(n,()=>{d.querySelectorAll("button").forEach(x=>x.classList.toggle("on",x===b));allFog=false;setModel(demoWith(k),false);});if(k===kind)b.classList.add("on");return b;}));allFog=false;setModel(demoWith(kind),true);}
async function live(){try{const r=await fetch("api/canal");if(!r.ok)throw 0;$("#stale").textContent="";allFog=false;try{const nr=await fetch("api/notes");NOTES=nr.ok?await nr.json():null;}catch(e2){NOTES=null;}const nk=!NOTES||NOTES.available!==true?"x":(NOTES.notes||[]).length+":"+(NOTES.notes||[]).some(x=>x.by==="ramone");if(nk!==NOTESKEY){NOTESKEY=nk;build();}setModel(await r.json(),!MD);}catch(e){if(!MD){allFog=true;setModel(FOGMODEL(),true);}else{$("#stale").textContent="I could not refresh just now, so this may be a minute old.";}}}
function paintHealth(){const b=$("#hl");if(!b)return;const h=healthWords();b.className="pill hl "+h.cls;b.querySelector("span").textContent=h.text;}
function paintCue(){const c=$("#cue");if(!c)return;c.classList.toggle("on",vert&&scrollY<60&&document.documentElement.scrollHeight>innerHeight+80);}
function init(){const p=$("#pills");
 p.append(mkPill("Who's who",whosWho),mkPill("Morning meeting",()=>{meeting=!meeting;$(".pill.mm").classList.toggle("on",meeting);apply(false);}),mkPill("What happened",sheetEvents),mkPill("Failed jobs",sheetDrawer),mkPill("Dusty shelf",sheetDusty),mkPill("Replay last night",startReplay),mkPill("More detail",sheetMore),mkPill("Sound: off",sndToggle,"snd"));
 p.children[1].classList.add("mm");const hb=document.createElement("button");hb.id="hl";hb.className="pill hl";hb.innerHTML="<i></i><span></span>";hb.onclick=sheetSees;p.prepend(hb);const tb=document.createElement("button");tb.id="tvbtn";tb.className="pill";tb.textContent="TV mode";tb.onclick=tvToggle;p.append(tb);const eb=document.createElement("button");eb.className="pill";eb.textContent="Estate room";eb.onclick=sheetEstate;p.append(eb);const db=document.createElement("button");db.className="pill";db.textContent="Today";db.onclick=sheetToday;p.append(db);
 p.classList.add("fold");const mo=document.createElement("button");mo.className="pill more";mo.textContent="More";mo.setAttribute("aria-expanded","false");mo.onclick=()=>{const f=p.classList.toggle("fold");mo.textContent=f?"More":"Fewer";mo.setAttribute("aria-expanded",String(!f));paintCue();};p.insertBefore(mo,p.children[4]);
 svg.addEventListener("keydown",e=>{if((e.key==="Enter"||e.key===" ")&&e.target.matches&&e.target.matches("[data-room],.wk,.cr")){e.preventDefault();e.target.dispatchEvent(new MouseEvent("click",{bubbles:true}));}});
 const cue=document.createElement("button");cue.id="cue";cue.textContent="More rooms below";cue.onclick=()=>scrollBy({top:innerHeight*.7,behavior:reduce?"auto":"smooth"});document.body.append(cue);addEventListener("scroll",paintCue,{passive:true});const a=document.createElement("a");a.className="pill";a.href="canal";a.textContent="Old canal view";a.style.textDecoration="none";p.append(a);
 build();tvInit();
 const h=(location.hash||"").slice(1);
 if(h.startsWith("demo")){startDemo(["quiet","normal","busy","empty","fog","storm"].find(k=>h.endsWith(k))||"normal");}
 else{live();setInterval(live,60000);}
setPhase();setInterval(setPhase,60000);
 let rt;addEventListener("resize",()=>{clearTimeout(rt);rt=setTimeout(()=>{build();a11y();paintCue();},150);});}
init();

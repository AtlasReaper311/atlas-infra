/* Lockkeeper lock house: today, trophies and fireworks. Classic script, shares globals with the other files.
   True facts only. Everything here is read from what the page holds right now. Nothing is kept between visits.
   Fireworks fire only when a change really moves to merged while the page is open, never on first load.
   If the server later offers /api/days (a small list of past days) the sheet shows it; today there is none. */
"use strict";
const DAYS={shipped:null,boom:0};
function londonHM(iso){try{return new Date(iso).toLocaleTimeString("en-GB",{timeZone:"Europe/London",hour:"2-digit",minute:"2-digit"});}catch(e){return "";}}
function todayFacts(){
 const blind=allFog||ghFog;if(blind)return null;
 const sh=crates.filter(c=>c.stage==="shipped"),rt=sh.filter(c=>c.routine),own=sh.filter(c=>!c.routine);
 const ats=sh.map(c=>c.at).filter(Boolean).sort();
 return{sh,rt,own,first:ats[0]||"",last:ats[ats.length-1]||"",failed:crates.filter(c=>c.stage==="failed"),yours:crates.filter(c=>c.stage==="yours"),drawerBlind:((MD||{}).drawer||{}).state==="fog",drawer:(((MD||{}).drawer||{}).entries||[])};}
function trophies(f){
 if(!f)return[];const t=[];
 if(f.sh.length>=10)t.push(["Busy dock","10 or more changes merged in the last day: "+f.sh.length+"."]);
 if(f.rt.length>=5)t.push(["Update day","5 or more routine updates merged in the last day: "+f.rt.length+"."]);
 if(!f.failed.length&&!f.drawerBlind&&!f.drawer.length)t.push(["Clean sheet","No failed checks and nothing in the failed-jobs drawer right now."]);
 if(!f.yours.length)t.push(["Tidy desk","Nothing is waiting for Atlas right now."]);
 return t;}
async function sheetToday(){
 const f=todayFacts(),rows=[];
 if(!f){openSheet("Today in the house","I cannot see GitHub right now, so I cannot count today. That is not the same as a quiet day.",[rowEl("I cannot see this","The changes are hidden, not gone.",["can't see","b-guess"])]);return;}
 rows.push(rowEl("Merged in the last day",f.sh.length+" ("+f.own.length+" yours, "+f.rt.length+" routine updates)"+(f.last?". The latest was at "+londonHM(f.last)+" London time.":"."),["real","b-real"]));
 rows.push(rowEl("Stuck right now",f.failed.length?f.failed.map(c=>c.t).join("; "):"Nothing that I can see."));
 rows.push(rowEl("Waiting for Atlas",f.yours.length?f.yours.map(c=>c.t).join("; "):"Nothing."));
 const tr=trophies(f);
 rows.push(rowEl("Trophies earned now",tr.length?"":"None right now. A trophy only shows while it is true."));
 tr.forEach(([a,b])=>rows.push(rowEl("Trophy: "+a,b,["true now","b-real"])));
 rows.push(rowEl("Memories","This page keeps nothing between visits, so it cannot remember past days yet. I will not make any up.",["not kept","b-guess"]));
 openSheet("Today in the house","Counted from what the house can see right now. Merged means in main, not always live.",rows);
 try{const r=await fetch("api/days");if(r.ok){const d=await r.json();if(d&&Array.isArray(d.days)&&$("#st").textContent==="Today in the house"){const m=rows.findIndex(x=>x.textContent.startsWith("Memories"));const extra=d.days.slice(0,14).map(x=>rowEl(String(x.date||""),(x.merged!=null?x.merged+" merged":"merged not recorded")+(x.failed!=null?", "+x.failed+" failed":""),["kept","b-real"]));rows.splice(m,1,rowEl("Past days","Kept by the house server.",["kept","b-real"]),...extra);$("#sb").replaceChildren(...rows);}}}catch(e){}
}
/* Fireworks: one short burst on a canvas when a change really moves to merged while the page is open. */
function fireworks(){
 if(reduce)return;
 const cv=document.createElement("canvas");cv.id="fw";cv.setAttribute("aria-hidden","true");cv.width=innerWidth>>1;cv.height=innerHeight>>1;document.body.append(cv);
 const g=cv.getContext("2d"),cols=["#ffd37a","#4ad8c0","#f5a623","#ff8fa3","#9ad0ff"],P=[];
 for(let b=0;b<3;b++){const cx=cv.width*(.25+.25*b),cy=cv.height*(.25+.1*(b%2));for(let i=0;i<26;i++){const a=i/26*6.283,s=1.2+Math.random()*1.6;P.push({x:cx,y:cy,vx:Math.cos(a)*s,vy:Math.sin(a)*s,l:1,c:cols[(i+b)%5]});}}
 let t0=0;const step=t=>{if(!t0)t0=t;if(t-t0>2400){cv.remove();return;}g.clearRect(0,0,cv.width,cv.height);P.forEach(p=>{p.x+=p.vx;p.y+=p.vy;p.vy+=.03;p.l-=.011;if(p.l>0){g.globalAlpha=Math.max(0,p.l);g.fillStyle=p.c;g.fillRect(p.x,p.y,3,3);}});requestAnimationFrame(step);};
 requestAnimationFrame(step);}
function daysWatch(m){
 if(allFog||ghFog){return;}
 const n=(m.boats||[]).filter(b=>b.stage==="shipped").length;
 if(DAYS.shipped!==null&&n>DAYS.shipped&&!(location.hash||"").startsWith("#demo")){fireworks();sndDone();}
 DAYS.shipped=n;}

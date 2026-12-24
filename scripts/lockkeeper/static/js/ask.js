/* Lockkeeper lock house: tap a crew member and ask. Classic script, shares globals with the other files.
   A few plain questions per crew member. Every answer is built from data the page already holds.
   There is no model here and nothing is invented: when the data is missing, the answer says "I can't see that". */
"use strict";
const CANT="I can't see that right now. That is not the same as nothing happening.";
function askList(titles,max){const t=titles.slice(0,max||5);return t.join("; ")+(titles.length>t.length?"; and "+(titles.length-t.length)+" more":"")+".";}
function askBlind(c){return ghFog||allFog||fogIds.includes(c.id)||(c.src==="reader"&&!crewOn);}
const ASK_ALL=[
 {q:"What are you doing right now?",a:c=>{if(c.src==="guess")return c.name+" cannot be seen live, so I only show it asleep. Nothing is known about it.";const w=WK.find(x=>x.c.id===c.id);if(!w||w.state==="fog")return c.src==="reader"?(crewNote()||CANT):CANT;return c.name+" "+w.line+".";}},
 {q:"How do you know?",a:c=>c.why},
 {q:"Can I trust what you show?",a:c=>c.src==="real"?"Yes, as far as GitHub's answer is right. It is read from GitHub, and it is drawn solid.":c.src==="reader"?(crewOn?"Yes. It is read from the small reader on your PC, which copies only busy or idle and names of folders and jobs.":"Not yet. I need the reader on your PC, and I cannot see it, so I am greyed out and I show nothing."):"No. I am drawn dashed because I cannot be seen live. I only sleep in the window."}];
const ASK_BY={
 sparks:[{q:"What is being tested?",a:c=>{if(askBlind(c))return CANT;const l=crates.filter(x=>x.stage==="checking").map(x=>x.t+" ("+x.repo+" #"+x.n+")");return l.length?"Being checked: "+askList(l)+".":"Nothing is being checked right now.";}},
  {q:"Is anything waiting for me?",a:c=>{if(askBlind(c))return CANT;const l=crates.filter(x=>x.stage==="yours").map(x=>x.t+(x.checks==="approval"?" (needs Approve and run)":" (needs your yes)"));return l.length?l.length+" waiting for you: "+askList(l):"Nothing is waiting for you.";}},
  {q:"Has anything been failing for days?",a:async c=>{const d=await getDays();if(!d)return CANT;if((d.days||[]).length<3)return"I have not kept enough days yet to say.";const m=memoriesFrom(d).filter(x=>x.who==="sparks");return m.length?m.map(x=>x.text).join(" "):"Nothing that I have kept shows a check failing for days in a row.";}},
  {q:"Did anything fail?",a:c=>{if(askBlind(c))return CANT;const l=crates.filter(x=>x.stage==="failed").map(x=>x.t+" ("+x.repo+" #"+x.n+")");return l.length?"Yes: "+askList(l):"No failed checks that I can see.";}}],
 bumper:[{q:"What updates are you carrying?",a:c=>{if(askBlind(c))return CANT;const l=crates.filter(x=>x.routine&&x.stage!=="shipped").map(x=>x.t+" ("+x.repo+")");return l.length?l.length+" routine updates: "+askList(l):"No routine updates are open.";}},
  {q:"How many did you finish today?",a:c=>{if(askBlind(c))return CANT;const n=crates.filter(x=>x.routine&&x.stage==="shipped").length;return n+" routine "+(n===1?"update was":"updates were")+" merged in the last day. Merged means in main, not always live.";}}],
 coder:[{q:"Which repo are you in?",a:c=>{const d=duty[c.id];return askBlind(c)||!d?CANT:"The status file says: "+c.name+" "+d[0]+".";}}],
 coder2:[{q:"Which repo are you in?",a:c=>{const d=duty[c.id];return askBlind(c)||!d?CANT:"The status file says: "+c.name+" "+d[0]+".";}}],
 tick:[{q:"What jobs are running?",a:c=>{const j=((MD||{}).crew||{}).jobs||{};if(!crewOn||!j.known)return CANT;const r=j.running||[];return r.length?"Running now: "+askList(r):"No scheduled job is running right now. The reader can see the list, and it is empty.";}}],
 quill:[{q:"Are you writing the report?",a:c=>{const r=((MD||{}).crew||{}).reporter;if(!crewOn||!r)return CANT;return r.state==="running"?"Yes, the canal report is being written now.":"No. The reporter is "+({not_scheduled:"not scheduled yet",idle:"idle",never:"not run yet"}[r.state]||(r.state?String(r.state).replace(/_/g," "):"not running"))+".";}}],
 ramone:[{q:"Are you in Gaming Mode?",a:c=>{const r=((MD||{}).crew||{}).ramone;if(!crewOn||!r)return CANT;return r.gaming===true?"Yes, so Ramone is keeping quiet.":r.running===false?"Ramone is not running.":r.running===true?"No. Ramone is running.":CANT;}}],
 cloud:[]};
function askBlock(c){
 const box=document.createElement("div");box.className="ask";
 const h=document.createElement("small");h.textContent="Ask "+c.name+". Answers come from what the page can see, nothing else.";box.append(h);
 const out=document.createElement("p");out.className="askout";out.setAttribute("role","status");out.setAttribute("aria-live","polite");
 const qs=[...ASK_ALL,...(ASK_BY[c.kind]||[])];
 const bar=document.createElement("div");bar.className="askbar";
 qs.forEach(x=>{const b=document.createElement("button");b.className="pill";b.textContent=x.q;b.onclick=async()=>{let t;try{t=await x.a(c);}catch(e){t=CANT;}out.textContent=t;};bar.append(b);});
 box.append(bar,out);return box;}

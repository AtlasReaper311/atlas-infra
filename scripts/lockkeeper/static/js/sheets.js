/* Lockkeeper lock house: sheets, replay, daylight, practice button. Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
/* ============ sheets ============ */
const SRCB={real:["Real, read from GitHub or atlas-notify","b-real"],guess:["Only a guess","b-guess"]};
function rowEl(a,b,badge,extra){const d=document.createElement("div");d.className="row";d.innerHTML="<b></b><small></small>";d.firstChild.textContent=a;d.lastChild.textContent=b;if(badge){const sp=document.createElement("span");sp.className="badge "+badge[1];sp.textContent=badge[0];d.firstChild.appendChild(sp);}if(extra)d.appendChild(extra);return d;}
function hrow(html){const d=document.createElement("div");d.className="row";d.innerHTML=html;return d;}
const btn=(href,t)=>{const a=document.createElement("a");a.className="btn";a.href=href;a.target="_blank";a.rel="noopener noreferrer";a.textContent=t;return a;};
/* a new part of the day, a new moon or a new reading redraws only what it changes */
let lastPhase=null;function setPhase(){const p=phaseNow();if(lastPhase&&lastPhase!==p)apply(false);lastPhase=p;}
/* Christmas lights and tree, 1 Dec to 5 Jan. #xmas and #noxmas are for testing only. */
function xmasOn(){if(/noxmas/.test(location.hash))return false;if(/xmas/.test(location.hash))return true;try{const d=new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/London",month:"numeric",day:"numeric"}).formatToParts(new Date()),mo=+d.find(x=>x.type==="month").value,dy=+d.find(x=>x.type==="day").value;return mo===12||(mo===1&&dy<=5);}catch(e){return false;}}
/* replay of the last night: real events only, about 30 seconds */
let replayT=null;
function replayItems(fromMs){const m=MD||FOGMODEL(),now=Date.now(),from=fromMs||now-14*36e5,out=[];
 (m.events||[]).forEach(e=>{const t=Date.parse(e.ts||"");if(t>=from&&t<=now&&e.tone!=="expected")out.push({t,text:e.text,kind:"event"});});
 crates.filter(c=>c.stage==="shipped"&&Date.parse(c.at)>=from).forEach(c=>out.push({t:Date.parse(c.at),text:"Merged: "+c.t+" ("+c.repo+")",kind:"merge"}));
 out.sort((a,b)=>a.t-b.t);return out;}
function sampleItems(out){if(out.length>12){const step=out.length/12;return Array.from({length:12},(_,i)=>out[Math.floor(i*step)]);}return out;}
function stopReplay(){clearTimeout(replayT);replayT=null;$("#replay").classList.remove("on");}
/* startReplay(): the pill, the last 14 hours. startReplay({items,intro,quiet,blind}): used by the morning offer. */
function startReplay(opts){if(replayT){stopReplay();return;}const o=opts&&Array.isArray(opts.items)?opts:null,blind=o?!!o.blind:(allFog||ghFog),items=sampleItems(o?o.items:replayItems()),R=$("#replay");R.classList.add("on");
 const show=(tm,tx,pct)=>{$("#rt").textContent=tm;$("#rx").textContent=tx;$("#rb").style.width=pct+"%";};
 if(!items.length){show("",o&&o.quiet?o.quiet:"The events from the last night could not be read, or nothing happened. I cannot tell which.",100);replayT=setTimeout(stopReplay,4000);return;}
 const per=Math.max(1800,Math.min(3200,30000/items.length));let i=o&&o.intro?-1:0;
 const step=()=>{if(i<0){show("",o.intro,0);i=0;replayT=setTimeout(step,2600);return;}if(i>=items.length){show("","That was the night"+(blind?", as far as I could see it.":"."),100);replayT=setTimeout(stopReplay,3000);return;}
  const it=items[i];show(new Date(it.t).toLocaleTimeString("en-GB",{timeZone:"Europe/London",hour:"2-digit",minute:"2-digit"}),it.text,Math.round(i/items.length*100));i++;replayT=setTimeout(step,per);};step();}
function lettersText(){if(!NOTES||NOTES.available!==true)return"I cannot see the notes list, so I cannot say whether any letters are waiting. That is not the same as none.";const l=NOTES.notes||[];if(!l.length)return"None. Notes you leave for the Claudes wait here until you mark them done.";return l.slice(-10).reverse().map(n=>`${n.written_by||"Unknown sender"}\n${n.repo}: ${String(n.text||"").slice(0,200)}${n.off_limits?"\nOff limits: "+String(n.off_limits).slice(0,100):""}`).join("\n\n")+(l.length>10?`\nand ${l.length-10} more`:"")+"\n\nA letter is only a note. Nothing starts until you say so.";}
function openSheet(t,j,rows){$("#st").textContent=t;$("#sj").textContent=j;$("#sb").replaceChildren(...rows);$("#sheet").classList.add("open");SHEET_FROM=document.activeElement;$("#sx").focus({preventScroll:true});}
let SHEET_FROM=null;
function closeSheet(){$("#sheet").classList.remove("open");if(SHEET_FROM&&SHEET_FROM.focus&&document.contains(SHEET_FROM))SHEET_FROM.focus({preventScroll:true});SHEET_FROM=null;}
$("#sx").onclick=closeSheet;
addEventListener("keydown",e=>{if(e.key==="Escape"&&$("#sheet").classList.contains("open"))closeSheet();});
function crewShort(){return crewReason==="pc_unreachable"?"Can't see, PC is off":crewReason==="stale"?"Can't see, PC may be off":"Can't see yet";}
function pickWorker(id){const w=WK.find(x=>x.c.id===id),c=w.c,rn=ROOMS.find(r=>r.id===w.room).at;
 const badge=c.src==="reader"?(crewOn?["Real, from the reader on your PC","b-real"]:["Can't see yet: needs the reader on your PC","b-soon"]):SRCB[c.src];
 const rows=[rowEl("Right now",w.state==="fog"?crewNote()||"I cannot see this right now. That is not the same as resting.":`${c.name} ${w.line}.`),rowEl("Where",w.state==="fog"?"In their own room, greyed out, because I cannot see them.":rn.charAt(0).toUpperCase()+rn.slice(1)+"."),rowEl("Where the signal comes from",c.why,badge)];
 rows.push(askBlock(c));openSheet(c.name,c.job,rows);}
/* PRACTICE button: says exactly what the real one would do, sends nothing, keeps a small log in this browser only. */
function practiceLog(){try{return JSON.parse(localStorage.getItem("lk_practice")||"[]");}catch(e){return [];}}
function practiceBlock(c){const box=document.createElement("div");box.className="practice";
 box.textContent=`PRACTICE ONLY. If this were real, pressing the button would ask GitHub to run the failed checks of ${c.repo} #${c.n} again. It would change no code and start no deploy. Right now no call is made and nothing leaves this page.`;
 const b=document.createElement("button");b.className="btn2";b.textContent="Try the tests again (practice)";const out=document.createElement("div");out.style.marginTop="6px";
 b.onclick=()=>{const t=new Date().toLocaleTimeString("en-GB",{timeZone:"Europe/London",hour:"2-digit",minute:"2-digit"});
  try{const l=practiceLog();l.push({t:Date.now(),repo:c.repo,n:c.n});localStorage.setItem("lk_practice",JSON.stringify(l.slice(-50)));}catch(e){}
  out.textContent=`Practice press noted at ${t}. Nothing was sent. In this browser you have ${practiceLog().length} practice press${practiceLog().length===1?"":"es"} so far.`;};
 box.append(document.createElement("br"),b,out);return box;}
function pickCrate(id){const c=crates.find(x=>x.id===id);if(!c)return;
 openSheet(c.t,`${c.repo} #${c.n}`,[rowEl("Where it is",crateRoom(c)==="parcels"?"A routine update, waiting in the parcel room.":STAGE_WORDS[c.stage]+"."),rowEl("Why",c.why),rowEl("What is this, and is it safe?",c.note),...(c.stage==="failed"?[(()=>{const r=rowEl("Try the tests again","Practice mode for the first week.");r.appendChild(practiceBlock(c));return r;})()]:[]),...(c.url?[rowEl("Open it",c.url,0,btn(c.url,"Open on GitHub"))]:[])]);}
function pickRoom(id){if(id==="lookout")return sheetEstate();const plan=workerPlan(),counts={};crates.forEach(c=>{const r=crateRoom(c);counts[r]=(counts[r]||0)+1;});const r=ROOMS.find(x=>x.id===id),blind=allFog||ghFog;
 if(id==="office"){const ys=crates.filter(c=>c.stage==="yours");
  if(blind){openSheet("Atlas's office","I cannot see your list",[rowEl("Cannot see","I could not read GitHub, so I cannot say whether anything is waiting for you. That is not the same as nothing waiting.")]);return;}
  const rows=ys.length?ys.slice(0,40).map(c=>rowEl(`${c.t} (${c.repo} #${c.n})`,c.why,0,c.url?btn(c.url,"Open on GitHub"):null)):[rowEl("Nothing waiting","Your office is empty. Nothing needs your yes right now.")];
  if(ys.length>40)rows.push(rowEl(`And ${ys.length-40} more`,"Open GitHub to see the rest."));
  rows.push(rowEl("What the buttons do","They only open the GitHub page. Nothing is changed from here."));openSheet("Atlas's office",ys.length?`${ys.length} waiting for your yes`:"All clear",rows);return;}
 const here=CREW.filter(c=>plan[c.id].room===id),cs=crates.filter(c=>crateRoom(c)===id);
 const jobs={workshop:"Where changes are made. A failed check sends a change back here.",testing:"Where Sparks runs the automatic checks.",parcels:"Where Bumper brings in routine updates. They wait here until they are tested or merged.",break:"Where the crew rests when nothing is running.",ramone:"Ramone, your assistant, has his own corner by the water. The small House alarm lamp on his windowsill shows the estate alerts. House alarm now: "+(alarm==="fog"?"I cannot see the estate status, which is not the same as quiet.":alarm+"."),night:"Tick runs the scheduled jobs on your PC from here.",report:"Quill writes the canal report here.",dock:"Merged changes leave by boat. Merged means in main, not always live."};
 const chRows=blind&&["workshop","testing","parcels","dock"].includes(id)?"I cannot see GitHub right now, so I cannot list them.":cs.length?cs.slice(0,30).map(c=>`${c.t} (${c.repo} #${c.n})${c.stage==="failed"?" - failed check":""}`).join("\n")+(cs.length>30?`\nand ${cs.length-30} more`:""):"None.";
 openSheet(r.name,jobs[id],[rowEl("Who is here",here.length?here.map(c=>`${c.name}: ${plan[c.id].fog?crewShort():plan[c.id].line}`).join("\n"):"Nobody right now."),...(["workshop","testing","parcels","dock","office"].includes(id)?[rowEl(id==="dock"?"Merged today":"Changes here",chRows)]:[]),...(id==="workshop"?[rowEl("Letters on the desk",lettersText())]:[])]);}
const DUST_DAYS=7;
function dustyList(){const now=Date.now();return crates.filter(c=>c.stage==="open"&&c.at&&(now-Date.parse(c.at))>DUST_DAYS*864e5).sort((a,b)=>String(a.at).localeCompare(String(b.at)));}
function sheetDusty(){const blind=allFog||ghFog;
 if(blind)return openSheet("Dusty shelf","Old drafts nobody has touched.",[rowEl("I cannot see this","I cannot read GitHub right now, so I cannot say which drafts are old. That does not mean the shelf is empty.")]);
 const d=dustyList(),days=iso=>Math.max(0,Math.floor((Date.now()-Date.parse(iso))/864e5));
 openSheet("Dusty shelf",`Drafts untouched for more than ${DUST_DAYS} days. I only suggest. Nothing here is closed or changed.`,d.length?d.map(c=>rowEl(`${c.t} (${c.repo} #${c.n})`,`Untouched for ${days(c.at)} days${c.created?`, opened ${days(c.created)} days ago`:""}. Finish it, or bin it? Your call. ${c.note}`,0,c.url?btn(c.url,"Open on GitHub"):null)):[rowEl("Nothing dusty","Every draft I can see was touched in the last "+DUST_DAYS+" days.")]);}
function whosWho(){openSheet("Who's who","Each crate is one change on GitHub. These are characters for things you already have.",[
 rowEl("Workshop","Changes being made, and anything that failed its checks."),rowEl("Test bench","Changes having their automatic checks run."),rowEl("Atlas's office","Changes that need your yes. Tap it for the list and a button to open each on GitHub."),rowEl("Parcels","Routine updates, brought in by Bumper."),rowEl("The boat","Changes merged today. Merged means in main, not always live."),
 rowEl("Ramone's corner","Ramone, your assistant, in his own place by the water. The small House alarm lamp on his windowsill shows alerts and the failed-jobs list."),rowEl("Clock room","Scheduled jobs on your PC."),rowEl("Library","Summaries. Quill is off duty until the Reporter is switched on."),rowEl("Kitchen","Crew with nothing to do."),rowEl("The lookout","The map of your sites, services, PC, Forge and backups, and the shelf of old drafts."),rowEl("The lantern on the clock tower","The house's own health."),rowEl("The moon and the weather","The moon is tonight's real moon. The weather is only drawn when there is a fresh reading. Otherwise the sky is plain."),
 rowEl("Sparks","GitHub's automatic tests."),rowEl("Bumper","Dependabot and other routine updates."),rowEl("The Claudes","Your Claude sessions on the PC. The sleepy cloud is Claude in the cloud, which cannot be seen live."),rowEl("Tick","The scheduled jobs."),rowEl("Quill","The Reporter."),rowEl("Greyed out with a ?","I cannot see them right now. That is not the same as resting.")]);}
function tone(t){return `<span class="dot ${esc(t)}"></span>`;}
function sheetEvents(){const m=MD||FOGMODEL();openSheet("What happened","Newest first, in plain words.",(m.events||[]).length?m.events.map(e=>hrow(`${tone(e.tone)}<time>${esc((e.ts||"").slice(11,16))}</time>${esc(e.text)}${e.tone==="expected"?"<small>Routine housekeeping.</small>":""}`)):[rowEl("Nothing readable yet","The event feed could not be read, or it is empty.")]);}
function sheetDrawer(){const d=(MD||FOGMODEL()).drawer||{state:"fog",entries:[]};openSheet("Failed jobs","The drawer: things that failed and are waiting to be retried.",d.state==="fog"?[rowEl("I cannot see this","The failed-jobs list could not be read at "+(d.read_at||"--:--")+". That does not mean it is empty.")]:d.state==="empty"?[rowEl("None","Read at "+d.read_at+", and it was readable.")]:d.entries.map(e=>rowEl(e.text,e.detail||"")));}
function lt(iso){try{return new Date(iso).toLocaleTimeString("en-GB",{timeZone:"Europe/London",hour:"2-digit",minute:"2-digit"});}catch(e){return "";}}
function jobWhen(i){const f=i.failed_at?"Failed at "+lt(i.failed_at)+".":"Failed (time not known).",n=i.next_at?" Runs again "+(new Date(i.next_at)>new Date()?"at "+lt(i.next_at):"soon")+".":" Next run not known.";return f+n;}
function sheetMore(){const m=MD||FOGMODEL(),cw=m.crew||{};openSheet("More detail","Where each part comes from.",[
 ...(m.incidents||[]).map(i=>rowEl("Incident "+i.id,`${i.trigger}. ${i.sealed?"Sealed.":"Still recording."} ${i.has_postmortem?"Write-up published.":""}`)),
 ...(m.deploys||[]).map(e=>hrow(`<time>${esc((e.ts||"").slice(11,16))}</time>${esc(e.title)}`)),
 ...(cw.available?((cw.jobs||{}).failed_info||[]).map(i=>rowEl("Job failed: "+i.name,jobWhen(i))):[]),rowEl("Crew reader",cw.available?`Read at ${cw.written_at}. ${((cw.jobs||{}).total||0)} scheduled jobs known, ${((cw.jobs||{}).failed||[]).length} failed.`:crewNote()),
 rowEl("Practice presses",practiceLog().length?"In this browser: "+practiceLog().slice(-5).map(x=>x.repo+" #"+x.n+" at "+new Date(x.t).toLocaleTimeString("en-GB",{timeZone:"Europe/London",hour:"2-digit",minute:"2-digit"})).join(", ")+". No call was made for any of them.":"None yet. The Try the tests again button is practice only for now."),rowEl("Sources",Object.entries(m.sources||{}).map(([k,v])=>k+": "+v).join("\n")),...(m.not_connected||[]).map(x=>rowEl("Not connected",x))]);}

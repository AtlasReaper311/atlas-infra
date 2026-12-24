/* Lockkeeper lock house: plain-language summaries. Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
/* ============ words ============ */
function crewNote(){return crewOn?"":crewReason==="pc_unreachable"?"Can't see, your PC is off, so the Claudes and Tick are greyed out.":crewReason==="stale"?"Can't see, your PC may be off or its reader has stopped, so the Claudes and Tick are greyed out.":"Can't see yet: the small reader on your PC is not running, so the Claudes, Tick and Quill are greyed out.";}
function seenList(){const m=MD||FOGMODEL(),hs=m.house,out=[];
 out.push(["GitHub changes",!(allFog||ghFog),"I cannot read the changes from GitHub."]);
 out.push(["Estate status",(m.weather||{}).kind!=="fog"&&!allFog,"I cannot read the estate status from atlas-notify."]);
 out.push(["Failed-jobs list",((m.drawer||{}).state||"fog")!=="fog"&&!allFog,"I cannot read the failed-jobs drawer."]);
 out.push(["Your PC (the Claudes, Tick, Quill)",crewOn,crewNote()]);
 return out;}
function healthWords(){const l=seenList(),n=l.filter(x=>x[1]).length;return{n,t:l.length,cls:n===l.length?"ok":n===0?"blind":"part",text:n===l.length?"House sees everything":"House sees "+n+" of "+l.length};}
function sheetSees(){const l=seenList();openSheet("What the house can see","Separate from whether the estate is fine. Cannot see never means fine.",l.map(([a,ok,why])=>rowEl(a,ok?"Can see this.":why,ok?["seen","b-real"]:["cannot see","b-guess"])));}
function facts(){const m=MD||FOGMODEL(),sh=crates.filter(c=>c.stage==="shipped"),ys=crates.filter(c=>c.stage==="yours"),fl=crates.filter(c=>c.stage==="failed");return{m,sh,ys,fl,open:crates.filter(c=>c.stage!=="shipped"),dr:(m.drawer||{}).entries||[],dep:(m.deploys||[]).slice(0,3)};}
function words(){const f=facts(),m=f.m,plan=workerPlan(),w=CREW.filter(c=>plan[c.id].st==="work").length,pl=(n,a,b)=>n+" "+(n===1?a:b);let h,sub;
 const wk=(m.weather||{}).kind;
 if(allFog||ghFog){h="I <em>cannot see</em> GitHub right now.";sub="The changes are hidden, not gone."+(((m.problems||[]).find(x=>x.source==="github")||{}).text?" "+m.problems.find(x=>x.source==="github").text:"");}
 else if(meeting){h="<em>Morning meeting.</em> Here is the last day in plain words.";sub="Quill is off duty, so this is read from the same facts the page already has.";}
 else{
  if(f.fl.length||wk==="storm"){h="Something <em>needs a look</em>."+(f.fl.length?" "+pl(f.fl.length,"change has","changes have")+" a failed check.":"")+(f.ys.length?" "+f.ys.length+" need"+(f.ys.length===1?"s":"")+" your yes.":"");}
  else if(wk==="fog"){h="I <em>cannot see</em> the estate status right now.";}
  else if(f.ys.length){const n=f.ys.length;h="All good. <em>"+(n===1?"One thing is":n+" things are")+" waiting for you.</em>";}
  else if(!crates.length){h="All good. <em>It is quiet.</em>";}
  else h="All good. <em>Nothing needs you.</em>";
  const bits=[];if(w)bits.push(pl(w,"crew member is","crew are")+" working");if(f.sh.length)bits.push(f.sh.length+" merged today");const chk=crates.filter(c=>c.stage==="checking").length;if(chk)bits.push(chk+" being checked");const dr=crates.filter(c=>c.stage==="open").length;if(dr)bits.push(pl(dr,"draft","drafts"));
  sub=(bits.length?bits.join(". ")+". ":"Nothing is moving right now. ")+"Last checked "+m.read_at+". "+crewNote();}
 $("#head").innerHTML=h;$("#sub").textContent=sub;
 const card=$("#card");if(meeting&&!allFog){$("#ct").textContent="The last day, in plain words";const lines=[];
  lines.push(f.sh.length?`${f.sh.length} ${f.sh.length===1?"change was":"changes were"} merged${f.sh.length>1?" (for example "+f.sh.slice(0,3).map(c=>c.t).join(", ")+")":": "+f.sh[0].t}. Merged means in main, not always live.`:"Nothing was merged in the last day.");
  lines.push(f.ys.length?`${f.ys.length} ${f.ys.length===1?"change is":"changes are"} waiting for your yes: ${f.ys.slice(0,3).map(c=>c.t).join(", ")}${f.ys.length>3?" and "+(f.ys.length-3)+" more":""}.`:"Nothing is waiting for your yes.");
  lines.push(f.fl.length?`${f.fl.length} ${f.fl.length===1?"change has":"changes have"} a failed check: ${f.fl.slice(0,3).map(c=>c.t).join(", ")}.`:"No change has a failed check.");
  lines.push(f.dr.length?`${f.dr.length} failed ${f.dr.length===1?"job is":"jobs are"} in the drawer.`:(m.drawer||{}).state==="fog"?"I could not read the failed-jobs list, so I cannot say if it is empty.":"The failed-jobs list is empty.");
  if(f.dep.length)lines.push("Went live: "+f.dep.map(d=>String(d.title).replace(/^Deployed:\s*/i,"")).join(", ")+".");
  lines.push(`Estate status: ${(m.weather||{}).label||"unknown"}.`);
  $("#cb").replaceChildren(...lines.map(l=>{const p=document.createElement("p");p.textContent=l;return p;}));card.classList.add("show");}else card.classList.remove("show");}

/* Lockkeeper lock house: memories from past days. Classic script, shares globals with the other files.
   Reads GET /api/days (docs/lockkeeper/estate-health-contract.md). Only true, recorded facts are said.
   null means "not recorded" and is never treated as 0. Today is never complete. Fewer than 3 days says nothing.
   Comparisons use complete days only. Nothing is stored in the browser. */
"use strict";
const MEM={at:0,data:null};
async function getDays(){
 if(MEM.data!==null&&Date.now()-MEM.at<60000)return MEM.data;
 let d=false;try{const r=await fetch("api/days");if(r.ok){const j=await r.json();if(j&&j.schema===1&&Array.isArray(j.days))d=j;}}catch(e){d=false;}
 MEM.data=d;MEM.at=Date.now();return d;}
function dayWord(iso){try{return new Date(iso+"T12:00:00Z").toLocaleDateString("en-GB",{timeZone:"Europe/London",weekday:"long",day:"numeric",month:"long"});}catch(e){return iso;}}
function memoriesFrom(d){
 if(!d||!Array.isArray(d.days)||d.days.length<3)return[];
 const days=d.days,done=days.filter(x=>x.complete===true),out=[];
 // 1. a check that keeps failing: same repo and check on consecutive days, newest first, at least 3 days
 const key=f=>f.repo+"|"+f.check,streak={};
 const first=new Set(((days[0]||{}).failures||[]).map(key));
 first.forEach(k=>{let n=0;for(const x of days){if((x.failures||[]).some(f=>key(f)===k))n++;else break;}streak[k]=n;});
 Object.entries(streak).filter(([k,n])=>n>=3).sort((a,b)=>b[1]-a[1]).slice(0,3).forEach(([k,n])=>{const [repo,check]=k.split("|");out.push({tone:"warn",title:"Still failing: "+check,text:check+" on "+repo+" has failed on "+n+" days in a row. It failed on that many different days, so it may be the check and not one change.",who:"sparks"});});
 // 2. quiet run: complete days in a row with no failed checks seen (not null)
 let q=0;for(const x of days){if(x.complete!==true)continue;if(x.failed_checks_seen===0)q++;else break;}
 if(q>=3)out.push({tone:"ok",title:"A quiet run",text:q+" complete days in a row with no failed checks seen.",who:"sparks"});
 // 3. busiest complete day, only with 3 or more complete days and a real maximum above zero
 const m=done.filter(x=>typeof x.merged==="number");
 if(m.length>=3){const b=m.reduce((a,c)=>c.merged>a.merged?c:a,m[0]);if(b.merged>0&&m.filter(x=>x.merged===b.merged).length===1)out.push({tone:"ok",title:"Busiest day so far",text:dayWord(b.date)+" with "+b.merged+" merged, among the "+m.length+" complete days I have kept.",who:"bumper"});}
 // 4. the house itself: repairs
 const rp=done.reduce((n,x)=>n+(typeof x.repairs==="number"?x.repairs:0),0);
 if(rp>0)out.push({tone:"ok",title:"Repairs",text:"The house repaired itself "+rp+" "+(rp===1?"time":"times")+" over the "+done.length+" complete days kept.",who:"house"});
 return out;}
function memoryRows(d){
 if(!d)return[rowEl("Past days","I cannot read the house's history right now. That is not the same as having none.",["can't see","b-guess"])];
 const rows=[],n=(d.days||[]).length;
 if(n<3)return[rowEl("Past days","The house has kept "+n+" day"+(n===1?"":"s")+" so far"+(d.since?", starting "+dayWord(d.since):"")+". I start remembering at 3, and I will not make any up.",["not yet","b-soon"])];
 if(d.store&&d.store.state!=="ok")rows.push(rowEl("History file",d.store.state==="unwritable"?"The house cannot write its history, so recent days may be missing.":"The history file was rebuilt, so some days may be missing.",["gaps possible","b-soon"]));
 memoriesFrom(d).forEach(x=>rows.push(rowEl(x.title,x.text,[x.tone==="warn"?"worth a look":"true","b-"+(x.tone==="warn"?"soon":"real")])));
 d.days.slice(0,14).forEach(x=>rows.push(rowEl(dayWord(x.date)+(x.complete?"":" (not a full day)"),(x.merged==null?"merged not recorded":x.merged+" merged")+(x.failed_checks_seen==null?"":", "+x.failed_checks_seen+" failed check"+(x.failed_checks_seen===1?"":"s")+" seen")+(x.waited_for_atlas==null?"":", "+x.waited_for_atlas+" waited for Atlas"),["kept","b-real"])));
 return rows;}

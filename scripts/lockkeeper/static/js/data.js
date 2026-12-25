/* Lockkeeper lock house: turning the feed into crates, crew and words; example data (demo only). Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
/* ============ data ============ */
const AREAC={web:"#7fb8ff",ramone:"#f5a623",estate:"#4ad8c0",watch:"#c79bff",night:"#9aa3b5"};
let alarm="fog";
const REPO_AREA={"atlas-systems":"web","atlas-article-gen":"web","atlas-scheduler":"web","atlas-twin":"web","ramone-voice":"ramone","ramone-neural-core":"ramone","ramone-memory":"ramone","ramone-uptime-witness":"ramone","atlas-watch":"watch"};
const areaOf=r=>REPO_AREA[r]||"estate";
/* at is how a sentence says someone is there */
const ROOMS=[
 {id:"workshop",name:"Workshop",at:"in the workshop"},{id:"testing",name:"Test bench",at:"at the test bench"},{id:"parcels",name:"Parcels",at:"in the parcel room"},{id:"break",name:"Kitchen",at:"in the kitchen"},{id:"office",name:"Atlas\u2019s office",at:"in your office"},
 {id:"report",name:"Library",at:"in the library"},{id:"lookout",name:"The lookout",at:"up in the lookout"},{id:"night",name:"Clock room",at:"in the clock room"},{id:"dock",name:"The boat",at:"on the boat"},{id:"ramone",name:"Ramone\u2019s corner",at:"in his corner by the water"}];
const CREW=[
 {id:"coreb",name:"Claude on your PC",job:"A Claude session on your PC",kind:"coder",home:"workshop",hx:296,hy:889,src:"reader",why:"Each Claude Code session on your PC keeps a small status file. The reader on the PC copies only busy or idle and the repo folder name. It never copies what is typed, session names, file paths or file contents."},
 {id:"coreb2",name:"Second Claude on your PC",job:"Another Claude session on your PC",kind:"coder2",home:"workshop",hx:350,hy:889,src:"reader",why:"Same feed as Claude on your PC. One worker per live session, up to four."},
 {id:"bumper",name:"Bumper",job:"Brings routine updates (Dependabot)",kind:"bumper",home:"parcels",hx:1112,hy:889,src:"real",why:"Open Dependabot pull requests and routine version bumps, read from GitHub."},
 {id:"cloudb",name:"Claude in the cloud",job:"A Claude thread in the cloud",kind:"cloud",home:"workshop",hx:112,hy:520,src:"guess",why:"Cloud threads cannot be seen live, so this one only sleeps above the house. It is drawn dashed so it is never mistaken for a live signal."},
 {id:"sparks",name:"Sparks",job:"Runs the automatic checks",kind:"sparks",home:"testing",hx:618,hy:889,src:"real",why:"GitHub's automatic checks (running, passed, failed, or waiting for you to approve them), read from GitHub."},
 {id:"ramone",name:"Ramone",job:"Your assistant. Looks at the house alarm",kind:"ramone",home:"ramone",hx:1586,hy:889,src:"reader",why:"Only signals that really exist: whether Ramone is running, whether Gaming Mode is on (a marker file on your PC), and busy or idle if Core supplies it. Never what he says or who he talks to. The small lamp on his windowsill is the House alarm, which reads the estate status and failed-jobs list from atlas-notify."},
 {id:"clock",name:"Tick",job:"Runs the scheduled jobs on your PC",kind:"tick",home:"night",hx:1086,hy:549,src:"reader",why:"The reader on the PC lists which scheduled jobs are running or failed. Job names come from a short friendly list. Any other job shows as \"a private job\"."},
 {id:"quill",name:"Quill",job:"Writes the canal report",kind:"quill",home:"report",hx:1086,hy:719,src:"reader",why:"The Reporter. It is not scheduled yet, so Quill rests until it is switched on."}];
const CID=Object.fromEntries(CREW.map(c=>[c.id,c]));
const STAGE_ROOM={open:"workshop",failed:"workshop",checking:"testing",queued:"parcels",yours:"office",shipped:"dock"};
/* The test bench holds only changes whose checks are really running (checks "pending"), so Sparks and the number always agree.
   A routine update that is not being tested waits in the parcel room ("queued"). Any other finished change waits for Atlas. */
const crateRoom=c=>STAGE_ROOM[c.stage];
const STAGE_WORDS={open:"A draft, being worked on in the workshop",failed:"A check failed, so it is back in the workshop",checking:"Its automatic checks are running right now",queued:"A routine update waiting in the parcel room",yours:"Waiting for your yes in your office",shipped:"Merged today (merged, not necessarily live yet)"};
let NOTES=null,MD=null,crates=[],duty={},fogIds=[],meeting=false,allFog=false,ghFog=false,crewOn=false,crewReason="not_configured",demoMode=false;
const safeUrl=u=>/^https:\/\/github\.com\//.test(u||"")?u:null;
/* Atlas decides on any finished change of a person that is not failing and not still being checked. That includes ones with no checks at all. */
const isNeed=b=>b.stage!=="shipped"&&b.stage!=="waiting"&&!b.routine&&b.checks!=="red"&&b.checks!=="pending";
const noChecks=b=>b.checks==="unknown"&&b.checks_seen===true;
function plainTitle(b){const t=String(b.title||"");let m=/^(?:chore|build)\(deps[^)]*\):\s*bump\s+(.+?)\s+from\b/i.exec(t)||/^bump\s+(.+?)\s+from\b/i.exec(t);if(m)return "Update "+m[1];return t.replace(/^(feat|fix|docs|chore|ci|test|refactor)(\([^)]*\))?:\s*/i,"");}
function whyText(b,stage){
 if(stage==="yours")return b.checks==="approval"?"GitHub is holding its automatic checks until you press Approve and run workflows on GitHub.":b.checks==="green"?"All checks passed. It needs your yes to merge.":noChecks(b)?"It is finished but has no automatic checks, so nothing was tested. It needs your decision.":"It is finished, but I could not read its checks. Open it to see. It needs your decision.";
 if(stage==="queued")return b.checks==="red"?"A check failed on this routine update.":b.checks==="green"?"Passed its checks. A routine update waiting to merge.":"A routine update. Nothing is testing it right now.";
 if(stage==="failed")return "A check failed on this change. Open it and look at the failed job.";
 if(stage==="open")return "A draft. Its author has not marked it ready yet, so checks are not looked at.";
 if(stage==="shipped")return "Merged today. Merged means the code is in main, which is not always the same as live.";
 if(b.checks==="pending")return "Its automatic checks are running right now.";
 if(b.checks==="red")return "A check failed on this routine update.";
 if(b.checks==="green")return b.routine?"Passed its checks. A routine update waiting to merge.":"Passed its checks.";
 if(b.checks_failed)return "I could not look up its checks just now. That does not mean they failed.";
 return "I have not looked at its checks yet. That is not the same as passing.";}
/* "What is this, and is it safe?" Built only from facts GitHub gave: size, checks, author, branch. Title is shown as text, never read for meaning. */
function sizeWord(f){if(!f||f.additions==null||f.deletions==null)return null;const n=f.additions+f.deletions,fl=f.files==null?0:f.files;return n<=20&&fl<=3?"tiny":n<=150&&fl<=8?"small":n<=500&&fl<=20?"medium":"large";}
function noteFor(b,stage){
 const f=b.facts,sw=sizeWord(f),L=[];
 L.push(b.routine?"A routine update from a bot (for example a dependency bump).":b.author?"Opened by "+String(b.author).replace(/[^A-Za-z0-9._\[\]-]/g,"")+".":"I cannot see who opened it.");
 if(sw)L.push(`Size: ${sw}, ${f.files==null?"?":f.files} file${f.files===1?"":"s"}, +${f.additions} and -${f.deletions} lines.`);else if(stage!=="shipped")L.push("I could not read its size, so I cannot say how big it is.");
 if(f&&f.base)L.push("It targets "+f.base+(f.base==="main"?", the main branch (merged is not the same as live).":"."));
 if(f&&f.from_fork===true)L.push("It comes from a fork, so treat it with more care.");
 L.push(b.checks==="green"?"Its automatic checks passed.":b.checks==="red"?"A check failed.":b.checks==="approval"?"Its checks have not run: GitHub is waiting for your approval.":b.checks==="pending"?"Its checks are still running.":"I have not seen its checks.");
 L.push("This does not show that the code is correct or safe to run. Passing checks only means the tests that exist did not object."+(sw==="large"?" It is large, so read it before saying yes.":""));
 return L.join(" ");}
/* "Today" means since midnight in London. The server counts it (so it stays true above 100); the page falls back to what it can see. */
function mergedCount(){const t=MD&&MD.merged_today;return t&&typeof t.count==="number"?t.count:crates.filter(c=>c.stage==="shipped").length;}
function cratesFrom(m){const out=[];
 for(const b of (m.boats||[])){let stage;
  if(b.stage==="shipped")stage="shipped";else if(b.stage==="waiting")stage="open";else if(isNeed(b))stage="yours";else if(b.checks==="red"&&!b.routine)stage="failed";else if(b.checks==="pending")stage="checking";else stage="queued";
  out.push({id:b.repo+"#"+b.number,repo:b.repo,n:b.number,t:plainTitle(b),title:b.title,area:areaOf(b.repo),stage,routine:!!b.routine,checks:b.checks,url:safeUrl(b.url),why:whyText(b,stage),created:b.created_at||"",note:noteFor(b,stage),at:b.merged_at||b.updated_at||"",review:b.review||null,facts:b.facts||null,nochecks:noChecks(b)});}
 out.sort((a,b)=>(a.routine-b.routine)||String(b.at).localeCompare(String(a.at)));return out;}
function crewFrom(m){const d={},fog=[],src=m.sources||{},pl=n=>n+" "+(n===1?"change":"changes");
 ghFog=String(src.pull_requests||"").startsWith("fog");
 const open=(m.boats||[]).filter(b=>b.stage!=="shipped");
 if(ghFog)fog.push("sparks","bumper");
 else{const pend=open.filter(b=>b.checks==="pending").length,ap=open.filter(b=>b.checks==="approval").length,rt=open.filter(b=>b.routine).length;
  if(ap)d.sparks=["is waiting for you to approve checks on "+pl(ap),"ask"];else if(pend)d.sparks=["is testing "+pl(pend),"work"];
  const rp=open.filter(b=>b.routine&&b.checks==="pending").length;if(rt)d.bumper=rp?["is bringing in "+rp+" routine "+(rp===1?"update":"updates")+" that "+(rp===1?"is":"are")+" being tested","work"]:["has "+rt+" routine "+(rt===1?"update":"updates")+" waiting, nothing is moving","idle"];}
 const wk=(m.weather||{}).kind,dr=m.drawer||{},ents=dr.entries||[];
 alarm=wk==="fog"&&dr.state==="fog"?"fog":wk==="storm"?"an alert is active":ents.length?ents.length+" failed "+(ents.length===1?"job is":"jobs are")+" in the drawer":"all quiet";
 const cw=m.crew||{};crewOn=!!cw.available;crewReason=cw.reason||"not_configured";
 if(crewOn){const ss=cw.sessions||[];["coreb","coreb2"].forEach((id,i)=>{const s=ss[i];if(s)d[id]=[(s.state==="busy"?"is busy in ":"is idle in ")+(s.repo||"a repo"),s.state==="busy"?"work":"idle"];});
  const j=cw.jobs||{};if(!j.known)fog.push("clock");else if((j.running||[]).length)d.clock=["is running "+j.running[0],"work"];
  if(cw.reporter&&cw.reporter.state==="running")d.quill=["is writing the canal report","work"];
  const ra=cw.ramone||{};
  if(ra.gaming===true)d.ramone=["is in Gaming Mode, keeping quiet","post"];
  else if(ra.running===false)d.ramone=["is not running","off"];
  else if(ra.running===true&&ra.state==="busy")d.ramone=["is busy","work"];
  else if(ra.running===true)d.ramone=["is running and listening"+(ra.state==="idle"?"":" (activity not known)"),"post"];
  else fog.push("ramone");}
 else fog.push("coreb","coreb2","clock","quill","cloudb","ramone");
 return {d,fog};}
function setFrom(m){MD=m;crates=cratesFrom(m);const c=crewFrom(m);duty=c.d;fogIds=c.fog;}
const FOGMODEL=()=>({generated_at:new Date().toISOString(),read_at:"--:--",weather:{kind:"fog",label:"fog"},boats:[],drawer:{state:"fog",read_at:"--:--",entries:[]},events:[],deploys:[],incidents:[],models:[],crew:{available:false,reason:"not_configured"},sources:{pull_requests:"fog: the server could not be reached"},problems:[],not_connected:["The server could not be reached."]});
/* example data, only behind #demo-... and always labelled on screen */
function demoModel(kind){const now=Date.now(),H=36e5,iso=ms=>new Date(now-ms).toISOString();let id=0;
 const repos=["atlas-infra","atlas-notify","atlas-corpus","ramone-voice","atlas-watch","site-pulse","github-pulse","atlas-blackbox","atlas-api-public","atlas-eval-harness","atlas-bootstrap","atlas-scheduler"];
 const mk=(repo,title,stage,checks,routine,age,extra={})=>({id:repo+"#"+(100+ ++id),repo,number:100+id,title,url:"https://github.com/AtlasReaper311/"+repo+"/pull/"+(100+id),routine,draft:stage==="waiting",checks,stage,updated_at:iso(age),merged_at:stage==="shipped"?iso(age):null,checks_seen:true,...extra});
 let boats=[];
 if(kind==="busy"){for(let i=0;i<38;i++){const st=i<14?"checking":i<26?"ready":"waiting";boats.push(mk(repos[i%repos.length],"Bump dep"+i+" from 1.0 to 1.1",st,st==="ready"?"green":st==="checking"?(i%9===0?"red":"pending"):"unknown",true,(i+1)*.2*H));}
  boats.push(mk("atlas-infra","Add the lock house","ready","green",false,.5*H),mk("ramone-voice","Save loose scripts into the repo","ready","green",false,1*H),mk("atlas-api-public","Fix the public API cache","checking","approval",false,.7*H),mk("atlas-notify","Digest fallback wording","checking","red",false,.9*H),mk("atlas-twin","Fix a security warning","checking","pending",false,.3*H));
  for(let i=0;i<42;i++)boats.push(mk(repos[(i*3)%repos.length],i%3?"Routine update merged":"Feature merged","shipped","green",i%3===0,(i+1)*.5*H));}
 else if(kind==="empty"||kind==="fog"){boats=[];}
 else{boats=[mk("atlas-infra","Lockkeeper shows the lock house","checking","pending",false,.1*H),mk("atlas-bootstrap","Bump a dependency from 1 to 2","ready","green",true,.4*H),mk("atlas-infra","Show the moon phase in Ramone's window","ready","green",false,.7*H,{facts:{files:3,additions:96,deletions:12,base:"main",from_fork:false},review:{live:"page",files_seen:true,threads_open:0,changes_requested:false}}),mk("atlas-infra","Retry the updater after a failed pull","ready","green",false,1.1*H,{facts:{files:4,additions:130,deletions:9,base:"main",from_fork:false},review:{live:"maybe",files_seen:true,threads_open:0,changes_requested:false}}),mk("atlas-infra","Add a rain sound to the kitchen","ready","green",false,1.6*H,{facts:{files:2,additions:55,deletions:0,base:"main",from_fork:false},review:{live:"page",files_seen:true,threads_open:2,changes_requested:false}}),mk("ramone-voice","Playlist by voice","ready","unknown",false,2.2*H,{checks_seen:true,facts:{files:5,additions:210,deletions:30,base:"main",from_fork:false},review:{live:"unknown",files_seen:true,threads_open:0,changes_requested:false}}),mk("atlas-twin","Fix page text","shipped","green",false,2*H),mk("atlas-eval-harness","Add eval cases","waiting","unknown",false,3*H)];}
 const wk=kind==="storm"?"storm":kind==="fog"?"fog":"fair";
 return {generated_at:new Date().toISOString(),read_at:new Date().toISOString().slice(11,16),weather:{kind:wk,label:wk,detail:wk==="storm"?"Example: a check failed on something that is live.":""},boats,
  drawer:{state:kind==="fog"?"fog":"empty",read_at:"13:20",entries:[]},
  events:[{ts:iso(.1*H),text:"Opened change #238 in atlas-infra",tone:"info",repo:"atlas-infra"},{ts:iso(.6*H),text:"Shipped change #236 in atlas-infra",tone:"good"}],
  deploys:[{ts:iso(.6*H),title:"Deployed: atlas-infra",level:"success"}],incidents:[],models:[],crew:{available:false,reason:"not_configured"},
  sources:{pull_requests:kind==="fog"?"fog: example":"example",estate_status:"example",drawer:"example"},not_connected:["Example mode: nothing here is live."]};}

/* Lockkeeper lock house: the "Do this next" card. Classic script, shares globals with the other files.
   One job: pick the single most useful thing from data the page already holds, and say why.
   Order is fixed and explained on screen: stuck first, then waiting for Atlas, then stale drafts.
   It never invents work and never guesses a time. When the data is unreadable it says so. */
"use strict";
function nextThing(){
 const m=MD||FOGMODEL();
 if(allFog||ghFog)return{kind:"blind",title:"I cannot tell what is next.",why:"I cannot read GitHub right now, so I cannot see the changes. Nothing is being hidden on purpose.",open:null};
 const failed=crates.filter(c=>c.stage==="failed");
 if(failed.length){const c=failed[0];return{kind:"stuck",title:"Look at the failed check on "+c.t,why:(failed.length>1?failed.length+" changes are stuck, this is the first. ":"")+"A check failed on "+c.repo+" #"+c.n+" and nothing will merge it until someone looks.",open:()=>pickCrate(c.id),rank:"Stuck things come first."};}
 const dr=m.drawer||{};
 if(dr.state!=="fog"&&(dr.entries||[]).length){const e=dr.entries[0];return{kind:"stuck",title:"Look at the failed job: "+e.text,why:(dr.entries.length>1?dr.entries.length+" failed jobs are waiting to be retried. ":"")+(e.detail||"It is in the failed-jobs drawer."),open:sheetDrawer,rank:"Stuck things come first."};}
 const ys=crates.filter(c=>c.stage==="yours");
 if(ys.length){const c=ys[0];return{kind:"you",title:(c.checks==="approval"?"Approve the checks on ":"Look at ")+c.t,why:(ys.length>1?ys.length+" changes wait for you, this is the first. ":"")+whyText(c,"yours"),open:()=>pickCrate(c.id),rank:"Nothing is stuck, so what waits for you is next."};}
 const d=dustyList();
 if(d.length){const c=d[0];return{kind:"dust",title:"Decide about the old draft: "+c.t,why:d.length+" draft"+(d.length===1?" has":"s have")+" been untouched for more than "+DUST_DAYS+" days. This is the oldest. I only suggest, nothing is closed for you.",open:sheetDusty,rank:"Nothing is stuck or waiting for you, so old drafts are next."};}
 if(dr.state==="fog")return{kind:"blind",title:"Nothing I can see needs you.",why:"But I cannot read the failed-jobs list, so I cannot promise nothing is stuck.",open:null};
 return{kind:"none",title:"Nothing needs doing.",why:"No failed checks, nothing waiting for you, no old drafts.",open:null};
}
function paintNext(){
 const box=$("#next");if(!box)return;const n=nextThing();
 box.className="next "+n.kind;
 box.querySelector("b").textContent=n.title;
 box.querySelector("span").textContent=n.why;
 const go=box.querySelector("button");go.hidden=!n.open;go.onclick=n.open||null;
 box.querySelector("small").textContent=n.rank||"";
}

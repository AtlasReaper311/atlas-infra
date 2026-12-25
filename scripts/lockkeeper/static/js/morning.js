/* Lockkeeper lock house: the morning offer. Classic script, shares globals with the other files.
   When the page is opened between 05:00 and 11:59 London time, offer about 30 seconds of what really happened since 21:00.
   Real events and merges only, from data the page already has. Skippable. When nothing happened it says so quietly,
   and when the events could not be read it says it cannot tell, which is not the same as a quiet night.
   Nothing is stored: the offer is made once per page load. */
"use strict";
const MORN={offered:false};
function londonNowParts(){try{const p=new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/London",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(new Date());return{h:+p.find(x=>x.type==="hour").value,m:+p.find(x=>x.type==="minute").value};}catch(e){return null;}}
function overnightStart(now){const l=londonNowParts();if(!l)return null;const since=((l.h*60+l.m)-21*60+1440)%1440;return(now||Date.now())-since*60000;}
function morningWindow(){const l=londonNowParts();return!!l&&l.h>=5&&l.h<12;}
function morningPlan(){
 const from=overnightStart();if(!from)return null;
 const m=MD||FOGMODEL(),evBlind=allFog||String((m.sources||{}).events||"fog").startsWith("fog"),prBlind=allFog||ghFog;
 const items=replayItems(from),merges=items.filter(x=>x.kind==="merge").length,events=items.length-merges;
 const blind=evBlind||prBlind;
 const intro=items.length?"Since 21:00: "+(events?events+" thing"+(events===1?"":"s")+" noted":"nothing noted")+", "+merges+" merged"+(blind?" (some of it hidden from me)":"")+".":"";
 return{items,blind,intro,quiet:blind?"I cannot see all of last night, so I cannot say whether anything happened.":"A quiet night. Nothing happened since 21:00.",evBlind,prBlind};}
function morningOffer(){
 const b=$("#morning");if(!b)return;const plan=morningPlan();if(!plan)return;
 b.querySelector("span").textContent=plan.items.length?"Good morning. "+plan.items.length+" thing"+(plan.items.length===1?"":"s")+" happened since 21:00. Watch last night? About 30 seconds.":(plan.blind?"Good morning. I cannot see all of last night. Watch what I can see?":"Good morning. A quiet night: nothing happened since 21:00.");
 const watch=$("#mwatch");watch.hidden=!plan.items.length&&!plan.blind;
 watch.onclick=()=>{b.hidden=true;startReplay({items:plan.items,intro:plan.intro,quiet:plan.quiet,blind:plan.blind});};
 $("#mno").onclick=()=>{b.hidden=true;};
 b.hidden=false;if(!plan.items.length&&!plan.blind)setTimeout(()=>{b.hidden=true;},8000);}
function morningWatch(m){
 if(MORN.offered||demoMode||!morningWindow()||(typeof TV!=="undefined"&&TV.on)||(location.hash||"").includes("nomorning"))return;
 if(allFog)return;MORN.offered=true;morningOffer();}
addEventListener("keydown",e=>{if(e.key==="Escape"){const b=$("#morning");if(b&&!b.hidden)b.hidden=true;else if(replayT)stopReplay();}});
document.addEventListener("click",e=>{if(e.target&&e.target.id==="rskip")stopReplay();});

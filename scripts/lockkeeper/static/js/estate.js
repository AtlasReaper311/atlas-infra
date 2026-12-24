/* Lockkeeper lock house: the health light and the estate room. Classic script, shares globals with the other files.
   Reads the server's /api/estate and /api/health contract (docs/lockkeeper/estate-health-contract.md).
   States are ok, warn, bad, unknown. unknown means "can't see" and is never drawn as fine or as broken.
   The light comes from the house block already inside /api/canal, so it adds no polling.
   The map in the lookout reads /api/estate when the page opens and every five minutes. The sheet asks again when it is opened. */
"use strict";
const ST_WORD={ok:"fine",warn:"warning",bad:"broken",unknown:"can't see"};
const ST_BADGE={ok:"b-real",warn:"b-soon",bad:"b-bad",unknown:"b-guess"};
function houseLight(){const h=(MD||{}).house;
 if(!h||!["ok","warn","bad","unknown"].includes(h.state))return{state:"unknown",label:"I cannot see the house's own health yet",repairs:[]};
 return{state:h.state,label:String(h.label||ST_WORD[h.state]),repairs:Array.isArray(h.repairs)?h.repairs:[]};}
function paintLamp(){const l=$("#lamp");if(!l)return;const h=houseLight();
 l.className="lamp "+h.state;l.querySelector("span").textContent=h.label;l.setAttribute("aria-label","House health: "+h.label);}
function ageWords(s){if(s==null)return"";if(s<90)return"just now";if(s<5400)return Math.round(s/60)+" min ago";if(s<172800)return Math.round(s/3600)+" h ago";return Math.round(s/86400)+" days ago";}
function estateRow(it){const a=ageWords(it.age_seconds);return rowEl(it.label,(it.detail||"")+(it.latency_ms!=null?" ("+it.latency_ms+" ms)":"")+(a?", "+a:"")+(it.source?". From: "+it.source:""),[ST_WORD[it.state]||"can't see",ST_BADGE[it.state]||"b-guess"]);}
/* the five lamps on the map in the lookout. Anything not read is grey, never fine */
function estateLamps(){const g=EST&&Array.isArray(EST.groups)?EST.groups:[];return["sites","services","pc","forge","backups"].map(id=>{const s=(g.find(x=>x.id===id)||{}).state;return ST_WORD[s]?s:"unknown";});}
async function readEstate(){let e=null;try{const r=await fetch("api/estate");if(r.ok)e=await r.json();}catch(x){e=null;}EST=e;return e;}
async function sheetEstate(){
 openSheet("The estate room","Sites, services, your PC, Forge and backups. 'Can't see' means I could not read it, which is not the same as fine.",[rowEl("Looking...","Asking the house for the estate status.")]);
 const e=await readEstate();apply(false);
 const rows=[];
 if(!e||!Array.isArray(e.groups)){rows.push(rowEl("I cannot see the estate","The house could not read /api/estate. That does not mean the estate is fine.",["can't see","b-guess"]));}
 else{
  rows.push(rowEl("Overall"+(e.role?" (answered by "+e.role+")":""),"The worst state of the sites, services, PC and Forge. Backups are listed apart.",[ST_WORD[e.overall]||"can't see",ST_BADGE[e.overall]||"b-guess"]));
  e.groups.forEach(g=>{rows.push(rowEl(g.label+": "+g.seen+" of "+g.total+" readable","",[ST_WORD[g.state]||"can't see",ST_BADGE[g.state]||"b-guess"]));(g.items||[]).forEach(it=>rows.push(estateRow(it)));});
  (e.not_connected||[]).forEach(t=>rows.push(rowEl("Not connected",t,["can't see","b-guess"])));
 }
 const h=houseLight();
 rows.push(rowEl("The house itself",h.label,[ST_WORD[h.state],ST_BADGE[h.state]]));
 h.repairs.forEach(r=>rows.push(rowEl("Repair: "+(r.text||r.kind||""),(r.at?lt(r.at)+" ":"")+(r.needs_you?"This needs you.":"Done by the house."))));
 if($("#sheet").classList.contains("open")&&$("#st").textContent==="The estate room")$("#sb").replaceChildren(...rows);}

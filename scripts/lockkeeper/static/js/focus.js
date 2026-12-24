/* Lockkeeper lock house: follow the room Ramone is describing. Classic script, shares globals with the other files.
   Reads GET /api/focus, which the house server fills from one small file written by Ramone's side. The page never
   sends anything. It does nothing when the feature is not configured, the answer is missing, stale or for an unknown
   room. It never takes over: no move if there was a click, key, touch or wheel in the last 20 seconds, if a sheet is
   open, or while a replay is playing. The caption is worded here from the room name, never from any chat content.
   When the focus ends it returns to the whole house, but only if this file moved the view. */
"use strict";
const FOCUS={configured:null,last:0,room:null,moved:false,timer:null};
function focusBusy(){return Date.now()-FOCUS.last<20000||$("#sheet").classList.contains("open")||!!replayT;}
function focusCaption(room){const c=$("#focus");if(!c)return;if(!room){c.hidden=true;return;}const r=ROOMS.find(x=>x.id===room);if(!r){c.hidden=true;return;}c.textContent="Ramone is talking about what is happening "+r.at+".";c.hidden=false;}
function focusMove(room){
 if(typeof TV!=="undefined"&&TV.on&&typeof tvRoomBox==="function"){TV.target=tvRoomBox(room);TV.next=performance.now()+20000;return true;}
 if(typeof lookAt==="function")return lookAt(room)!==false;
 return false;}
function focusHome(){
 if(typeof TV!=="undefined"&&TV.on){TV.next=0;return;}
 if(typeof lookAt==="function")lookAt(null);}
function focusApply(f){
 if(f&&f.active&&typeof f.room==="string"){
  if(focusBusy()){focusCaption(null);return;}
  focusCaption(f.room);
  if(FOCUS.room!==f.room&&focusMove(f.room)){FOCUS.moved=true;FOCUS.room=f.room;}
 }else{
  focusCaption(null);
  if(FOCUS.room!==null||FOCUS.moved){if(FOCUS.moved&&!focusBusy())focusHome();FOCUS.room=null;FOCUS.moved=false;}
 }}
async function focusPoll(){
 clearTimeout(FOCUS.timer);
 let f=null;
 if(!document.hidden){try{const r=await fetch("api/focus");if(r.ok)f=await r.json();}catch(e){f=null;}}
 if(f&&f.schema===1){FOCUS.configured=f.configured===true;focusApply(f);}
 else if(!document.hidden){FOCUS.configured=false;focusApply(null);}
 FOCUS.timer=setTimeout(focusPoll,FOCUS.configured?3000:60000);}
function focusInit(){
 if(demoMode)return;
 ["pointerdown","keydown","touchstart","wheel"].forEach(t=>addEventListener(t,()=>{FOCUS.last=Date.now();},{passive:true}));
 document.addEventListener("visibilitychange",()=>{if(!document.hidden)focusPoll();});
 focusPoll();}

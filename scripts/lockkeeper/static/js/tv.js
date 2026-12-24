/* Lockkeeper lock house: TV mode. Classic script, shares globals with the other files.
   Full screen, bigger text, a slow camera that drifts toward rooms with real activity, and a small
   position shift every minute so nothing stays on the same pixels (burn-in). It reads the same data
   as the page and adds no polling of its own. Off by default. Reduced motion: no camera, only the shift. */
"use strict";
const TV={on:false,idx:-1,timer:0,shift:0};
function tvActiveRooms(){
 const plan=workerPlan(),ids=[];
 CREW.forEach(c=>{const p=plan[c.id];if(p&&!p.fog&&(p.st==="work"||p.st==="ask")&&!ids.includes(p.room))ids.push(p.room);});
 crates.forEach(c=>{if(c.stage==="yours"||c.stage==="failed"){const r=crateRoom(c);if(r&&!ids.includes(r))ids.push(r);}});
 return ids;}
/* the camera looks at one room, or at everything. It is one slow CSS move, so nothing is drawn again while it drifts */
function tvLook(id){const w=$("#world"),st=$("#stage"),W=st.clientWidth,H=st.clientHeight;if(!id){w.style.transform="translate(0px,0px) scale(1)";return;}
 const [x,y,a,b]=BOX[id],z=Math.min(2.4,Math.max(1,Math.min(W/(a*1.9*UNIT),H/(b*2.1*UNIT)))),cl=(v,lo)=>Math.max(lo,Math.min(0,v));
 w.style.transform=`translate(${cl(W/2-(x+a/2-VIEW.x)*UNIT*z,W-VIEW.w*UNIT*z).toFixed(0)}px,${cl(H/2-(y+b/2-VIEW.y)*UNIT*z,H-VIEW.h*UNIT*z).toFixed(0)}px) scale(${z.toFixed(3)})`;}
/* busy rooms take turns, with a look at the whole house in between. A quiet house is shown whole */
function tvNext(){const rooms=vert?[]:tvActiveRooms();TV.idx++;const id=rooms.length&&TV.idx%(rooms.length+1)?rooms[TV.idx%(rooms.length+1)-1]:null;tvLook(id);TV.timer=setTimeout(tvNext,id?28000:rooms.length?20000:45000);}
function tvShift(){const s=document.documentElement.style,a=[[0,0],[10,6],[-8,10],[6,-8],[-10,-4]][TV.shift++%5];s.setProperty("--bx",a[0]+"px");s.setProperty("--by",a[1]+"px");}
function tvIdle(){document.body.classList.remove("tvidle");clearTimeout(TV.hide);TV.hide=setTimeout(()=>document.body.classList.add("tvidle"),3000);}
function tvStart(){
 if(TV.on)return;TV.on=true;document.body.classList.add("tv");
 const el=document.documentElement;if(el.requestFullscreen)el.requestFullscreen().catch(()=>{});
 if(navigator.wakeLock&&navigator.wakeLock.request)navigator.wakeLock.request("screen").then(l=>{TV.lock=l;}).catch(()=>{});
 build();TV.idx=-1;tvShift();TV.shiftT=setInterval(tvShift,60000);
 addEventListener("mousemove",tvIdle);tvIdle();
 if(!reduce&&!STILL)TV.timer=setTimeout(tvNext,1500);  // no camera with reduced motion
 const b=$("#tvbtn");if(b)b.textContent="Leave TV mode";}
function tvStop(){
 if(!TV.on)return;TV.on=false;clearTimeout(TV.timer);clearInterval(TV.shiftT);clearTimeout(TV.hide);removeEventListener("mousemove",tvIdle);
 document.body.classList.remove("tv","tvidle");const s=document.documentElement.style;s.removeProperty("--bx");s.removeProperty("--by");
 if(TV.lock){TV.lock.release().catch(()=>{});TV.lock=null;}
 if(document.fullscreenElement&&document.exitFullscreen)document.exitFullscreen().catch(()=>{});
 build();a11y();const b=$("#tvbtn");if(b)b.textContent="TV mode";}
function tvToggle(){TV.on?tvStop():tvStart();}
function tvInit(){
 addEventListener("keydown",e=>{if(e.target.matches&&e.target.matches("input,textarea"))return;
  if(e.key==="t"||e.key==="T"){if(!e.ctrlKey&&!e.metaKey&&!e.altKey)tvToggle();}
  else if(e.key==="Escape"&&TV.on&&!$("#sheet").classList.contains("open"))tvStop();});
 addEventListener("dblclick",()=>{if(TV.on)tvStop();});
 document.addEventListener("fullscreenchange",()=>{if(TV.on&&!document.fullscreenElement&&TV.fs)tvStop();TV.fs=!!document.fullscreenElement;});
 if((location.hash||"").includes("tv"))setTimeout(tvStart,400);}

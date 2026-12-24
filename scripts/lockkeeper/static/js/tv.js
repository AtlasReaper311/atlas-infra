/* Lockkeeper lock house: TV mode. Classic script, shares globals with the other files.
   Full screen, bigger text, a slow camera that drifts toward rooms with real activity, and a small
   position shift every minute so nothing stays on the same pixels (burn-in). It reads the same data
   as the page and adds no polling of its own. Off by default. Reduced motion: no camera, only the shift. */
"use strict";
const TV={on:false,cam:null,target:null,list:[],idx:0,next:0,raf:0,last:0,shift:0};
function tvActiveRooms(){
 const plan=workerPlan(),ids=[];
 CREW.forEach(c=>{const p=plan[c.id];if(p&&!p.fog&&(p.st==="work"||p.st==="ask")&&!ids.includes(p.room))ids.push(p.room);});
 crates.forEach(c=>{if(c.stage==="yours"||c.stage==="failed"){const r=STAGE_ROOM[c.stage];if(r&&!ids.includes(r))ids.push(r);}});
 return ids;}
function tvWhole(){const v=(TV.home||"0 0 "+VW+" "+VH).split(" ").map(Number);return{x:v[0],y:v[1],w:v[2],h:v[3]};}
function tvRoomBox(id){const o=rorg(id),pw=RW*2.3,ph=pw*(innerHeight/Math.max(1,innerWidth))*0.95;const w=Math.max(pw,ph*innerWidth/innerHeight);const h=w*innerHeight/innerWidth;return{x:Math.max(0,Math.min(VW-w,o.x+RW/2-w/2)),y:Math.max(0,Math.min(VH-h,o.y+RH/2-h/2)),w:Math.min(w,VW),h:Math.min(h,VH)};}
function tvPick(){
 const rooms=tvActiveRooms();
 if(!rooms.length||vert)return tvWhole();
 TV.idx=(TV.idx+1)%rooms.length;return tvRoomBox(rooms[TV.idx]);}
function tvSetView(b){svg.setAttribute("viewBox",`${b.x.toFixed(1)} ${b.y.toFixed(1)} ${b.w.toFixed(1)} ${b.h.toFixed(1)}`);svg.setAttribute("preserveAspectRatio","xMidYMid meet");}
function tvFrame(t){
 if(!TV.on)return;TV.raf=requestAnimationFrame(tvFrame);
 if(t-TV.last<66)return;TV.last=t;  // about 15 frames a second is plenty for a slow drift
 if(t>=TV.next){TV.target=tvPick();TV.next=t+(TV.target.w>=VW?45000:28000);}
 if(TV.cam&&TV.target){const k=.025,c=TV.cam,g=TV.target;
  c.x+=(g.x-c.x)*k;c.y+=(g.y-c.y)*k;c.w+=(g.w-c.w)*k;c.h+=(g.h-c.h)*k;tvSetView(c);}
}
function tvShift(){const s=document.documentElement.style,a=[[0,0],[10,6],[-8,10],[6,-8],[-10,-4]][TV.shift++%5];s.setProperty("--bx",a[0]+"px");s.setProperty("--by",a[1]+"px");}
function tvIdle(){document.body.classList.remove("tvidle");clearTimeout(TV.hide);TV.hide=setTimeout(()=>document.body.classList.add("tvidle"),3000);}
function tvStart(){
 if(TV.on)return;TV.on=true;document.body.classList.add("tv");
 const el=document.documentElement;if(el.requestFullscreen)el.requestFullscreen().catch(()=>{});
 if(navigator.wakeLock&&navigator.wakeLock.request)navigator.wakeLock.request("screen").then(l=>{TV.lock=l;}).catch(()=>{});
 TV.home=svg.getAttribute("viewBox");TV.cam=tvWhole();TV.target=tvWhole();TV.next=0;TV.last=0;tvShift();TV.shiftT=setInterval(tvShift,60000);
 addEventListener("mousemove",tvIdle);tvIdle();
 if(!reduce)TV.raf=requestAnimationFrame(tvFrame);
 const b=$("#tvbtn");if(b)b.textContent="Leave TV mode";}
function tvStop(){
 if(!TV.on)return;TV.on=false;cancelAnimationFrame(TV.raf);clearInterval(TV.shiftT);clearTimeout(TV.hide);removeEventListener("mousemove",tvIdle);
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
 addEventListener("resize",()=>{if(TV.on)setTimeout(()=>{TV.home=null;TV.home=svg.getAttribute("viewBox");TV.cam=tvWhole();TV.target=tvWhole();TV.next=0;},200);});
 if((location.hash||"").includes("tv"))setTimeout(tvStart,400);}

/* Lockkeeper lock house: Ramone's record player and a few small secrets. Classic script, shares globals with the other files in js/ (loaded after home.js, before boot.js).
   The record player turns only when /api/home says Ramone's playlist is really on (music.ramones_corner_playing === true). False and unknown both look the same: still, with the arm lifted. It never spins on a guess.
   The secrets are play. They are not listed anywhere on the page, never change a sign, a lamp or a number, never use the amber or red of a real warning, and make no sound unless sound is on.
   They are reached by tap or by the keyboard (Tab, then Enter or Space), and they sit under the crew and the crates, so they never get in the way of opening a room. They name nobody. */
"use strict";
const SECRET_SPOTS=()=>{const [,cx,cy]=catToday();
 const s=[{id:"cat",label:"The cat",x:cx-26,y:cy-26,w:52,h:30},
  {id:"watch",label:"An old pocket watch",x:1603,y:710,w:28,h:28},
  {id:"clock",label:"The tower clock",x:1060,y:282,w:72,h:72}];
 [[470,577],[508,580],[682,578],[720,580]].forEach(([x,y],i)=>s.push({id:"poster"+i,label:"A poster",x:x-2,y:y-2,w:37,h:52}));
 if(homeNow().party)s.push({id:"cake",label:"The cake",x:348,y:658,w:44,h:34});
 if(ENV&&ENV.xmas)s.push({id:"star",label:"The star on the tree",x:22,y:682,w:52,h:44});
 return s;};
function secretsLayer(){return $("#secrets");}
/* ============ the record player ============ */
function recordSVG(on){
 const arm=on?"M1802,862 L1788,865":"M1802,862 L1806,850";
 return `<g pointer-events="none"><rect x="1748" y="870" width="60" height="20" rx="2" fill="#734628" stroke="#0c0b14" stroke-width="2"/><path d="M1752,876 H1804" stroke="#a56b40" stroke-width="1.6" opacity=".7"/><circle cx="1792" cy="883" r="2.200" fill="#c9a23a"/>
 <rect x="1744" y="865" width="68" height="6" rx="2" fill="#a56b40" stroke="#0c0b14" stroke-width="2"/>
 <g transform="translate(1772 864) scale(1 .3)"><g class="rec${on?" spin":""}"><circle r="16" fill="#17151f" stroke="#7f76a8" stroke-width="1.600"/><circle r="11" fill="none" stroke="#2c2840" stroke-width="1"/><circle r="5.500" fill="#e04f6e"/><circle cx="12" cy="0" r="1.800" fill="#ffd6f0"/><path d="M0,-16 V-6" stroke="#2c2840" stroke-width="1"/></g></g>
 <path d="${arm}" fill="none" stroke="#0c0b14" stroke-width="4" stroke-linecap="round"/><path d="${arm}" fill="none" stroke="#e9e4f2" stroke-width="1.800" stroke-linecap="round"/><circle cx="1802" cy="862" r="3" fill="#c9a23a" stroke="#0c0b14" stroke-width="1.400"/></g>`;}
/* ============ a special day ============
   The page only knows that /api/home says occasion "special day"; the date lives in private config on the server and is never in this repo.
   Ramone does his own quiet thing: a small wrapped gift by the seat he keeps, one candle on his table, and a paper lantern that drifts up from the jetty now and then. Nothing here moves fast. */
function specialSVG(){
 return `<g pointer-events="none"><g transform="translate(1724 876)"><rect width="18" height="14" rx="1.500" fill="#4f7f74" stroke="#0c0b14" stroke-width="1.800"/><path d="M9,0 V14 M0,6 H18" stroke="#ffe08a" stroke-width="2.200"/><path d="M9,0 q-6,-6 -8,-1 q2,4 8,1 q6,3 8,-1 q-2,-5 -8,1" fill="#ffe08a" stroke="#0c0b14" stroke-width="1.200"/></g>
 <g transform="translate(1644 867)"><rect x="-2" y="-10" width="4" height="10" fill="#f6f4fb" stroke="#0c0b14" stroke-width="1.400"/><g class="flame"><path d="M0,-11 q-3,-4 0,-9 q3,5 0,9z" fill="#ffd37a" stroke="#0c0b14" stroke-width="1"/></g></g>
 <g transform="translate(1846 884)"><g class="lantern"><path d="M-6,0 q-2,-8 0,-14 h12 q2,6 0,14z" fill="#ffd894" stroke="#0c0b14" stroke-width="1.600"/><path d="M-4,-14 h8" stroke="#c98d50" stroke-width="2"/><ellipse cx="0" cy="-6" rx="9" ry="12" fill="#ffb35c" opacity=".25"/></g></g></g>`;}
let SPECIAL_SHOWN=false;
function specialDay(){if(SPECIAL_SHOWN||!homeNow().party||document.hidden||STILL)return;SPECIAL_SHOWN=true;setTimeout(()=>{if(typeof fireworks==="function")fireworks();if(typeof sndDone==="function")sndDone();},1800);}
/* ============ painting ============ */
let SEC_KEY="";
function paintSecrets(){const g=secretsLayer();if(!g)return;const on=!!homeNow().corner,spots=SECRET_SPOTS(),key=JSON.stringify([on,spots.map(s=>s.id+s.x+s.y)]);
 if(g.dataset.key===key&&g.firstChild)return;g.dataset.key=key;specialDay();
 g.innerHTML=recordSVG(on)+(homeNow().party?specialSVG():"")+`<g id="sfx" pointer-events="none"></g>`+spots.map(s=>`<rect class="secret" data-secret="${s.id}" x="${s.x}" y="${s.y}" width="${s.w}" height="${s.h}" fill="#fff" fill-opacity="0" tabindex="0" role="button" aria-label="${s.label}"/>`).join("");}
/* a short effect that removes itself */
function sfx(inner,ms){const layer=$("#sfx");if(!layer)return;const g=document.createElementNS(SVGNS,"g");g.setAttribute("pointer-events","none");g.innerHTML=inner;layer.append(g);setTimeout(()=>g.remove(),ms);}
/* CSS animation replaces an element's transform attribute, so every moving piece sits inside a plain positioned group */
const heart=(x,y,c,d)=>`<g transform="translate(${x} ${y})"><path class="fx rise" style="animation-delay:${d}ms" d="M0,5 C-9,-2 -6,-9 0,-4 C6,-9 9,-2 0,5Z" fill="${c}" stroke="#0c0b14" stroke-width="1.200"/></g>`;
const SEC_DONE={};
function secretTap(id){
 if(id==="cat"){const [,x,y]=catToday();sfx(heart(x-8,y-26,"#ff8fb4",0)+heart(x+6,y-34,"#ffd6f0",180)+heart(x+16,y-24,"#ff8fb4",360),1600);sndTone([98,104,98,104,98],.05,.1,.28);}
 else if(id==="watch"){sfx(`<g transform="translate(1617 724)"><circle class="fx ring" r="14" fill="none" stroke="#fff3d2" stroke-width="2"/><path class="fx tick" d="M0,0 L1,-7" stroke="#0c0b14" stroke-width="2" stroke-linecap="round"/></g>`,900);sndTone([1500],.05,.01,.07);}
 else if(id==="clock"){const h=+(new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/London",hour:"numeric",hour12:false}).format(new Date()))%12||12;
  sfx(`<g transform="translate(1096 318)"><circle r="30" fill="none"/><g class="fx spinfast"><circle r="30" fill="none"/><path d="M0,0 V-26" stroke="#0c0b14" stroke-width="3" stroke-linecap="round"/></g><g class="fx spinslow"><circle r="20" fill="none"/><path d="M0,0 V-17" stroke="#0c0b14" stroke-width="4" stroke-linecap="round"/></g><circle r="3" fill="#c9a23a" stroke="#0c0b14" stroke-width="1.200"/></g>`,2600);
  sndTone(Array.from({length:h},()=>392),.06,.32,.6);}
 else if(id==="cake"){sfx(`<g transform="translate(370 660)">${[-8,0,8].map((x,i)=>`<g transform="translate(${x} 0)"><path class="fx twinkle" style="animation-delay:${i*160}ms" d="M0,-9 L1.800,-1.800 L9,0 L1.800,1.800 L0,9 L-1.800,1.800 L-9,0 L-1.800,-1.800Z" fill="#fff3d2"/></g>`).join("")}</g>`,1500);if(typeof fireworks==="function")fireworks();sndTone([523,659,784,1047],.05,.12,.4);}
 else if(id==="star"){sfx(`<g transform="translate(48 702)">${[0,1,2,3].map(i=>`<g transform="rotate(${i*45})"><path class="fx twinkle" style="animation-delay:${i*140}ms" d="M0,-16 L2,0 L0,16 L-2,0Z" fill="#fff3d2" stroke="#0c0b14" stroke-width="1"/></g>`).join("")}</g>`,1400);sndTone([784,988,1175,1568],.04,.12,.4);}
 else if(id.startsWith("poster")){const i=+id.slice(6),p=[[470,577],[508,580],[682,578],[720,580]][i];sfx(`<g transform="translate(${p[0]} ${p[1]})"><rect class="fx flash" width="33" height="48" fill="#fff"/><g transform="translate(${i%2?9:24} 12)"><path class="fx twinkle" d="M0,-7 L1.500,-1.500 L7,0 L1.500,1.500 L0,7 L-1.500,1.500 L-7,0 L-1.500,-1.500Z" fill="#ffe58f"/></g></g>`,1100);sndTone([523+i*66,659+i*66],.04,.1,.3);}
}
svg.addEventListener("click",e=>{const t=e.target&&e.target.closest?e.target.closest("[data-secret]"):null;if(t)secretTap(t.dataset.secret);});

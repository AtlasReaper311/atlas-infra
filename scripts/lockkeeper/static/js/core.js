/* Lockkeeper lock house: shared helpers, drawing primitives and looks. Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
const $=s=>document.querySelector(s),svg=$("#c");
const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;
let vert=false,cols=4,rows=2,M=50,B0=170,VW=1200,VH=840,RW=265,RH=260,GAP=8,LOOK="soft",STILL=null;

/* ============ looks ============ */
const LOOKS={
 soft:{ow:2,out:"#05070d",sky:["#050912","#16233f"],wall:["#2d3c5b","#1e2a44"],wallL:"#18223a",ceil:"#0b101c",floor:["#8a643b","#573a24"],lip:"#2d1d12",frame:"#0b101a",roof:["#443340","#241a24"],water:["#12335a","#060f1c"],glow:.42,bench:["#946338","#603f23"],metal:["#a3adbf","#5f697b"],stars:1,wob:0,grain:0},
 flat:{ow:0,out:"#000",sky:["#0b1020","#0b1020"],wall:["#2c3b5c","#2c3b5c"],wallL:"#223050",ceil:"#101626",floor:["#6e4d33","#6e4d33"],lip:"#3b281a",frame:"#0e1424",roof:["#3a2a34","#3a2a34"],water:["#12304f","#12304f"],glow:0,bench:["#8a5d34","#8a5d34"],metal:["#8a94a8","#8a94a8"],stars:1,wob:0,grain:0},
 story:{ow:3,out:"#2a1810",sky:["#1a2147","#44406f"],wall:["#625f8a","#4a496e"],wallL:"#3a385c",ceil:"#26243f",floor:["#b78250","#8a5a38"],lip:"#4b2f1c",frame:"#2a2038",roof:["#84504f","#523242"],water:["#2e5a88","#17304f"],glow:.55,bench:["#c58d55","#8f6137"],metal:["#c1c8d6","#8089a0"],stars:1,wob:1,grain:1}};
let S=LOOKS.soft;
const O=()=>S.ow?` stroke="${S.out}" stroke-width="${S.ow}" stroke-linejoin="round" stroke-linecap="round"`:"";
const rc=(x,y,w,h,f,rx=0,o=1,ex="")=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${f}"${o?O():""} ${ex}/>`;
const ci=(x,y,r,f,o=1,ex="")=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${f}"${o?O():""} ${ex}/>`;
const el=(x,y,rx,ry,f,o=1,ex="")=>`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${f}"${o?O():""} ${ex}/>`;
const pa=(d,f,o=1,ex="")=>`<path d="${d}" fill="${f}"${o?O():""} ${ex}/>`;
const ln=(x1,y1,x2,y2,c,w,ex="")=>`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${c}" stroke-width="${w}" stroke-linecap="round" ${ex}/>`;
const limb=(d,c,w)=>(S.ow?`<path d="${d}" fill="none" stroke="${S.out}" stroke-width="${w+S.ow*2}" stroke-linecap="round" stroke-linejoin="round"/>`:"")+`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
const tx=(x,y,s,fs,fill,anc="start",wt=500,ex="")=>`<text x="${x}" y="${y}" font-size="${vert&&fs<13?+(fs*1.25).toFixed(1):fs}" fill="${fill}" text-anchor="${anc}" font-weight="${wt}" font-family="IBM Plex Mono,monospace" ${ex.includes('stroke="none"')?"":'stroke="#080c16" stroke-width="3.2" paint-order="stroke" stroke-linejoin="round"'} ${ex}>${esc(s)}</text>`;
const esc=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
const cut=(s,n)=>s.length>n?s.slice(0,n-1).trimEnd()+"…":s;

function defs(){const g=(id,a,b)=>`<linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>`;
 const rg=(id,c)=>`<radialGradient id="${id}"><stop offset="0" stop-color="${c}" stop-opacity="${S.glow}"/><stop offset="${S.ow===0?.98:1}" stop-color="${c}" stop-opacity="${S.ow===0?S.glow:0}"/>${S.ow===0?`<stop offset="1" stop-color="${c}" stop-opacity="0"/>`:""}</radialGradient>`;
 return `<defs>${g("gSky",...skyFor())}${g("gWall",...S.wall)}${g("gFloor",...S.floor)}${g("gRoof",...S.roof)}${g("gWater",...S.water)}${g("gBench",...S.bench)}${g("gMetal",...S.metal)}
 ${rg("glA","#ffc86a")}${rg("glG","#4ade80")}${rg("glB","#7fb8ff")}${rg("glP","#d9a7ff")}${rg("glW","#fff0c8")}
 <radialGradient id="gMoon"><stop offset="0" stop-color="#fff3d0" stop-opacity=".5"/><stop offset="1" stop-color="#fff3d0" stop-opacity="0"/></radialGradient>
 <filter id="wob" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".035" numOctaves="2" seed="4"/><feDisplacementMap in="SourceGraphic" scale="3.2"/></filter>
 <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="9"/><feColorMatrix values="0 0 0 0 .2  0 0 0 0 .12  0 0 0 0 .08  0 0 0 .5 0"/></filter>
 <filter id="gray"><feColorMatrix type="saturate" values="0"/></filter>
 </defs>`;}

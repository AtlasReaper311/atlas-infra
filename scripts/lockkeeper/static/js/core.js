/* Lockkeeper lock house: shared helpers, drawing primitives and looks. Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
const $=s=>document.querySelector(s),svg=$("#c");
const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;
const STILL=/still/.test(location.hash); // one still picture, for testing

const S={ow:2.3,out:"#0d0d16"}; // the ink line around everything
const O=()=>S.ow?` stroke="${S.out}" stroke-width="${S.ow}" stroke-linejoin="round" stroke-linecap="round"`:"";
const rc=(x,y,w,h,f,rx=0,o=1,ex="")=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${f}"${o?O():""} ${ex}/>`;
const ci=(x,y,r,f,o=1,ex="")=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${f}"${o?O():""} ${ex}/>`;
const el=(x,y,rx,ry,f,o=1,ex="")=>`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${f}"${o?O():""} ${ex}/>`;
const pa=(d,f,o=1,ex="")=>`<path d="${d}" fill="${f}"${o?O():""} ${ex}/>`;
const ln=(x1,y1,x2,y2,c,w,ex="")=>`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${c}" stroke-width="${w}" stroke-linecap="round" ${ex}/>`;
const tx=(x,y,s,fs,fill,anc="start",wt=500,ex="")=>`<text x="${x}" y="${y}" font-size="${fs}" fill="${fill}" text-anchor="${anc}" font-weight="${wt}" font-family="IBM Plex Mono,monospace" ${ex.includes('stroke="none"')?"":'stroke="#080c16" stroke-width="3.2" paint-order="stroke" stroke-linejoin="round"'} ${ex}>${esc(s)}</text>`;
const esc=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
const cut=(s,n)=>s.length>n?s.slice(0,n-1).trimEnd()+"…":s;

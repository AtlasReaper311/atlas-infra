/* Lockkeeper lock house: THE ART SEAM: every character and crate drawing lives here (charSVG, crateSVG, CH). Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
/* ============ characters ============ */
const CH={ramone:{coat:"#f5a623",pants:"#3a2a1e",skin:"#d9a679",w:15},coder:{coat:"#ff8f70",pants:"#2e3550",skin:"#f2c9a3",w:13},coder2:{coat:"#e67fb3",pants:"#2e3550",skin:"#c68a62",w:13},tick:{coat:"#ffd37a",pants:"#2a2030",skin:"#f0cfae",w:11},sparks:{coat:"#4a86e0",pants:"#2c4a8a",skin:"#e8b890",w:14},bumper:{coat:"#5fcf86",pants:"#2c5a3a",skin:"#f4c8a0",w:16},quill:{coat:"#a87be0",pants:"#5a3a8a",skin:"#ecd2b8",w:13}};
function eyes(k,closed,y){const ey=y-1.5;
 if(closed)return `<path d="M-6.5,${ey} q2.5,2.4 5,0 M1.5,${ey} q2.5,2.4 5,0" fill="none" stroke="#1a1018" stroke-width="1.6" stroke-linecap="round"/>`;
 if(k==="sparks")return ci(-4.5,ey,2.4,"#1a1018",0)+ci(4.5,ey,2.4,"#1a1018",0)+ci(-3.9,ey-.8,.8,"#fff",0)+ci(5.1,ey-.8,.8,"#fff",0);
 if(k==="tick")return `<path d="M-7,${ey+1} q2.5,-3.6 5,0 M2,${ey+1} q2.5,-3.6 5,0" fill="none" stroke="#1a1018" stroke-width="1.7" stroke-linecap="round"/>`;
 if(k==="quill")return ci(-4.5,ey,2,"#1a1018",0)+ci(4.5,ey,2,"#1a1018",0)+`<path d="M-8,${ey-4} l5,1.5 M8,${ey-4} l-5,1.5" stroke="#3c2260" stroke-width="1.3" stroke-linecap="round"/>`;
 if(k==="bumper")return ci(-4.8,ey,3,"#fff",0)+ci(4.8,ey,3,"#fff",0)+ci(-4.2,ey+.5,1.7,"#1a1018",0)+ci(5.4,ey+.5,1.7,"#1a1018",0);
 if(k==="coder2")return ci(-4.5,ey,2,"#1a1018",0)+ci(4.5,ey,2,"#1a1018",0);
 return ci(-4.5,ey,2.3,"#1a1018",0)+ci(4.5,ey,2.3,"#1a1018",0)+ci(-3.9,ey-.8,.8,"#fff",0)+ci(5.1,ey-.8,.8,"#fff",0);}
function mouth(k,closed,y){const my=y+5;
 if(k==="tick")return `<path d="M-8,${my-2} q4,-3 8,0 q4,-3 8,0 q-4,3 -8,1 q-4,2 -8,-1z" fill="#3a2a1e"/><path d="M-3,${my+2} q3,2 6,0" fill="none" stroke="#3a1a1a" stroke-width="1.3" stroke-linecap="round"/>`;
 if(k==="quill")return `<path d="M-3,${my} q3,1.6 6,0" fill="none" stroke="#3a1a1a" stroke-width="1.4" stroke-linecap="round"/>`;
 if(k==="bumper")return `<path d="M-5,${my-1} q5,6 10,0z" fill="#7a2a2a"/>`;
 if(k==="ramone")return `<path d="M-5,${my-1} q5,5 10,0" fill="none" stroke="#3a1a1a" stroke-width="1.6" stroke-linecap="round"/>`;
 if(k==="coder")return `<path d="M-5.5,${my-1} q5.5,7 11,0z" fill="#7a2a2a"/>`;
 return `<path d="M-3.5,${my} q3.5,2.6 7,0" fill="none" stroke="#3a1a1a" stroke-width="1.5" stroke-linecap="round"/>`;}
function cloudChar(st){const closed=st==="off",gr=st==="fog";
 return `<g class="drift" opacity=".92"><g stroke-dasharray="5 4">${ci(-16,-30,13,"#cdd7ea",1)+ci(0,-40,17,"#d7e0f0",1)+ci(17,-30,13,"#cdd7ea",1)+rc(-24,-30,48,14,"#cdd7ea",7,0)}</g>
 ${ci(-10,-30,9,"#cdd7ea",0)+ci(0,-38,13,"#d7e0f0",0)+ci(12,-30,10,"#cdd7ea",0)}
 ${eyes("cloud",closed,-34)}${mouth("cloud",closed,-34)}<circle cx="-9" cy="-26" r="3" fill="#f5b3b3" opacity=".6"/><circle cx="9" cy="-26" r="3" fill="#f5b3b3" opacity=".6"/></g>`;}
function charSVG(k,st,sit){
 if(k==="cloud")return cloudChar(st);
 const c=CH[k],w=c.w,closed=(st==="off"||st==="idle"),hy=-62,sk=c.skin;let s=el(0,1,17,4.5,"rgba(0,0,0,.4)",0);
 if(sit){s+=rc(-w*.6,-9,w*1.25+10,9,c.pants,4)+el(w*.9+6,-3,5,4,"#1d1d28",1);}
 else{const lw=w*.62;s+=rc(-w*.72,-22,lw,22,c.pants,3)+rc(w*.1,-22,lw,22,c.pants,3)+el(-w*.4,1,w*.46,3.6,"#1d1d28",1)+el(w*.42,1,w*.46,3.6,"#1d1d28",1);}
 const dy=sit?12:0;s+=`<g transform="translate(0 ${dy})" ${st==="work"?'class="bob"':""}>`;
 const body=k==="quill"?`M${-w-3},0 L${-w},-40 Q${-w},-53 ${-w*.5},-53 L${w*.5},-53 Q${w},-53 ${w},-40 L${w+3},0 Z`:`M${-w},-18 L${-w},-40 Q${-w},-53 ${-w*.5},-53 L${w*.5},-53 Q${w},-53 ${w},-40 L${w},-18 Z`;
 s+=limb(`M${-w+2},-46 q-7,10 -3,22`,c.coat,7)+limb(`M${w-2},-46 q7,10 3,22`,c.coat,7)+ci(-w-3,-23,3.5,sk,1)+ci(w+3,-23,3.5,sk,1);
 s+=pa(body,c.coat,1)+pa(`M${-w*.5},-53 Q0,-44 ${w*.5},-53`,"#00000022",0);
 if(k==="tick"){s+=pa(`M-7,-52 L0,-24 L7,-52z`,"#fff3d0",1)+[0,1,2].map(i=>ci(0,-44+i*7,1.2,"#6a4a1a",0)).join("")+`<path d="M7,-42 q5,4 2,10" fill="none" stroke="#c9a23a" stroke-width="1.4"/>`+ci(9,-31,3.2,"#f5d96a",1);}
 if(k==="sparks"){s+=rc(-w+3,-36,w*2-6,20,"#2c4a8a",3,0)+ln(-w+5,-53,-w+7,-36,"#2c4a8a",3)+ln(w-5,-53,w-7,-36,"#2c4a8a",3)+ci(-w+7,-36,2,"#ffd23a",0)+ci(w-7,-36,2,"#ffd23a",0)+rc(-5,-31,10,7,"#1f3a6e",2,0);}
 if(k==="coder"||k==="coder2")s+=rc(-5,-34,10,8,"#00000025",2,0);
 if(k==="ramone")s+=ln(-w+2,-24,w-2,-24,"#8a5a12",3)+rc(-3,-27,6,6,"#ffd37a",1,0);
 if(k==="bumper")s+=ln(-w+3,-26,w-3,-26,"#2c5a3a",2.4);
 if(k==="quill")s+=pa(`M-3,-53 L0,-28 L3,-53z`,"#7a4cc0",0);
 // head
 s+=ci(-12.5,hy,3,sk,1)+ci(12.5,hy,3,sk,1);
 if(k==="coder")s+=pa(`M-17,${hy+4} Q-18,${hy-22} 0,${hy-20} Q18,${hy-22} 17,${hy+4} Q9,${hy-6} 0,${hy-8} Q-9,${hy-6} -17,${hy+4}Z`,"#d9694a",1);
 s+=ci(0,hy,12,sk,1);
 if(k==="coder")s+=pa(`M-12,${hy-3} Q-8,${hy-15} 2,${hy-14} Q10,${hy-13} 12,${hy-3} Q6,${hy-8} 0,${hy-7} Q-8,${hy-6} -12,${hy-3}Z`,"#3a2a30",1)+pa(`M-2,${hy-14} l4,-6 l2,7z`,"#3a2a30",1);
 if(k==="coder2")s+=pa(`M-13,${hy+7} Q-15,${hy-14} 0,${hy-14} Q15,${hy-14} 13,${hy+7} L10,${hy+1} Q8,${hy-8} 0,${hy-8} Q-8,${hy-8} -10,${hy+1}Z`,"#2a3b4f",1);
 if(k==="ramone")s+=pa(`M-13,${hy-2} Q-13,${hy-17} 0,${hy-17} Q13,${hy-17} 13,${hy-2} Q0,${hy-7} -13,${hy-2}Z`,"#5a4636",1)+rc(-13.5,hy-4,27,4.4,"#cbb89a",2)+ci(0,hy-19,3,"#cbb89a",1);
 if(k==="tick")s+=rc(-11,hy-24,22,18,"#2a2030",3)+rc(-16,hy-8,32,5,"#2a2030",2)+rc(-11,hy-13,22,3.6,"#ffd37a",0,0);
 if(k==="sparks")s+=pa(`M-14,${hy-3} Q-14,${hy-18} 0,${hy-18} Q14,${hy-18} 14,${hy-3}Z`,"#ffd23a",1)+rc(-17,hy-5,34,4,"#e6b800",2)+ci(-5,hy-11,3.8,"#cfe8ff",1)+ci(5,hy-11,3.8,"#cfe8ff",1)+rc(-2,hy-11,4,2,"#2c4a8a",0,0);
 if(k==="bumper")s+=pa(`M-13,${hy-3} Q-12,${hy-16} 0,${hy-16} Q12,${hy-16} 13,${hy-3}Z`,"#2f8a52",1)+rc(2,hy-5,17,4,"#2f8a52",2);
 if(k==="quill")s+=pa(`M-24,${hy-5} Q0,${hy-12} 24,${hy-5} Q0,${hy-3} -24,${hy-5}Z`,"#3c2260",1)+pa(`M-11,${hy-6} Q-9,${hy-29} 0,${hy-33} Q9,${hy-29} 11,${hy-6}Z`,"#3c2260",1)+pa(`M8,${hy-22} q14,-16 20,-10 q-8,4 -14,12z`,"#ffe9a8",1)+rc(-11,hy-12,22,3,"#d9a7ff",0,0);
 if(k==="coder2")s+=`<path d="M-14,${hy+2} Q-14,${hy-17} 0,${hy-17} Q14,${hy-17} 14,${hy+2}" fill="none" stroke="#1a1a24" stroke-width="3" stroke-linecap="round"/>`+ci(-14,hy+3,4.4,"#e8e8f0",1)+ci(14,hy+3,4.4,"#e8e8f0",1);
 s+=eyes(k,closed,hy)+mouth(k,closed,hy)+ci(-8,hy+4,2.4,"#f08a8a",0,'opacity=".4"')+ci(8,hy+4,2.4,"#f08a8a",0,'opacity=".4"');
 if(k==="bumper")s+=[[-4,2],[-1,4],[4,3],[7,1]].map(([x,y])=>ci(x,hy+y+1,.7,"#a8693a",0)).join("");
 if(k==="coder2"||k==="quill")s+=(k==="coder2"?rc(-9,hy-3.5,7.4,6,"none",1.6,1,'stroke="#222" stroke-width="1.2"')+rc(1.6,hy-3.5,7.4,6,"none",1.6,1,'stroke="#222" stroke-width="1.2"'):ci(-4.5,hy-1.5,4.2,"none",1,'stroke="#c9a23a" stroke-width="1.1"')+ci(4.5,hy-1.5,4.2,"none",1,'stroke="#c9a23a" stroke-width="1.1"'));
 if(k==="ramone")s+=ci(-4.5,hy-1.5,4.6,"none",1,'stroke="#5a3a1a" stroke-width="1.1"')+ci(4.5,hy-1.5,4.6,"none",1,'stroke="#5a3a1a" stroke-width="1.1"')+`<path d="M-8,${hy+6} q8,6 16,0" fill="none" stroke="#6a4a30" stroke-width="2" opacity=".5"/>`;
 // props
 if(k==="ramone")s+=ln(w+3,-23,w+5,-12,"#3b2a1c",1.6)+rc(w+1,-12,8,9,"#f5a623",2)+rc(w+2.5,-10,5,5,"#ffd37a",1,0)+lampGlow(w+5,-8,16,16,"glA",1);
 if(k==="coder"||k==="coder2")s+=`<g>${rc(-12,-30,24,15,"#1c2230",3)}${rc(-9.5,-28,19,10.5,st==="work"?"#4ade80":"#2a4a6a",1.5,0,st==="work"?'class="flick"':"")}</g>`;
 if(k==="sparks")s+=`<g class="${st==="work"?"bob":""}">${ln(w+3,-24,w+14,-44,"#8a8f9c",3.4)}${rc(w+9,-50,10,6,"#cfd8e8",2)}</g>`+(st==="work"?`${ci(w+22,-46,1.6,"#fff7b0",0,'class="flick"')}${ci(w+19,-54,1.3,"#fff7b0",0,'class="flick"')}`:"");
 if(k==="bumper")s+=st==="work"?`<g>${rc(-12,-44,24,18,"#b88a4a",2)}${rc(-12,-37,24,3,"#8a6330",0,0)}</g>`:rc(w+2,-14,11,9,"#b88a4a",2);
 if(k==="quill")s+=ln(w+4,-24,w+8,-44,"#fff",2.4)+pa(`M${w+8},-44 l6,-8 l-2,10z`,"#d9a7ff",1)+(st==="work"?rc(w-2,-22,16,10,"#f0e8d0",2):"");
 if(k==="tick")s+=st==="work"?`<g class="spin">${ci(w+15,-48,6,"#ffd37a",1)}${ci(w+15,-48,2,"#2a2030",0)}</g>`:"";
 s+="</g>";
 if(closed)s+=`<g class="flick">${tx(14,-74,"z",12,"#cfd6e6","start",600)}${tx(21,-82,"z",9,"#cfd6e6","start",600)}</g>`;
 if(st==="ask")s+=`<g class="pulse">${ci(0,-95,10,"#f5a623",1)}${tx(0,-90.5,"!",14,"#0a0a0f","middle",700,'stroke="none"')}</g>`;
 if(st==="fog")s+=`<g>${ci(0,-90,9,"#aaa9a0",1)}${tx(0,-85,"?",13,"#0a0a0f","middle",700,'stroke="none"')}</g>`;
 return s;}
function crateSVG(c,hl){const col=AREAC[c.area]||"#9aa3b5",lt=shadeHex(col,1.25),dk=shadeHex(col,.6),bad=c.stage==="failed";
 return `<g>${el(2,1,14,3.4,"rgba(0,0,0,.4)",0)}${rc(-11,-16,22,16,col,2)}${pa("M-11,-16 L-5,-23 L17,-23 L11,-16Z",lt,1)}${pa("M11,-16 L17,-23 L17,-7 L11,0Z",dk,1)}${rc(-3,-16,6,16,"#00000030",0,0)}${bad?`<g class="pulse">${ci(0,-29,7,"#e24b4a",1)}${tx(0,-25,"!",11,"#fff","middle",700,'stroke="none"')}</g>`:""}${hl?`<rect x="-14" y="-26" width="31" height="30" rx="5" fill="none" stroke="#fff" stroke-width="1.6" stroke-dasharray="3 3"/>`:""}</g>`;}
function shadeHex(h,f){const n=parseInt(h.slice(1),16),r=Math.min(255,(n>>16&255)*f),g=Math.min(255,(n>>8&255)*f),b=Math.min(255,(n&255)*f);return"rgb("+[r,g,b].map(Math.round).join(",")+")";}

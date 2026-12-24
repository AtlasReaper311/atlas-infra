/* Lockkeeper lock house: the small drawings that are not people: the sleepy cloud and the crates. The crew themselves are in crew.js, ramone.js and cast.js. Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
/* Claude in the cloud cannot be seen live, so it is drawn dashed and only sleeps */
function cloudChar(st){const closed=st==="off";
 const f=closed?`<path d="M-6.5,-35.5 q2.5,2.4 5,0 M1.5,-35.5 q2.5,2.4 5,0" fill="none" stroke="#1a1018" stroke-width="1.6" stroke-linecap="round"/>`:ci(-4.5,-35.5,2.3,"#1a1018",0)+ci(4.5,-35.5,2.3,"#1a1018",0);
 return `<g class="drift" opacity=".92"><g stroke-dasharray="5 4">${ci(-16,-30,13,"#cdd7ea",1)+ci(0,-40,17,"#d7e0f0",1)+ci(17,-30,13,"#cdd7ea",1)+rc(-24,-30,48,14,"#cdd7ea",7,0)}</g>
 ${ci(-10,-30,9,"#cdd7ea",0)+ci(0,-38,13,"#d7e0f0",0)+ci(12,-30,10,"#cdd7ea",0)}
 ${f}<path d="M-3,-29 q3,${closed?1:2.4} 6,0" fill="none" stroke="#3a1a1a" stroke-width="1.5" stroke-linecap="round"/><circle cx="-9" cy="-26" r="3" fill="#f5b3b3" opacity=".6"/><circle cx="9" cy="-26" r="3" fill="#f5b3b3" opacity=".6"/></g>`;}
/* a crate is one change on GitHub, in the colour of its area. A failed check gets a red mark */
function crateSVG(c){return House.crate(0,0,AREAC[c.area]||"#9aa3b5",c.stage==="failed");}

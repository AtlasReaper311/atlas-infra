/* Lockkeeper lock house: grid layout, room shells and furniture. Classic script, shares globals with the other files in js/ (loaded in order by index.html). */
"use strict";
/* ============ layout ============ */
function layout(){vert=innerWidth<700;cols=vert?2:4;rows=vert?4:2;M=vert?20:50;B0=170;VW=M*2+cols*RW+(cols+1)*GAP;VH=B0+rows*RH+(rows+1)*GAP+18+96;}
const cell=i=>({x:M+GAP+(i%cols)*(RW+GAP),y:B0+GAP+Math.floor(i/cols)*(RH+GAP)});
const ridx=id=>ROOMS.findIndex(r=>r.id===id);
const rorg=id=>cell(ridx(id));
const FL=RH-46,D=16;

/* ============ rooms (static) ============ */
function shell(r,i){const a=r.acc,fs=vert?15:11,pw=Math.min(RW-D-50,r.name.length*(fs*.64)+22);
 return `<clipPath id="cp${i}"><rect x="0" y="0" width="${RW}" height="${RH}"/></clipPath>
 <g clip-path="url(#cp${i})">
 ${pa(`M0,0 L${RW},0 L${RW},6 L${D},6 Z`,S.ceil,0)}
 ${rc(D,6,RW-D,FL-6,"url(#gWall)",0,0)}
 ${pa(`M0,0 L${D},6 L${D},${FL} L0,${RH-14} Z`,S.wallL,0)}
 ${pa(`M0,${RH-14} L${D},${FL} L${RW},${FL} L${RW},${RH-14} Z`,"url(#gFloor)",0)}
 ${ln(D,FL,RW,FL,"#00000055",1.5)}${[0,1,2,3,4].map(k=>ln(D+k*56-8,FL,k*70-10,RH-14,"#00000022",1.2)).join("")}
 ${rc(0,RH-14,RW,14,S.lip,0,0)}
 </g>
 `;}
function plaque(r){const a=r.acc,fs=vert?15:11,pw=Math.min(RW-D-50,r.name.length*(fs*.64)+22);return `<g>${rc(D+8,12,pw,vert?24:20,"#06090f",5,0,'opacity=".72"')}${tx(D+19,vert?29:26,r.name,fs,a,"start",600)}</g>`;}
function bench(x,y,w,h=44){return rc(x,y+10,w,h,"#2e2018",3)+rc(x+4,y+10,w-8,h-4,"#3d2b1d",2,0)+rc(x-3,y,w+6,12,"url(#gBench)",4);}
function lampGlow(x,y,rx,ry,id="glA",op=1){return `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="url(#${id})" opacity="${op}" class="flick"/>`;}
function windowSky(x,y,w,h,moon=true){let s=rc(x,y,w,h,"#0d1830",3)+(S.stars?`${ci(x+w*.25,y+h*.3,1.2,"#cfe0ff",0)}${ci(x+w*.7,y+h*.2,1,"#cfe0ff",0)}${ci(x+w*.5,y+h*.6,1,"#cfe0ff",0)}`:"");if(moon)s+=ci(x+w*.72,y+h*.3,6,"#fff0c8",0)+ci(x+w*.72+2.5,y+h*.3-1.5,5,"#0d1830",0);
 return s+ln(x+w/2,y,x+w/2,y+h,S.out,S.ow||1.5)+ln(x,y+h/2,x+w,y+h/2,S.out,S.ow||1.5)+rc(x-3,y+h,w+6,5,"#3b2a1c",2);}
function letterOnDesk(){if(!NOTES||NOTES.available!==true||!(NOTES.notes||[]).length)return"";const n=NOTES.notes.length,fromR=NOTES.notes.some(x=>x.by==="ramone");
 return `<g class="letter"><title>${n} letter${n>1?"s":""} waiting for the Claudes</title>${ci(150,92,26,"#f5e6b8",0,'opacity=".14"')+rc(134,82,34,22,"#f4ecd8",2)+ln(134,83,151,95,"#bfae8a",1.2)+ln(151,95,168,83,"#bfae8a",1.2)+ln(134,103,146,93,"#bfae8a",1)+ln(168,103,156,93,"#bfae8a",1)+ci(151,95,3,"#c0392b",1)}${fromR?ci(168,82,6,"#f5a623",1)+tx(168,85,"R",8,"#241a08","middle",700):""}${n>1?tx(151,76,n+" letters",9,"#e8e8e0","middle"):""}</g>`;}
function furniture(id){let s="";
 if(id==="workshop"){
  s+=rc(30,62,92,64,"#2a2f3b",4)+[0,1,2].map(k=>ln(40+k*28,70,40+k*28,118,"#ffffff10",1)).join("")
   +limb("M44,78 L44,104","#c9ced8",4)+ci(44,76,6,"#c9ced8",1)+limb("M74,80 L74,108","#9aa3b5",4)+rc(68,72,12,8,"#e24b4a",2)+pa("M102,76 q10,-6 14,4 l-6,8 q-8,-2 -8,-12z","#cfd6e6",1)+rc(52,104,24,6,"#8a6330",2);
  s+=windowSky(186,60,62,54,false)+`<g class="drift">${ci(206,86,8,"#e8eef9",0)}${ci(216,82,10,"#e8eef9",0)}${ci(227,87,7,"#e8eef9",0)}</g>`;
  s+=bench(38,156,176)+rc(56,128,34,22,"#1b2230",3)+rc(60,131,26,15,"#4ade8055",2,0)+rc(108,128,34,22,"#1b2230",3)+rc(112,131,26,15,"#7fb8ff55",2,0)
   +rc(46,148,6,8,"#8a8a96",2)+lampGlow(118,150,90,44,"glA",.9)+letterOnDesk();}
 if(id==="testing"){
  s+=rc(28,62,38,50,"#e6dcc0",3)+[0,1,2,3].map(k=>rc(34,70+k*10,6,5,k<3?"#4ade80":"#e24b4a",1,0)+ln(44,73+k*10,60,73+k*10,"#4a4030",2)).join("")+rc(40,58,14,8,"#8a8f9c",3);
  s+=ci(112,90,24,"#1b2230")+ci(112,90,19,"#e8e8e0",0)+ln(112,90,126,80,"#e24b4a",2.4)+[0,1,2,3,4,5].map(k=>ln(112+Math.cos(k*1.05+2.6)*15,90+Math.sin(k*1.05+2.6)*15,112+Math.cos(k*1.05+2.6)*18,90+Math.sin(k*1.05+2.6)*18,"#333",1.5)).join("");
  s+=rc(150,66,92,14,"#161c28",4)+[0,1,2,3,4].map(k=>ci(163+k*17,73,4,["#4ade80","#4ade80","#f5a623","#4ade80","#4ade80"][k],0,'class="flick"')).join("");
  s+=bench(30,162,210)+rc(86,118,80,48,"url(#gMetal)",5)+rc(94,126,40,22,"#0d1830",3)+ln(98,134,126,134,"#4ade80",2)+ln(98,140,118,140,"#7fb8ff",2)+ci(148,132,5,"#e24b4a",1)+ci(148,146,5,"#4ade80",1)+rc(250,100,6,26,"#8a8f9c",2,0)+pa("M240,112 q-2,-16 12,-16 q10,0 8,16z","#ffd23a",1)
   +lampGlow(126,138,70,46,"glB",.8);}
 if(id==="office"){
  s+=windowSky(150,60,86,56,true)+ci(190,100,0,"#000",0)+pa("M150,116 h86 v4 h-86z","#162033",0)+[0,1,2,3].map(k=>rc(158+k*20,106,8,10,"#ffd37a55",1,0)).join("");
  s+=rc(124,150,134,10,"url(#gBench)",3)+rc(130,160,122,52,"#2e2018",3)+rc(136,166,48,40,"#3d2b1d",2,0)+rc(190,166,56,40,"#3d2b1d",2,0)+rc(146,166+0,0,0,"#000",0)+rc(150,118,46,32,"#10141e",4)+rc(154,122,38,23,"#1d3a2a",2,0)+ln(158,128,184,128,"#4ade80",2)+ln(158,134,176,134,"#4ade80",1.6)+ln(158,140,182,140,"#4ade80",1.6)+rc(168,150,10,4,"#10141e",1,0);
  s+=`<g>${ln(132,150,134,128,"#4a4f5c",3)}${pa("M124,128 l20,0 l-4,-10 l-12,0z","#4ade80",1)}</g>`;
  
  s+=rc(250,196,4,14,"#2e2018",1,0);}
 if(id==="break"){
  s+=rc(34,62,50,38,"#17202f",3)+rc(39,67,40,28,"#2c3e5f",2,0)+pa("M52,84 q4,-14 14,-8 q-2,10 -8,12z","#c9a76a",0)+ci(59,80,5,"#fff0c8",0,'opacity=".7"');
  s+=rc(190,100,56,6,"url(#gBench)",2)+rc(200,106,3,8,"#3b2a1c",1,0)+rc(233,106,3,8,"#3b2a1c",1,0)+rc(206,84,20,16,"#8a8f9c",4)+pa("M226,90 q10,0 10,8","none",1,'stroke="#8a8f9c" stroke-width="3" fill="none"')
   +[0,1,2].map(k=>`<ellipse cx="${212+k*6}" cy="76" rx="3" ry="5" fill="#e8e8e0" opacity=".55" class="steam" style="animation-delay:${k*.8}s"/>`).join("");
  s+=el(112,204,92,13,"#7a2f3a",0,'opacity=".75"')+el(112,204,78,9,"#a24a58",0,'opacity=".55"');
  s+=rc(40,160,140,40,"#6a3a46",12)+rc(34,148,18,52,"#7a4452",8)+rc(168,148,18,52,"#7a4452",8)+rc(48,138,124,28,"#7a4452",10)+rc(46,176,128,22,"#8a5260",8,0)
   +ln(80,176,80,196,"#5a2f3a",2)+ln(112,176,112,196,"#5a2f3a",2)+ln(144,176,144,196,"#5a2f3a",2);
  s+=rc(250,150,4,60,"#3b2a1c",1,0)+pa("M240,150 h24 l-5,-14 h-14z","#fff0c8",1)+lampGlow(252,140,60,60,"glW",.7);}
 if(id==="ramone"){
  s+=rc(28,58,58,100,"#2e2018",4)+[0,1,2,3].map(k=>rc(32,64+k*24,50,3,"#4a3322",0,0)+[0,1,2,3,4,5].map(j=>rc(34+j*8,70+k*24-((j*7+k)%3)*4,6,20+((j*7+k)%3)*4-2,["#e24b4a","#f5a623","#7fb8ff","#4ade80","#d9a7ff","#e8e8e0"][(j+k)%6],1,0)).join("")).join("");
  s+=windowSky(188,62,56,52,true);
  {const lit=alarm!=="fog"&&alarm!=="all quiet",lc=alarm==="fog"?"#6b6f78":lit?"#ff6b5a":"#7fe3c2";
   s+=rc(214,146,30,5,"#3b2a1c",1.5)+rc(226,128,6,18,"#3b2a1c",1)+`<path d="M215,128 Q229,108 243,128Z" fill="${lc}" stroke="#2a1b10" stroke-width="1.5" ${lit?'class="pulse"':""}/>`+tx(229,170,"House alarm",9.5,"#e8e8e0","middle");}
  s+=rc(100,92,52,30,"#2a2f3b",5)+ci(118,107,8,"#10141e",0)+ci(138,107,8,"#10141e",0)+[0,1].map(k=>`<path d="M${156+k*7},${100-k*2} q6,7 0,14" fill="none" stroke="#f5a623" stroke-width="2" stroke-linecap="round" class="flick" opacity="${.9-k*.3}"/>`).join("");
  s+=el(128,206,70,12,"#6b3a1f",0,'opacity=".6"')+rc(96,150,68,44,"#8a4a2a",14)+rc(90,164,16,36,"#9a5a34",8)+rc(154,164,16,36,"#9a5a34",8)+rc(104,174,52,22,"#a8663c",6,0);
  s+=ln(214,150,214,126,"#3b2a1c",2)+rc(204,126,20,22,"#f5a623",4)+rc(207,130,14,14,"#ffd37a",2,0)+lampGlow(214,138,70,60,"glA",.9);}
 if(id==="night"){
  s+=ci(86,88,32,"#2a2030")+ci(86,88,26,"#f4e9cc",0)+[0,1,2,3,4,5,6,7,8,9,10,11].map(k=>ln(86+Math.cos(k*.5236)*22,88+Math.sin(k*.5236)*22,86+Math.cos(k*.5236)*(k%3?24:20),88+Math.sin(k*.5236)*(k%3?24:20),"#3a3040",k%3?1.2:2)).join("")+ln(86,88,86,70,"#1d1622",2.6)+ln(86,88,100,92,"#1d1622",2.6)+ci(86,88,3,"#e24b4a",0);
  s+=rc(150,62,90,70,"#e8dec0",3)+[0,1,2,3].map(k=>rc(158,70+k*15,34,6,["#f5a623","#7fb8ff","#4ade80","#9aa3b5"][k],2,0)+rc(198,70+k*15,34,6,"#c9bf9f",2,0)).join("")+rc(185,57,14,9,"#8a8f9c",3);
  s+=rc(26,156,100,10,"url(#gBench)",3)+rc(32,166,88,46,"#2e2018",3)+rc(40,172,32,34,"#3d2b1d",2,0)+rc(78,172,36,34,"#3d2b1d",2,0)+ln(44,152,50,126,"#4a4f5c",3)+pa("M38,128 l24,0 l-6,-12 l-12,0z","#ffd37a",1)+lampGlow(50,140,80,56,"glA",.95)+rc(92,144,16,12,"#e8e8d8",2);}
 if(id==="report"){
  s+=rc(134,60,108,76,"#8a6a44",4)+rc(139,65,98,66,"#c9a876",2,0)+[[146,74,"#ffe9a8"],[176,72,"#ffffff"],[206,76,"#ffb3c8"],[152,102,"#bfe3ff"],[186,100,"#ffe9a8"],[214,104,"#d9c4ff"]].map(([x,y,c],k)=>rc(x,y,22,22,c,1)+ln(x+3,y+7,x+19,y+7,"#8a7a5a",1.2)+ln(x+3,y+13,x+15,y+13,"#8a7a5a",1.2)+ci(x+11,y-1,2,"#e24b4a",0)).join("")+pa("M160,84 L176,92 M198,92 L214,100","none",0,'stroke="#e24b4a" stroke-width="1" fill="none"');
  s+=rc(24,156,110,10,"url(#gBench)",3)+rc(30,166,98,46,"#2e2018",3)+rc(46,134,50,24,"#2a2f3b",5)+rc(52,128,38,12,"#161c28",3)+rc(54,142,34,4,"#cfd6e6",2,0)+rc(38,146,6,10,"#fff",2)+rc(104,138,14,18,"#e8e8d8",2)+rc(100,142,16,14,"#ffe9a8",2)+lampGlow(70,140,80,52,"glP",.9);
  s+=rc(238,134,8,76,"#3b2a1c",2)+pa("M226,134 h32 l-4,-10 h-24z","#6a4a2a",1);}
 if(id==="dock"){
  s+=`<g><rect x="${D}" y="6" width="${RW-D}" height="${FL-6}" fill="url(#gSky)"/>${[[40,30],[90,60],[150,24],[210,50],[240,90],[60,100],[180,96]].map(([x,y])=>ci(x,y,1.2,"#cfe0ff",0)).join("")}${ci(212,60,13,"#fff0c8",0)}${ci(218,56,11,"#13204a",0)}${rc(D,FL-40,RW-D,40,"#0b1428",0,0)}</g>`;
  s+=rc(188,52,10,164,"#46505f",2)+rc(100,52,98,9,"#46505f",2)+ln(112,61,112,108,"#cfd6e6",2)+rc(104,108,16,10,"#f5a623",2)+ln(188,52,150,52,"#46505f",0)+pa("M188,60 L140,60 L188,92z","none",1,'stroke="#46505f" stroke-width="3" fill="none"');
  s+=rc(28,180,34,30,"#8a6330",2)+rc(38,162,34,30,"#a87a3a",2)+rc(26,176,38,4,"#6a4a22",1,0)+rc(210,176,6,36,"#3b2a1c",2)+el(213,176,7,3,"#6a6a76",1)+ln(220,148,220,128,"#3b2a1c",2)+rc(212,118,16,14,"#f5a623",3)+lampGlow(220,126,60,60,"glA",.85);}
 return s;}

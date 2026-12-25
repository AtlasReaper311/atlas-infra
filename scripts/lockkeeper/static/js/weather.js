/* Lockkeeper lock house: everything outside that moves, on one canvas between the still house and the crew: ripples, moonlight on the water, rain, snow, fog, wind, lightning, smoke and the Christmas bulbs. Classic script, shares globals with the other files in js/ (loaded in order by index.html).
   It draws what outside() in sky.js says and decides nothing itself. It is clipped to the outdoors, so no weather ever falls in a room or in Ramone's corner.
   Cheap enough to leave open all day: about 11 frames a second when calm, 24 when it rains or snows, none while the tab is hidden, and one still frame with reduced motion. */
"use strict";
const FX={cv:null,g:null,view:null,k:1,raf:0,last:0,t:0,env:null,moon:null,rip:[],drops:[],leaves:[],veil:null,flash:0,nextFlash:0,star:null,nextStar:0,out:null,seed:5};
const FX_HOUSE="M190,890 V552 L198,546 L262,384 L280,368 L296,362 V236 H350 V344 H548 L546,340 L624,268 L702,340 V344 H938 L964,368 Q1050,328 1082,236 V182 L1096,168 L1112,182 V236 Q1142,328 1230,368 V388 H1220 V766 H1264 L1274,790 H1206 V890Z";
const FX_HUT="M1436,714 L1642,582 L1848,714 L1838,720 H1820 V890 H1458 V720Z";
const fxr=()=>(FX.seed=FX.seed*16807%2147483647)/2147483647;
/* view is the part of the world on screen, k the size of one world unit in css pixels */
function fxSetup(env,view,k,w,h){FX.env=env;FX.view=view;FX.k=k;const cv=FX.cv=$("#fx"),d=Math.min(devicePixelRatio||1,1.5);cv.width=Math.round(w*d);cv.height=Math.round(h*d);FX.g=cv.getContext("2d");FX.d=d;
 FX.seed=5;const x0=view.x,W=view.w,pal=House.pal(env);FX.pal=pal;
 FX.rip=Array.from({length:Math.round(W/17)},()=>({x:x0+fxr()*W,y:980+fxr()*96,w:12+fxr()*34,a:.12+fxr()*.3,p:fxr()*6.3,c:pal.lines}));
 // warm windows and the lamp in Ramone's corner, lying on the water
 [[300,"#ffb35c"],[400,"#ffc266"],[560,"#8fd0ff"],[660,"#c38bff"],[870,"#ffc266"],[1090,"#ffc266"],[1530,"#ffb35c"]].forEach(([x,c])=>{for(let i=0;i<9;i++)FX.rip.push({x:x-30+fxr()*24,y:980+i*11,w:26+fxr()*38,a:(.42-i*.04)*pal.glow,p:fxr()*6.3,c,b:3});});
 const o=env.wx,rain=o==="rain"||o==="storm",n=rain?Math.round(130+400*env.heavy):o==="snow"?Math.round(110+120*env.heavy):env.xsnow?56:0;
 FX.drops=Array.from({length:Math.round(n*W/1930)},()=>({x:x0-200+fxr()*(W+400),y:view.y+fxr()*view.h,z:.5+fxr()*.5,p:fxr()*6.3}));FX.wet=rain;
 FX.leaves=env.wind>.45?Array.from({length:Math.round(env.wind*36)},(_,i)=>({x:x0+fxr()*W,y:300+fxr()*620,z:.6+fxr()*.6,p:fxr()*6.3,leaf:i%3>0})):[];
 FX.veil=o==="fog"?Array.from({length:14},(_,i)=>({x:x0+W*(i/13),y:[640,800,900,980][i%4]+fxr()*50,r:300+fxr()*160,v:4+fxr()*6})):[];
 if(!FX.out){const p=new Path2D();p.rect(-600,-500,3100,2000);p.addPath(new Path2D(FX_HOUSE));p.addPath(new Path2D(FX_HUT));FX.out=p;
  const q=new Path2D();q.rect(-600,900,3100,600);for(let i=0;i<5;i++)q.rect(1260+i*62,898,15,74);for(let i=0;i<6;i++)q.rect(1479+i*64,898,13,82);FX.sea=q;}
 fxDraw(0);fxStart();}
function fxStart(){if(FX.raf||reduce||STILL||document.hidden||!FX.g)return;FX.last=performance.now();FX.raf=requestAnimationFrame(fxFrame);}
function fxFrame(ts){FX.raf=0;if(document.hidden)return;const busy=FX.drops.length||FX.leaves.length||FX.flash>0||FX.star,gap=busy?41:90,dt=ts-FX.last;
 if(dt>=gap-4){FX.last=ts;FX.t+=Math.min(.2,dt/1000);fxDraw(Math.min(.2,dt/1000));if(typeof sceneFloat==="function")sceneFloat(FX.t);}
 FX.raf=requestAnimationFrame(fxFrame);}
document.addEventListener("visibilitychange",()=>{if(document.hidden){cancelAnimationFrame(FX.raf);FX.raf=0;}else fxStart();});
function fxDraw(dt){const g=FX.g,v=FX.view,e=FX.env,t=FX.t,s=FX.k*FX.d;if(!g||!v||!e)return;
 g.setTransform(1,0,0,1,0,0);g.clearRect(0,0,FX.cv.width,FX.cv.height);g.setTransform(s,0,0,s,-v.x*s,-v.y*s);g.lineCap="round";
 const wind=e.wind,shine=House.shine(e),dash=(x,y,w)=>{g.beginPath();g.moveTo(x,y);g.lineTo(x+w,y);g.stroke();};
 // moonlight on the water, under wherever the moon is, behind the jetty and the posts
 if(FX.moon){const mx=FX.moon.x,day=e.ph==="day"?.3:1;g.save();g.clip(FX.sea,"evenodd");g.globalCompositeOperation="screen";
  const q=g.createRadialGradient(mx,1000,4,mx,1000,130);q.addColorStop(0,"rgba(255,238,194,"+(.42*shine*day).toFixed(3)+")");q.addColorStop(1,"rgba(255,238,194,0)");g.fillStyle=q;g.fillRect(mx-130,900,260,240);
  g.strokeStyle="#fff0c4";g.lineWidth=2.3;for(let i=0;i<22;i++){const w=20+((i*37)%50)*(.6+i/40);g.globalAlpha=Math.max(0,(.72-i*.021)*Math.max(.24,shine)*day*(.8+.2*Math.sin(t*1.1+i*1.7)));dash(mx-w/2+((i*13)%17)-8+Math.sin(t*.9+i*1.3)*6,910+i*8,w);}g.restore();}
 FX.rip.forEach(r=>{g.globalAlpha=Math.max(0,r.a*(.8+.2*Math.sin(t+r.p)));g.strokeStyle=r.c;g.lineWidth=r.b||1.5;dash(r.x+Math.sin(t*1.2+r.p)*(4.5+wind*5),r.y,r.w);});
 g.globalAlpha=1;
 g.save();g.clip(FX.out,"evenodd");
 // smoke from the kitchen chimney leans with the wind
 g.fillStyle=e.ph==="day"?"#ffffff":"#cfd6ee";for(let i=0;i<5;i++){const u=((t*.09+i/5)%1);g.globalAlpha=.26*(1-u)*Math.min(1,u*8);g.beginPath();g.arc(322+u*(22+wind*170)+Math.sin(t*.8+i)*3,232-u*(110-wind*50),9+u*22,0,6.3);g.fill();}
 g.globalAlpha=1;
 if(FX.veil.length){const c0=e.ph==="day"?"226,233,242":e.ph==="night"?"120,134,176":"206,190,206",h=g.createLinearGradient(0,480,0,960);h.addColorStop(0,`rgba(${c0},0)`);h.addColorStop(1,`rgba(${c0},.5)`);g.fillStyle=h;g.fillRect(v.x,480,v.w,700);FX.veil.forEach(b=>{b.x+=b.v*dt;if(b.x-b.r>v.x+v.w)b.x=v.x-b.r;const c=e.ph==="day"?"236,241,247":e.ph==="night"?"150,164,204":"222,208,220",q=g.createRadialGradient(b.x,b.y,0,b.x,b.y,b.r);q.addColorStop(0,`rgba(${c},.62)`);q.addColorStop(.6,`rgba(${c},.32)`);q.addColorStop(1,`rgba(${c},0)`);g.save();g.translate(0,b.y*.62);g.scale(1,.38);g.fillStyle=q;g.fillRect(b.x-b.r,b.y-b.r,b.r*2,b.r*2);g.restore();});}
 if(FX.drops.length&&FX.wet){const sl=.08+wind*.5,vy=860;g.strokeStyle=e.ph==="day"?"#f2f8ff":"#c9d8ff";g.lineWidth=1.8;[.55,.8,1].forEach((lim,b)=>{g.globalAlpha=.4+b*.2;g.beginPath();FX.drops.forEach(p=>{if(!(p.z<=lim&&p.z>(b?[.55,.8][b-1]:0)))return;p.y+=vy*p.z*dt;p.x-=vy*p.z*sl*dt;const l=26*p.z;if(p.y>905+p.z*150){p.y=v.y-20-(p.p%1)*60;p.x=v.x-100+((p.x-v.x+700.7*p.z)%(v.w+500));}g.moveTo(p.x,p.y);g.lineTo(p.x+sl*l,p.y-l);});g.stroke();});
  // rings where it lands
  g.lineWidth=1.2;g.strokeStyle="#dfe9ff";for(let i=0;i<Math.round(26*e.heavy)+6;i++){const u=(t*1.4+i*.37)%1,x=v.x+((i*233+Math.floor(t*1.4+i*.37)*911)%v.w),y=984+((i*47)%90);g.globalAlpha=.5*(1-u);g.beginPath();g.ellipse(x,y,2+u*11,.8+u*3,0,0,6.3);g.stroke();}}
 else if(FX.drops.length){g.fillStyle="#fff";FX.drops.forEach(p=>{p.y+=(30+38*p.z)*dt;p.x+=(Math.sin(t*.9+p.p)*13-wind*150)*dt;if(p.y>1075){p.y=v.y-10;}if(p.x<v.x-60)p.x+=v.w+120;if(p.x>v.x+v.w+60)p.x-=v.w+120;g.globalAlpha=.5+.45*p.z;g.beginPath();g.arc(p.x,p.y,1.3+p.z*2,0,6.3);g.fill();});}
 FX.leaves.forEach(p=>{p.x-=(190+wind*260)*p.z*dt;const y=p.y+Math.sin(t*2.2*p.z+p.p)*20;if(p.x<v.x-80)p.x=v.x+v.w+80;if(p.leaf){g.globalAlpha=.95;g.fillStyle=["#d98a3c","#b5562f","#8fa85a"][Math.floor(p.p)%3];g.save();g.translate(p.x,y);g.rotate(t*3*p.z+p.p);g.beginPath();g.ellipse(0,0,5,2.5,0,0,6.3);g.fill();g.restore();}else{g.globalAlpha=.5;g.strokeStyle="#eaf1ff";g.lineWidth=2.4;g.beginPath();g.moveTo(p.x,y);g.bezierCurveTo(p.x+50,y-12,p.x+95,y+12,p.x+150,y-3);g.stroke();}});
 // a storm lights the sky softly, one slow glow at a time, never a strobe
 if(e.wx==="storm"&&dt){if(!FX.nextFlash)FX.nextFlash=t+7;if(t>FX.nextFlash){FX.flash=1;FX.fx=v.x+v.w*((t*7.3)%1);FX.nextFlash=t+16+(t*3.7)%14;}if(FX.flash>0){const q=g.createRadialGradient(FX.fx,300,20,FX.fx,300,760);q.addColorStop(0,`rgba(214,224,255,${(.34*FX.flash).toFixed(3)})`);q.addColorStop(1,"rgba(214,224,255,0)");g.globalAlpha=1;g.fillStyle=q;g.fillRect(v.x,v.y,v.w,v.h);FX.flash-=dt*1.3;}}
 // now and then, on a clear night, a shooting star. Decoration, like the ripples
 if(e.wx==="clear"&&e.ph==="night"&&dt){if(!FX.nextStar)FX.nextStar=t+40;if(t>FX.nextStar){FX.star={x:v.x+v.w*(.2+.6*((t*1.7)%1)),y:v.y+40,u:0};FX.nextStar=t+150+(t*5.1)%120;}if(FX.star){const p=FX.star;p.u+=dt/.9;if(p.u>=1)FX.star=null;else{const x=p.x-p.u*260,y=p.y+p.u*95,q=g.createLinearGradient(x,y,x+90,y-33);q.addColorStop(0,"rgba(255,255,255,.95)");q.addColorStop(1,"rgba(255,255,255,0)");g.globalAlpha=Math.sin(p.u*Math.PI);g.strokeStyle=q;g.lineWidth=2.2;g.beginPath();g.moveTo(x,y);g.lineTo(x+90,y-33);g.stroke();}}}
 g.restore();g.globalAlpha=1;
 // the pendulum in the clock room
 {const a=reduce||STILL?.1:Math.sin(t*3.1)*.12,x=1114-Math.sin(a)*106,y=384+Math.cos(a)*106;[["#0c0b14",5.4],["#c9a23a",2]].forEach(([c,w])=>{g.strokeStyle=c;g.lineWidth=w;g.beginPath();g.moveTo(1114,398);g.lineTo(x,y);g.stroke();});g.beginPath();g.arc(x,y,9,0,6.3);g.fillStyle="#ffd44d";g.fill();g.strokeStyle="#0c0b14";g.lineWidth=2;g.stroke();}
 // Christmas bulbs take turns to brighten
 if(e.xmas){g.globalCompositeOperation="lighter";House.bulbs.forEach(([x,y,c],i)=>{const a=reduce||STILL?.4:Math.max(0,Math.sin(t*1.5+i*1.9));if(a<.05)return;g.globalAlpha=a*.55;g.fillStyle=c;g.beginPath();g.arc(x,y,6.5,0,6.3);g.fill();});g.globalCompositeOperation="source-over";}
 g.globalAlpha=1;}

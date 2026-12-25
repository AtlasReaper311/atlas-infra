/* Lockkeeper lock house: what is really outside. The moon phase, daylight and the weather reading. Classic script, shares globals with the other files in js/ (loaded in order by index.html).
   The moon is worked out here from the date. The weather comes only from GET /api/weather. A reading that is missing, unknown or stale means a plain clear sky and no claim about the weather.
   Nothing here knows, asks for or shows a location. */
"use strict";
/* ============ the moon: lit share and side, from the date (Meeus, Astronomical Algorithms, chapter 48, main terms) ============ */
function moonAt(ms){const T=(ms/864e5+2440587.5-2451545)/36525,r=Math.PI/180,
 D=(297.8501921+445267.1114034*T)*r,Ms=(357.5291092+35999.0502909*T)*r,Mm=(134.9633964+477198.8675055*T)*r,
 i=180-D/r-6.289*Math.sin(Mm)+2.1*Math.sin(Ms)-1.274*Math.sin(2*D-Mm)-.658*Math.sin(2*D)-.214*Math.sin(2*Mm)-.11*Math.sin(D),
 age=(((180-i)%360)+360)%360,lit=(1+Math.cos(i*r))/2;
 const name=age<8||age>352?"new":age<82?"a waxing crescent":age<98?"a first quarter":age<166?"nearly full, still growing":age<194?"full":age<262?"past full, shrinking":age<278?"a last quarter":"a waning crescent";
 return{lit,waxing:age<180,age,name};}
/* #moon-0 to #moon-100 (add w for waning) only exist for testing */
function moonNow(){const h=/moon-(\d+)(w?)/.exec(location.hash);if(h){const lit=Math.min(1,+h[1]/100),a=Math.acos(1-2*lit)*180/Math.PI;return{lit,waxing:!h[2],age:h[2]?360-a:a,name:"an example"};}return moonAt(Date.now());}

/* ============ the weather reading ============ */
let WX=null;                                   // the last answer from /api/weather, or null
const WX_WORD={clear:"clear",cloud:"cloudy",rain:"rain",snow:"snow",fog:"fog",storm:"a storm"};
function wxKind(code){if(typeof code!=="number")return null;if(code<=1)return"clear";if(code<=3)return"cloud";if(code===45||code===48)return"fog";if((code>=71&&code<=77)||code===85||code===86)return"snow";if(code>=95&&code<=99)return"storm";if((code>=51&&code<=67)||(code>=80&&code<=82))return"rain";return null;}
const wxNum=v=>typeof v==="number"&&isFinite(v)?v:null;
/* what the scene draws: kind, how heavy (0 to 1), and wind (0 calm to 1 gale). known is false when nothing may be claimed.
   #wx-rain, #wx-wind and so on only exist for testing and are labelled as an example on screen */
function outside(){const h=/wx-(clear|cloud|rain|snow|fog|storm|wind)/.exec(location.hash);
 if(h)return{known:true,example:true,kind:h[1]==="wind"?"cloud":h[1],heavy:h[1]==="storm"?1:.6,wind:h[1]==="wind"?.9:h[1]==="storm"?.7:.2,temp:null,age:null};
 const w=WX,kind=w&&w.stale===false&&w.condition!=="unknown"?wxKind(w.code):null;
 if(!kind)return{known:false,kind:"clear",heavy:0,wind:0,temp:null,age:null};
 const mm=wxNum(w.rain_mm_last_hour),drizzle=w.code<=57,kmh=Math.max(wxNum(w.wind_kmh)||0,(wxNum(w.wind_gust_kmh)||0)*.65);
 return{known:true,kind,heavy:kind==="storm"?1:mm?Math.max(.3,Math.min(1,.3+mm/6)):drizzle?.3:.55,wind:Math.max(0,Math.min(1,(kmh-12)/48)),temp:wxNum(w.temperature_c),age:wxNum(w.age_min)};}
async function readWeather(){try{const r=await fetch("api/weather");const j=r.ok?await r.json():null;WX=j&&typeof j==="object"?j:null;}catch(e){WX=null;}}

/* ============ daylight: real sunrise and sunset when the reading has them, fixed hours when it does not ============ */
function londonMinutes(){try{const p=new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/London",hour:"numeric",minute:"numeric",hourCycle:"h23"}).formatToParts(new Date());return +p.find(x=>x.type==="hour").value*60+ +p.find(x=>x.type==="minute").value;}catch(e){const d=new Date();return d.getUTCHours()*60+d.getUTCMinutes();}}
const hmMin=s=>{const m=/^([01]\d|2[0-3]):([0-5]\d)$/.exec(s||"");return m?+m[1]*60+ +m[2]:null;};
function phaseNow(){const m=/phase-(dawn|day|dusk|night)/.exec(location.hash);if(m)return m[1];
 const t=londonMinutes(),up=WX?hmMin(WX.sunrise):null,down=WX?hmMin(WX.sunset):null;
 if(up!==null&&down!==null&&up<down)return t>=up-40&&t<up+40?"dawn":t>=up+40&&t<down-40?"day":t>=down-40&&t<down+40?"dusk":"night";
 return t>=480&&t<960?"day":t>=360&&t<480?"dawn":t>=960&&t<1080?"dusk":"night";}

/* one quiet line. It says what the moon is doing, and the weather only when there is a real reading */
function skyWords(){const o=outside(),m="The moon is "+moonNow().name+".";
 if(!o.known)return m;
 if(o.example)return m+" Example weather, not a reading.";
 const age=o.age===null?"":o.age<2?", read just now":", read "+Math.round(o.age)+" min ago";
 return m+" Outside: "+WX_WORD[o.kind]+(o.wind>.55?" and windy":"")+(o.temp===null?"":", "+Math.round(o.temp)+"\u00b0C")+age+".";}
/* everything the drawing needs, in one place. There is always at least a sliver of moon, because Atlas loves it: a drawing choice only, the words still say new */
function skyEnv(){const o=outside(),m=moonNow();return{ph:phaseNow(),wx:o.kind,heavy:o.heavy,wind:o.wind,lit:Math.max(.04,Math.round(m.lit*50)/50),waxing:m.waxing,xmas:xmasOn(),/* Christmas only: settled snow on the roofs unless it is really raining, and a few slow flakes only when the real weather is known and dry */xcap:xmasOn()&&o.kind!=="rain"&&o.kind!=="storm",xsnow:xmasOn()&&o.known===true&&(o.kind==="clear"||o.kind==="cloud")};}

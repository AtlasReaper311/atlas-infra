/* Lockkeeper lock house, PUBLIC demo build: the pieces the public page replaces.
   Loaded after the shared scripts and before boot.js. Everything here is made-up example data.
   Nothing in the public build talks to a network, reads a clock of the owner's, or knows who is home. */
"use strict";
window.PUBLIC_DEMO=true;

/* The owner's private pages (home, secrets, focus, morning replay, memories) are not shipped. These stand in for them. */
const HOME=null;
function homeWords(){return"";}
function paintHome(){}
function paintSecrets(){}
function focusInit(){}
function morningWatch(){}
async function getDays(){return false;}
function memoriesFrom(){return[];}
function memoryRows(){return[];}
async function readHome(){}
async function readWeather(){WX=null;}

/* A made-up estate: five lamps, all plausible, none real. Same shape as the real /api/estate answer. */
const PUBLIC_ESTATE=(()=>{const it=(id,label,state,detail,ms)=>({id,label,state,detail,latency_ms:ms,age_seconds:240,source:"example data"});
 const grp=(id,label,items)=>({id,label,state:items.some(i=>i.state==="bad")?"bad":items.some(i=>i.state==="warn")?"warn":"ok",seen:items.length,total:items.length,items});
 return{schema:1,role:"example",overall:"ok",groups:[
  grp("sites","Live sites",[it("a","Main site","ok","answering",120),it("b","Status page","ok","answering",85)]),
  grp("services","Services",[it("c","Public API","ok","answering",64),it("d","Notification service","ok","answering",71),it("e","Search index","ok","answering",140)]),
  grp("pc","Main computer",[it("f","Build machine","ok","awake",null)]),
  grp("forge","Backup computer",[it("g","Standby machine","ok","awake",null)]),
  grp("backups","Backups",[it("h","Nightly copy","ok","finished this morning",null)])],not_connected:["Example mode: nothing here is live."]};})();
async function readEstate(){EST=PUBLIC_ESTATE;return EST;}
EST=PUBLIC_ESTATE;

/* The example house always reports itself healthy, so the lantern is lit. */
(function(){const dm=demoModel;demoModel=function(kind){const m=dm(kind);m.crew={available:true,written_at:new Date().toISOString(),sessions:[{state:"busy",repo:"atlas-infra"},{state:"idle",repo:"atlas-corpus"}],jobs:{known:true,total:24,running:["the noon digest"],failed:kind==="storm"?["a nightly job"]:[]},reporter:{state:"not_scheduled"},ramone:{running:true,state:"idle"}};
 m.house={state:kind==="storm"?"warn":"ok",label:kind==="storm"?"One repair is waiting":"The house can see everything",repairs:[]};return m;};})();

/* The visitor's intro. */
(function(){const a=document.getElementById("about");if(!a)return;const open=()=>{a.hidden=false;a.querySelector("button").focus();},close=()=>{a.hidden=true;try{sessionStorage.setItem("lh-about","1");}catch(e){}};
 document.getElementById("aboutbtn").addEventListener("click",open);a.querySelector("button").addEventListener("click",close);
 document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!a.hidden)close();});
 let seen=false;try{seen=sessionStorage.getItem("lh-about")==="1";}catch(e){}if(seen)a.hidden=true;})();

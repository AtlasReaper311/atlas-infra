/* Lockkeeper lock house: the list in Atlas's office. Classic script, shares globals with the other files in js/.
   View only. Each change gets a colour, a word and a symbol (never colour or bold alone), two short lines and one button
   that opens the change on GitHub. The suggestion is worked out only from facts the server read from GitHub:
   checks, review comments, the list of changed files, size and where it comes from. It never reads the title or description for meaning. */
"use strict";
const WCHECKS={green:"Checks passed",red:"A check failed",approval:"Checks wait for your approval",pending:"Checks still running"};
const WLIVE={no:"Only docs or tests",page:"Only the house page",maybe:"Could start or deploy something",unknown:"Not sure if it goes live"};
function checksWord(c){return c.checks==="unknown"?(c.nochecks?"No checks at all":"Checks not seen"):(WCHECKS[c.checks]||"Checks not seen");}
function waitingFacts(c){const r=c.review;return{live:r&&WLIVE[r.live]?r.live:"unknown",threads:r&&typeof r.threads_open==="number"?r.threads_open:null,changes:r?r.changes_requested:null,seen:!!r};}
/* One suggestion per change: {tone, sign, text}. tone is go, care, wait or stop. */
function suggest(c){const f=waitingFacts(c),x=c.facts,big=sizeWord(x)==="large";
 if(c.checks==="red")return{tone:"stop",sign:"\u2717",text:"Not yet. A check failed."};
 if(c.checks==="approval")return{tone:"wait",sign:"\u23F3",text:"Not yet. Press Approve and run on GitHub."};
 if(f.changes===true)return{tone:"stop",sign:"\u2717",text:"Not yet. A reviewer asked for changes."};
 if(f.threads>0)return{tone:"stop",sign:"\u2717",text:`Not yet. ${f.threads} review comment${f.threads===1?" is":"s are"} still open.`};
 if(c.checks!=="green")return{tone:"care",sign:"!",text:c.nochecks?"Take care. Nothing was tested.":"Not sure. I could not see its checks."};
 if(f.threads===null||f.changes===null)return{tone:"care",sign:"?",text:"Not sure. I could not read its review comments."};
 if(x&&x.from_fork===true)return{tone:"care",sign:"!",text:"Take care. It comes from a fork."};
 if(f.live==="maybe")return{tone:"care",sign:"!",text:"Look closely. It touches things that run."};
 if(f.live==="unknown")return{tone:"care",sign:"?",text:"Not sure. I cannot tell if it goes live."};
 if(big)return{tone:"care",sign:"!",text:"Big change. Read it first."};
 return{tone:"go",sign:"\u2713",text:"Looks ready for your yes."};}
function waitingRow(c){const s=suggest(c),f=waitingFacts(c),card=document.createElement("div");card.className="wcard w-"+s.tone;
 const pill=document.createElement("div");pill.className="wpill";pill.textContent=s.sign+" "+s.text;
 const t=document.createElement("div");t.className="wt";t.textContent=c.t;
 const facts=document.createElement("div");facts.className="wf";facts.textContent=checksWord(c)+". "+WLIVE[f.live]+".";
 const src=document.createElement("div");src.className="ws";src.textContent=c.repo+" #"+c.n;
 card.append(pill,t,facts,src);
 if(c.url){const a=document.createElement("a");a.className="wbtn";a.href=c.url;a.target="_blank";a.rel="noopener noreferrer";a.textContent="Open on GitHub";card.append(a);}
 return card;}
/* what waits for Atlas: finished changes of a person, ready ones first, then any with a failed check */
function waitingList(){const w=crates.filter(c=>(c.stage==="yours"||(c.stage==="failed"&&!c.routine)));const rank=c=>({go:0,care:1,wait:2,stop:3})[suggest(c).tone];return w.sort((a,b)=>rank(a)-rank(b));}

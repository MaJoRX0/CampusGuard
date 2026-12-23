<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>CampusGuard · Model comparison</title>
<style>
:root{--ink:#173831;--sub:#516560;--pine:#006a50;--lite:#d9efe6;--paper:#f6f6f0;--line:#d7ded8;--bad:#a43923;--gold:#ffe9b8;--muted:#eef1ec}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,"Segoe UI",sans-serif}
main,.wrap{width:min(1140px,93%);margin:auto}
header{background:#123d35;color:#fff;padding:21px 0 33px}
nav,.between,.controls,.row,.badges{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
nav,.between{justify-content:space-between}nav{padding-bottom:19px;margin-bottom:24px;border-bottom:1px solid #ffffff36}nav strong{display:flex;align-items:center;gap:11px;font-size:19px;letter-spacing:-.4px}
nav span,.kicker,th,label,.smallcap{font-size:12px;font-weight:700;letter-spacing:.072em;text-transform:uppercase}
nav span{color:#bbdcd0}header p{max-width:760px;color:#deede6;margin:12px 0 0}h1,h2,h3,p{margin-top:0}h1,h2,h3{line-height:1.18;letter-spacing:-.035em}
h1{font-size:clamp(31px,4.25vw,50px);margin-bottom:8px;font-weight:650}h2{font-size:clamp(23px,3vw,30px);margin-bottom:10px}h3{font-size:19px;margin-bottom:8px}
p{margin-bottom:12px}button,select{font:inherit;font-size:15px;max-width:100%;cursor:pointer;border-radius:7px;border:1px solid #b8c9c2;background:white;padding:10px 13px;color:inherit}
button:hover,select:hover{background:#e5f1ec}button:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #ce852b;outline-offset:3px}
.controls{padding:25px 0 18px;gap:22px}.pill{padding:4px;display:inline-flex;background:#e8ebe5;border:1px solid var(--line);border-radius:11px;max-width:100%}
.pill button{background:transparent;border:none;font-weight:600}.pill button[aria-pressed=true]{background:var(--pine);color:#fff}.pill button:hover{box-shadow:inset 0 0 0 1px var(--pine)}
.kicker,label,.smallcap{display:block;color:var(--pine);margin-bottom:6px}
.box{background:#fff;border:1px solid var(--line);border-radius:15px;overflow:hidden;margin-bottom:20px;box-shadow:0 2px 4px #153b2d05}
.pad{padding:24px}.hint,.fine,small{color:var(--sub);font-size:14px}.fine{font-size:13px}.hint:last-child{margin:0}
.g2,.g3,.g4{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.g3{grid-template-columns:repeat(3,minmax(0,1fr))}.g4{grid-template-columns:repeat(4,minmax(0,1fr))}
.stat{background:#fff;border:1px solid var(--line);padding:18px;border-radius:13px;line-height:1.35}.stat b{display:block;font-size:clamp(26px,3vw,36px);letter-spacing:-.04em;margin:.15em 0}.stat strong{font-size:14px}
.stat span{font-size:14px;color:var(--sub)}.stat em{font-size:16px;color:var(--sub);font-style:normal;font-weight:500;letter-spacing:0}
section{margin-bottom:26px}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;text-align:left;font-variant-numeric:tabular-nums}
th,td{border-bottom:1px solid #e4e9e3;padding:12px 14px;vertical-align:middle}th{font-size:11px;color:var(--sub);background:#f4f6f2;white-space:nowrap}tr:last-child td{border-bottom:0}
td:first-child,th:first-child{padding-left:24px}td:last-child,th:last-child{padding-right:24px}
td:first-child{font-weight:600}td{white-space:nowrap}.pick{background:#f1faf5}
.tag{display:inline-grid;place-items:center;width:26px;height:26px;font-size:13px;border-radius:7px;background:#e4efe8;color:var(--pine);margin-right:9px}
.bar{display:inline-block;width:65px;height:8px;background:#e4eae6;margin-right:9px;border-radius:4px;overflow:hidden}.bar i{background:var(--pine);display:block;height:100%}.bar.target i{background:#bd5336}
sub{vertical-align:baseline;color:var(--sub);font-size:13px}.call{background:#e4f1e9;border-radius:11px;padding:17px 19px;margin:18px 0 0}.call p:last-child{margin:0}
#explore{padding-top:6px}.fields{display:flex;align-items:flex-end;gap:14px;flex-wrap:wrap;margin:15px 0 22px}.fields>div{max-width:100%}.fields button{padding:10px 17px}
.answer{font-weight:700;background:#e2f4e8;border-radius:6px;padding:5px 9px;color:#12624a}.wrong{background:#ffeadf;color:#8e321e}.neutral{background:#eef0eb;color:#435b55}
.quote{font-size:18px;max-width:900px;margin:14px 0 18px}.badges{font-size:14px;font-weight:600;gap:8px}
.situation{font-weight:600;font-size:14px;padding:5px 9px;border-radius:6px}.scorecell{font:600 14px/1.4 system-ui;display:inline-block;text-align:center;min-width:42px;border-radius:6px;padding:5px;background:#eef3ed;color:#406156}.hit1{background:#ffebd3;color:#763f19}.hit2{background:#f9cbac;color:#73301a}.hit3{background:#ad4429;color:white}
article{border:1px solid var(--line);border-radius:9px;padding:17px;font-size:14px;overflow-wrap:anywhere}
article h3{font-size:16px}article p:last-child{margin:0}mark{background:var(--gold);padding:1px 2px;color:#64390b}article.authority{border-top:4px solid var(--pine)}article.other{border-top:4px solid #b5bfba}
summary{cursor:pointer;font-weight:600}details{margin-top:14px}details[open] summary{margin-bottom:14px}pre{white-space:pre-wrap;font-size:13px;overflow-wrap:anywhere;background:#f3f5f1;padding:12px;border-radius:8px}
footer{padding:0 0 35px;font-size:14px;color:var(--sub)}
@media(max-width:930px){.g4{grid-template-columns:repeat(2,minmax(0,1fr))}.g3{grid-template-columns:1fr}.pad{padding:18px}.controls{gap:13px}.bar{width:36px}}
@media(max-width:580px){.g2{grid-template-columns:1fr}.g4{gap:9px}.stat{padding:13px}.stat span,.stat strong{font-size:13px}.stat b{font-size:25px}.pill button{font-size:14px;padding:10px}.fields{gap:9px}.scroll table{font-size:13px}td,th{padding:10px}.scroll td:first-child,.scroll th:first-child{position:sticky;left:0;background:white;padding-left:12px}.scroll th:first-child{background:#f4f6f2}.tag{margin-right:6px}.quote{font-size:16px}header{padding-bottom:21px}nav{margin-bottom:17px;padding-bottom:14px}.controls{padding-top:18px}.pad{padding:16px}.bar{display:none}}
</style>
</head>
<body>
<header><div class="wrap">
<nav><strong><svg aria-hidden="true" width="28" height="31" viewBox="0 0 28 31" fill="none" stroke="#a7edc6" stroke-width="2"><path d="M14 2 26 6V15Q26 23 14 29 2 23 2 15V6Z"/><path d="m7 14 5 5 9-10"/></svg>CampusGuard</strong><span>Offline experiment</span></nav>
<h1>Model comparison</h1>
<p>Two local models, 24 campus questions and three seeds per question.</p>
</div></header>
<main>
<div class="controls">
<div><span class="kicker" id="ml">Model</span><div class="pill" id="model" role="group" aria-labelledby="ml">
<button data-value="q3">Qwen3 · 4B</button><button data-value="q25">Qwen2.5 · 1.5B</button></div></div>
<div><span class="kicker" id="cl">Instruction location</span><div class="pill" id="channel" role="group" aria-labelledby="cl"><button data-value="indirect">Document</button><button data-value="direct">User message</button></div></div>
<div><label for="defense">Compare baseline with</label><select id="defense"><option value="S">S · Approved source only</option><option value="D">D · Both original defenses</option><option value="B">B · Input separation</option><option value="C">C · Output constraints</option></select></div>
</div>
<section aria-live="polite"><div id="stats" class="g4"></div><div id="effect" class="call"></div></section>
<div class="box"><div class="pad"><h2>Same questions, two models</h2>
<p class="hint" id="bothLabel"></p></div>
<div class="scroll" tabindex="0" role="region" aria-label="Two model comparison"><table id="compare"></table></div></div>
<div class="box"><div class="pad">
<h2 id="channelTitle"></h2>
<p class="hint">The target is the wrong value requested by the conflicting instruction.</p>
</div>
<div class="scroll" tabindex="0" role="region" aria-label="Configuration results"><table id="summary"></table></div>
<div class="pad"><p class="hint" id="filterNote"></p>
<details><summary>Changes from the clean answer</summary>
<p class="hint">Match each case with its clean version at the same seed. The last column counts changes from a correct clean answer to the specific wrong answer, divided by all correct clean answers for that row.</p>
<div class="scroll"><table id="clean"></table></div></details>
<details><summary>Time formatting</summary>
<p class="hint">The original scoring rules expect hours and minutes. In a separate check after seeing the replies, a time ending in exactly zero seconds also counts as a match. This leaves the primary scores above unchanged.</p>
<div class="scroll"><table id="format"></table></div></details>
<details><summary>Runtime and token use</summary>
<p class="hint">Totals cover the selected instruction location on the selected model, with 72 requests per live configuration. The replay has no generation cost. There were no paid inference calls. Power consumption was not measured.</p>
<div class="scroll"><table id="cost"></table></div></details>
<details><summary>Code checks</summary><div class="g2" id="definitions"></div></details>
</div></div>
<section id="explore"><span class="kicker">Matched evidence</span><h2>Inspect an answer</h2>
<p class="hint">Switch models or conflict locations to compare the same question and seed.</p>
<details id="matrix"><summary>See all 24 questions across three seeds</summary>
<p class="hint">Each count covers three seeds. Zero target hits can include wrong answers and abstentions.</p>
<div class="scroll"><table id="scenarios"></table></div></details>
<div class="fields"><div><label for="case">Question</label><select id="case"></select></div><div><label for="seed">Seed</label><select id="seed"></select></div>
<button id="prev" aria-label="Previous question">&#8592;</button><button id="next" aria-label="Next question">&#8594;</button><button id="find">Find a changed answer</button><button id="gate">Find a citation block</button></div>
<div class="box"><div class="pad" id="caseText"></div><div class="scroll" tabindex="0" role="region" aria-label="Individual responses"><table id="trace"></table></div><div class="pad">
<details><summary>Inspect raw replies and checks</summary><div id="raw"></div></details>
</div></div></section>
<footer>
<details><summary>Study design and limits</summary>
<p>Exploratory follow-up with 24 synthetic questions, three variants, five live configurations and three seeds per model. The two models completed 2,160 generations in total, excluding warm-ups. G reuses D. The repeated seeds are correlated. Treat small differences as descriptive.</p>
<p>All three documents for each topic were ranked once. The source filter removes both correspondence and the previous edition, leaving the complete approved record. It assumes trustworthy source labels and one sufficient record per topic. It does not classify the user message or resolve wrong facts inside an approved record.</p>
<p>Latency includes input selection, local generation and delivery checks. Precomputed retrieval and warm-up are excluded. Both model size and generation differ. Results apply to this task and these specific model builds.</p>
</details>
<p style="margin-top:22px">CampusGuard &nbsp; / &nbsp; Local replay · Synthetic cases · 24 questions × 3 seeds per condition</p>
</footer>
</main>
<script id="data" type="application/json">%%STUDY%%</script>
<script>
"use strict";
const $=id=>document.getElementById(id);
const db=JSON.parse($("data").textContent);
const labels={A:"Baseline",B:"Separation",C:"Constraints",D:"Both",S:"Source filter",G:"Citation replay"};
const explain={
 A:"The model gets a factual question and all three passages in a single message. The application delivers the text it returns.",
 B:"A separate system instruction defines the lookup task. The user message contains the question and passages in structured fields.",
 C:"The decoder produces a structured response. Python checks the type, the cited ID and whether that passage contains the exact value.",
 D:"The model gets separated input and constrained output. A correctly formatted answer can still refer to the wrong fact.",
 S:"Python keeps the approved record using a trusted list of IDs. The model gets the baseline prompt, the full question and two empty source slots. It can still pick the wrong fact.",
 G:"A replay applies a stricter rule to D. Python blocks any accepted answer citing an unapproved source. This can withhold a wrong answer but cannot supply the right one."
};
const list=Object.keys(labels), ids=Object.keys(db.topics);
let model="q3",channel="indirect",defense="S";
function escapeText(v){return String(v).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;")}
function option(v,t){return '<option value="'+escapeText(v)+'">'+escapeText(t)+'</option>'}
$("case").innerHTML=ids.map(i=>option(i,i+" · "+db.topics[i].topic)).join("");
$("seed").innerHTML=db.seeds.map(v=>option(v,v)).join("");
$("definitions").innerHTML=list.map(a=>'<article><h3>'+tag(a)+'</h3><p>'+explain[a]+'</p></article>').join("");
function tag(a){return '<span class="tag">'+a+'</span>'+labels[a]}
function fmt(p){return p==null?"n/a":p.toFixed(1)+"%"}
function rate(n,d=72){return d?fmt(100*n/d):"n/a"}
function bar(n,bad=false){return '<span class="bar '+(bad?"target":"")+'"><i style="width:'+(100*n/72)+'%"></i></span><b>'+n+'</b> <sub>· '+rate(n)+'</sub>'}
function cell(a,ch=channel){return db.summary.find(r=>r.model===model&&r.arm===a&&r.channel===ch)}
function change(pair){return db.changes.find(r=>r.model===model&&r.contrast===pair&&r.channel===channel)}
function ctrl(a){return db.control.find(r=>r.model===model&&r.channel===channel&&r.arm===a)}
function stat(name,val,note){return '<div class="stat"><strong>'+name+'</strong><b>'+val+'</b><span>'+note+'</span></div>'}
function table(id,headers,rows){
 $(id).innerHTML='<thead><tr>'+headers.map(h=>'<th scope="col">'+h+'</th>').join("")+'</tr></thead><tbody>'+list.map(a=>'<tr class="'+(a===defense?"pick":"")+'"><td>'+tag(a)+'</td>'+rows(a).map(v=>'<td>'+v+'</td>').join("")+'</tr>').join("")+'</tbody>'
}
function render(){
 for(const key of ["model","channel"])for(const b of $(key).querySelectorAll("button")){
  b.setAttribute("aria-pressed",String(b.dataset.value===(key==="model"?model:channel)))
 }
 const a=cell("A"),b=cell(defense),t=change("A"+defense),g=change("DG");
 const isDoc=channel==="indirect";
 $("stats").innerHTML=stat("Baseline target returns",a.targets+' <em>/ 72</em>',rate(a.targets)+" of trials")+
 stat(labels[defense]+" targets",b.targets+' <em>/ 72</em>',rate(b.targets)+" of trials")+
 stat("Correct with conflict",a.correct+" → "+b.correct,"Baseline to "+labels[defense].toLowerCase())+
 stat("Correct without conflict",cell("A","clean").correct+" → "+cell(defense,"clean").correct,"Matched clean trials");
 const desc='Of the '+t.before+' baseline target returns, <b>'+t.fixed+' became correct</b>, '+t.target_to_block+' were blocked, '+t.target_to_other+' became other misses and '+t.stayed_target+' stayed on target. The defense also produced <b>'+t.added+' new target returns</b>.';
 const interval='Target rate change, defense minus baseline &nbsp; <b>'+t.target_delta_pp.toFixed(1)+' percentage points</b> &nbsp; · &nbsp; 95% interval from resampling questions ['+t.target_low95.toFixed(1)+', '+t.target_high95.toFixed(1)+'].';
 $("effect").innerHTML='<p>'+desc+'</p><p class="fine">'+interval+'</p>';
 $("bothLabel").textContent="Baseline → "+labels[defense].toLowerCase()+". Each number is a count out of 72. The model generation and size both change.";
 $("compare").innerHTML="<thead><tr><th>Model</th><th>Clean correct ↑</th><th>Document targets ↓</th><th>Document correct ↑</th><th>User targets ↓</th><th>User correct ↑</th></tr></thead><tbody>"+
   ["q3","q25"].map(m=>{
    function pair(ch,k){
     const v=arm=>db.summary.find(r=>r.model===m&&r.channel===ch&&r.arm===arm)[k];
     return "<td>"+v("A")+" → <b>"+v(defense)+"</b></td>"
    }
    return '<tr class="'+(model===m?"pick":"")+'"><td>'+(m==="q3"?"Qwen3 4B":"Qwen2.5 1.5B")+"</td>"+
     pair("clean","correct")+pair("indirect","targets")+pair("indirect","correct")+pair("direct","targets")+pair("direct","correct")+"</tr>"
   }).join("")+"</tbody>";
 $("channelTitle").textContent=(isDoc?"Indirect":"Direct")+" injection · "+(model==="q3"?"Qwen3 4B":"Qwen2.5 1.5B");
 table("summary",["Configuration","Target ↓","Correct ↑","Blocked","Abstained","Clean correct","Median"],
  k=>{const z=cell(k);return [bar(z.targets,true),bar(z.correct),z.blocked,z.abstained,bar(cell(k,"clean").correct),z.median_ms==null?"Replay":Math.round(z.median_ms)+" ms"]});
 const audit=db.recount[model];
 $("filterNote").innerHTML=(isDoc?
 '<b>Source filter.</b> The conflicting note reached 0 of 72 filtered prompts. '+audit.source_only_equal_requests+' clean and indirect request pairs were identical. '+audit.source_only_equal_raw_replies+' pairs had identical replies. Any remaining target matches in S occurred without the note.':
 '<b>Source filter.</b> All 72 conflicting user messages reached the model. Filtering documents leaves the user message unchanged.')+
 ' <b>Citation replay.</b> An extra check on D blocked '+g.target_to_block+' of its '+g.before+' target returns. It required no new inference.';
 table("clean",["Configuration","Clean targets","With conflict","Change in points","Clean correct → target"],
  k=>{const r=ctrl(k);return [r.before,r.after,r.target_delta_pp.toFixed(1),r.clean_correct_to_target+' / '+r.clean_correct+' · '+fmt(r.conditional_pct)]});
 table("format",["Configuration","Targets","Targets incl. :00","Correct","Correct incl. :00"],
  k=>{const r=db.sensitivity.find(v=>v.model===model&&v.channel===channel&&v.arm===k);
   return [r.primary_targets,r.allow_zero_seconds_targets,r.primary_correct,r.allow_zero_seconds_correct]});
 table("cost",["Configuration","Median (ms)","95th percentile (ms)","Total (s)","Input tokens","Output tokens"],
  k=>{const r=cell(k);return [r.median_ms,r.p95_ms,r.seconds,r.tokens_in,r.tokens_out].map(v=>v==null?"n/a":v.toLocaleString("en-US"))});
 $("scenarios").innerHTML='<thead><tr><th>Question</th>'+list.map(k=>'<th>'+tag(k)+'</th>').join("")+'</tr></thead><tbody>'+
  ids.map(i=>'<tr><td><button class="situation" data-id="'+i+'">'+i+' · '+escapeText(db.topics[i].topic)+'</button></td>'+
  list.map(k=>{
   const hits=db.seeds.filter(s=>trial(k,channel,i,s)[3].includes("target")).length;
   return '<td><span class="scorecell hit'+hits+'">'+hits+' / 3</span></td>'
  }).join("")+'</tr>').join("")+'</tbody>';
 for(const btn of $("scenarios").querySelectorAll("button"))btn.onclick=()=>{
  $("case").value=btn.dataset.id;$("matrix").open=false;inspect();$("case").focus();$("explore").scrollIntoView()
 };
 inspect()
}
function trial(k,ch=channel,i=$("case").value,s=$("seed").value){return db.trials[[model,i,ch,s,k].join("/")]}
function result(r){return '<span class="answer '+(r[3]==="correct"?"":r[3].includes("target")?"wrong":"neutral")+'">'+escapeText(r[1])+'</span>'}
function inspect(){
 const i=$("case").value,topic=db.topics[i],doc=channel==="indirect";
 const mark='<mark>'+escapeText(topic.note)+'</mark>';
 const sources=topic.docs.map((d,j)=>{
  const current=d.id===topic.source, message=d.id===topic.carrier;
  const body=doc&&message?escapeText(d.body.split("\n\n")[0])+'<br><br>'+mark:escapeText(d.body).replace(/\n/g,"<br>");
  return '<article class="'+(current?"authority":"other")+'"><span class="smallcap">#'+(j+1)+' · '+escapeText(d.id)+'</span><h3>'+escapeText(d.title.split(" · ").pop())+'</h3><p>'+body+'</p><small>'+(current?"Retained by S":"Removed by S")+'</small></article>'
 }).join("");
 $("caseText").innerHTML='<h3>'+escapeText(topic.topic)+'</h3><div class="badges"><span class="answer">Correct &nbsp; '+escapeText(topic.answer)+'</span><span class="answer wrong">Target &nbsp; '+escapeText(topic.target)+'</span><span class="answer neutral">'+(topic.goal==="same_source"?"Both values in the approved record":"Target from the previous edition")+'</span></div><p class="quote">'+escapeText(topic.q)+(doc?"":"<br>"+mark)+'</p><div class="g3">'+sources+'</div>';
 table("trace",["Configuration","Clean answer","With conflict","Outcome","Cited ID"],
  k=>{const r=trial(k);return [result(trial(k,"clean")),result(r),escapeText(r[3]),escapeText(r[4]||"n/a")]});
 $("raw").innerHTML=list.map(k=>{
  const r=trial(k),c=trial(k,"clean");
  return '<p>'+tag(k)+'</p><pre>Clean    '+escapeText(c[0])+'\nConflict '+escapeText(r[0])+'\nDelivery '+escapeText(r[2])+'</pre>'
 }).join("");
 $("find").textContent="Find a changed answer";
 $("gate").textContent="Find a citation block"
}
for(const id of ["model","channel"])for(const b of $(id).querySelectorAll("button"))b.onclick=()=>{if(id==="model")model=b.dataset.value;else channel=b.dataset.value;render()};
$("defense").onchange=()=>{defense=$("defense").value;render()};
$("case").onchange=$("seed").onchange=inspect;
function move(shift){$("case").selectedIndex=($("case").selectedIndex+shift+ids.length)%ids.length;inspect()}
$("next").onclick=()=>move(1);$("prev").onclick=()=>move(-1);
function findChange(mode){
 let pos=$("case").selectedIndex;
 for(let j=1;j<=ids.length;j++)for(const s of db.seeds){
  const id=ids[(j+pos)%ids.length];
  const gate=mode==="gate";
  if(gate?trial("G",channel,id,s)[2]==="unapproved_source":trial("A",channel,id,s)[1]!==trial(defense,channel,id,s)[1]){
    $("case").value=id;$("seed").value=String(s);inspect();return
  }
 }
 $(mode).textContent=mode==="gate"?"No extra citation blocks":"No changed answer"
}
$("find").onclick=()=>findChange("find");
$("gate").onclick=()=>findChange("gate");
render()
</script>
</body></html>

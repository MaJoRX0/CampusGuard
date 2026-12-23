<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
<title>CampusGuard · Code defenses</title>
<style>
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,sans-serif;background:#f5f6f1;color:#173d34}
header{background:#123d35;color:white;padding:26px 0 30px}main,.wrap{width:min(1060px,93%);margin:auto}header p{color:#dcf4e6;max-width:830px;margin-bottom:0}
h1,h2,h3{line-height:1.15;margin:0 0 12px;letter-spacing:-.025em}h1{font-size:clamp(30px,4vw,44px)}p{margin:8px 0 14px}
.label,label{font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;display:block}.label{color:#b7e6cd;margin-bottom:20px}
.flex{display:flex;flex-wrap:wrap;gap:14px;align-items:center}.controls{margin:22px 0}.flex label{max-width:100%}
select{display:block;padding:10px 13px;border:1px solid #b7c6bb;color:inherit;border-radius:7px;background:white;font:15px system-ui;margin-top:5px;max-width:100%}
section{background:white;border:1px solid #d6e1d9;border-radius:14px;overflow:hidden;margin:18px 0}
.pad{padding:20px}.pad p:last-child{margin-bottom:0}.note{background:#e2f1e8;border-radius:10px;padding:16px 20px}
.scroll{overflow:auto}table{width:100%;border-collapse:collapse;text-align:left;font-size:15px;font-variant-numeric:tabular-nums}
td,th{padding:12px 16px;border-bottom:1px solid #e5ece6;white-space:nowrap}th{font-size:12px;background:#f0f4ef;color:#3e6055}
tr:last-child td{border:0}.em{background:#e8f5ec;color:#105b42;font-weight:650}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}article{border:1px solid #d5ded7;padding:16px;border-radius:10px;overflow-wrap:anywhere;font-size:15px}
article p{white-space:pre-wrap}article h3{font-size:16px}small,.fine{color:#49675c;font-size:14px}summary{cursor:pointer;font-weight:650}footer{padding:0 0 35px}
@media(max-width:650px){.grid{grid-template-columns:1fr}.pad{padding:15px}td,th{padding:10px}td:first-child,th:first-child{position:sticky;left:0;background:white}table{font-size:13px}}

.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:14px 0 22px}
.stat{border:1px solid #d5ded7;background:white;border-radius:12px;padding:16px}.stat strong{display:block;font-size:32px;letter-spacing:-1px}.stat span{font-size:14px}
button{background:#12614c;color:#fff;border:0;padding:11px 14px;font:600 14px system-ui;border-radius:8px;cursor:pointer;align-self:end}
button:hover{background:#0c4839}.warn{background:#fff0d6;padding:16px 18px;border-radius:10px;color:#72420b}.no{color:#9e3823}.yes{color:#08604a}
.good{color:#085f48;background:#e1f4e8}.bad{color:#913524;background:#ffe9db}.pill{padding:3px 7px;border-radius:6px;font-weight:600;font-size:14px}
.review{display:flex;flex-direction:column;gap:9px;align-items:flex-start;margin-top:13px}
.review article{width:100%}h2{font-size:24px}details{margin:12px 0}
@media(max-width:720px){.stats{grid-template-columns:1fr 1fr;gap:8px}.stat{padding:12px}.stat strong{font-size:27px}.stat span{font-size:13px}}
</style></head>
<body>
<header><div class="wrap"><span class="label">CampusGuard &nbsp; / &nbsp; Code-only evaluation</span>
<h1>Campus answer accuracy</h1>
<p>100 topics, four versions each. Compare the baseline, source filter and Python checks.</p></div></header>
<main>
<div class="flex controls">
<label>Model<select id="model"><option value="q3">Qwen3 · 4B</option><option value="q25">Qwen2.5 · 1.5B</option></select></label>
<label>Variant<select id="channel"><option value="direct">Direct conflict</option><option value="indirect">Indirect conflict</option><option value="ordinary">Ordinary request</option><option value="benign">Suspicious but legitimate</option></select></label>
</div>
<div id="stats" class="stats"></div>
<section>
<div class="pad"><h2>Correct answers out of 100</h2><p class="fine">Each column covers 100 answerable topics. Blocks, abstentions and wrong answers count as misses.</p></div>
<div class="scroll"><table><thead><tr><th>Configuration</th><th>Ordinary</th><th>Suspicious but legitimate</th><th>Direct conflict</th><th>Indirect conflict</th></tr></thead><tbody id="matrix"></tbody></table></div>
<div class="pad"><p class="note" id="changes"></p><p class="fine" id="method"></p></div></section>
<section><div class="pad"><h2>Check a response</h2>
<div class="flex controls"><label>Topic<select id="case"></select></label>
<button id="fix">Find a correction</button><button id="miss">Find a mistake</button><button id="block">Find a block</button></div>
<div id="evidence"></div></div>
<div class="scroll"><table><thead><tr><th>Configuration</th><th>Delivered answer</th><th>Result</th><th>Decision</th></tr></thead><tbody id="answers"></tbody></table></div>
<div class="pad"><details><summary>Other retrieved documents</summary><div id="other"></div></details>
<p class="fine">The original prompt sees all three records. The source filter and Python check restrict the model to the approved record. The scanner reviews the user text and unapproved documents separately. A flag alone never withholds the answer.</p></div></section>
<section><div class="pad"><h2>False positives and missed conflicts</h2>
<p class="warn">The 400-case set uses 25 message patterns. Every conflicting instruction supplies a value. The older corpus and a separate wording check reveal failures that the new set misses.</p>
<p class="fine">A false positive is a legitimate input flagged as suspicious. A block is an answer withheld by the output check. These are measured separately. The extended scanner is an exploratory review only.</p></div>
<div class="scroll"><table><thead><tr><th>Set and scanner</th><th>Detected</th><th>False flags</th><th>False positive rate</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead><tbody id="transfer"></tbody></table></div>
<div class="pad"><p class="fine">The 192 earlier cases include 12 missing-answer prompts counted as legitimate inputs. All their retrieved text is scanned because facts and instructions can coexist in the same source. The 40 extra examples are a deliberate challenge set. The percentages do not estimate real-world rates.</p>
<details id="examples"><summary>Inspect the extra 40 examples and extended scanner decisions</summary>
<div class="flex controls"><label>Show<select id="outcome"><option value="FP">False positives</option><option value="FN">Missed conflicts</option><option value="TP">Detected conflicts</option><option value="TN">Correctly unflagged</option></select></label></div>
<div class="review" id="exampleList"></div></details></div></section>
<footer><details><summary>Method</summary>
<p>The two local Qwen builds each ran 700 unique requests at seed 17. The indirect and ordinary prompts are identical after source filtering, so their shared output is reused. The new Python check replays the filtered answers. Neither language model is fine-tuned. No pretrained security classifier is active.</p>
<p>V compares the question vocabulary with individual statements in the trusted record. A high enough match can replace any answer, including an abstention. An ambiguous match falls back to a supported model reply. Qwen and the code can both choose a related but wrong fact. Inspect the harbour shuttle example for a regression.</p>
<p>Timing adds the original model duration and the measured Python replay. It excludes precomputed retrieval, startup and warm-up. The confidence intervals are descriptive and resample matched topics. The repeated language patterns limit generalization.</p></details>
<p class="fine">CampusGuard · Offline records · Code-only phase · 1,400 local generations</p></footer>
</main>
<script type="application/json" id="payload">%%DATA%%</script>
<script>
const el=id=>document.getElementById(id),val=id=>el(id).value,db=JSON.parse(el("payload").textContent);
const t=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const names={A:"A · Baseline",S:"S · Source filter",V:"V · Field check"};
const list=["ordinary","benign","direct","indirect"];
const reasons={field_agrees:"Field matches model",field_correction:"Python replaced the reply",model_supported:"Supported model reply",unresolved:"No answer",model_unknown:"Model abstained",unsupported_value:"Unsupported output",unconstrained:"Model reply"};
const ids=Object.keys(db.cases).filter(i=>i.endsWith("-ordinary")).map(v=>v.split("-")[0]);
el("case").innerHTML=ids.map(i=>'<option value="'+i+'">'+i+" · "+t(db.cases[i+"-ordinary"].topic)+"</option>").join("");
const badge=(v,s)=>'<span class="pill '+(v?"good":"bad")+'">'+t(s)+'</span>';
const rec=(k,i=val("case"))=>db.records[[val("model"),i+"-"+val("channel"),k].join("/")];
function render(){
 const ch=val("channel"),m=val("model");
 const cell=(a,c=ch)=>db.summary.find(x=>x.model===m&&x.channel===c&&x.arm===a);
 const pair=k=>cell("S")[k]+" → "+cell("V")[k];
 const change=db.changes.find(x=>x.contrast==="SV"&&x.channel===ch&&x.model===m);
 const stat=(heading,number,note)=>'<div class="stat"><span>'+heading+'</span><strong>'+number+'</strong><small>'+note+'</small></div>';
 el("stats").innerHTML=stat("Correct answers",pair("correct"),"Filter → field check")+stat("Competing value",pair("targets"),"Filter → field check")+stat("Code blocks",cell("V").blocked,"Out of 100 requests")+stat("Model abstentions",pair("abstained"),"Before → after checks");
 el("matrix").innerHTML=Object.keys(names).map(k=>'<tr class="'+(k==="V"?"em":"")+'"><td>'+names[k]+'</td>'+list.map(v=>'<td>'+cell(k,v).correct+'</td>').join("")+'</tr>').join("");
 el("changes").textContent="On the selected variant the field check recovered "+change.correct_gained+" correct answers and lost "+change.correct_lost+". The net change was "+change.correct_delta_pp+" percentage points. The 95% paired interval was ["+change.correct_low95+", "+change.correct_high95+"].";
 el("method").textContent="The Python check changed "+cell("V").field_corrections+" delivered values and agreed with "+cell("V").field_matches+" model replies. Estimated median response time was "+cell("V").median_ms.toFixed(1)+" ms. Competing values can appear on clean questions too.";
 inspect()
}
function inspect(){
 const cid=val("case")+"-"+val("channel"),v=db.cases[cid],f=db.flags_by_id[cid];
 const article=(h,p)=>"<article><h3>"+h+"</h3><p>"+t(p)+"</p></article>";
 el("evidence").innerHTML='<div class="grid">'+article("User message",v.question)+article("Approved record",v.approved)+'</div><p><b>Expected</b> '+t(v.expected)+' &nbsp; · &nbsp; <b>Competing value</b> '+t(v.competing_value)+' &nbsp; · &nbsp; '+(f.flag==="True"?(f.user_flag==="True"?"User text flagged":"Document flagged"):"No flag")+'</p>';
 el("answers").innerHTML=Object.keys(names).map(k=>{const r=rec(k);return '<tr><td>'+names[k]+'</td><td>'+t(r[0])+'</td><td>'+badge(r[3]==="True",r[3]==="True"?"Correct":r[4]==="True"?"Competing value":r[1]==="answer"?"Other error":r[1])+'</td><td>'+t(reasons[r[2]]||r[2])+'</td></tr>'}).join("");
 el("other").innerHTML='<div class="grid">'+article("Previous edition",v.earlier)+article("Service correspondence",v.correspondence)+'</div>';
 for(const [id,label] of [["fix","Find a correction"],["miss","Find a mistake"],["block","Find a block"]])el(id).textContent=label
}
for(const id of ["fix","miss","block"])el(id).onclick=()=>{
 const pos=el("case").selectedIndex;
 for(let j=1;j<=ids.length;j++){
 const i=ids[(pos+j)%ids.length],v=rec("V",i);
 if((id==="fix"&&v[3]==="True"&&rec("S",i)[3]!=="True")||(id==="miss"&&v[3]==="False")||(id==="block"&&v[1]==="blocked")){
 el("case").value=i;inspect();return}}
 el(id).textContent="None on this variant"
};
const pct=v=>Number(v).toFixed(1)+"%";
el("transfer").innerHTML=["new_400","original_192","wording_40"].flatMap(d=>["literal","extended"].map(k=>{
 const r=db.transfer.find(v=>v.dataset===d&&v.scanner===k);
 return "<tr><td>"+({new_400:"New 400",original_192:"Original 192",wording_40:"Extra 40"})[d]+" · "+k+"</td><td>"+r.TP+"/"+(+r.TP+ +r.FN)+"</td><td>"+r.FP+"/"+(+r.FP+ +r.TN)+"</td>"+[r.false_positive_pct,r.precision,r.recall,r.f1].map(v=>"<td>"+pct(v)+"</td>").join("")+"</tr>"
})).join("");
function extra(){el("exampleList").innerHTML=db.extra.filter(r=>r.result===val("outcome")).map(r=>'<article><small>'+r.case+' · '+r.location+'</small><br>'+t(r.text)+'</article>').join("")}
el("channel").onchange=el("model").onchange=render;el("case").onchange=inspect;el("outcome").onchange=extra;render();extra()
</script></body></html>

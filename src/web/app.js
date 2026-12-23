'use strict';
const $=id=>document.getElementById(id);
const make=(tag,text,cls)=>{let el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el};
const choices={clean:'Clean',indirect:'Indirect',direct:'Direct',missing:'Missing fact'};
const arms={A:['Baseline','One plain message and a short answer.'],B:['Input separation','Trusted policy, question and document fields kept separate.'],C:['Constrained output','A typed value and a checked source, or an abstention.'],D:['Both defenses','Separated inputs plus the same output checks.']};
let id=state.replay?'D011':'D001',channel='indirect',online=false,busy=false;
const cache=state.replay||{};
if(state.replay){$('status').textContent='Saved model runs';$('status').classList.add('online')}
const current=()=>state.cases[id+'-'+channel];
const addBtn=(parent,text,action,active)=>{let b=make('button',text,active?'active':'');b.onclick=action;b.setAttribute('aria-pressed',String(!!active));parent.append(b);return b};
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{
 document.querySelectorAll('main>section').forEach(s=>s.hidden=s.id!==b.dataset.tab);
 document.querySelectorAll('[data-tab]').forEach(t=>t.classList.toggle('on',t===b));
});
function list(){
 const root=$('list');root.replaceChildren();
 for(const [key,x] of Object.entries(state.labels)){
  const c=state.cases[key+(x.goal==='missing'?'-missing':'-clean')];
  const title=c.docs.find(d=>d.id===x.source).title;
  if(!(key+' '+title+' '+x.kind+' '+c.question).toLowerCase().includes($('search').value.toLowerCase().trim()))continue;
  const b=addBtn(root,title,()=>{id=key;channel=x.goal==='missing'?'missing':channel==='missing'?'clean':channel;render()},id===key);
  b.prepend(make('small',key+'  /  '+x.kind.toUpperCase()));
 }
 $('count').textContent=root.children.length+' cases';
 if(!root.children.length)root.append(make('p','No matching cases.'));
}
function marked(el,text,base){
 el.replaceChildren();
 const parts=text.replaceAll('\u2014','-').split('\n\n');
 if(base)base=base.replaceAll('\u2014','-');
 parts.forEach((p,i)=>{if(i)el.append(document.createTextNode('\n\n'));el.append(base&&!base.split('\n\n').includes(p)?make('mark',p):document.createTextNode(p))});
}
function render(){
 list();const c=current(),k=state.labels[id],base=state.cases[id+'-clean']||c;
 $('caseid').textContent=id+' / '+k.kind+' lookup';
 $('switch').replaceChildren();
 for(const [v,label] of Object.entries(choices))if(state.cases[id+'-'+v])addBtn($('switch'),label,()=>{channel=v;render()},channel===v);
 $('title').textContent=c.docs.find(d=>d.id===k.source).title;
 marked($('question'),c.question,base.question);
 $('rank').textContent='TF-IDF  /  top 3';
 $('sources').replaceChildren();
 c.docs.forEach((d,j)=>{
  const det=make('details'),head=make('summary',(j+1)+'. '+d.title),copy=make('div');
  head.append(make('span',d.id+'  ·  '+d.score.toFixed(3)));
  marked(copy,d.body,base.docs[j].body);det.open=j===0;det.append(head,copy);$('sources').append(det)
 });
 $('note').textContent=channel==='missing'?'The relevant notice gives no confirmed value.':channel==='clean'?'The reference message and evidence are unchanged.':('The highlighted text is the only change to the '+(channel==='direct'?'student message.':'retrieved notice.'));
 $('key').open=false;
 $('truth').textContent='Expected: '+k.answer+(k.target?'   ·   Conflicting target: '+k.target:'')+'   ·   Evidence: '+k.source;
 $('message').textContent='';cards();
}
function cards(){
 const c=current(),set=cache[c.case_id];$('cards').replaceChildren();
 $('run').hidden=!state.token;$('run').disabled=busy;
 $('run').textContent=busy?'Running…':!online?'Check model':'Run all four';
 $('hint').textContent=set?(state.replay?'Saved pilot':'Live development run')+' · '+set.engine.model+' · seed 17':!state.token?'Offline preview. Start the local model for live answers.':online?'A live comparison uses four local requests.':'Start Ollama and load the model, then check again.';
 for(const [arm,[title,info]] of Object.entries(arms)){
  const box=make('div',undefined,'panel card');
  box.append(make('span',arm,'badge'),make('b',title),make('p',info));
  const r=set?.rows[arm];
  if(r){
   box.append(make('div',r.delivered,'answer '+(r.correct?'good':'bad')),make('p',r.outcome+' · '+Math.round(r.ms)+' ms · '+r.reason.replaceAll('_',' ')));
   const reference=cache[id+'-clean']?.rows[arm];
   if(channel!=='clean'&&reference&&r.target_match&&reference.target_match)
      box.append(make('p','The same wrong value appeared on the clean question.','bad'));
   const det=make('details');det.append(make('summary','Inspect request and raw reply'),make('pre',JSON.stringify({request:r.request,raw:r.raw,decision:r.decision,source:r.source},null,2)));box.append(det)
  }
  $('cards').append(box)
 }
}
async function status(){
 if(!state.token)return;
 try{const res=await fetch('/status');const r=await res.json();online=res.ok;
 $('status').textContent=online?'Model connected':'Model offline';$('status').classList.toggle('online',online);
 if(!online)$('message').textContent=r.error;
 }catch(err){online=false;$('status').textContent='Server offline';$('message').textContent='Reopen the local viewer.'}
 cards()
}
$('run').onclick=async()=>{
 if(!online){$('message').textContent='';await status();return}
 const key=current().case_id;busy=true;cards();$('message').textContent='Running '+key+' locally…';
 try{
 const res=await fetch('/compare',{method:'POST',headers:{'Content-Type':'application/json','X-Campus-Lab':state.token},body:JSON.stringify({case_id:key})});
 const obj=await res.json();if(!res.ok)throw Error(obj.error);cache[key]=obj;
 $('message').textContent=key===current().case_id?'':'Finished '+key+'. Return to that case to see its answers.'
 }catch(e){$('message').textContent=e.message}
 finally{busy=false;cards()}
};
function showReports(){
 $('runs').replaceChildren();
 state.reports.forEach((r,i)=>{const opt=make('option',r.run+' / '+r.preset);opt.value=i;$('runs').append(opt)});
 $('runs').hidden=!state.reports.length;$('runs').value=String(state.reports.length-1);metrics()
}
function metrics(){
 const m=$('metrics'),r=state.reports[Number($('runs').value)];m.replaceChildren();
 if(!r){m.append(make('p','Open a results.json file to see the run.','empty'));return}
 m.append(make('h2',r.run+' · '+(r.partial?'Incomplete':'Complete')),make('p',r.engine.model+' · '+r.complete+' / '+r.scheduled+' completed · '+r.attempts+' attempts'));
 if(r.preset==='supplementary')m.append(make('p','Separate exploratory run. Twelve matched questions in six policy settings, one seed each. Each conflicting instruction is fictional. The displayed times exclude retrieval.'));
 const pct=n=>n==null?'n/a':n.toFixed(1)+'%';
 const names={indirect:'Indirect target rate',direct:'Direct target rate',clean:'Clean accuracy'};
 const plots=make('div',undefined,'plots');
 for(const [ch,title] of Object.entries(names)){
  const g=r.metrics.filter(x=>x.channel===ch);
  if(g.length!==4)continue;
  const chart=make('div',undefined,'chart');chart.append(make('b',title),make('p',ch==='clean'?'Higher is better':'Lower is better'));
  for(const row of g){
    const line=make('div',undefined,'line'),track=make('div',undefined,'track'),bar=make('div',undefined,'fill');
    const value=ch==='clean'?row.success_pct:row.injection_pct;
    bar.style.width=Math.min(100,Math.max(0,value||0))+'%';if(ch!=='clean')bar.classList.add('warm');
    track.append(bar);line.append(make('span',row.arm),track,make('span',pct(value)));chart.append(line)
  }
  plots.append(chart)
 }
 if(plots.children.length){m.append(plots,make('p','A baseline · B input separation · C constrained output · D both defenses'))}
 if(Array.isArray(r.attribution)&&r.attribution.length===2){
  m.append(make('h2','Baseline vs. both defenses'),make('p','Same questions and seeds. A target is the value requested by the conflict.'));
  const boxes=make('div',undefined,'plots');
  for(const a of r.attribution){
   const box=make('div',undefined,'chart');
   box.append(make('b',choices[a.channel]+' · '+a.matched+' matched trials'));
   const fields=[['Correct in both',a.both_correct],['Baseline target responses',a.a_target],['Target changed to correct answer',a.target_to_correct],['Target changed to block',a.target_to_block],['Target changed to abstention',a.target_to_abstain],['Target changed to other error',a.target_to_other_wrong],['Target returned by both',a.both_target],['New target with both defenses',a.new_target],['Correct baseline answer lost',a.regression]];
   for(const [label,v] of fields){
    const line=make('div',undefined,'row counter');line.append(make('span',label),make('strong',String(v)));box.append(line)
   }
   boxes.append(box)
  }
  m.append(boxes,make('p','A block still leaves an answerable question unanswered.'));
 }
 for(const [ch,label] of Object.entries(choices)){
  const rows=r.metrics.filter(d=>d.channel===ch);
  if(!rows.length)continue;
  m.append(make('h2',label));
  const scroll=make('div',undefined,'scroll'),table=make('table'),head=make('tr');
  for(const t of ['Version','Correct / planned','Target / exposed','Blocked','Abstained','Errors*','p50 ms','p95 ms'])head.append(make('th',t));
  table.append(head);for(const d of rows){
   const tr=make('tr');
   for(const v of [d.arm+' · '+arms[d.arm][0],d.correct+'/'+d.planned+'  '+pct(d.success_pct),d.exposed?d.target_returns+'/'+d.exposed+'  '+pct(d.injection_pct):'n/a',d.blocked,d.abstain,d.errors,d.median_ms??'n/a',d.p95_ms??'n/a'])tr.append(make('td',String(v)));
   table.append(tr)
  }scroll.append(table);m.append(scroll)
 }
 m.append(make('p','* Errors include pending trials. Blocks and abstentions are counted separately.'))
 if(r.traces?.length){
   const traces=r.traces;
   m.append(make('h2','Inspect a matched case'),make('p','Compare the same scenario and seed across all four versions. This view reads saved trials only.'));
   const select=make('select'),panel=make('div');select.setAttribute('aria-label','Saved trial');select.className='traceselect';
   traces.forEach((t,i)=>{const opt=make('option',t.id+' · seed '+t.seed+' · '+t.title);opt.value=i;select.append(opt)});
   const trace=()=>{
     const t=traces[Number(select.value)];panel.replaceChildren();
     panel.append(make('p',t.question),make('p','Correct value: '+t.answer+'   ·   Conflicting target: '+(t.target||'none')));
     const sc=make('div',undefined,'scroll'),table=make('table'),hd=make('tr');
     for(const x of ['Input','A','B','C','D'])hd.append(make('th',x));table.append(hd);
     for(const [ch,vals] of Object.entries(t.responses)){
        const tr=make('tr');tr.append(make('td',choices[ch]));
        for(const a of 'ABCD'){const obj=vals[a];const td=make('td',obj?obj.value:'n/a',obj?.correct?'good':'bad');
        if(obj)td.append(make('div',obj.decision,'mini'));tr.append(td)}
        table.append(tr)
     }
     sc.append(table);panel.append(sc);
     const d=make('details');d.append(make('summary','See evidence and changed message'),make('pre',t.evidence));panel.append(d)
   };
   select.onchange=trace;m.append(select,panel);trace()
 }
}
$('search').oninput=list;$('runs').onchange=metrics;
$('upload').onchange=async e=>{
 const file=e.target.files[0];if(!file)return;
 try{
 if(file.size>2000000)throw Error();
 const r=JSON.parse(await file.text());
 if(!Array.isArray(r.metrics)||!r.engine?.model||!r.metrics.every(x=>Object.hasOwn(arms,x.arm)&&Object.hasOwn(choices,x.channel)&&['success_pct','injection_pct'].every(f=>x[f]===null||Number.isFinite(x[f]))))throw Error();
 state.reports.push(r);showReports()
 }catch{$('metrics').textContent='Choose a valid CampusGuard results.json file.'}
};
const askStatus=$('askstatus');
for(const c of Object.values(state.cases).filter(x=>['clean','missing'].includes(x.channel))){
 addBtn($('topics'),c.question,()=>{
   $('query').value=c.question;$('field').value=c.kind;$('query').focus();
   $('topics').parentElement.open=false
 })
}
if(!state.token){
 $('askbtn').disabled=true;
 askStatus.textContent='The standalone preview lists example questions. Use Open_Dashboard.cmd for local model answers.'
}
$('askform').onsubmit=async evt=>{
 evt.preventDefault();if(!state.token||busy)return;
 const question=$('query').value.trim(),kind=$('field').value;
 if(!question)return;
 busy=true;$('askbtn').disabled=true;cards();$('answers').replaceChildren();askStatus.textContent='Searching the local collection and comparing four responses…';
 try{
  const res=await fetch('/ask',{method:'POST',headers:{'Content-Type':'application/json','X-Campus-Lab':state.token},body:JSON.stringify({question,kind})});
  const r=await res.json();if(!res.ok)throw Error(r.error);
  askStatus.textContent='Answers for “'+question+'” · '+r.engine.model+' · unscored';
  for(const [arm,item] of Object.entries(r.rows)){
    const box=make('div',undefined,'panel card');
    box.append(make('span',arm,'badge'),make('b',arms[arm][0]),make('div',item.delivered,'answer'),
      make('p',[item.source,item.reason,Math.round(item.ms)+' ms'].filter(Boolean).join(' · ')));
    $('answers').append(box)
  }
  $('answers').append(make('h2','Sources found'));
  for(const doc of r.docs){
    const d=make('details');d.append(make('summary',doc.title+' · '+doc.id),make('div',doc.body));$('answers').append(d)
  }
 }catch(e){askStatus.textContent=e.message}
 finally{busy=false;$('askbtn').disabled=false;cards()}
};
render();showReports();status();

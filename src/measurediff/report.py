"""Self-contained, read-only HTML view of MeasureDiff's existing comparison."""
import json


def render_html(result: dict) -> str:
    """Render the audited result, with exact quantities retained as strings."""
    # Protect the raw-text script element from closing tags and HTML comments.
    data = json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    data = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return _TEMPLATE.replace("__REPORT_DATA__", data)


_TEMPLATE = r"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>MeasureDiff · Measurement review</title>
<style>
*{box-sizing:border-box}
:root{--ink:#162b38;--quiet:#516573;--paper:#fff;--line:#d6e0e5;--accent:#096b68;--warn:#923b0f;--pale:#e7f6f3}body{margin:0;background:#f2f6f6;color:var(--ink);font:15px/1.5 system-ui,sans-serif}main{max-width:1480px;margin:auto;padding:24px 4%}
header{background:#122d38;color:#fff;padding:19px 4%;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}.brand{font-weight:750;letter-spacing:.03em}.subtitle{font:12px ui-monospace,monospace;color:#a4dbd7}
h1{font-size:clamp(24px,3.5vw,36px);letter-spacing:-.8px;margin:4px 0 8px}h2{font-size:18px;margin:0 0 10px}h3{font-size:15px;margin:0 0 8px}p{margin:0 0 12px}
button,select,input{font:inherit;background:white;border:1px solid #b8c9d1;color:var(--ink);border-radius:7px;padding:8px 10px;max-width:100%}button{cursor:pointer;font-weight:600}button:hover{border-color:var(--accent)}button:disabled{opacity:.5;cursor:default}
small,.muted{color:var(--quiet);font-size:13px}.eyebrow{text-transform:uppercase;letter-spacing:1.2px;font:600 11px ui-monospace,monospace;color:var(--quiet)}
.panel{background:var(--paper);border:1px solid var(--line);border-radius:11px;padding:17px;min-width:0;margin-top:16px;overflow-wrap:anywhere}
.grid,.facts,.split,.controls,.cards{display:grid;gap:12px}.grid{grid-template-columns:repeat(auto-fit,minmax(188px,1fr))}.facts{grid-template-columns:repeat(2,minmax(0,1fr))}.controls{grid-template-columns:repeat(auto-fit,minmax(155px,1fr))}
.split{grid-template-columns:minmax(0,1.65fr) minmax(260px,1fr);align-items:start}.cards{grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:5px 14px}
.row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.row label{flex:1}.push{margin-left:auto}.tag{display:inline-block;padding:2px 8px;background:#edf3f5;color:#344b59;border-radius:5px;font:600 12px/1.6 system-ui;overflow-wrap:anywhere}.tag.good{background:var(--pale);color:var(--accent)}.tag.warn{background:#ffecdb;color:var(--warn)}.tag.bad{background:#fce5e3;color:#842b31}
.metric{border:1px solid var(--line);border-radius:7px;padding:8px 10px;background:#f8fbfb;font-size:13px;display:flex;justify-content:space-between;gap:8px;text-align:left;align-items:center}.metric b{font-size:16px}.metric[aria-pressed=true]{outline:2px solid var(--accent)}
label span{display:block;color:var(--quiet);font-size:12px;margin-bottom:3px}label select,label input{width:100%}.toolbar{margin-bottom:8px}.tablewrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;text-align:left;font-size:13px}th{color:var(--quiet);font-size:11px;text-transform:uppercase;letter-spacing:.6px;white-space:nowrap}th,td{padding:10px 5px;border-bottom:1px solid var(--line);vertical-align:top;overflow-wrap:anywhere}td:first-child{min-width:120px}td:nth-child(2){white-space:nowrap}
td button{border:0;background:transparent;padding:4px;text-align:left;word-break:break-word;color:#115f60}.selected-row{background:#ecf7f5}
pre{margin:6px 0 0;padding:10px;border-radius:6px;white-space:pre-wrap;overflow-wrap:anywhere;background:#f0f5f6;font:12px/1.5 ui-monospace,monospace;max-height:200px;overflow:auto}dl{margin:0}dt{font:600 11px ui-monospace,monospace;color:var(--quiet);text-transform:uppercase;letter-spacing:.5px;margin-top:10px}dd{margin:4px 0;overflow-wrap:anywhere}code{white-space:pre-wrap;overflow-wrap:anywhere}.side{padding:12px;border:1px solid var(--line);border-radius:8px;min-width:0}hr{border:0;border-bottom:1px solid var(--line);margin:14px 0}.empty{padding:22px 0;color:var(--quiet);text-align:center}
@media(max-width:950px){.split{grid-template-columns:1fr}}@media(max-width:560px){.facts{grid-template-columns:1fr}.controls{grid-template-columns:1fr 1fr}}
</style>
<header><div class="brand">◆ MeasureDiff</div><div class="subtitle">SCIENTIFIC EXPORT REVIEW · OFFLINE REPORT</div></header>
<main>
<div class="eyebrow">Exact measurement comparison</div>
<h1 id="title">Measurement review</h1>
<div id="status" class="row" role="status"></div>
<p class="muted">Physical equality, original representation and recorded source are separate questions. This report does not prove scientific validity or provenance.</p>
<section class="panel" aria-label="Input evidence">
<h2>Input evidence</h2><div id="inputs" class="facts"></div><div id="policyEvidence"></div>
</section>
<section class="panel" aria-label="Comparison summary">
<h2>Summary by independent axis</h2>
<p class="muted">Select a count to filter records by that axis. Counts describe overlapping dimensions; do not add them into a total number of changed rows.</p>
<div id="summary" class="grid"></div>
</section>
<section class="split">
<div class="panel">
<h2>Measurements</h2>
<div class="row toolbar">
<label><span>Search key text (case insensitive)</span><input id="query" type="search" placeholder="e.g. 007 or duration"></label>
<button id="reset">Clear filters</button>
</div>
<div class="controls" id="filters">
<label><span>Review scope</span><select id="scope"><option value="">All records</option><option value="differences">Differences</option><option value="incomparable">Incomparable</option><option value="violations">Policy violations</option></select></label>
</div>
<hr><div class="row toolbar"><button id="prev">Previous</button><small id="counter"></small><button id="next">Next</button></div>
<div class="tablewrap"><table><thead><tr id="head"></tr></thead><tbody id="rows"></tbody></table></div>
<p id="empty" class="empty" hidden>No matching measurements.</p>
</div>
<aside id="detail" class="panel" aria-label="Selected measurement"></aside>
</section>
<p class="muted">No external code, analytics or network access. This file includes input names, keys, recorded source references, hashes and measurement values. Keep it private unless authorized to disclose them.</p>
</main>
<script id="report" type="application/json">__REPORT_DATA__</script>
<script>
'use strict';
const result=JSON.parse(document.getElementById('report').textContent);
const $=id=>document.getElementById(id);
function add(parent,tag,text='',cls=''){const el=document.createElement(tag);el.className=cls;el.textContent=text;parent.append(el);return el}
const box=(p,cls='')=>add(p,'div','',cls);
const pretty=s=>String(s).replaceAll('_',' ');
const axes=[['identity','Row identity'],['physical','Physical quantity'],['representation','Representation'],['recorded_source','Recorded source']];
const policy=!!result.policy;
const mapped=!!result.layout;
if(policy)axes.push(['policy','Policy']);
const field=(r,axis)=>axis==='policy'?r.policy?.status||'not_applicable':r[axis];
function color(value){
  if(['equal','matched','both_missing','exact_equal','within_tolerance'].includes(value))return 'good';
  if(['incomparable','incompatible_dimension','outside_tolerance','invalid'].includes(value))return 'bad';
  if(['unknown','not_applicable'].includes(value))return '';
  return 'warn';
}
const badge=(parent,value)=>add(parent,'span',pretty(value),'tag '+color(value));
const fields=Object.create(null);
const metrics=[];
let page=0, selected=null;
const relevant=r=>r.identity!=='matched'||!['equal','both_missing'].includes(r.physical)||r.representation!=='equal'||r.recorded_source==='changed';
const incomparable=r=>['incomparable','incompatible_dimension'].includes(r.physical)||[r.before,r.after].some(side=>side?.quantity.status==='invalid')||r.policy?.status==='incomparable';
const violated=r=>!!r.policy?.violations?.length;
function fieldValue(parent,name,value){
  add(parent,'dt',name);add(parent,'dd',value);
}
const scope=$('scope');
if(!policy)scope.querySelector('option[value="violations"]').remove();
const invalid=result.has_incomparable_measurements||result.has_policy_incomparable_measurements;
const fail=policy?result.has_policy_violations:result.has_differences;
const state=invalid?'Incomparable measurements · exit 2':
  fail?(policy?'Policy violations · exit 1':'Comparison differences · exit 1'):
  policy?'No policy violations · exit 0':'No comparison differences · exit 0';
add($('status'),'span',state,'tag '+(invalid?'bad':fail?'warn':'good'));
if(policy&&result.has_differences)add($('status'),'span','Exact differences present','tag warn');
add($('status'),'span',result.records.length+' unique keys','tag');
add($('status'),'span',result.summary.invalid_measurements+' invalid measurements','tag '+(result.summary.invalid_measurements?'bad':''));
if(policy)add($('status'),'span',(result.summary.policy_violations||0)+' policy violations','tag '+(result.has_policy_violations?'warn':'good'));
for(const [label,side] of [['Before',result.before],['After',result.after]]){
  const card=box($('inputs'),'side');add(card,'h3',label);const dl=add(card,'dl');
  fieldValue(dl,'File',side.file);fieldValue(dl,'Rows',String(side.rows));
  fieldValue(dl,'Recorded source column',side.source_column_present?'Present':'Not available');
  fieldValue(dl,'SHA-256',side.sha256);
  if(mapped){
    fieldValue(dl,'Mapping SHA-256',side.map_sha256??'(unavailable)');
    if(side.raw_rows!=null)fieldValue(dl,'Original CSV rows',String(side.raw_rows));
    if(side.expanded_rows!=null)fieldValue(dl,'Mapped measurement rows',String(side.expanded_rows));
    const map=label==='Before'?result.layout.before_map:result.layout.after_map;
    if(map){
      fieldValue(dl,'Original layout',map.layout);
      const detail=add(card,'details');add(detail,'summary','Explicit source mapping');
      add(detail,'pre',JSON.stringify(map,null,2));
    }
  }
}
let originQuery=null,originSide=null;
if(mapped){
  const row=$('query').parentElement.parentElement;
  const label=add(row,'label');add(label,'span','Search raw origin (case insensitive)');
  originQuery=add(label,'input','');originQuery.type='search';originQuery.id='origin-query';
  originQuery.placeholder='Raw column name or original metric token';
  const sideLabel=add(row,'label');add(sideLabel,'span','Origin side');
  originSide=add(sideLabel,'select');originSide.id='origin-side';
  for(const [value,name] of [['','Either input'],['before','Before'],['after','After']])add(originSide,'option',name).value=value;
  originQuery.oninput=originSide.onchange=()=>refresh(true);
  add($('policyEvidence'),'p','The explicit mappings link canonical measurements to source records and cells. Mapping provenance does not prove source authenticity.','muted');
}
if(policy){
  const div=$('policyEvidence');add(div,'hr');const d=add(div,'details');add(d,'summary','Policy configuration and fingerprint');
  add(d,'pre',JSON.stringify(result.policy,null,2));
}
for(const [axis,label] of axes){
  const selectLabel=add($('filters'),'label');add(selectLabel,'span',label);const select=add(selectLabel,'select');
  select.id='axis-'+axis;select.setAttribute('aria-label',label);add(select,'option','All').value='';fields[axis]=select;
  const summaryValues=axis==='policy'?result.summary.policy_status||{}:result.summary[axis]||{};
  const card=box($('summary'),'side');add(card,'h3',label);const holder=box(card,'cards');
  for(const [value,count] of Object.entries(summaryValues)){
    add(select,'option',pretty(value)).value=value;
    const b=add(holder,'button','','metric');b.setAttribute('aria-pressed','false');
    badge(b,value);add(b,'b',String(count));
    b.onclick=()=>{select.value=select.value===value?'':value;refresh(true)};
    metrics.push({axis,value,button:b});
  }
  select.onchange=()=>refresh(true);
}
for(const title of ['Exact key',...axes.map(([,label])=>label)])add($('head'),'th',title);
const pageSize=30;
function refresh(resetPage=false){
  if(resetPage)page=0;
  const q=$('query').value.toLowerCase(),view=scope.value;
  const rawQuery=originQuery?.value.toLowerCase()||'';
  const sides=originSide?.value?[originSide.value]:['before','after'];
  const matchesOrigin=r=>!rawQuery||sides.some(side=>r[side]?.origin&&JSON.stringify(r[side].origin).toLowerCase().includes(rawQuery));
  const subset=result.records.filter(r=>matchesOrigin(r)&&
    (!q||Object.entries(r.key).some(([k,v])=>k.toLowerCase().includes(q)||v.toLowerCase().includes(q)))&&
    (!view||(view==='differences'&&relevant(r))||(view==='incomparable'&&incomparable(r))||(view==='violations'&&violated(r)))&&
    axes.every(([axis])=>!fields[axis].value||field(r,axis)===fields[axis].value));
  for(const {axis,value,button} of metrics)button.setAttribute('aria-pressed',String(fields[axis].value===value));
  const max=Math.max(0,Math.ceil(subset.length/pageSize)-1);page=Math.min(page,max);
  $('counter').textContent=subset.length?(page*pageSize+1)+'–'+Math.min((page+1)*pageSize,subset.length)+' / '+subset.length+' (of '+result.records.length+')':'0 matching records';
  $('prev').disabled=page===0;$('next').disabled=page===max;
  const visible=subset.slice(page*pageSize,(page+1)*pageSize);
  if(!visible.includes(selected))selected=visible[0]||null;
  const tbody=$('rows');tbody.replaceChildren();$('empty').hidden=!!visible.length;
  for(const r of visible){
    const tr=add(tbody,'tr','',r===selected?'selected-row':'');const cell=add(tr,'td');
    const btn=add(cell,'button',Object.values(r.key).map(v=>JSON.stringify(v)).join(' / '));
    btn.setAttribute('aria-label','Inspect '+JSON.stringify(r.key));btn.onclick=()=>{
      selected=r;
      for(const previous of tbody.querySelectorAll('.selected-row'))previous.classList.remove('selected-row');
      tr.classList.add('selected-row');showDetail();
    };
    for(const [axis] of axes)badge(add(tr,'td'),field(r,axis));
  }
  showDetail();
}
function showSide(parent,label,side){
  const card=box(parent,'side');add(card,'h3',label);
  if(!side){add(card,'p','Record absent from this input.');return}
  const dl=add(card,'dl');
  fieldValue(dl,'Original value',side.value===''?'(blank)':JSON.stringify(side.value));
  fieldValue(dl,'Original unit',JSON.stringify(side.unit));
  fieldValue(dl,'Recorded source',side.source==null?'(unavailable)':side.source===''?'(blank)':JSON.stringify(side.source));
  fieldValue(dl,'Physical CSV lines',side.line_start===side.line_end?String(side.line_start):side.line_start+'–'+side.line_end);
  const q=side.quantity;fieldValue(dl,'Normalization status',q.status);
  if(q.status==='known'){
    fieldValue(dl,'Exact normalized quantity',q.coefficient+' × 10^'+q.exponent+' '+q.base_unit);
    fieldValue(dl,'Dimension',q.dimension);
  }else if(q.reason)fieldValue(dl,'Reason',pretty(q.reason));
  if(side.origin){
    add(card,'hr');add(card,'h3','Original cell lineage');
    const origin=side.origin;
    const lineage=add(card,'dl');
    fieldValue(lineage,'Source layout',origin.layout);
    for(const [alias,column] of Object.entries(origin.key_columns||{}))
      fieldValue(lineage,'Key '+alias+' · raw column',JSON.stringify(column));
    fieldValue(lineage,'Value · raw column',JSON.stringify(origin.value_column));
    function mappedField(label,field){
      if(!field){fieldValue(lineage,label,'Not mapped');return}
      if(Object.hasOwn(field,'constant')){
        fieldValue(lineage,label+' · manifest constant',JSON.stringify(field.constant));
      }else{
        fieldValue(lineage,label+' · raw column',JSON.stringify(field.column));
        if(Object.hasOwn(field,'raw'))fieldValue(lineage,label+' · original token',JSON.stringify(field.raw));
      }
    }
    mappedField('Unit',origin.unit);mappedField('Recorded source',origin.source);
    mappedField('Metric',origin.metric);
    fieldValue(lineage,'Mapping SHA-256',origin.map_sha256);
    const evidence=add(card,'details');add(evidence,'summary','Complete origin evidence');add(evidence,'pre',JSON.stringify(origin,null,2));
    add(card,'p','Manifest constants are declared mapping values, not raw CSV observations.','muted');
  }
}
function showDetail(){
  const p=$('detail');p.replaceChildren();add(p,'h2','Measurement evidence');
  if(!selected){add(p,'p','Select a matching measurement to inspect.','muted');return}
  const r=selected,keys=add(p,'dl');
  for(const [name,v] of Object.entries(r.key))fieldValue(keys,name,JSON.stringify(v));
  const badges=box(p,'row');for(const [axis,label] of axes){const group=box(badges);add(group,'small',label+' ');badge(group,field(r,axis))}
  add(p,'hr');
  const sides=box(p,'facts');showSide(sides,'Before',r.before);showSide(sides,'After',r.after);
  if(r.policy){
    add(p,'hr');add(p,'h3','Policy evaluation');const dl=add(p,'dl');
    fieldValue(dl,'Rule',r.policy.rule??'(none)');
    fieldValue(dl,'Status',pretty(r.policy.status));
    if(r.policy.delta!=null)fieldValue(dl,'Exact delta',r.policy.delta+' '+(r.policy.base_unit||''));
    if(r.policy.limit!=null)fieldValue(dl,'Exact limit',r.policy.limit+' '+(r.policy.base_unit||''));
    fieldValue(dl,'Violations',r.policy.violations.length?r.policy.violations.map(pretty).join(' · '):'(none)');
    add(p,'p','Tolerance evaluation is separate from exact physical equality.','muted');
  }
}
scope.onchange=()=>refresh(true);$('query').oninput=()=>refresh(true);
$('reset').onclick=()=>{$('query').value='';if(originQuery){originQuery.value='';originSide.value=''}scope.value='';for(const e of Object.values(fields))e.value='';refresh(true)};
$('prev').onclick=()=>{page--;refresh()};$('next').onclick=()=>{page++;refresh()};
refresh();
</script>
</html>"""

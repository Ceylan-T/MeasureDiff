"""Private, standalone HTML review of a multi-candidate measurement suite."""
from .core import InputError


def render(raw: str) -> str:
    data = raw.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    if len(data) > 64 * 1024 * 1024:
        raise InputError("suite HTML payload exceeds 64 MiB")
    return _HTML.replace("__DATA__", data, 1)


_HTML = r"""<!doctype html><html lang="en">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>MeasureDiff · Release comparison suite</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f6f7;color:#152c38;font:15px/1.5 system-ui,sans-serif}header{background:#12303c;color:white;padding:18px 4%;font-weight:bold;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}header small{color:#a5d9dc}main{max-width:1460px;margin:auto;padding:24px 4%}h1{font-size:clamp(24px,3vw,36px);margin:0}h2{margin:0 0 10px;font-size:19px}p{margin:8px 0 12px}.muted{font-size:13px;color:#586c75}.panel{background:white;border:1px solid #d3e1e5;border-radius:11px;margin-top:16px;padding:18px;overflow-wrap:anywhere;min-width:0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}.card{padding:10px 14px;border:1px solid #dce7eb;border-radius:7px;background:#f8fbfc}.card b{font-size:24px;display:block}.tag{font-size:12px;background:#e9f0f3;border-radius:4px;font-weight:bold;display:inline-block;padding:3px 8px}.good{color:#086450;background:#e2f4ed}.warn{color:#8a4616;background:#ffead5}.bad{color:#8a3430;background:#fde9e7}.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.push{margin-left:auto}button,select,input{font:inherit;padding:7px 10px;background:white;color:inherit;border:1px solid #b7cbd2;border-radius:7px}button{cursor:pointer;font-weight:600}button:disabled{opacity:.5;cursor:default}.selected{background:#e7f6f1}.tablewrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px;text-align:left}th{font-size:11px;text-transform:uppercase;letter-spacing:.4px;color:#50656d;white-space:nowrap}td,th{padding:10px 8px;border-bottom:1px solid #d9e2e6;vertical-align:top}.track{height:11px;background:#f1f4f5;border:1px solid #d5e1e5;border-radius:8px;overflow:hidden;min-width:65px}.fill{height:100%;background:#288a79}pre{background:#f3f7f9;border-radius:7px;padding:12px;font:12px/1.5 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;max-height:420px;overflow:auto}.split{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:16px}label{display:inline-flex;align-items:center;gap:8px;flex-wrap:wrap}input{max-width:100%}@media(max-width:800px){.split{grid-template-columns:1fr}}[hidden]{display:none!important}
</style>
<header><div>◆ MeasureDiff Suite</div><small>PRIVATE · OFFLINE SCIENTIFIC EXPORT REVIEW</small></header>
<main><h1>Measurement release comparison</h1><div id="state" class="row"></div><p id="base" class="muted"></p>
<p>Every candidate is checked against the same baseline. A clean candidate does not offset a different candidate's failure.</p><div class="grid" id="cards"></div>
<section class="panel"><h2>Candidate outcomes</h2><div class="row"><label>Status <select id="candidateFilter"><option value="">All</option><option value="0">Pass</option><option value="1">Difference / violation</option><option value="2">Inconclusive / invalid</option></select></label></div><div class="tablewrap"><table><thead><tr><th>Candidate</th><th>Result</th><th>Records</th><th>Added</th><th>Violating rows</th><th>Evidence</th></tr></thead><tbody id="candidateRows"></tbody></table></div></section>
<section class="panel"><h2>Baseline key coverage</h2><p class="muted">Presence and comparable physical quantities differ. Failed candidate inputs remain in the denominator; absent and input error are distinct. A policy-dimension failure may still involve physically comparable values. Exact utilization is ratio of delta to positive budget, not a quantity in any unit.</p>
<div class="row"><label>Search key <input id="covQuery" type="search"></label><label>Scope <select id="covFilter"><option value="">All</option><option value="gaps">Coverage gaps</option><option value="faults">Violations / incomparable</option></select></label></div>
<div class="tablewrap"><table><thead><tr><th>Baseline key</th><th>Present</th><th>Known comparable</th><th>Absent</th><th>Input error</th><th>Both missing</th><th>Missingness changed</th><th>Incomparable</th><th>Violations</th><th>Worst budget use</th></tr></thead><tbody id="coverageRows"></tbody></table></div><div class="row"><button id="covPrev">Previous</button><small id="covCount"></small><button id="covNext">Next</button></div></section>
<section class="panel"><h2 id="drillTitle">Candidate evidence</h2><p id="candidateEvidence" class="muted"></p>
<div class="row"><label>Search record <input id="recordQuery" type="search"></label><label>Scope <select id="recordFilter"><option value="">All</option><option value="fault">Violating / incomparable</option></select></label><button id="clearKey" hidden>Show all keys</button></div>
<div class="split"><section><div class="tablewrap"><table><thead><tr><th>Key</th><th>Identity</th><th>Physical</th><th>Policy</th></tr></thead><tbody id="recordRows"></tbody></table></div><div class="row"><button id="recPrev">Previous</button><small id="recCount"></small><button id="recNext">Next</button></div></section><aside><h3>Selected row · complete record</h3><pre id="details">Choose a record.</pre></aside></div></section>
<p class="muted">Contains full original values, source references and identifiers. Keep the report private. Not a scientific validity, uncertainty or source authenticity assessment.</p></main>
<script id="data" type="application/json">__DATA__</script>
<script>
'use strict';
const data=JSON.parse(document.getElementById('data').textContent),$=id=>document.getElementById(id),size=30;
const el=(p,tag,text='',cls='')=>{const x=document.createElement(tag);x.textContent=text;x.className=cls;p.append(x);return x};
const label=n=>['Pass','Difference / violation','Inconclusive / invalid'][n];
const badge=(p,n)=>el(p,'span',label(n),'tag '+['good','warn','bad'][n]);
const ktext=k=>data.columns.keys.map(c=>c+': '+k[c]).join(' / ');
const kid=k=>JSON.stringify(data.columns.keys.map(c=>k[c]));
const table=(row,...cells)=>cells.forEach(c=>el(row,'td',String(c??'—')));
let active=data.candidates[0],covPage=0,recPage=0,focusedKey=null;
badge($('state'),data.exit_code);
el($('state'),'span',data.policy?'Tolerance policy applied':'Exact comparisons','tag');
$('base').textContent=data.baseline.file+' · '+data.baseline.rows+' baseline rows · SHA-256 '+data.baseline.sha256+(data.policy?' · policy SHA-256 '+data.policy.sha256:'');
for(const [title,n] of [['Candidates',data.summary.candidates],['Passed',data.summary.passed],['Violations / differences',data.summary.differences_or_violations],['Inconclusive',data.summary.inconclusive],['Input errors',data.summary.candidate_input_errors]]){let c=el($('cards'),'div','','card');el(c,'small',title);el(c,'b',String(n))}
function violate(r){return r.policy?!!r.policy.violations.length:r.identity!=='matched'||!['equal','both_missing'].includes(r.physical)||r.representation!=='equal'||r.recorded_source==='changed'}
function incomparable(r){return ['incomparable','incompatible_dimension'].includes(r.physical)||r.policy?.status==='incomparable'||r.before?.quantity.status==='invalid'||r.after?.quantity.status==='invalid'}
function choose(c,k=null){active=c;focusedKey=k;recPage=0;$('recordQuery').value='';$('recordFilter').value='';drawCandidates();drawRecords();$('drillTitle').scrollIntoView?.({block:'nearest'})}
function drawCandidates(){const body=$('candidateRows');body.replaceChildren();for(const c of data.candidates){const f=$('candidateFilter').value;if(f!==''&&String(c.exit_code)!==f)continue;const tr=el(body,'tr','',c===active?'selected':'');const td=el(tr,'td');const b=el(td,'button',c.label);b.onclick=()=>choose(c);badge(el(tr,'td'),c.exit_code);table(tr,c.report?.records.length,c.added_keys,c.report?.records.filter(violate).length,c.error||c.report?.after.sha256)}}
function pager(prefix,total,page){const pages=Math.max(1,Math.ceil(total/size));$(prefix+'Prev').disabled=page===0;$(prefix+'Next').disabled=page+1>=pages;$(prefix+'Count').textContent=total?('Page '+(page+1)+' / '+pages+' · '+total+' rows'):'No records'}
function drawCoverage(){const q=$('covQuery').value.toLowerCase(),f=$('covFilter').value;
const rows=data.coverage.filter(r=>ktext(r.key).toLowerCase().includes(q)&&(f!=='gaps'||r.present<r.expected_candidates||r.known_comparable<r.expected_candidates)&&(f!=='faults'||r.violations||r.incomparable||r.candidate_errors));
covPage=Math.min(covPage,Math.max(0,Math.ceil(rows.length/size)-1));const body=$('coverageRows');body.replaceChildren();
for(const r of rows.slice(covPage*size,covPage*size+size)){const tr=el(body,'tr');const b=el(el(tr,'td'),'button',ktext(r.key));b.onclick=()=>choose(data.candidates.find(c=>c.label===r.worst_candidate)||data.candidates.find(c=>c.report)||active,kid(r.key));
const present=el(tr,'td');el(present,'div',r.present+' / '+r.expected_candidates);const bar=el(present,'div','','track');el(bar,'div','','fill').style.width=(100*r.present/r.expected_candidates)+'%';
table(tr,r.known_comparable,r.absent,r.candidate_errors,r.both_missing,r.missingness_changed,r.incomparable,r.violations);
const td=el(tr,'td');if(r.zero_budget_violations)el(td,'span','Zero-budget violations: '+r.zero_budget_violations,'tag warn');if(r.worst_limit_ratio!==null)el(td,'div',r.worst_limit_ratio+' × · '+r.worst_candidate);else if(!r.zero_budget_violations)td.textContent='n/a';
}pager('cov',rows.length,covPage)}
function drawRecords(){const c=active,report=c.report;
$('drillTitle').textContent='Evidence · '+c.label;$('candidateEvidence').textContent=c.error||(report.after.file+' · SHA-256 '+report.after.sha256);
$('clearKey').hidden=focusedKey===null;
const q=$('recordQuery').value.toLowerCase(),f=$('recordFilter').value;
const rows=(report?.records||[]).filter(r=>(focusedKey===null||kid(r.key)===focusedKey)&&ktext(r.key).toLowerCase().includes(q)&&(f!=='fault'||violate(r)||incomparable(r)));
recPage=Math.min(recPage,Math.max(0,Math.ceil(rows.length/size)-1));const body=$('recordRows');body.replaceChildren();$('details').textContent='Choose a record.';
for(const r of rows.slice(recPage*size,recPage*size+size)){const tr=el(body,'tr');const b=el(el(tr,'td'),'button',ktext(r.key));b.onclick=()=>{$('details').textContent=JSON.stringify(r,null,2)};table(tr,r.identity,r.physical,r.policy?.status)}
if(rows.length)$('details').textContent=JSON.stringify(rows[recPage*size],null,2);
pager('rec',rows.length,recPage)}
$('candidateFilter').onchange=drawCandidates;$('covQuery').oninput=() => {covPage=0;drawCoverage()};$('covFilter').onchange=()=>{covPage=0;drawCoverage()};$('covPrev').onclick=()=>{covPage--;drawCoverage()};$('covNext').onclick=()=>{covPage++;drawCoverage()};
$('recordQuery').oninput=()=>{recPage=0;drawRecords()};$('recordFilter').onchange=()=>{recPage=0;drawRecords()};$('recPrev').onclick=()=>{recPage--;drawRecords()};$('recNext').onclick=()=>{recPage++;drawRecords()};$('clearKey').onclick=()=>{focusedKey=null;recPage=0;drawRecords()};
drawCandidates();drawCoverage();drawRecords();
</script></html>"""

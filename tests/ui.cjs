// Use Node and jsdom 26 on a self-generated, trusted example report only.
const fs=require('node:fs'),assert=require('node:assert/strict'),{JSDOM}=require('jsdom');
const html=fs.readFileSync(process.argv[2],'utf8');
const dom=new JSDOM(html,{runScripts:'dangerously'});
const d=dom.window.document,$=id=>d.getElementById(id),view=()=>$('detail').textContent;
assert.match($('status').textContent,/exit 1/);
assert.equal($('rows').children.length,9);
assert.match(view(),/007/);assert.match(view(),/1 × 10\^0 s/);
assert.match(view(),/"1000"/);
$('query').value='007';$('query').oninput();assert.equal($('rows').children.length,1);
assert.match(view(),/007/);assert.doesNotMatch(view(),/raw-a:3/);
$('reset').click();$('axis-physical').value='changed';$('axis-physical').onchange();
assert.equal($('rows').children.length,1);assert.match(view(),/S2/);
assert.match(view(),/1001 × 10\^-3 s/);
$('reset').click();$('axis-recorded_source').value='changed';$('axis-recorded_source').onchange();
assert.equal($('rows').children.length,2);assert.match($('counter').textContent,/2 \/ 2/);
dom.window.close();
// Synthetic extension tests pagination, XSS and independent policy exit semantics.
const result=JSON.parse(html.match(/<script id="report" type="application\/json">(.*?)<\/script>/)[1]);
const evil='</script><img src=x onerror=alert(1)>';
result.records=Array.from({length:35},(_,i)=>({...result.records[0],key:{sample:i?String(i).padStart(3,'0'):evil,metric:'duration'}}));
result.records.forEach(r=>r.policy={rule:'demo',status:'within_tolerance',delta:'1/1000',limit:'2/1000',base_unit:'s',violations:[]});
result.policy={sha256:'abc',schema_version:1};
result.summary.policy_status={within_tolerance:35};result.summary.policy_violations=0;
result.has_policy_violations=false;result.has_policy_incomparable_measurements=false;
function rerender(obj){
  return new JSDOM(html.replace(/(<script id="report" type="application\/json">).*?(<\/script>)/,
    (_,prefix,suffix)=>prefix+JSON.stringify(obj).replaceAll('<','\\u003c')+suffix),{runScripts:'dangerously'});
}
const local=rerender(result),ld=local.window.document,q=id=>ld.getElementById(id);
assert.match(q('status').textContent,/exit 0/);
assert.match(q('status').textContent,/Exact differences present/);
assert.equal(q('rows').children.length,30);
assert.equal(ld.querySelectorAll('img').length,0);
assert.match(q('detail').textContent,/img src=x/);
assert.match(q('detail').textContent,/1\/1000 s/);
q('next').click();assert.equal(q('rows').children.length,5);
q('prev').click();assert.equal(q('rows').children.length,30);
q('scope').value='violations';q('scope').onchange();assert.equal(q('rows').children.length,0);
local.window.close();
result.has_policy_incomparable_measurements=true;
const bad=rerender(result);
assert.match(bad.window.document.getElementById('status').textContent,/exit 2/);
bad.window.close();
console.log('MeasureDiff interactive report controls OK');

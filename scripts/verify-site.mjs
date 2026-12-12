import {readFile,readdir} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {validateRegistry} from '../web/line-registry.mjs';
import {evaluateStudy} from '../web/study-reliability.mjs';
import {validateUrbanistReport} from '../web/urbanist-report.mjs';
const site='prototypes/costa-cabral/proposal';
for(const name of ['index.html','viewer.mjs','replay.json.gz','manifest.json','capture-index.json','signal-audit.json','signal-audit-index.json']){
 if(!(await readFile('prototypes/line-701/focused-replay/'+name)).equals(await readFile(site+'/701-inspection/'+name)))throw Error('Focused replay source differs: '+name);
}
const focused=JSON.parse(await readFile(site+'/701-inspection/capture-index.json','utf8'));
for(const [file,key]of [['replay.json.gz','replay_sha256'],['manifest.json','manifest_sha256']])if(createHash('sha256').update(await readFile(site+'/701-inspection/'+file)).digest('hex')!==focused[key])throw Error('Focused replay hash mismatch: '+file);
const signalAudit=JSON.parse(await readFile(site+'/701-inspection/signal-audit-index.json','utf8'));
if(createHash('sha256').update(await readFile(site+'/701-inspection/signal-audit.json')).digest('hex')!==signalAudit.sha256)throw Error('Signal source audit hash mismatch');
const signalReport=JSON.parse(await readFile(site+'/701-inspection/signal-audit.json','utf8'));
const focusedCapture=JSON.parse(await readFile(site+'/701-inspection/manifest.json','utf8'));
if(signalReport.network_sha256!==signalAudit.network_sha256||signalReport.network_sha256!==focusedCapture.source.network_sha256)throw Error('Signal audit differs from captured native network');
const pairs=[['prototypes/line-701/pilot.template.html','index.html'],['prototypes/line-701/pilot.js','line-701.js'],...['proposal.mjs','proposal-views.mjs','line-explorer.mjs','line-explorer.css','inspection-2d.mjs'].map(n=>['prototypes/line-701/'+n,n]),...['inspection-3d.js','native-replay.mjs'].map(n=>['prototypes/costa-cabral/'+n,n]),...['line-registry.mjs','proposal-page.mjs','punctuality.mjs','study-labels.mjs','lines.json'].map(n=>['web/'+n,n])];
for(const [source,name]of pairs)if(!(await readFile(source)).equals(await readFile(site+'/'+name)))throw Error('Generated public source differs: '+name);
for(const [source,target]of [['prototypes/line-701/priority-panel.mjs','priority-panel.mjs'],['prototypes/line-701/data/porto-street-assets.geojson','701-street-assets.geojson'],['prototypes/line-701/full/priority-search.json','701-priority/priority-search.json'],['prototypes/line-701/full/PRIORITY_SEARCH.md','701-priority/PRIORITY_SEARCH.md']])if(!(await readFile(source)).equals(await readFile(site+'/'+target)))throw Error('Generated priority evidence differs: '+target);
const search=JSON.parse(await readFile(site+'/701-priority/priority-search.json','utf8'));
for(const item of [...Object.values(search.models).flatMap(m=>Object.values(m.evidence)),...search.trials.flatMap(t=>Object.values(t.evidence))])if(createHash('sha256').update(await readFile(site+'/701-priority/'+item.file)).digest('hex')!==item.gzip_sha256)throw Error('Priority native evidence hash mismatch: '+item.file);
const html=await readFile(site+'/index.html','utf8');if(Buffer.byteLength(html)>100_000||html.includes('id="line-data"'))throw Error('Page shell must load line data separately');
const registry=validateRegistry(JSON.parse(await readFile(site+'/lines.json','utf8')));
for(const line of registry.lines){
 const data=JSON.parse(await readFile(site+'/'+line.data,'utf8')),ref=JSON.parse(await readFile(site+'/'+line.reference,'utf8'));
 if(String(data.meta.route)!==line.id||String(ref.route)!==line.id)throw Error('Line data identity mismatch');
 await readFile(site+'/'+line.report);
 const base=site+'/'+data.replay_assets.replace(/^\.\//,''),manifest=JSON.parse(await readFile(base+'manifest.json','utf8'));
 for(const item of [{file:'scene.json.gz',sha256:manifest.scene.sha256},...manifest.clips]){const bytes=await readFile(base+item.file);if(createHash('sha256').update(bytes).digest('hex')!==item.sha256)throw Error('Native asset hash mismatch: '+item.file)}
 if(data.reliability_decision?.winner&&!data.reliability_decision.assessed.find(p=>p.id===data.reliability_decision.winner)?.eligible)throw Error('Unqualified proposal published as winner');
 if(line.assets?.experiments&&line.assets?.reliability){
  const bytes=await readFile(site+'/'+line.assets.experiments),raw=JSON.parse(bytes),stored=JSON.parse(await readFile(site+'/'+line.assets.reliability,'utf8')),computed=evaluateStudy(raw);
  if(createHash('sha256').update(bytes).digest('hex')!==stored.sourceSha256||JSON.stringify(computed.directions)!==JSON.stringify(stored.directions)||JSON.stringify(computed.decision)!==JSON.stringify(stored.decision)||JSON.stringify(computed.decision)!==JSON.stringify(data.reliability_decision))throw Error('Published punctuality or decision is stale against native evidence');
  for(const [direction,cases]of Object.entries(computed.directions))for(const [scenario,policies]of Object.entries(cases))for(const [policy,metrics]of Object.entries(policies))if(JSON.stringify(metrics)!==JSON.stringify(data.native_directions[direction].cases[scenario][policy].punctuality))throw Error('Page punctuality is stale against its native evidence');
 }
}
const deployment=JSON.parse(await readFile('deployment-assets.json','utf8'));
const proposal=site+'/701-proposal';
for(const name of ['page.css','page.mjs','report.json','report-index.json','report.md'])if(!(await readFile('prototypes/line-701/urbanist/'+name)).equals(await readFile(proposal+'/'+name)))throw Error('Urbanist source differs: '+name);
if(!(await readFile('prototypes/line-701/urbanist/index.html')).equals(await readFile(proposal+'/technical.html')))throw Error('Technical replay entry differs');
for(const name of ['index.html','article.css','article.mjs','article-map.mjs','article-copy.mjs','policy-copy.mjs','story-copy.mjs','evidence-figures.mjs','article-data.json','timetable-checks.csv','stop-audit.csv','stop-spacing.csv'])if(!(await readFile('prototypes/line-701/editorial/'+name)).equals(await readFile(proposal+'/'+name)))throw Error('Public 701 report differs: '+name);
const articleData=JSON.parse(await readFile(proposal+'/article-data.json','utf8'));
const hashes={'traffic/full-transit/repeat-traffic.json':articleData.sources.repeats_sha256,'traffic/full-transit/early-holds.json':articleData.sources.early_holds_sha256,'../701-line-explorer.json':articleData.sources.route_sha256,'timetable-checks.csv':articleData.sources.checks_csv_sha256,'stop-audit.csv':articleData.sources['stop-audit_sha256'],'stop-spacing.csv':articleData.sources['stop-spacing_sha256'],'../701-observations.json':articleData.sources.observations_sha256};
for(const [file,expected] of Object.entries(hashes))if(createHash('sha256').update(await readFile(proposal+'/'+file)).digest('hex')!==expected)throw Error('Public 701 chart source differs: '+file);
const heldCases=JSON.parse(await readFile(proposal+'/traffic/full-transit/early-holds.json','utf8')).cases;
for(const run of Object.values(articleData.stop_audit)){
 const original=heldCases[run.id];
 if(run.stops_sha256!==original.stops_sha256||run.early_departures!==original.holding_701.premature_departures)throw Error('Public 701 all-stop audit differs from the run ledger');
}

for(const selected of Object.values(articleData.cases)){
 const archive=heldCases[selected.id];
 if(selected.run_evidence_sha256!==archive.run_evidence_sha256||selected.stops_sha256!==archive.stops_sha256||selected.late!==archive.late_701||selected.peak_late!==archive.peak_failed_701)throw Error('Public 701 results differ from the run ledger');
}
if(!(await readFile('web/urbanist-report.mjs')).equals(await readFile(proposal+'/urbanist-report.mjs')))throw Error('Urbanist renderer differs');
if(!(await readFile('web/traffic-data.mjs')).equals(await readFile(proposal+'/traffic-data.mjs')))throw Error('Traffic input panel differs');
for(const name of ['report.md','sources.md','results.json','bus-only.json','pedido-dados.pt.md','traffic-sites-single.json','traffic-sites-single-turn-sensitivity.json','porto-traffic-baseline.md','porto-pmus-cordon-counts.csv','peak-traffic-sources.md'])if(!(await readFile('docs/research/701-areosa-verification/'+name)).equals(await readFile(proposal+'/traffic/areosa/'+name)))throw Error('Areosa verification source differs: '+name);
for(const name of ['report.md','results.json','berths.json','holding.md','early-holds.json'])if(!(await readFile('docs/research/701-full-transit/'+name)).equals(await readFile(proposal+'/traffic/full-transit/'+name)))throw Error('Full-transit study differs: '+name);
const reportBytes=await readFile(proposal+'/report.json'),reportIndex=JSON.parse(await readFile(proposal+'/report-index.json','utf8'));
if(createHash('sha256').update(reportBytes).digest('hex')!==reportIndex.report_sha256)throw Error('Urbanist report hash mismatch');
const report=validateUrbanistReport(JSON.parse(reportBytes));
for(const [role,summary]of [['starting',report.baseline],['candidate',report.candidate]]){
 const replay=report.replays[role];if(!replay||replay.parent_execution_sha256!==summary.source.execution_sha256)throw Error('Urbanist replay does not bind its numerical case');
 const base=proposal+'/'+replay.path,manifest=JSON.parse(await readFile(base+'view-manifest.json','utf8'));
 if(createHash('sha256').update(await readFile(base+'view-manifest.json')).digest('hex')!==replay.view_manifest_sha256)throw Error('Urbanist presentation manifest mismatch');
 if(manifest.parent_execution_sha256!==summary.source.execution_sha256||manifest.source_case_sha256!==replay.case_sha256||manifest.role!=='verified_service_window')throw Error('Wrong urbanist replay execution');
 for(const [name,key]of [['case.json','source_case_sha256'],['scene.json','scene_sha256'],['frames.json.gz','frames_sha256'],['viewer.mjs','view_implementation_sha256']])if(createHash('sha256').update(await readFile(base+name)).digest('hex')!==manifest[key])throw Error('Urbanist replay hash mismatch: '+role+'/'+name);
 const nativeCase=JSON.parse(await readFile(base+'case.json','utf8'));
 if(nativeCase.parent_execution_sha256!==manifest.parent_execution_sha256||nativeCase.output_hashes['frames.json.gz']!==manifest.frames_sha256||nativeCase.prefix_stop_events_equal!==true)throw Error('Urbanist replay differs from verified native case');
}
for(const file of deployment.files){const bytes=await readFile(file.repository_path);if(bytes.length!==file.bytes||createHash('sha256').update(bytes).digest('hex')!==file.sha256)throw Error('Prepare deployment manifest again: '+file.repository_path)}
console.log('Public source parity, line registry, replay hashes and deployment assets verified.');

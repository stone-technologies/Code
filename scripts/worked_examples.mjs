import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {solveScenario, sensitivityCurve, countryEnvelopes} from '../dist/solver.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const data = JSON.parse(fs.readFileSync(path.join(root, 'dist/data/energy-data.json'), 'utf8'));
const specifications = [
  {id:'us-lng-supply', product:'lng', year:2025, shocks:[{code:842,cut:0.5}]},
  {id:'us-france-lng-corridor', product:'lng', year:2025, shocks:[], corridor:{sourceCode:842,targetCodes:[251],cut:1}},
  {id:'russia-crude-supply', product:'crude', year:2025, shocks:[{code:643,cut:0.5}]},
  {id:'us-qatar-lng-supply', product:'lng', year:2025, shocks:[{code:842,cut:0.5},{code:634,cut:0.5}]},
];
const results = [];
for (const spec of specifications) {
  const panel = data.products[spec.product].panels[String(spec.year)];
  const options = {spareSupply:0.10, linkExpansion:0.25, routeMode:'existing', shocks:spec.shocks};
  if (spec.corridor) options.corridor = spec.corridor;
  const solved = solveScenario(panel, options);
  const curve = sensitivityCurve(panel, options);
  const envelopes = countryEnvelopes(panel, options);
  const byCode = new Map(envelopes.rows.map(r=>[r.code,r]));
  const countries = solved.countries.map(c=>({...c, allocationRange:byCode.get(c.code)}));
  const flows = [...solved.edges].sort((a,b)=>Math.abs(b.delta)-Math.abs(a.delta)).slice(0,12);
  results.push({id:spec.id,product:spec.product,year:spec.year,options,metrics:solved.metrics,
    benchmark:solved.benchmark,curve,countries,largestChanges:flows});
}
const output = {snapshotUtc:data.metadata.snapshotUtc,volumeUnit:'million physical barrels within each product',examples:results};
fs.mkdirSync(path.join(root,'review'),{recursive:true});
fs.writeFileSync(path.join(root,'review/worked-examples.json'),JSON.stringify(output,null,2)+'\n');
for (const r of results) console.log(JSON.stringify({id:r.id,lost:r.metrics.lost,lossPct:r.metrics.lossPct,
  directLoss:r.metrics.directLoss,recoveryPct:r.metrics.recoveryPct,routingPenaltyPp:r.metrics.routingPenaltyPp,
  absorptionThreshold:r.curve.absorptionThreshold,integratedLossPct:r.curve.integratedLossPct}));

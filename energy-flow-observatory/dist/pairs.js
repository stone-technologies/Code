/** Full catalog coverage with explicit observation and modeling states. */
export const PAIR_LABELS = Object.freeze({positive:'Recorded positive',zero:'Known zero',unknown:'Unknown baseline',outside:'Outside panel',self:'Self excluded'});
export function makePairIndex(countries, panel) {
  const sources=new Map(panel.sourceCodes.map((c,i)=>[c,i]));
  const targets=new Map(panel.targetCodes.map((c,j)=>[c,j]));
  const catalog=new Map(countries.map(c=>[c.code,c]));
  return {sources,targets,catalog,panel};
}
export function describePair(index, source, target) {
  source=Number(source); target=Number(target);
  const {sources,targets,catalog,panel}=index,i=sources.get(source),j=targets.get(target);
  if(!catalog.has(source)||!catalog.has(target)) throw new Error('Country code absent from the catalog.');
  let status,reason;
  const sourceActive=i!=null && panel.supply[i]>0, targetActive=j!=null && panel.demand[j]>0;
  if(source===target){status='self';reason='Domestic self-pairs are excluded.';}
  else if(!sourceActive||!targetActive){status='outside';reason=!sourceActive&&!targetActive?'Exporter and importer roles are outside this measured panel.':!sourceActive?'No active exporter role in this measured panel.':'Importer is outside this measured panel.';}
  else if(!panel.usable?.[i]?.[j]){status='unknown';reason='No usable observed baseline quantity. Direct route exposure cannot be estimated.';}
  else if(panel.baseline[i][j]>0){status='positive';reason='Usable positive bilateral quantity in the common reporting panel.';}
  else{status='zero';reason='No recorded trade within the eligible reporting scope.';}
  const inPanel=source!==target && sourceActive && targetActive;
  const eligible=inPanel && (status==='positive'||status==='zero');
  return {source,target,status,label:PAIR_LABELS[status],reason,eligible,inPanel,known:status==='positive'||status==='zero',baseline:status==='positive'||status==='zero'?panel.baseline[i][j]:null,modelBaseline:eligible?panel.baseline[i][j]:null,sourceActive,targetActive};
}
export function allCountryPairs(countries,panel) {
  const index=makePairIndex(countries,panel),rows=[],counts={positive:0,zero:0,unknown:0,outside:0,self:0,eligible:0};
  for(const a of countries) for(const b of countries){const row=describePair(index,a.code,b.code); rows.push(row);counts[row.status]++;if(row.eligible)counts.eligible++;}
  return {rows,counts,index,directedCount:countries.length*(countries.length-1),catalogCount:countries.length};
}
export function validDestinations(panel,source) {
  const i=panel.sourceCodes.indexOf(Number(source));
  return panel.targetCodes.filter((c,j)=>c!==Number(source)&&panel.demand[j]>0&&Boolean(panel.usable?.[i]?.[j]));
}

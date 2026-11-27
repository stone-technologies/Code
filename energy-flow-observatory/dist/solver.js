/**
 * Energy Flow Observatory — continuous capacitated transport model.
 * All quantities are in million physical barrels within one product.
 * Exporter and importer roles are separate nodes. No transshipment is inferred.
 *
 * Allocation priorities match the Python model:
 * 1. maximum total service
 * 2. maximum minimum buyer service fraction
 * 3. minimum L1 departure from the baseline, with a 1e-9 fairness relaxation
 * Remaining allocation ties need not match another solver's selected vertex.
 */

const panelCache = new WeakMap();
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const sum = a => a.reduce((s, x) => s + x, 0);
const assert = (ok, message) => { if (!ok) throw new Error(message); };

function normalisePanel(input) {
  if (panelCache.has(input)) return panelCache.get(input);
  const sourceCodes = input.sourceCodes || input.sources?.map(x => x.code);
  const targetCodes = input.targetCodes || input.targets?.map(x => x.code);
  assert(Array.isArray(sourceCodes) && Array.isArray(targetCodes), 'A source and buyer country catalog is required.');
  const baseline = input.baseline;
  const nr = sourceCodes.length, nc = targetCodes.length;
  assert(nr > 0 && nc > 0 && baseline?.length === nr, 'The baseline matrix has invalid dimensions.');
  assert(new Set(sourceCodes).size === nr && new Set(targetCodes).size === nc, 'Country codes must be unique within each role.');
  const supply = Array(nr).fill(0), demand = Array(nc).fill(0);
  for (let i = 0; i < nr; i++) {
    assert(baseline[i]?.length === nc, 'The baseline matrix is not rectangular.');
    for (let j = 0; j < nc; j++) {
      const x = baseline[i][j];
      assert(Number.isFinite(x) && x >= 0, 'Baseline volumes must be finite and nonnegative.');
      assert(sourceCodes[i] !== targetCodes[j] || x === 0, 'Domestic self-pairs are excluded from the trade network.');
      supply[i] += x;
      demand[j] += x;
    }
  }
  const total = sum(supply);
  assert(total > 0, 'The baseline panel contains no measured trade.');
  const p = { ...input, sourceCodes, targetCodes, baseline, supply, demand, total, nr, nc,
    sourceNames: input.sources?.map(x => x.name) || sourceCodes.map(String),
    targetNames: input.targets?.map(x => x.name) || targetCodes.map(String),
    eps: Math.max(1e-12, total * 1e-14) };
  panelCache.set(input, p);
  return p;
}

function checkedOptions(options = {}) {
  const spareSupply = options.spareSupply ?? 0.10;
  const linkExpansion = options.linkExpansion ?? 0.25;
  const routeMode = options.routeMode || 'existing';
  assert(Number.isFinite(spareSupply) && spareSupply >= 0 && spareSupply <= 10, 'Spare supply must be between 0 and 1,000%.');
  assert(Number.isFinite(linkExpansion) && linkExpansion >= 0 && linkExpansion <= 10, 'Link expansion must be between 0 and 1,000%.');
  assert(['existing', 'complete'].includes(routeMode), 'Choose existing or complete candidate routes.');
  const shocks = (options.shocks || []).map(x => ({code: Number(x.code), cut: Number(x.cut)}));
  assert(new Set(shocks.map(x => x.code)).size === shocks.length, 'A supplier can only be selected once.');
  for (const x of shocks) assert(Number.isFinite(x.cut) && x.cut >= 0 && x.cut <= 1, 'Each availability cut must be between 0% and 100%.');
  let corridor = null;
  if (options.corridor) {
    assert(shocks.length === 0, 'Choose either supplier cuts or a corridor cut in one scenario.');
    corridor = {sourceCode: Number(options.corridor.sourceCode), targetCodes: [...new Set(options.corridor.targetCodes.map(Number))], cut: Number(options.corridor.cut)};
    assert(Number.isFinite(corridor.cut) && corridor.cut >= 0 && corridor.cut <= 1, 'The corridor cut must be between 0% and 100%.');
    assert(corridor.targetCodes.length > 0, 'Select at least one destination for the corridor cut.');
  }
  assert(shocks.length > 0 || corridor, 'Select a supplier or a corridor to stress.');
  return {spareSupply, linkExpansion, routeMode, shocks, corridor};
}

export function buildProblem(input, rawOptions) {
  const p = normalisePanel(input), o = checkedOptions(rawOptions);
  const sourceIndex = new Map(p.sourceCodes.map((c, i) => [c, i]));
  const cuts = new Map(o.shocks.map(x => [sourceIndex.get(x.code), x.cut]));
  for (const x of o.shocks) assert(sourceIndex.has(x.code) && p.supply[sourceIndex.get(x.code)] > 0, `Supplier ${x.code} is not active in this baseline.`);
  if (o.corridor) assert(sourceIndex.has(o.corridor.sourceCode), 'The corridor source is absent from the baseline.');
  const corridorIndex = o.corridor ? sourceIndex.get(o.corridor.sourceCode) : -1;
  const corridorTargets = new Set(o.corridor?.targetCodes || []);
  const supply = p.supply.map((s, i) => cuts.has(i) ? (1 - cuts.get(i)) * s : (1 + o.spareSupply) * s);
  const edges = [];
  let directLoss = 0;
  for (const [i, q] of cuts) directLoss += q * p.supply[i];
  for (let i = 0; i < p.nr; i++) for (let j = 0; j < p.nc; j++) {
    const baseline = p.baseline[i][j];
    const affectedCorridor = i === corridorIndex && corridorTargets.has(p.targetCodes[j]);
    if (affectedCorridor) directLoss += o.corridor.cut * baseline;
    const allowed = o.routeMode === 'existing' ? baseline > 0 : p.sourceCodes[i] !== p.targetCodes[j];
    if (!allowed) continue;
    let capacity = o.routeMode === 'existing' ? (1 + o.linkExpansion) * baseline : Math.min((1 + o.spareSupply) * p.supply[i], p.demand[j]);
    if (affectedCorridor) capacity = (1 - o.corridor.cut) * baseline;
    edges.push({i, j, baseline, capacity, source: p.sourceCodes[i], target: p.targetCodes[j], known: Boolean(p.usable?.[i]?.[j])});
  }
  return {panel: p, options: o, supply, demand: p.demand.slice(), edges, directLoss, eps: p.eps};
}

class Dinic {
  constructor(n, eps) { this.g = Array.from({length: n}, () => []); this.eps = eps; }
  add(u, v, cap) {
    assert(Number.isFinite(cap) && cap >= -this.eps, 'Invalid network capacity.');
    const a = {to: v, rev: this.g[v].length, cap: Math.max(0, cap), original: Math.max(0, cap)};
    const b = {to: u, rev: this.g[u].length, cap: 0, original: 0};
    this.g[u].push(a); this.g[v].push(b);
    return a;
  }
  flow(s, t, limit = Infinity) {
    const n = this.g.length, level = new Int32Array(n), ptr = new Int32Array(n), queue = new Int32Array(n);
    let total = 0;
    const send = (u, amount) => {
      if (u === t) return amount;
      while (ptr[u] < this.g[u].length) {
        const e = this.g[u][ptr[u]];
        if (e.cap > this.eps && level[e.to] === level[u] + 1) {
          const got = send(e.to, Math.min(amount, e.cap));
          if (got > this.eps) {e.cap -= got; this.g[e.to][e.rev].cap += got; return got;}
        }
        ptr[u]++;
      }
      return 0;
    };
    while (total < limit - this.eps) {
      level.fill(-1); level[s] = 0;
      let head = 0, tail = 0; queue[tail++] = s;
      while (head < tail) {
        const u = queue[head++];
        for (const e of this.g[u]) if (e.cap > this.eps && level[e.to] < 0) {level[e.to] = level[u] + 1; queue[tail++] = e.to;}
      }
      if (level[t] < 0) break;
      ptr.fill(0);
      while (total < limit - this.eps) {
        const got = send(s, limit - total);
        if (got <= this.eps) break;
        total += got;
      }
    }
    return total;
  }
  reachable(s) {
    const seen = new Uint8Array(this.g.length), queue = [s]; seen[s] = 1;
    for (let k = 0; k < queue.length; k++) for (const e of this.g[queue[k]]) if (e.cap > this.eps && !seen[e.to]) {seen[e.to] = 1; queue.push(e.to);}
    return seen;
  }
}

export function maximumService(problem, withCut = false) {
  const p = problem.panel, s = p.nr + p.nc, t = s + 1;
  const net = new Dinic(t + 1, problem.eps), arcs = [];
  const add = (u,v,capacity,kind,source=null,target=null) => {
    net.add(u,v,capacity);
    if (withCut) arcs.push({u,v,capacity,kind,source,target});
  };
  problem.supply.forEach((cap,i) => add(s,i,cap,'supplier',p.sourceCodes[i]));
  for (const e of problem.edges) if (e.capacity > problem.eps) add(e.i,p.nr+e.j,e.capacity,'route',e.source,e.target);
  problem.demand.forEach((cap,j) => add(p.nr+j,t,cap,'buyer',null,p.targetCodes[j]));
  let served = net.flow(s,t);
  if (Math.abs(served - p.total) < p.total * 1e-12) served = p.total;
  let cut = [];
  if (withCut) {
    const reached = net.reachable(s);
    cut = arcs.filter(a => reached[a.u] && !reached[a.v] && a.capacity > problem.eps).map(({u,v,...a})=>a);
    assert(Math.abs(sum(cut.map(x=>x.capacity))-served) <= Math.max(1e-6,p.total*1e-9), 'The maximum-flow/minimum-cut certificate does not agree.');
  }
  return {served, cut};
}

function fairFeasible(problem, total, fraction) {
  const p = problem.panel, s = p.nr+p.nc, t=s+1, ss=t+1, tt=ss+1;
  const net = new Dinic(tt+1, problem.eps), balance = Array(t+1).fill(0);
  problem.supply.forEach((cap,i)=>net.add(s,i,cap));
  for (const e of problem.edges) if(e.capacity>problem.eps) net.add(e.i,p.nr+e.j,e.capacity);
  problem.demand.forEach((cap,j)=>{
    const lower = fraction*cap;
    net.add(p.nr+j,t,Math.max(0,cap-lower));
    balance[p.nr+j]-=lower; balance[t]+=lower;
  });
  balance[t]-=total; balance[s]+=total;
  let required=0;
  for(let u=0;u<=t;u++) {
    if(balance[u]>problem.eps){net.add(ss,u,balance[u]);required+=balance[u];}
    else if(balance[u]<-problem.eps)net.add(u,tt,-balance[u]);
  }
  const got=net.flow(ss,tt,required);
  return required-got<=Math.max(problem.eps*20,p.total*1e-12);
}

function bestFairness(problem,total) {
  if(total<=problem.eps)return 0;
  let low=0, high=Math.min(1,total/problem.panel.total);
  if(fairFeasible(problem,total,high))return high;
  assert(fairFeasible(problem,total,0),'Maximum service has no feasible allocation.');
  for(let k=0;k<43 && high-low>1e-12;k++){
    const mid=(low+high)/2;
    if(fairFeasible(problem,total,mid))low=mid;else high=mid;
  }
  return low;
}

/** Successive shortest paths on the lower-bound reduction. Initial residual
 * routes form a DAG, so negative (-1) baseline costs have no negative cycle.
 * Shortest augmentation preserves min-cost optimality at every flow value. */
class MinCostFlow {
  constructor(n,eps){this.g=Array.from({length:n},()=>[]);this.eps=eps;}
  add(u,v,capacity,cost){
    const a={to:v,rev:this.g[v].length,cap:capacity,original:capacity,cost};
    const b={to:u,rev:this.g[u].length,cap:0,original:0,cost:-cost};
    this.g[u].push(a);this.g[v].push(b);return a;
  }
  flow(s,t,required){
    const n=this.g.length, previousNode=new Int32Array(n),previousEdge=new Int32Array(n);
    let delivered=0,cost=0,iterations=0;
    while(delivered<required-this.eps){
      const dist=new Float64Array(n);dist.fill(Infinity);dist[s]=0;
      const queued=new Uint8Array(n),queue=[s];queued[s]=1;
      for(let head=0;head<queue.length;head++){
        const u=queue[head];queued[u]=0;
        for(let k=0;k<this.g[u].length;k++){
          const e=this.g[u][k];
          if(e.cap>this.eps && dist[u]+e.cost<dist[e.to]-1e-10){
            dist[e.to]=dist[u]+e.cost;previousNode[e.to]=u;previousEdge[e.to]=k;
            if(!queued[e.to]){queue.push(e.to);queued[e.to]=1;}
          }
        }
        assert(queue.length<1000000,'Minimum-cost path search did not converge.');
      }
      if(!Number.isFinite(dist[t]))break;
      let amount=required-delivered;
      for(let v=t;v!==s;v=previousNode[v])amount=Math.min(amount,this.g[previousNode[v]][previousEdge[v]].cap);
      assert(amount>this.eps,'Minimum-cost augmentation stalled.');
      for(let v=t;v!==s;v=previousNode[v]){
        const e=this.g[previousNode[v]][previousEdge[v]];e.cap-=amount;this.g[v][e.rev].cap+=amount;
      }
      delivered+=amount;cost+=amount*dist[t];iterations++;
      assert(iterations<100000,'Minimum-cost allocation exceeded its iteration bound.');
    }
    return {delivered,cost,iterations};
  }
}

function minimumChangeAllocation(problem,total,fairness){
  const p=problem.panel,s=p.nr+p.nc,t=s+1,ss=t+1,tt=ss+1;
  const net=new MinCostFlow(tt+1,problem.eps), balance=Array(t+1).fill(0), refs=[];
  problem.supply.forEach((cap,i)=>net.add(s,i,cap,0));
  for(const e of problem.edges){
    const upto=Math.min(e.baseline,e.capacity),extra=Math.max(0,e.capacity-upto),segments=[];
    if(upto>0)segments.push(net.add(e.i,p.nr+e.j,upto,-1));
    if(extra>0)segments.push(net.add(e.i,p.nr+e.j,extra,1));
    refs.push(segments);
  }
  const fairnessFractionTolerance=1e-9, floor=Math.max(0,fairness-fairnessFractionTolerance);
  problem.demand.forEach((cap,j)=>{
    const lower=floor*cap;net.add(p.nr+j,t,Math.max(0,cap-lower),0);
    balance[p.nr+j]-=lower;balance[t]+=lower;
  });
  balance[t]-=total;balance[s]+=total;
  let required=0;
  for(let u=0;u<=t;u++){
    if(balance[u]>problem.eps){net.add(ss,u,balance[u],0);required+=balance[u];}
    else if(balance[u]<-problem.eps)net.add(u,tt,-balance[u],0);
  }
  const result=net.flow(ss,tt,required);
  assert(required-result.delivered<=Math.max(1e-6,p.total*1e-9),'The allocation could not satisfy its fixed throughput and fairness constraints.');
  const flows=refs.map(arcs=>sum(arcs.map(a=>Math.max(0,a.original-a.cap))));
  const rowTotals=Array(p.nr).fill(0),colTotals=Array(p.nc).fill(0);
  let violation=0,l1Change=0,positiveReallocation=0;
  flows.forEach((x,k)=>{
    const e=problem.edges[k];rowTotals[e.i]+=x;colTotals[e.j]+=x;
    violation=Math.max(violation,x-e.capacity,-x);
    l1Change+=Math.abs(x-e.baseline);positiveReallocation+=Math.max(0,x-e.baseline);
  });
  rowTotals.forEach((x,i)=>violation=Math.max(violation,x-problem.supply[i]));
  colTotals.forEach((x,j)=>violation=Math.max(violation,x-problem.demand[j],floor*problem.demand[j]-x));
  const throughputError=Math.abs(sum(flows)-total);
  assert(Math.max(violation,throughputError)<=Math.max(1e-6,p.total*1e-9),'The selected allocation violates a flow constraint.');
  return {flows,rowTotals,colTotals,fairness,fairnessFractionTolerance,l1Change,positiveReallocation,violation,throughputError,iterations:result.iterations};
}

function summary(problem,served){
  const total=problem.panel.total, lost=Math.max(0,total-served),direct=problem.directLoss;
  const supplyFloor=Math.max(0,total-sum(problem.supply));
  return {total,served,lost,lossPct:100*lost/total,servedPct:100*served/total,
    directLoss:direct,directExposurePct:100*direct/total,noAdjustmentService:total-direct,
    recoveryPct:direct>problem.eps?clamp(100*(direct-lost)/direct,0,100):null,
    supplyFloor,additionalNetworkLoss:Math.max(0,lost-supplyFloor)};
}

export function solveScenario(input,rawOptions){
  const started=typeof performance!=='undefined'?performance.now():Date.now();
  const pr=buildProblem(input,rawOptions),p=pr.panel;
  const primary=maximumService(pr,true),fairness=bestFairness(pr,primary.served);
  const allocation=minimumChangeAllocation(pr,primary.served,fairness);
  const alternativeMode=pr.options.routeMode==='existing'?'complete':'existing';
  const benchmarkProblem=buildProblem(input,{...pr.options,routeMode:alternativeMode});
  const benchmark=summary(benchmarkProblem,maximumService(benchmarkProblem).served);
  benchmark.routeMode=alternativeMode;
  const metrics=summary(pr,primary.served);
  metrics.routingPenaltyPp=Math.max(0,pr.options.routeMode==='existing'?metrics.lossPct-benchmark.lossPct:benchmark.lossPct-metrics.lossPct);
  Object.assign(metrics,{minimumServiceFraction:fairness,worstBuyerLossPct:100*(1-fairness),
    l1Change:allocation.l1Change,positiveReallocation:allocation.positiveReallocation,
    fairnessFractionTolerance:allocation.fairnessFractionTolerance,
    maximumConstraintViolation:allocation.violation});
  const countryDirect=Array(p.nc).fill(0),cuts=new Map(pr.options.shocks.map(x=>[x.code,x.cut]));
  const ct=new Set(pr.options.corridor?.targetCodes||[]);
  for(let i=0;i<p.nr;i++)for(let j=0;j<p.nc;j++){
    if(cuts.has(p.sourceCodes[i]))countryDirect[j]+=p.baseline[i][j]*cuts.get(p.sourceCodes[i]);
    if(pr.options.corridor && p.sourceCodes[i]===pr.options.corridor.sourceCode && ct.has(p.targetCodes[j]))countryDirect[j]+=p.baseline[i][j]*pr.options.corridor.cut;
  }
  const countries=p.targetCodes.map((code,j)=>{
    const demand=p.demand[j],served=allocation.colTotals[j],shortfall=Math.max(0,demand-served);
    return {code,name:p.targetNames[j],demand,served,shortfall,shortfallPct:demand>0?100*shortfall/demand:0,
      directLoss:countryDirect[j],directExposurePct:demand>0?100*countryDirect[j]/demand:0};
  });
  const edges=pr.edges.map((e,k)=>({source:e.source,target:e.target,baseline:e.baseline,flow:allocation.flows[k],
    delta:allocation.flows[k]-e.baseline,capacity:e.capacity,known:e.known}));
  const sources=p.sourceCodes.map((code,i)=>({code,name:p.sourceNames[i],baseline:p.supply[i],capacity:pr.supply[i],flow:allocation.rowTotals[i],spare:Math.max(0,pr.supply[i]-allocation.rowTotals[i])}));
  metrics.affectedBuyers=countries.filter(x=>x.shortfall>Math.max(1e-7,x.demand*1e-8)).length;
  const finished=typeof performance!=='undefined'?performance.now():Date.now();
  return {product:p.product,year:p.year,options:pr.options,metrics,countries,edges,sources,cut:primary.cut,benchmark,
    allocationRule:'Maximum total service, then maximum minimum buyer service fraction, then minimum absolute flow change. Remaining optimal allocations can differ.',
    computeMs:finished-started};
}

function withCommonCut(options,q){
  return options.corridor?{...options,corridor:{...options.corridor,cut:q}}:{...options,shocks:options.shocks.map(x=>({...x,cut:q}))};
}

export function sensitivityCurve(input,rawOptions,{steps=40}={}){
  const p=normalisePanel(input),o=checkedOptions(rawOptions);
  assert(Number.isInteger(steps)&&steps>=10&&steps<=200,'Use 10 to 200 curve intervals.');
  const single=!o.corridor&&o.shocks.length===1,results={},grid=new Set(Array.from({length:steps+1},(_,i)=>i/steps));
  for(const x of o.shocks)grid.add(x.cut);
  if(o.corridor)grid.add(o.corridor.cut);
  for(const routeMode of ['existing','complete']){
    const fullPr=buildProblem(input,withCommonCut({...o,routeMode},1));
    const fullLost=Math.max(0,p.total-maximumService(fullPr).served);
    let threshold=1;
    if(single){
      const i=p.sourceCodes.indexOf(o.shocks[0].code),source=p.supply[i];
      threshold=clamp(1-fullLost/source,0,1);grid.add(threshold);
      results[routeMode]={fullLost,threshold,source};
    }else{
      if(fullLost>p.total*1e-11){
        let lo=0,hi=1;
        for(let k=0;k<38;k++){
          const mid=(lo+hi)/2,loss=p.total-maximumService(buildProblem(input,withCommonCut({...o,routeMode},mid))).served;
          if(loss<=p.total*1e-11)lo=mid;else hi=mid;
        }
        threshold=lo;
      }
      grid.add(threshold);results[routeMode]={fullLost,threshold};
    }
  }
  const points=[...grid].sort((a,b)=>a-b).map(severity=>{
    const r={severity};
    for(const routeMode of ['existing','complete']){
      const z=results[routeMode];
      const lost=single?Math.max(0,z.fullLost-(1-severity)*z.source):Math.max(0,p.total-maximumService(buildProblem(input,withCommonCut({...o,routeMode},severity))).served);
      r[`${routeMode}LossPct`]=100*lost/p.total;
    }
    return r;
  });
  const integrated={};
  for(const routeMode of ['existing','complete']){
    const r=results[routeMode];
    integrated[routeMode]=single?50*r.fullLost*(1-r.threshold)/p.total:
      sum(points.slice(1).map((b,i)=>(b.severity-points[i].severity)*(b[`${routeMode}LossPct`]+points[i][`${routeMode}LossPct`])/2));
  }
  return {points,curveMode:'common-cut',absorptionThreshold:results[o.routeMode].threshold,
    existingAbsorptionThreshold:results.existing.threshold,completeAbsorptionThreshold:results.complete.threshold,
    fullOutageLossPct:100*results[o.routeMode].fullLost/p.total,
    integratedLossPct:integrated[o.routeMode],integratedBySupport:integrated,
    integrationMethod:single?'exact single-source hinge':'trapezoidal integration of solved severity points',
    description:o.corridor?'Cut to the selected corridor.':'Every selected supplier is cut by the same fraction along this curve.'};
}

export function sensitivityGrid(input,rawOptions,{spareSupply=[0,.05,.10,.20],linkExpansion=[0,.25,.50,1]}={}){
  const o=checkedOptions(rawOptions);
  assert(spareSupply.length*linkExpansion.length<=100,'Limit the sensitivity grid to 100 cells.');
  const cells=[];
  for(let row=0;row<spareSupply.length;row++)for(let column=0;column<linkExpansion.length;column++){
    const pr=buildProblem(input,{...o,spareSupply:spareSupply[row],linkExpansion:linkExpansion[column]});
    const m=summary(pr,maximumService(pr).served);
    cells.push({row,column,spareSupply:spareSupply[row],linkExpansion:linkExpansion[column],lossPct:m.lossPct,served:m.served,lost:m.lost});
  }
  return {spareSupply,linkExpansion,cells,routeMode:o.routeMode};
}

export function rankSuppliers(input,rawOptions,{cut=.5}={}){
  const p=normalisePanel(input),o=checkedOptions(rawOptions);
  assert(cut>=0&&cut<=1,'Ranking severity must be between 0% and 100%.');
  const rows=p.sourceCodes.map((code,i)=>{
    const pr=buildProblem(input,{...o,corridor:null,shocks:[{code,cut}]});
    return {code,name:p.sourceNames[i],...summary(pr,maximumService(pr).served)};
  }).sort((a,b)=>b.lossPct-a.lossPct||b.directLoss-a.directLoss);
  return {cut,routeMode:o.routeMode,rows};
}

/** Buyer extrema on the maximum-total-service face, before the allocation
 * tie-break. Terminal-flow vectors form a polymatroid. Minimum service to j is
 * F* minus the maximum service with j removed. Maximum service to j is its
 * standalone maximum, which can be extended to a maximum total flow. */
export function countryEnvelopes(input,rawOptions){
  const pr=buildProblem(input,rawOptions),p=pr.panel,total=maximumService(pr).served;
  const rows=p.targetCodes.map((code,j)=>{
    const removed={...pr,demand:pr.demand.map((x,k)=>k===j?0:x)};
    const minimumService=Math.max(0,total-maximumService(removed).served);
    const upper=sum(pr.edges.filter(e=>e.j===j).map(e=>Math.min(pr.supply[e.i],e.capacity)));
    const maximum=Math.min(p.demand[j],upper,total);
    return {code,demand:p.demand[j],minimumService,maximumService:maximum,
      minimumShortfallPct:p.demand[j]>0?Math.max(0,100*(1-maximum/p.demand[j])):0,
      maximumShortfallPct:p.demand[j]>0?Math.min(100,100*(1-minimumService/p.demand[j])):0};
  });
  return {total,rows,description:'Separate country extrema at maximum aggregate service. Endpoints need not be jointly attainable. These are allocation ranges, not confidence intervals.'};
}


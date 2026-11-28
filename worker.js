import {solveScenario,sensitivityCurve,sensitivityGrid,rankSuppliers,countryEnvelopes} from './solver.js';

const operations={solve:solveScenario,curve:sensitivityCurve,grid:sensitivityGrid,ranking:rankSuppliers,envelopes:countryEnvelopes};
const cache=new Map();

self.onmessage=event=>{
  const {id,type,panel,options,settings}=event.data;
  try{
    if(!operations[type])throw new Error('Unknown analysis request.');
    const key=JSON.stringify([type,panel.product,panel.year,options,settings]);
    let result=cache.get(key);
    if(!result){result=operations[type](panel,options,settings);cache.set(key,result);if(cache.size>60)cache.delete(cache.keys().next().value);}
    self.postMessage({id,type,result});
  }catch(error){self.postMessage({id,type,error:error?.message||String(error)});}
};

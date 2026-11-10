// Run the real app script against a small DOM harness to check location transitions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
class Element {
  constructor(tag='div') { this.tagName=tag; this.children=[]; this.value=''; this.textContent=''; this.disabled=false; this.hidden=false; this.dataset={}; this.attrs={}; this.events={}; this.parts=new Map(); this.className=''; this.classList={add(){},remove(){},toggle(){}}; }
  set innerHTML(value) { this.html=value; this.children=[]; this.value=''; }
  get innerHTML() { return this.html || ''; }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children=children; }
  setAttribute(key,value) { this.attrs[key]=String(value); }
  removeAttribute(key) { delete this.attrs[key]; }
  addEventListener(type,fn) { this.events[type]=fn; }
  querySelector(key) { if(!this.parts.has(key)) this.parts.set(key,new Element()); return this.parts.get(key); }
  querySelectorAll() { return []; }
  focus() { this.focused=true; }
  scrollIntoView() { this.scrolled=true; }
  fire(type) { return this.events[type]?.({preventDefault(){}}); }
}
(async () => {
  const nodes=new Map();
  const get=id => {if(!nodes.has(id)) nodes.set(id,new Element());return nodes.get(id);};
  const racks=JSON.parse(fs.readFileSync('data/locations.json','utf8'));
  const requests=[];
  const document={hidden:false,querySelector:get,querySelectorAll:key=>key==='.location-row'?get('#location-list').children.filter(row=>row.className.includes('location-row')):[],createElement:tag=>new Element(tag),createElementNS:(_,tag)=>new Element(tag),addEventListener(){}};
  const fetch=async url=>{
    requests.push(url);
    if(url==='/api/locations') return {ok:true,json:async()=>racks};
    if(url==='/api/sections') return {ok:true,json:async()=>[{name:'Centro de Estudiante',rack_count:8},{name:'Edificio de Ingeniería',rack_count:0}]};
    if(url.endsWith('/history')) return {ok:true,json:async()=>({reports:[],photo_report_id:null,freshness_minutes:30})};
    return {ok:true,json:async()=>[]};
  };
  const window={setTimeout(){return 1},clearTimeout(){},setInterval(){},matchMedia(){return {matches:true}}};
  vm.runInNewContext(fs.readFileSync('app/static/app.js','utf8'),{document,window,fetch,URL:{revokeObjectURL(){},createObjectURL(){return 'blob:test'}},AbortController,CSS:{escape:value=>value},FormData});
  const settle=async()=>{for(let i=0;i<4;i++) await new Promise(resolve=>setImmediate(resolve));};
  await settle();
  assert.equal(get('#location-list').children.filter(row=>row.className==='location-row').length,0);
  assert.equal(get('#location-select').disabled,true);
  assert.equal(get('#submit-button').disabled,true);
  assert.equal(get('#map-centro').disabled,false);
  get('#map-centro').fire('click');await settle();
  assert.equal(get('#section-select').value,'Centro de Estudiante');
  assert.equal(get('#map-centro').attrs['aria-pressed'],'true');
  assert.equal(get('#section-racks-title').focused,true);
  assert.equal(get('#section-racks-title').scrolled,true);
  assert.equal(get('#location-list').children.length,8);
  assert.equal(get('#location-select').value,'');
  assert.equal(get('#submit-button').disabled,true);
  get('#location-list').children[0].fire('click');await settle();
  assert.equal(get('#location-select').value,racks[0].id);
  assert.equal(get('#submit-button').disabled,false);
  assert.equal(get('#upload-zone').disabled,false);
  assert.equal(get('#report-history').hidden,false);
  get('#map-centro').fire('click');await settle();
  assert.equal(get('#location-select').value,racks[0].id);
  get('#available-spaces').value='5';
  get('#section-select').value='Edificio de Ingeniería';get('#section-select').fire('change');await settle();
  assert.equal(get('#location-select').disabled,true);
  assert.equal(get('#location-select').value,'');
  assert.equal(get('#available-spaces').value,'');
  assert.equal(get('#submit-button').disabled,true);
  assert.equal(get('#upload-zone').disabled,true);
  assert.equal(get('#report-history').hidden,true);
  assert.equal(get('#scan-availability').hidden,true);
  assert.match(get('#section-status').textContent,/pending/);
  assert.equal(get('#map-centro').attrs['aria-pressed'],'false');
  get('#section-select').value='Centro de Estudiante';get('#section-select').fire('change');await settle();
  assert.equal(get('#location-list').children.length,8);
  assert.equal(get('#location-select').value,'');
  assert.equal(get('#submit-button').disabled,true);
  console.log('PASS: map activation, keyboard focus/scroll target, dropdown sync, repeated click preserves rack selection, location first, 8 filtered racks, explicit rack selection, empty Engineering state, stale selections cleared, reporting disabled until a rack is chosen.');
})().catch(error=>{console.error(error);process.exitCode=1});

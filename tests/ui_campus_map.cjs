const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const {Element}=require('./dom-harness.cjs');
const racks=require('../data/locations.json');
async function run({library=true,healthy=true}={}){
  const nodes=new Map(),markers=[],events=[],tileEvents={},fits=[];
  const get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id)};
  const map={setView(){return this},fitBounds(...args){fits.push(args)},closePopup(){this.closed=true}};
  const L={map:()=>map,tileLayer:(url,options)=>{assert.equal(url,'https://tile.openstreetmap.org/{z}/{x}/{y}.png');assert.match(options.attribution,/OpenStreetMap/);return {addTo(){return this},on(type,fn){tileEvents[type]=fn}}},divIcon:options=>options,
    marker:(position,options)=>{const marker={position,options,addTo(){return this},bindPopup(popup){this.popup=popup;return this}};markers.push(marker);return marker}};
  vm.runInNewContext(fs.readFileSync('app/static/campus-map.js','utf8'),{
    window:{L:library?L:null,CicloRecommendations:require('../app/static/recommendations.js')},
    document:{querySelector:get,createElement:tag=>new Element(tag),dispatchEvent:event=>events.push(event)},
    CustomEvent:class{constructor(type,options){this.type=type;this.detail=options.detail}},
    fetch:async()=>({ok:healthy,json:async()=>[...racks,{id:'unmapped',coordinate_status:'pending',coordinates:null}]})
  });
  for(let i=0;i<4;i++)await new Promise(resolve=>setImmediate(resolve));
  return {get,markers,events,tileEvents,fits,map};
}
(async()=>{
  const result=await run();
  assert.equal(result.markers.length,26);
  assert.equal(result.get('#map-fit-campus').disabled,false);
  const triple=result.markers.find(marker=>marker.position[0]===18.211216);
  assert.equal(triple.popup.children[1].children.length,3);
  triple.popup.children[1].children[2].children[2].fire('click');
  assert.equal(result.events[0].type,'ciclorum:select-rack');
  assert.equal(result.events[0].detail.rackId,'biblioteca-derecha-small-3');
  assert.equal(result.map.closed,true);
  result.get('#map-fit-campus').fire('click');assert.equal(result.fits.length,2);
  result.tileEvents.tileerror();assert.match(result.get('#campus-map-status').textContent,/background unavailable/);
  assert.match((await run({library:false})).get('#campus-map-status').textContent,/Map unavailable/);
  assert.match((await run({healthy:false})).get('#campus-map-status').textContent,/could not be loaded/);
  console.log('PASS: 44 racks grouped into 26 pins, shared-pin rack selection, campus reset, tile failure, missing library and API failure.');
})().catch(error=>{console.error(error);process.exitCode=1});

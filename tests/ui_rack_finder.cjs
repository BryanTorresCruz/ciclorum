const assert=require('node:assert/strict');
const fs=require('node:fs');const vm=require('node:vm');
const {Element}=require('./dom-harness.cjs');
const engine=require('../app/static/recommendations.js');
(async()=>{
 const nodes=new Map();const get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id)};
 let now=Date.now(), mapped=true, healthy=true;const timestamp=new Date(now).toISOString();
 const requests=[],gps=[],events=[];
 const document={hidden:false,querySelector:get,addEventListener(){},createElement:tag=>new Element(tag),dispatchEvent:event=>events.push(event)};
 const fetch=async url=>{requests.push(url);return {ok:healthy,json:async()=>url==='/api/locations' ? [{id:'A',name:'Rack A',section:'Area A',capacity:8,coordinate_status:mapped?'confirmed':'pending',coordinates:{latitude:18,longitude:-67}},{id:'B',name:'Rack B',section:'Area B',capacity:20,coordinate_status:mapped?'confirmed':'pending',coordinates:{latitude:18.001,longitude:-67}}]:[{location_id:'A',available_spaces:2,reported_at:timestamp},{location_id:'B',available_spaces:5,reported_at:timestamp}]}};
 const window={CicloRecommendations:{...engine,rankRacks:(racks,reports,position)=>engine.rankRacks(racks,reports,position,now)},setInterval(){}};
 const navigator={geolocation:{getCurrentPosition:(success,error)=>gps.push({success,error})}};
 class Clock extends Date{static now(){return now}}
 class CustomEvent{constructor(type,options){this.type=type;this.detail=options.detail}}
 vm.runInNewContext(fs.readFileSync('app/static/rack-finder.js','utf8'),{document,window,navigator,fetch,Date:Clock,CustomEvent});
 const settle=async()=>{for(let i=0;i<5;i++)await new Promise(resolve=>setImmediate(resolve))};
 await settle();assert.equal(gps.length,0);assert.equal(get('#finder-locate').disabled,false);
 const best=get('#finder-most-space');assert(best.children.some(item=>item.textContent==='Rack B'));
 best.children.find(item=>item.tagName==='button').fire('click');assert.equal(events[0].detail.rackId,'B');
 get('#finder-locate').fire('click');gps[0].error({code:1});assert.match(get('#finder-location-status').textContent,/denied/);
 get('#finder-locate').fire('click');gps[1].success({coords:{latitude:18,longitude:-67,accuracy:30}});await settle();
 assert(get('#finder-nearest').children.some(item=>item.textContent==='Rack A'));assert.match(get('#finder-location-status').textContent,/30 m/);
 now+=310000;get('#finder-refresh').fire('click');await settle();assert.match(get('#finder-location-status').textContent,/five minutes/);
 get('#finder-locate').fire('click');get('#finder-refresh').fire('click');await settle();assert.equal(get('#finder-forget').disabled,false);
 get('#finder-forget').fire('click');gps[2].success({coords:{latitude:18,longitude:-67,accuracy:5}});await settle();assert.match(get('#finder-location-status').textContent,/cleared/);
 mapped=false;get('#finder-refresh').fire('click');await settle();assert.equal(get('#finder-locate').disabled,true);assert.match(get('#finder-coordinate-status').textContent,/0 of 2/);
 now+=1800000;get('#finder-refresh').fire('click');await settle();assert(get('#finder-most-space').children.some(item=>/No fresh/.test(item.textContent)));
 healthy=false;get('#finder-refresh').fire('click');await settle();assert.match(get('#finder-status').textContent,/could not be refreshed/);assert.equal(get('#finder-most-space').children.length,0);
 assert(requests.every(url=>url==='/api/locations'||url==='/api/reports'));
 console.log('PASS: no automatic GPS prompt, permission denial, position accuracy/expiry, late callback ignored after clearing, unconfigured pins, expired availability, offline errors, open-rack action, no GPS data in API URLs.');
})().catch(error=>{console.error(error);process.exitCode=1});

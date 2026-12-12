const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const {Element}=require('./dom-harness.cjs');
async function run({gpsAvailable=true,healthy=true}={}){
  const nodes=new Map(),listeners={},windowListeners={},gps=[],cleared=[],events=[],positions=[],destinations=[],timers=new Map();
  let now=Date.now(),timerId=0,interval,centered=0;
  const get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id)};
  const document={hidden:false,querySelector:get,createElement:tag=>new Element(tag),addEventListener(type,fn){(listeners[type]??=[]).push(fn)},dispatchEvent(event){events.push(event);for(const fn of listeners[event.type]||[])fn(event)}};
  const dispatch=(type,detail)=>document.dispatchEvent({type,detail});
  const navigator={geolocation:gpsAvailable?{watchPosition(success,error,options){gps.push({success,error,options});return gps.length-1},clearWatch(id){cleared.push(id)}}:null};
  class Clock extends Date{static now(){return now}}
  class CustomEvent{constructor(type,options){this.type=type;this.detail=options?.detail}}
  const window={CicloRecommendations:require('../app/static/recommendations.js'),CicloCampusMap:{setPosition(...args){positions.push(args)},clearPosition(){positions.push(null)},showDestination(point){destinations.push(point)},centerPosition(){++centered}},addEventListener(type,fn){windowListeners[type]=fn},setTimeout(fn){timers.set(++timerId,fn);return timerId},clearTimeout(id){timers.delete(id)},setInterval(fn){interval=fn}};
  vm.runInNewContext(fs.readFileSync('app/static/navigation.js','utf8'),{document,navigator,window,Date:Clock,CustomEvent,encodeURIComponent,fetch:async()=>({ok:healthy,json:async()=>require('../data/locations.json')})});
  const settle=async()=>{for(let i=0;i<5;i++)await new Promise(resolve=>setImmediate(resolve))};await settle();
  return {get,dispatch,gps,cleared,events,positions,destinations,timers,document,windowListeners,window,settle,advance(ms){now+=ms;interval()},get centered(){return centered}};
}
(async()=>{
  let app=await run();assert.equal(app.gps.length,0);assert.equal(app.get('#navigation-rack').children.length,44);
  assert.equal(app.get('#navigation-directions').hidden,true);
  app.dispatch('ciclorum:navigate-rack',{rackId:'biblioteca-derecha-small-3'});
  let url=new URL(app.get('#navigation-directions').href);assert.equal(url.searchParams.get('destination'),'18.211216,-67.141214');
  assert.equal(url.searchParams.get('travelmode'),'walking');assert.equal(url.searchParams.has('origin'),false);
  app.get('#navigation-mode').value='bicycling';app.get('#navigation-mode').fire('change');assert.equal(new URL(app.get('#navigation-directions').href).searchParams.get('travelmode'),'bicycling');
  app.get('#navigation-start').fire('click');assert.equal(app.gps.length,1);assert.equal(app.get('#navigation-stop').disabled,false);
  app.gps[0].success({coords:{latitude:18.211216,longitude:-67.141214,accuracy:12},timestamp:Date.now()});
  assert.match(app.get('#navigation-summary').textContent,/0 m away/);assert.equal(app.centered,1);
  const urlAfter=app.get('#navigation-directions').href;assert.equal(new URL(urlAfter).searchParams.has('origin'),false);
  app.get('#navigation-stop').fire('click');assert.deepEqual(app.cleared,[0]);assert.equal(app.get('#navigation-center').disabled,true);
  const count=app.positions.length;app.gps[0].success({coords:{latitude:19,longitude:-67},timestamp:Date.now()});assert.equal(app.positions.length,count);
  app.get('#navigation-start').fire('click');app.document.hidden=true;app.dispatch('visibilitychange');assert.deepEqual(app.cleared,[0,1]);assert.match(app.get('#navigation-status').textContent,/paused/);
  app.document.hidden=false;app.get('#navigation-start').fire('click');app.get('#navigation-stop').fire('click');assert.equal(app.cleared.at(-1),2);
  app.get('#navigation-start').fire('click');app.gps.at(-1).success({coords:{latitude:18,longitude:-67,accuracy:25},timestamp:Date.now()});assert.equal(app.get('#navigation-center').disabled,false);
  app.advance(61000);assert.equal(app.get('#navigation-center').disabled,true);
  app.get('#navigation-stop').fire('click');app.get('#navigation-start').fire('click');app.gps.at(-1).error({code:1});assert.match(app.get('#navigation-status').textContent,/denied/);
  app.get('#navigation-start').fire('click');[...app.timers.values()][0]();assert.match(app.get('#navigation-status').textContent,/could not get/);assert.equal(app.get('#navigation-start').disabled,false);
  app.dispatch('ciclorum:rack-changed',{rackId:'not-a-rack'});assert.equal(app.get('#navigation-directions').hidden,true);
  app=await run({gpsAvailable:false});app.get('#navigation-start').fire('click');assert.match(app.get('#navigation-status').textContent,/could not get/);
  app=await run({healthy:false});assert.match(app.get('#navigation-summary').textContent,/could not be loaded/);
  console.log('PASS: GPS opt-in, rack selection, walking/cycling links without origin, live distance, clearWatch(0), cancellation, hidden-page pause, stale fixes, denied/missing GPS, API failure.');
})().catch(error=>{console.error(error);process.exitCode=1});

const assert=require('node:assert/strict');
const {rankRacks,distanceMeters}=require('../app/static/recommendations.js');
const now=Date.now();
const rack=(id,latitude,longitude,capacity=20)=>({id,name:id,capacity,freshness_minutes:30,coordinate_status:'confirmed',coordinates:{latitude,longitude}});
const report=(id,free,age=0)=>({location_id:id,available_spaces:free,reported_at:new Date(now-age).toISOString()});
const a=rack('A',18,-67), b=rack('B',18.001,-67,9), user={latitude:18,longitude:-67};
let result=rankRacks([a,b],[report('A',2),report('B',7)],user,now);
assert.equal(result.nearest.rack.id,'A');assert.equal(result.mostSpace.rack.id,'B');
assert.equal(result.nearest.distance,0);
assert(distanceMeters(user,b.coordinates)>110 && distanceMeters(user,b.coordinates)<112);
assert(distanceMeters({latitude:0,longitude:179.999},{latitude:0,longitude:-179.999})<230);
result=rankRacks([a,b],[report('A',2),report('B',2)],user,now);assert.equal(result.mostSpace.rack.id,'A');
result=rankRacks([a,b],[report('A',2),report('B',7)],null,now);assert.equal(result.nearest,null);assert.equal(result.mostSpace.rack.id,'B');
assert.equal(rankRacks([a],[report('A',9,1800001)],user,now).mostSpace,null);
assert(rankRacks([a],[report('A',9,1800000)],user,now).mostSpace);
assert.equal(rankRacks([a],[report('A',9,-1000)],user,now).mostSpace,null);
assert.equal(rankRacks([a],[report('A',0)],user,now).mostSpace,null);
assert.equal(rankRacks([a],[],user,now).nearest.free,null);
assert.equal(rankRacks([b],[report('B',12)],user,now).mostSpace,null);
const invalid=[{...a,coordinates:null},{...b,coordinate_status:'pending'},{...a,id:'C',coordinates:{latitude:'18',longitude:-67}},{...a,id:'D',coordinates:{latitude:200,longitude:-67}}];
result=rankRacks(invalid,[report('A',3)],user,now);assert.equal(result.locatedRacks,0);assert.equal(result.nearest,null);
assert.equal(rankRacks([a],[],{latitude:NaN,longitude:0},now).nearest,null);
// Exercise the real directory so every configured pin participates in ranking.
const campusRacks=require('../data/locations.json');
assert.equal(campusRacks.length,44);
assert.equal(rankRacks(campusRacks,[],null,now).locatedRacks,44);
for(const campusRack of campusRacks){
  const ranking=rankRacks(campusRacks,[],campusRack.coordinates,now);
  assert.equal(ranking.nearest.distance,0,campusRack.id);
  assert.deepEqual(ranking.nearest.rack.coordinates,campusRack.coordinates);
  assert.equal(ranking.mostSpace,null,'Pins alone must not imply free spaces');
}
const campusById=new Map(campusRacks.map(item=>[item.id,item]));
assert.deepEqual(campusById.get('centro-banco-popular-large-1').coordinates,{latitude:18.210332,longitude:-67.140946});
assert.deepEqual(campusById.get('inin-small-3').coordinates,{latitude:18.210556,longitude:-67.139444});
assert.deepEqual(campusById.get('estefani-small-3').coordinates,{latitude:18.209722,longitude:-67.140000});
assert.deepEqual(campusById.get('coliseo-manual-small-1').coordinates,{latitude:18.213056,longitude:-67.143611});
for(const id of ['biblioteca-derecha-small-1','biblioteca-derecha-small-2','biblioteca-derecha-small-3']){
  assert.deepEqual(campusById.get(id).coordinates,{latitude:18.211216,longitude:-67.141214});
}
console.log('PASS: distances, date-line crossing, nearest vs most-free ranking, ties, fresh/stale/future/zero/invalid reports, invalid and unconfirmed coordinates.');

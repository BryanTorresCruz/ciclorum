(function (root) {
  'use strict';
  function validPosition(point) {
    return point && typeof point.latitude === 'number' && Number.isFinite(point.latitude) && Math.abs(point.latitude) <= 90 && typeof point.longitude === 'number' && Number.isFinite(point.longitude) && Math.abs(point.longitude) <= 180;
  }
  function rackPosition(rack) {
    return rack.coordinate_status === 'confirmed' && validPosition(rack.coordinates) ? rack.coordinates : null;
  }
  function distanceMeters(a, b) {
    const rad = degrees => degrees * Math.PI / 180;
    const dLat = rad(b.latitude-a.latitude), dLon = rad(b.longitude-a.longitude);
    const value = Math.sin(dLat/2)**2 + Math.cos(rad(a.latitude))*Math.cos(rad(b.latitude))*Math.sin(dLon/2)**2;
    return 6371000 * 2 * Math.asin(Math.sqrt(Math.min(1,Math.max(0,value))));
  }
  function rankRacks(racks, reports, position=null, now=Date.now()) {
    const byId = new Map(reports.map(report => [report.location_id,report]));
    const candidates = racks.map(rack => {
      const point = rackPosition(rack);
      const report = byId.get(rack.id);
      const timestamp = report?.reported_at ? Date.parse(report.reported_at) : NaN;
      const age = now-timestamp;
      const threshold = Number(rack.freshness_minutes ?? 30)*60000;
      const available = report?.available_spaces;
      const recent = Number.isFinite(timestamp) && age >= 0 && Number.isFinite(threshold) && age <= threshold;
      const capacityMax = rack.capacity_max ?? rack.capacity;
      const usable = recent && Number.isInteger(available) && available >= 0 && available <= capacityMax;
      return {rack, report:report || null, fresh:usable, free:usable ? available : null,
        distance:validPosition(position) && point ? distanceMeters(position,point) : null};
    });
    const compareDistance = (a,b) => (a.distance ?? Infinity)-(b.distance ?? Infinity) || a.rack.name.localeCompare(b.rack.name);
    const nearest = candidates.filter(item => item.distance !== null).sort(compareDistance)[0] || null;
    const mostSpace = candidates.filter(item => item.free > 0).sort((a,b) => b.free-a.free || compareDistance(a,b))[0] || null;
    return {nearest,mostSpace,locatedRacks:racks.filter(rack=>rackPosition(rack)).length,totalRacks:racks.length};
  }
  const api = {rankRacks,validPosition,distanceMeters,rackPosition};
  if(typeof module !== 'undefined' && module.exports) module.exports=api;
  else root.CicloRecommendations=api;
})(globalThis);
